"""Shared paths, config, manifest and helpers."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
RENDERER = ROOT / "renderer"
ASSETS = ROOT / "assets"
CREDENTIALS = ROOT / "credentials"
LOGO_ORIGINAL = ASSETS / "images" / "Logo" / "skills scholar.jpeg"

STAGES = [
    "research", "script", "storyboard", "visuals", "narration", "compose",
    "render", "mix", "thumbnail", "metadata", "qc", "visual_review", "upload", "verify",
]


class PipelineError(RuntimeError):
    pass


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def load_config() -> dict:
    with open(ROOT / "config" / "channel.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def video_cfg(project_dir: Path | None = None) -> dict:
    """config.video merged with the project's own duration override (set by `new --duration`)."""
    v = dict(load_config()["video"])
    mf = Path(project_dir) / "manifest.json" if project_dir else None
    if mf and mf.exists():
        v.update(read_json(mf).get("video_override") or {})
    return v


def read_json(p: Path) -> Any:
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write_json(p: Path, data: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    tmp.replace(p)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def project_dir(slug: str) -> Path:
    d = PROJECTS / slug
    if not d.exists():
        raise PipelineError(f"project not found: {d}")
    return d


class Manifest:
    """projects/<slug>/manifest.json: the production record and stage state machine."""

    def __init__(self, slug: str):
        self.slug = slug
        self.dir = project_dir(slug)
        self.path = self.dir / "manifest.json"
        self.data = read_json(self.path)

    def save(self) -> None:
        self.data["updated_at"] = now_iso()
        write_json(self.path, self.data)

    def stage(self, name: str) -> dict:
        return self.data["stages"].setdefault(name, {"status": "pending"})

    def mark(self, name: str, status: str, **info: Any) -> None:
        st = self.stage(name)
        st["status"] = status
        st["at"] = now_iso()
        if status == "running":
            st["attempts"] = st.get("attempts", 0) + 1
        st.update(info)
        self.log(f"stage {name} -> {status}" + (f" {info}" if info else ""))
        self.save()

    def done(self, name: str) -> bool:
        return self.stage(name).get("status") in ("done", "skipped")

    def require(self, *names: str) -> None:
        missing = [n for n in names if not self.done(n)]
        if missing:
            raise PipelineError(f"stages not complete: {', '.join(missing)}")

    def log(self, msg: str) -> None:
        line = f"[{now_iso()}] {msg}"
        print(line, flush=True)
        with open(self.dir / "reports" / "production.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


def run(cmd: list[str], cwd: Path | None = None, timeout: int | None = None,
        check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    exe = shutil.which(cmd[0]) or cmd[0]
    proc = subprocess.run([exe, *cmd[1:]], cwd=cwd, timeout=timeout, text=True,
                          capture_output=capture, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "")[-3000:]
        raise PipelineError(f"command failed ({proc.returncode}): {' '.join(cmd[:4])}...\n{tail}")
    return proc


def retry(fn: Callable[[], Any], attempts: int, label: str, base_delay: float = 4.0) -> Any:
    last: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - recoverable by design, re-raised after attempts
            last = e
            print(f"[retry] {label} attempt {i}/{attempts} failed: {str(e)[:400]}", file=sys.stderr, flush=True)
            if i < attempts:
                time.sleep(base_delay * (2 ** (i - 1)))
    raise PipelineError(f"{label} failed after {attempts} attempts: {last}")


def ffprobe_json(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]).stdout
    return json.loads(out)


def media_duration(path: Path) -> float:
    return float(ffprobe_json(path)["format"]["duration"])

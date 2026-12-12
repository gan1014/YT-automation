"""Run the installed youtube-data-skills scripts with the project's existing OAuth login.

The skill scripts (youtube-topic-researcher, youtube-trending-scanner) expect a YT_API_KEY.
Instead of asking for one, we run them unmodified with googleapiclient's `build` patched to
use the authorised Hangova_Arena credentials (read-only search/list calls, ~700 quota units).
"""
from __future__ import annotations

import io
import os
import runpy
import sys
from contextlib import redirect_stdout
from pathlib import Path

from .core import Manifest, PipelineError, now_iso, write_json

SKILLS = Path(r"D:\AI_WORKSPACE\Skills\edu-video-skills\youtube-data-skills")
SCRIPTS = {
    "topic": SKILLS / "youtube-topic-researcher" / "scripts" / "research_topic.py",
    "trending": SKILLS / "youtube-trending-scanner" / "scripts" / "scan_trending.py",
}


def _run_script(path: Path, argv: list[str], cwd: Path) -> str:
    import googleapiclient.discovery as disc
    from .youtube import credentials

    if not path.exists():
        raise PipelineError(f"skill script missing: {path}")
    creds = credentials(interactive=False)
    orig = disc.build

    def build(*a, developerKey=None, **k):  # noqa: N803 - mirror googleapiclient's signature
        k.pop("credentials", None)
        return orig(*a, credentials=creds, cache_discovery=False, **k)

    disc.build = build
    old_argv, old_cwd, old_key = sys.argv, os.getcwd(), os.environ.get("YT_API_KEY")
    os.environ["YT_API_KEY"] = "oauth"   # the script only checks presence; OAuth credentials are used
    buf = io.StringIO()
    try:
        os.chdir(cwd)
        sys.argv = [str(path), *argv]
        with redirect_stdout(buf):
            runpy.run_path(str(path), run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            raise PipelineError(f"{path.name} exited {e.code}: {buf.getvalue()[-800:]}") from None
    finally:
        disc.build = orig
        sys.argv = old_argv
        os.chdir(old_cwd)
        if old_key is None:
            os.environ.pop("YT_API_KEY", None)
        else:
            os.environ["YT_API_KEY"] = old_key
    return buf.getvalue()


def research(m: Manifest, query: str, days: int = 30, max_results: int = 50) -> dict:
    out_root = m.dir / "research" / "youtube"
    out_root.mkdir(parents=True, exist_ok=True)
    logs = {
        "topic": _run_script(SCRIPTS["topic"], [query, "--max-results", str(max_results), "--reports-dir", str(out_root)], out_root),
        "trending": _run_script(SCRIPTS["trending"], [query, "--days", str(days), "--reports-dir", str(out_root)], out_root),
    }
    data = sorted(str(p.relative_to(m.dir)) for p in (out_root / "data").glob("*.json"))
    if len(data) < 2:
        raise PipelineError(f"YouTube research produced {len(data)} data files; expected topic + trending JSON")
    rec = {"query": query, "at": now_iso(), "data_files": data, "auth": "oauth (authorised channel)",
           "skills": [str(SCRIPTS["topic"]), str(SCRIPTS["trending"])],
           "stdout_tail": {k: v[-1500:] for k, v in logs.items()}}
    write_json(m.dir / "research" / "youtube_research.json", rec)
    return rec

"""Fixture tests for the three P1 patches. Never touches live production files.

Builds a throwaway fixture root (copies of orchestrator/, config/, produce.ps1 and read-only copies of the
Feynman project's storyboard/script/research/hf/timeline), applies each patch to the COPIES through the
patch scripts' own --apply path (targets re-pointed), then tests behaviour.

Run with the project venv:  D:\\AUTO_YOUTUBE_SYSTEM\\.venv\\Scripts\\python.exe run_fixture_tests.py <fixture_dir>
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

LIVE = Path(r"D:\AUTO_YOUTUBE_SYSTEM")
FEYN = LIVE / "projects" / "20261211-143517"
PATCHES = Path(__file__).resolve().parent.parent
HF_REAL = LIVE / "renderer" / "node_modules" / ".bin" / "hyperframes.cmd"
RESULTS: list[tuple[str, bool, str]] = []


def ok(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond), detail))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {('- ' + detail) if detail else ''}", flush=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_patch(fname: str):
    spec = importlib.util.spec_from_file_location(fname[:-3], PATCHES / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def retarget(mod, mapping: dict[Path, Path]) -> list[dict]:
    ts = copy.deepcopy(mod.TARGETS)
    for t in ts:
        t["path"] = mapping[t["path"]]
    return ts


def main(fx: Path) -> int:
    live_hashes = {p: sha(p) for p in [LIVE / "produce.ps1", *sorted((LIVE / "orchestrator").glob("*.py"))]}
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copytree(LIVE / "orchestrator", fx / "orchestrator", ignore=shutil.ignore_patterns("__pycache__", "*.bak-*"))
    shutil.copytree(LIVE / "config", fx / "config")
    shutil.copy2(LIVE / "produce.ps1", fx / "produce.ps1")
    mapping = {LIVE / "produce.ps1": fx / "produce.ps1"}
    for p in (LIVE / "orchestrator").glob("*.py"):
        mapping[p] = fx / "orchestrator" / p.name
    import _patchlib  # noqa: F401  (loaded via the patch modules' sys.path insert)

    p1, p2, p3 = (load_patch(f) for f in ("patch_01_usage_limit.py", "patch_02_research_number_validation.py",
                                          "patch_03_text_overflow.py"))

    # ---------------- apply-path safety on copies
    pl = sys.modules["_patchlib"]
    tgt = retarget(p2, mapping)
    f = tgt[0]["path"]
    orig = f.read_bytes()
    f.write_bytes(orig + b"\n# drift\n")
    rc = pl.main("patch_02", tgt, ["--apply"])
    ok("refuses --apply when the original hash changed", rc == 1 and f.read_bytes() == orig + b"\n# drift\n"
       and not list(f.parent.glob(f.name + ".bak-*")), f"rc={rc}")
    f.write_bytes(orig)

    real_validate = pl.validate_text
    calls = {"n": 0}

    def failing(t, text):
        calls["n"] += 1
        if calls["n"] > len(p3.TARGETS):         # first call after the writes
            raise pl.PatchError("simulated post-write failure")
        return real_validate(t, text)
    pl.validate_text = failing
    tgt3 = retarget(p3, mapping)
    before = {t["path"]: sha(t["path"]) for t in tgt3}
    rc = pl.main("patch_03", tgt3, ["--apply"])
    pl.validate_text = real_validate
    ok("forced failure after writing restores ALL targets", rc == 1 and all(sha(p) == h for p, h in before.items()),
       f"rc={rc}")
    for t in tgt3:
        for b in t["path"].parent.glob(t["path"].name + ".bak-*"):
            b.unlink()
    time.sleep(1.1)

    for mod, label in ((p1, "patch_01"), (p2, "patch_02"), (p3, "patch_03")):
        ts = retarget(mod, mapping)
        rc = pl.main(label, ts, ["--apply"])
        baks = [b for t in ts for b in t["path"].parent.glob(t["path"].name + ".bak-*")]
        ok(f"{label} --apply on fixture copies", rc == 0 and len(baks) == len(ts)
           and all(sha(b) == t["sha256"] for t in ts for b in t["path"].parent.glob(t["path"].name + ".bak-*")),
           f"rc={rc}, {len(baks)} verified backup(s)")
        time.sleep(1.1)
        rc = pl.main(label, retarget(mod, mapping), ["--apply"])
        ok(f"{label} second --apply refused (already patched)", rc == 1)

    test_usage_limit(fx)
    test_numbers(fx)
    test_overflow(fx)

    ok("live production files unchanged", all(sha(p) == h for p, h in live_hashes.items()))
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    (fx / "results.json").write_text(json.dumps([{"test": n, "pass": p, "detail": d} for n, p, d in RESULTS],
                                                indent=2), encoding="utf-8")
    return 1 if failed else 0


# ---------------------------------------------------------------- P1-01
STUB_MAIN = '''import os, sys
cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "new":
    print("fixture-slug")
elif cmd == "final-check":
    sys.exit(0 if os.environ.get("FAKE_FINAL") == "ok" else 1)
'''
FAKE_CLAUDE = r'''@echo off
echo call>>"%~dp0count.txt"
if "%FAKE_CLAUDE_MODE%"=="limit" goto limit
echo Working on stage narration; the time limit for this step is fine.
echo Error: stage failed, will resume
exit /b 1
:limit
echo Partial output before the stop.
echo You've hit your 5-hour limit - resets 4:10pm (Asia/Kolkata)
exit /b 1
'''


def run_produce(root: Path, script: Path, mode: str, final: str = "fail") -> tuple[int, int, str]:
    bin_ = root / "bin"
    (bin_ / "count.txt").unlink(missing_ok=True)
    env = dict(os.environ, PATH=f"{bin_};{os.environ['PATH']}", FAKE_CLAUDE_MODE=mode, FAKE_FINAL=final)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Topic", "x"],
                       cwd=root, env=env, capture_output=True, text=True, timeout=300)
    n = len((bin_ / "count.txt").read_text().split()) if (bin_ / "count.txt").exists() else 0
    return r.returncode, n, r.stdout + r.stderr


def test_usage_limit(fx: Path) -> None:
    root = fx / "ps_root"
    (root / "orchestrator").mkdir(parents=True)
    (root / "bin").mkdir()
    (root / "orchestrator" / "__init__.py").write_text("", encoding="utf-8")
    (root / "orchestrator" / "__main__.py").write_text(STUB_MAIN, encoding="utf-8")
    (root / "bin" / "claude.cmd").write_text(FAKE_CLAUDE, encoding="ascii")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(root / ".venv")], check=True)
    shutil.copy2(LIVE / "produce.ps1", root / "produce_original.ps1")
    shutil.copy2(fx / "produce.ps1", root / "produce.ps1")          # patched copy

    rc, n, _ = run_produce(root, root / "produce_original.ps1", "limit")
    ok("baseline (unpatched) burns every attempt on a usage limit", rc == 1 and n == 3, f"rc={rc}, claude runs={n}")
    rc, n, out = run_produce(root, root / "produce.ps1", "limit")
    ok("patched: usage limit stops after 1 attempt with exit 5", rc == 5 and n == 1 and "PAUSED" in out
       and "-Resume fixture-slug" in out, f"rc={rc}, claude runs={n}")
    rc, n, out = run_produce(root, root / "produce.ps1", "generic")
    ok("patched: ordinary failure still retries 3 times (word 'limit' in normal output ignored)",
       rc == 1 and n == 3 and "PAUSED" not in out, f"rc={rc}, claude runs={n}")
    rc, n, _ = run_produce(root, root / "produce.ps1", "generic", final="ok")
    ok("patched: success path unchanged (exit 0 after 1 attempt)", rc == 0 and n == 1, f"rc={rc}, claude runs={n}")
    # the exact pattern against the real UTF-16 attempt logs of the baseline run (read-only)
    ps = ("$n=0; Get-ChildItem 'D:\\AUTO_YOUTUBE_SYSTEM\\logs\\run_20261211-143517_attempt*.log' | % { "
          "if (Get-Content -LiteralPath $_.FullName -Tail 15 | Select-String -Pattern "
          f"'{load_patch('patch_01_usage_limit.py').LIMIT_PATTERN}' | Select-Object -First 1) {{ $n++ }} }}; $n")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    ok("pattern matches all 3 real baseline usage-limit logs", r.stdout.strip() == "3", f"matched {r.stdout.strip()}/3")


# ---------------------------------------------------------------- P1-02
def test_numbers(fx: Path) -> None:
    sys.path.insert(0, str(fx))
    for k in [k for k in sys.modules if k == "orchestrator" or k.startswith("orchestrator.")]:
        del sys.modules[k]
    import orchestrator.validate as v
    assert Path(v.__file__).resolve().parent == (fx / "orchestrator").resolve(), "imported the wrong orchestrator"
    proj = fx / "proj"
    for sub in ("storyboard", "script", "research"):
        (proj / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy2(FEYN / "script" / "script.json", proj / "script" / "script.json")
    shutil.copy2(FEYN / "research" / "research.json", proj / "research" / "research.json")
    sbp, scp = proj / "storyboard" / "storyboard.json", proj / "script" / "script.json"

    shutil.copy2(FEYN / "storyboard" / "storyboard.json", sbp)
    e, _ = v.validate_storyboard(sbp, scp)
    ok("approved Feynman storyboard still passes (no false positives)", not e, "; ".join(e)[:300])

    bak = sorted((FEYN / "storyboard").glob("storyboard.json.bak-*"))[0]
    shutil.copy2(bak, sbp)
    e, _ = v.validate_storyboard(sbp, scp)
    num = [x for x in e if "shows the number" in x]
    ok("original s05 invented percentages flagged", any("s05" in x and "90" in x for x in num)
       and any("s05" in x and "25" in x for x in num), f"{len(num)} number errors: " + " | ".join(num)[:400])

    sb = json.loads((FEYN / "storyboard" / "storyboard.json").read_text(encoding="utf-8"))
    s05 = next(s for s in sb["scenes"] if s["id"] == "s05")
    s05["params"]["cards"].append({"k": "Studies Reviewed", "v": "73"})
    s02 = next(s for s in sb["scenes"] if s["id"] == "s02")
    s02["params"]["subtitle"] = "Learn anything in 3 days"
    sbp.write_text(json.dumps(sb), encoding="utf-8")
    e, _ = v.validate_storyboard(sbp, scp)
    ok("unsupported card value 73 flagged", any("s05" in x and "number 73" in x for x in e))
    ok("unsupported subtitle number 3 flagged", any("s02" in x and "number 3" in x for x in e))

    s05["params"]["cards"][-1] = {"k": "Review Published", "v": "2013"}
    s02["params"]["subtitle"] = "Learn anything by explaining it"
    sbp.write_text(json.dumps(sb), encoding="utf-8")
    e, _ = v.validate_storyboard(sbp, scp)
    ok("research-backed number 2013 accepted", not [x for x in e if "shows the number" in x], "; ".join(e)[:200])

    sc = {"type": "glass_ui", "params": {"window_title": "4 Steps"}}
    left = v._digits(" ".join(v.screen_texts(sc))) - v._backing("The method has four simple steps.")
    ok("small count spoken in the scene VO accepted ('4 Steps' with 'four simple steps')", not left, str(left))
    stat = {"type": "stat_reveal", "params": {"value": 42.5, "decimals": 1, "suffix": "%", "caption": "x"}}
    ok("stat_reveal value is checked", "42.5" in v._digits(" ".join(v.screen_texts(stat))))


# ---------------------------------------------------------------- P1-03
def test_overflow(fx: Path) -> None:
    import orchestrator.__main__ as mm
    import orchestrator.composer as comp
    import orchestrator.qc as qc  # noqa: F401  (import must succeed: qc now imports render.layout_check)
    import orchestrator.render as rd
    from orchestrator.core import PipelineError
    rd.HF_BIN = HF_REAL
    projs = {}
    for name in ("clean", "clipped"):
        d = fx / "p3" / name
        shutil.copytree(FEYN / "hf", d / "hf", ignore=shutil.ignore_patterns(".hyperframes"))
        (d / "audio").mkdir(parents=True)
        (d / "reports").mkdir()
        shutil.copy2(FEYN / "audio" / "timeline.json", d / "audio" / "timeline.json")
        projs[name] = SimpleNamespace(dir=d)
    idx = projs["clipped"].dir / "hf" / "index.html"
    html = idx.read_text(encoding="utf-8")
    assert html.count(">One Concept<") == 1
    idx.write_text(html.replace(">One Concept<", ">Choose One Concept<"), encoding="utf-8")   # the baseline defect

    t0 = time.time()
    rep = rd.layout_check(projs["clean"])
    ok("clean composition: no clipped text", not rep["clipped_text"], f"{rep['samples']} samples, {time.time() - t0:.0f}s")
    t0 = time.time()
    rep = rd.layout_check(projs["clipped"])
    hit = [c for c in rep["clipped_text"] if c["text"] == "Choose One Concept"]
    ok("clipped label 'Choose One Concept' detected", bool(hit),
       f"{[(c['code'], round(c['rect']['left'], 1)) for c in hit]}, {time.time() - t0:.0f}s")
    ok("layout_check.json written", (projs["clipped"].dir / "reports" / "layout_check.json").exists())

    comp.compose = lambda m: None      # isolate _compose: no real compose/lint on the fixture
    rd.lint = lambda m: {"errorCount": 0}
    try:
        mm._compose(projs["clipped"])
        ok("compose stage fails on clipped text", False)
    except PipelineError as ex:
        ok("compose stage fails on clipped text", "Choose One Concept" in str(ex))
    ok("compose stage passes clean composition", mm._compose(projs["clean"]) == {"errorCount": 0})


if __name__ == "__main__":
    sys.path.insert(0, str(PATCHES))
    sys.exit(main(Path(sys.argv[1])))

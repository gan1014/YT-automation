"""Shared safety logic for the P1 patch scripts. Nothing here runs on import.

Each patch script declares TARGETS: a list of dicts
    {"path": Path, "sha256": <original hash>, "kind": "py"|"ps1", "edits": [(old, new, where), ...]}
`where` names the affected function/section and is only for the report.

Modes (exactly one argument; there is no default action):
    --dry-run  read-only: verify hashes, apply edits in memory, validate, print diffs, list backups
    --apply    same checks, then refuse unless every target still has its recorded original hash,
               create NEW SHA-256-verified backups (never overwriting one), write atomically,
               re-validate from disk, and restore ALL targets from their backups on any failure
"""
from __future__ import annotations

import datetime
import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class PatchError(Exception):
    pass


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_exact(p: Path) -> str:
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def write_exact(p: Path, text: str) -> None:
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def patched_text(t: dict, text: str) -> str:
    crlf = "\r\n" in text
    s = text.replace("\r\n", "\n")
    for old, new, where in t["edits"]:
        if s.count(old) != 1:
            raise PatchError(f"{t['path'].name}: edit for {where} matches {s.count(old)} times (need exactly 1)")
        s = s.replace(old, new)
    return s.replace("\n", "\r\n") if crlf else s


def validate_text(t: dict, text: str) -> None:
    s = text.replace("\r\n", "\n")
    for old, new, where in t["edits"]:
        if s.count(new) != 1:
            raise PatchError(f"{t['path'].name}: new block for {where} not present exactly once")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / ("check" + (".ps1" if t["kind"] == "ps1" else ".py"))
        write_exact(f, text)
        if t["kind"] == "py":
            try:
                compile(text, str(t["path"]), "exec")
            except SyntaxError as e:
                raise PatchError(f"{t['path'].name}: patched file does not compile: {e}")
        else:
            ps = ("$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile("
                  f"'{f}',[ref]$null,[ref]$e); exit $e.Count")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
            if r.returncode != 0:
                raise PatchError(f"{t['path'].name}: {r.returncode} PowerShell parse error(s)")


def _enclosing(text: str, old: str, kind: str) -> tuple[int, str]:
    s = text.replace("\r\n", "\n")
    line = s[: s.index(old)].count("\n") + 1
    pat = re.compile(r"^\s*def (\w+)" if kind == "py" else r"^\s*(function \w+|for \(.*\)|if \(.*\))")
    for k in range(line - 1, -1, -1):
        mm = pat.match(s.split("\n")[k])
        if mm:
            return line, mm.group(1)
    return line, "(module level)"


def backups_for(p: Path) -> list[Path]:
    return sorted(p.parent.glob(p.name + ".bak-*"))


def report(targets: list[dict]) -> list[tuple[dict, str, str]]:
    out = []
    for t in targets:
        p = t["path"]
        cur = read_exact(p)
        h = sha(p)
        print(f"\n=== {p}")
        print(f"recorded original sha256: {t['sha256']}")
        print(f"current sha256:           {h}  ({'MATCH' if h == t['sha256'] else 'CHANGED - apply would be refused'})")
        b = backups_for(p)
        print("existing backups: " + (", ".join(x.name for x in b) if b else "none") + " (never overwritten)")
        for old, new, where in t["edits"]:
            if cur.replace("\r\n", "\n").count(old) != 1:
                raise PatchError(f"{p.name}: original text for {where} not found exactly once "
                                 "(already applied, or the file changed)")
            line, fn = _enclosing(cur, old, t["kind"])
            print(f"edit: {where} | starts at line {line} | enclosing: {fn}")
        new = patched_text(t, cur)
        validate_text(t, new)
        a, z = cur.replace("\r\n", "\n"), new.replace("\r\n", "\n")
        print("".join(difflib.unified_diff(a.splitlines(True), z.splitlines(True), f"{p.name} (current)",
                                           f"{p.name} (patched)", n=2)))
        out.append((t, cur, new))
    return out


def rollback_text(backups: dict) -> str:
    lines = ["Rollback (PowerShell), then confirm each hash equals the recorded original:"]
    for f, b in backups.items():
        lines.append(f'  Copy-Item -LiteralPath "{b}" -Destination "{f}" -Force; (Get-FileHash "{f}").Hash')
    return "\n".join(lines)


def main(name: str, targets: list[dict], argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in ("--dry-run", "--apply"):
        print(f"usage: python {name} --dry-run | --apply   (exactly one; nothing happens otherwise)")
        return 2
    try:
        plans = report(targets)
        if argv[0] == "--dry-run":
            stamp = "<timestamp>"
            print(rollback_text({t["path"]: t["path"].with_name(f"{t['path'].name}.bak-{stamp}") for t in targets}))
            print("\nDRY RUN OK: all edits validated in memory; nothing was modified.")
            return 0
        for t, cur, _ in plans:
            if sha(t["path"]) != t["sha256"]:
                raise PatchError(f"{t['path']} changed since this patch was prepared; refusing to apply")
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backups = {}
        for t, _, _ in plans:
            f = t["path"]
            bak = f.with_name(f"{f.name}.bak-{stamp}")
            if bak.exists():
                raise PatchError(f"backup already exists, refusing to overwrite: {bak}")
            shutil.copy2(f, bak)
            if sha(bak) != t["sha256"]:
                raise PatchError(f"backup verification failed for {f}; nothing was modified")
            backups[f] = bak
            print(f"backup verified (sha256 match): {bak}")
    except PatchError as e:
        print(f"ABORTED before modifying anything: {e}")
        return 1
    try:
        for t, _, new in plans:
            tmp = t["path"].with_name(t["path"].name + ".patchtmp")
            write_exact(tmp, new)
            os.replace(tmp, t["path"])
        for t, _, new in plans:
            disk = read_exact(t["path"])
            if disk != new:
                raise PatchError(f"{t['path'].name}: file on disk differs from the validated content")
            validate_text(t, disk)
    except Exception as e:  # noqa: BLE001 - any failure restores every target
        for f, b in backups.items():
            shutil.copy2(b, f)
        ok = all(sha(f) == t["sha256"] for (t, _, _), f in zip(plans, backups))
        print(f"FAILED: {e}\nrestored all targets from backups ({'hash-verified' if ok else 'HASH MISMATCH, check manually'})")
        return 1
    print("APPLIED and validated.\n" + rollback_text(backups))
    return 0


if __name__ == "__main__":
    sys.exit("_patchlib is a library; run one of the patch_0N scripts")

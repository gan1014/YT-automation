"""P1-01: stop the retry loop on a Claude usage limit instead of burning the remaining attempts.

Target: D:\\AUTO_YOUTUBE_SYSTEM\\produce.ps1, the attempt loop (lines 46-69) and the header.
Problem (baseline, 2026-12-11): attempt 1 hit "You've hit your 5-hour limit · resets 4:10pm"; attempts 2 and 3
started within 5 s, hit the same limit and the run ended "FAILED after 3 attempts".
Change: after final-check and the blocked.md check, read the last 15 lines of the attempt log; on a usage-limit
message print the reset text and the resume command, and exit 5 (new code) without starting another attempt.
Ordinary failures still retry exactly as before. No other behaviour changes; private-only upload is untouched.

Usage: python patch_01_usage_limit.py --dry-run | --apply
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _patchlib import main  # noqa: E402

PRODUCE = Path(r"D:\AUTO_YOUTUBE_SYSTEM\produce.ps1")
LIMIT_PATTERN = "you.ve hit your [a-z0-9 -]*limit|usage limit reached"

TARGETS = [{
    "path": PRODUCE,
    "sha256": "6012b245f50d1afa50de8c84ea95201e899ac66c66f3e1529e02986c91d4aab3",
    "kind": "ps1",
    "edits": [
        ("  Exit code 0 only when YouTube confirms the upload is PRIVATE.\n",
         "  Exit code 0 only when YouTube confirms the upload is PRIVATE.\n"
         "  Exit code 5: Claude usage limit reached; completed stages are kept, resume later with -Resume <slug>.\n",
         "header comment (exit codes)"),
        ('    exit 4\n  }\n  Say "not finished yet; resuming"\n',
         '    exit 4\n  }\n'
         '  # A Claude usage limit cannot clear by retrying now: stop instead of burning the remaining attempts.\n'
         '  $limit = Get-Content -LiteralPath $log -Tail 15 -ErrorAction SilentlyContinue |\n'
         f'    Select-String -Pattern "{LIMIT_PATTERN}" | Select-Object -First 1\n'
         '  if ($limit) {\n'
         '    Say "PAUSED: Claude usage limit reached ($($limit.Line.Trim())). Completed stages are saved; nothing was published."\n'
         '    Say "Resume after the reset with: produce.cmd -Resume $Slug"\n'
         '    exit 5\n'
         '  }\n'
         '  Say "not finished yet; resuming"\n',
         "attempt loop: after the blocked.md check"),
    ],
}]

if __name__ == "__main__":
    sys.exit(main(Path(__file__).name, TARGETS, sys.argv[1:]))

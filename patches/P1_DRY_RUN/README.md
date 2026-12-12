# P1 patches (prepared 2026-12-11, NOT applied)

Three independent patches; each touches different files and can be applied alone, in any order.

| Patch | Targets (original SHA-256) | Effect |
|---|---|---|
| `patch_01_usage_limit.py` | `produce.ps1` (6012b245f50d1afa50de8c84ea95201e899ac66c66f3e1529e02986c91d4aab3) | Claude usage limit: stop after the attempt with exit 5 and a resume command; ordinary failures still retry |
| `patch_02_research_number_validation.py` | `orchestrator/validate.py` (ece5168b12e4bfaba51989627857b3a2eec9123c24d753b9c242ba90511a1078) | every number drawn on screen must appear in a research claim or the scene's spoken line; storyboard error otherwise (QC re-checks) |
| `patch_03_text_overflow.py` | `orchestrator/render.py` (3af04ff127a8559e1132ea79384c9ba143a332a6438a7ca154c1bb522daa192c), `orchestrator/__main__.py` (7deb1cb1616827479c0240f7c109765236a7c640b6ec894a8b0d779bafb814b1), `orchestrator/qc.py` (e8d4a78b76f2ea7e5ffbfa98958adf34c496d39945ce8e01235df2d99267c925) | `hyperframes check` layout inspection, 3 samples per scene; clipped text fails compose and the new QC check `no_clipped_text` |

`_patchlib.py` holds the shared safety logic. Outputs: `dryrun_*.txt` (diffs and line numbers), `fixture_test_output.txt`.

## Use

```
python patch_0N_....py --dry-run     # read-only
python patch_0N_....py --apply       # only after approval
```

`--apply` refuses unless each target still has the recorded original hash. It creates `<file>.bak-<timestamp>` (never overwriting one) and verifies it by SHA-256, writes atomically, re-validates from disk (Python compile / PowerShell parse plus the edit blocks), and restores all of the patch's targets if anything fails.

## Rollback

`--apply` prints the exact backup paths. To roll back one patch (PowerShell):

```
Copy-Item -LiteralPath "<file>.bak-<timestamp>" -Destination "<file>" -Force
(Get-FileHash "<file>").Hash   # must equal the original hash in the table above
```

For patch 03, restore all three files (render.py, __main__.py, qc.py) from the same timestamp.

## Tests

`tests/run_fixture_tests.py <empty scratch dir>` (run with `.venv\Scripts\python.exe`) copies the targets into the scratch directory, applies the patches to the copies, and runs 26 behaviour tests. Live files are hash-checked before and after the run.

<#
  SkillScholar: ONE COMMAND from topic research to a verified PRIVATE YouTube upload.

    powershell -ExecutionPolicy Bypass -File D:\AUTO_YOUTUBE_SYSTEM\produce.ps1
    powershell -ExecutionPolicy Bypass -File D:\AUTO_YOUTUBE_SYSTEM\produce.ps1 -Topic "The Feynman technique" -Duration 180
    powershell -ExecutionPolicy Bypass -File D:\AUTO_YOUTUBE_SYSTEM\produce.ps1 -Resume 20261211-150000

  Exit code 0 only when YouTube confirms the upload is PRIVATE.
  Exit code 5: Claude usage limit reached; completed stages are kept, resume later with -Resume <slug>.
#>
param(
  [string]$Topic = "",
  [int]$Duration = 180,
  [string]$Aspect = "16:9",
  [string]$Resume = "",
  [int]$MaxAttempts = 3
)
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
Set-Location $Root
$Py = Join-Path $Root ".venv\Scripts\python.exe"
New-Item -ItemType Directory -Force (Join-Path $Root "logs") | Out-Null

function Say($m) { Write-Host "[produce $(Get-Date -Format HH:mm:ss)] $m" }

# 1. preflight (tools, logo, skills, credentials)
& $Py -m orchestrator preflight | Out-Host
if ($LASTEXITCODE -ne 0) {
  if (-not (Test-Path (Join-Path $Root "credentials\youtube_token.json"))) {
    Say "YouTube is not authorised yet. Opening the one-time Google consent in your browser..."
    & $Py -m orchestrator auth
    if ($LASTEXITCODE -ne 0) { Say "YouTube authorisation failed."; exit 3 }
    & $Py -m orchestrator preflight | Out-Null
  }
  if ($LASTEXITCODE -ne 0) { Say "Preflight failed; see the checks above."; exit 2 }
}
& $Py -m orchestrator whoami | Out-Host
if ($LASTEXITCODE -ne 0) { Say "YouTube token invalid. Run: $Py -m orchestrator auth"; exit 3 }

# 2. project
if ($Resume) { $Slug = $Resume } else { $out = & $Py -m orchestrator new "--topic=$Topic" "--duration=$Duration" "--aspect=$Aspect"
  if ($LASTEXITCODE -ne 0 -or -not $out) { Say "could not create the project (see error above)"; exit 2 }
  $Slug = ($out | Select-Object -Last 1).Trim() }
Say "project: $Slug"

# 3. Claude runs the producer skill headless; re-launched to resume on recoverable failures
for ($i = 1; $i -le $MaxAttempts; $i++) {
  $log = Join-Path $Root "logs\run_${Slug}_attempt$i.log"
  Say "attempt $i/$MaxAttempts (log: $log)"
  $prompt = @"
Use the skillscholar-producer skill (read D:\AUTO_YOUTUBE_SYSTEM\.claude\skills\skillscholar-producer\SKILL.md first and follow it exactly).
Project slug: $Slug. Project root: D:\AUTO_YOUTUBE_SYSTEM.
Run every remaining stage autonomously, resuming from the manifest, through to a verified PRIVATE upload and final-check.
This is attempt $i of $MaxAttempts. Do not ask questions; there is no human in this session.
"@
  $ErrorActionPreference = "Continue"   # claude may print warnings on stderr; only exit codes matter
  claude -p $prompt --permission-mode acceptEdits --max-turns 400 --output-format text 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log
  $ErrorActionPreference = "Stop"
  & $Py -m orchestrator final-check $Slug | Out-Host
  if ($LASTEXITCODE -eq 0) {
    Say "DONE: verified PRIVATE upload. Report: projects\$Slug\reports\final_report.md"
    exit 0
  }
  if (Test-Path (Join-Path $Root "projects\$Slug\reports\blocked.md")) {
    Say "BLOCKED (needs attention):"
    Get-Content (Join-Path $Root "projects\$Slug\reports\blocked.md") | Out-Host
    exit 4
  }
  # A Claude usage limit cannot clear by retrying now: stop instead of burning the remaining attempts.
  $limit = Get-Content -LiteralPath $log -Tail 15 -ErrorAction SilentlyContinue |
    Select-String -Pattern "you.ve hit your [a-z0-9 -]*limit|usage limit reached" | Select-Object -First 1
  if ($limit) {
    Say "PAUSED: Claude usage limit reached ($($limit.Line.Trim())). Completed stages are saved; nothing was published."
    Say "Resume after the reset with: produce.cmd -Resume $Slug"
    exit 5
  }
  Say "not finished yet; resuming"
}
Say "FAILED after $MaxAttempts attempts. Nothing was published. See logs\ and projects\$Slug\reports\."
exit 1

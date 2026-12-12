@echo off
rem One-command SkillScholar production. Usage: produce.cmd [-Topic "..."] [-Resume <slug>]
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0produce.ps1" %*

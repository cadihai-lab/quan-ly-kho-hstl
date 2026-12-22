@echo off
rem Bam dup de cai moi hoac cap nhat Kho HSTL (tu xin quyen Administrator).
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0'"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0CAI_DAT.ps1" %*
pause

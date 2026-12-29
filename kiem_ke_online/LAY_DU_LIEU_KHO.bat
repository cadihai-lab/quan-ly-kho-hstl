@echo off
chcp 65001 >nul
rem Bam dup de lay du lieu kho hien tai cho chuong trinh kiem ke. Chi doc, khong sua phan mem kho.
set "KHO=C:\kho-hstl"
set "RA=%~dp0DU_LIEU_KIEM_KE"
"%KHO%\venv\Scripts\python.exe" "%~dp0lay_du_lieu_kho.py" "%KHO%" "%RA%"
if not errorlevel 1 explorer "%RA%"
pause

@echo off
REM Usage: drag your exported HTML file onto publish.bat  (or: publish.bat "C:\path\XAUUSD_plan.html")
REM Needs Git for Windows and this repo cloned on your PC.
setlocal
if "%~1"=="" (
  echo Drag an HTML file onto this script, or run: publish.bat "path\to\file.html"
  pause
  exit /b 1
)
cd /d "%~dp0"
git pull --quiet
for %%F in (%*) do copy /Y "%%~F" "uploads\" >nul && echo Added %%~nxF
git add uploads
git commit -m "Plan update %date% %time%"
git push
echo.
echo Done. The links update in about 1-2 minutes.
pause

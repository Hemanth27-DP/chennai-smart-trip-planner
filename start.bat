@echo off
rem Double-click this file to start the app. Close the window or press Ctrl+C to stop it.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py start.py %*
goto done
:python
where python >nul 2>nul
if errorlevel 1 goto missing
python start.py %*
goto done
:missing
echo Python is not installed. Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
pause
exit /b 1
:done
if not errorlevel 1 exit /b 0
pause
exit /b 1

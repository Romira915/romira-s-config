@echo off
rem Launched by Herdr [[keys.command]] (type = popup) on Windows: open MSYS2 fish in the focused pane directory.
rem Herdr tracks the cwd of the pane's top process only, so ask pane-cwd.ps1 for the real shell cwd.
if defined HERDR_ACTIVE_PANE_ID for /f "usebackq delims=" %%D in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0pane-cwd.ps1" -PaneId "%HERDR_ACTIVE_PANE_ID%"`) do cd /d "%%D"
call "%~dp0msys2-fish.cmd"
exit /b %ERRORLEVEL%

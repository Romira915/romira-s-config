@echo off
rem Launched by Herdr [[keys.command]] (type = pane) on Windows: run thumbs-copy.sh with MSYS2 bash.
rem Herdr runs commands through cmd /d /c on Windows, so a .sh path cannot be given directly.
rem HERDR_ACTIVE_PANE_ID and HERDR_BIN_PATH are inherited from Herdr.
setlocal
set "MSYS2_ROOT=%USERPROFILE%\scoop\apps\msys2\current"
set "MSYSTEM=UCRT64"
set "CHERE_INVOKING=1"
set "MSYS2_PATH_TYPE=inherit"
"%MSYS2_ROOT%\usr\bin\bash.exe" -l "%~dp0thumbs-copy.sh"
exit /b %ERRORLEVEL%

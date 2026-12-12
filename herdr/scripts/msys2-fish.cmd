@echo off
rem Launched by Herdr via [terminal] default_shell: start MSYS2 (scoop) fish on UCRT64.
rem default_shell cannot take arguments, so fish -l is fixed here.
rem Not routed through msys2_shell.cmd: it adds an extra process layer between Herdr and fish.
setlocal
set "MSYS2_ROOT=%USERPROFILE%\scoop\apps\msys2\current"
set "MSYSTEM=UCRT64"
set "CHERE_INVOKING=1"
set "MSYS2_PATH_TYPE=inherit"
"%MSYS2_ROOT%\usr\bin\fish.exe" -l
exit /b %ERRORLEVEL%

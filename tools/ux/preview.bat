@echo off
rem Private preview of UX-005 on this computer. Nothing is published. It only reads the finished site, never the database.
rem   tools\ux\preview.bat           the site as it would be published
rem   tools\ux\preview.bat again     the same, without building it again
cd /d "%~dp0..\.."
set PYTHONUTF8=1
set PAKSH_VENDOR=C:\paksh_project\paksh\vendor
set PAKSH_TEST_ALSO=33683,33758,33950
set OUT=%TEMP%\paksh-ux005-preview
if "%1"=="again" goto serve
py tools\ux\build_light.py C:\paksh_project\paksh\_site "%OUT%" 400 --fast || goto :eof
:serve
echo.
echo Open http://127.0.0.1:8790 in a browser on this computer. Close this window to stop.
start "" http://127.0.0.1:8790
py tools\ux\serve_routes.py "%OUT%" 8790

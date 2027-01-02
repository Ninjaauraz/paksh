@echo off
setlocal
REM Paksh from an ordinary Windows terminal. No Claude Code needed.   Type:  .\paksh.bat help
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if "%~1"=="" goto help
if /i "%~1"=="help" goto help
if "%~1"=="--help" goto help
if "%~2"=="--help" if /i not "%~1"=="publish" goto help
if /i "%~1"=="backup" if not "%~2"=="" if /i not "%~2"=="status" goto helpfail
if /i "%~1"=="export" if not "%~2"=="" goto helpfail
if /i "%~1"=="cycle" if not "%~2"=="" goto helpfail
if /i "%~1"=="status" goto status
if /i "%~1"=="preview" goto preview
if /i "%~1"=="test" goto test
if /i "%~1"=="security" goto security
if /i "%~1"=="essentials" goto essentials
if /i "%~1"=="approve-release" goto approve
if not defined PAKSH_DATA_DIR if exist "D:\Paksh_Data\.paksh-production" set "PAKSH_DATA_DIR=D:\Paksh_Data"
if /i "%~1"=="holds" goto holds
if /i "%~1"=="hold" goto hold
if /i "%~1"=="release" goto release
if /i "%~1"=="review" goto review
if /i "%~1"=="pause-notice" goto pausenotice
if /i "%~1"=="resume-notice" goto resumenotice
if /i "%~1"=="backup" goto backup
if /i "%~1"=="export" goto export
if /i "%~1"=="cycle" goto cycle
if /i "%~1"=="live" goto live
if /i "%~1"=="publish" goto publish
echo Unknown command: %~1
goto helpfail

:status
echo --- This computer ---
py feed_health.py
set A=%ERRORLEVEL%
echo.
echo --- paksh.news, as a reader sees it ---
py site_watch.py
if not "%ERRORLEVEL%"=="0" set A=1
endlocal & exit /b %A%

:preview
py preview_site.py --assets
goto end

:test
py run_tests.py %2 %3 %4 %5 %6
goto end

:security
py security_check.py %2 %3
goto end

:essentials
py essentials_backup.py --to "%~2"
goto end

:approve
py publish_guard.py approve %2
goto end

:holds
py editorial.py list
goto end

:hold
py editorial.py hold %2 "%~3"
goto end

:release
py editorial.py release %2 "%~3"
goto end

:review
py editorial.py review %2 %3
goto end

:pausenotice
py feed_health.py --pause "%~2"
goto end

:resumenotice
py feed_health.py --resume
goto end

:backup
if /i "%~2"=="status" (py backup_db.py --status) else py backup_db.py
goto end

:export
py runlocked.py export -- py export_static.py
goto end

:cycle
echo One full cycle: collect, group, summarise, build. It uses the AI keys and writes to the database.
echo It does NOT publish. Stop now with Ctrl+C if you did not mean this.
timeout /t 8
py live.py --once
goto end

:live
set HOST=%~2
if "%HOST%"=="" set HOST=vercel
if /i "%HOST%"=="both" set HOST=vercel,cloudflare
if /i not "%HOST%"=="vercel" if /i not "%HOST%"=="cloudflare" if /i not "%HOST%"=="vercel,cloudflare" goto helpfail
echo This collects news every 3 hours AND PUBLISHES each result. Hosting: %HOST%
set ANSWER=
set /p ANSWER=Type PUBLISH to start, anything else to cancel: 
if not "%ANSWER%"=="PUBLISH" echo Cancelled. Nothing was started. & endlocal & exit /b 1
py live.py --deploy --every 180 --host "%HOST%"
goto end

:publish
if "%~2"=="" py tools\cloudflare\publish.py& goto end
if /i "%~2"=="go" py tools\cloudflare\publish.py --go& goto end
if /i "%~2"=="release" py live.py --publish --host cloudflare& goto end
py tools\cloudflare\publish.py %2 %3
goto end

:end
endlocal & exit /b %ERRORLEVEL%

:help
call :text
endlocal & exit /b 0
:helpfail
call :text
endlocal & exit /b 2

:text
echo.
echo   .\paksh.bat status                  is the feed healthy, is the website healthy (reads only)
echo   .\paksh.bat preview                 open the built site at http://localhost:8095
echo   .\paksh.bat test                    run every automated test on isolated data
echo   .\paksh.bat export                  rebuild the site files from the database (no publishing)
echo   .\paksh.bat backup                  take a checked copy of the database; deletes nothing
echo   .\paksh.bat backup status           what is known about every copy
echo   .\paksh.bat cycle                   one full update, no publishing
echo   .\paksh.bat live                    keep updating AND publishing every 3 hours (asks first), to Vercel
echo   .\paksh.bat live cloudflare         the same, to Cloudflare only.   live both = to both
echo   .\paksh.bat publish                 Cloudflare: build and check the last edition, send nothing
echo   .\paksh.bat publish go              Cloudflare: the same, then put it on the website
echo   .\paksh.bat publish release            build the site again and put it on Cloudflare once (an approved change, a correction)
echo   .\paksh.bat publish status          Cloudflare: what is shown, what waits, how the last attempt went
echo   .\paksh.bat publish verify          Cloudflare: look again at what is on the website, send nothing
echo   .\paksh.bat publish back            Cloudflare: show the edition before this one again
echo   .\paksh.bat publish old             Cloudflare: earlier uploads that can still be read
echo   .\paksh.bat publish signin          Cloudflare: sign in once, in the browser
echo   .\paksh.bat holds                   stories kept off the website, and why
echo   .\paksh.bat hold 123 "reason"       keep story 123 off the website from the next build
echo   .\paksh.bat release 123 "note"      put it back from the next build
echo   .\paksh.bat review                  recent stories an editor should look at first
echo   .\paksh.bat pause-notice "reason"   record that updates are paused on purpose
echo   .\paksh.bat resume-notice           remove that record
echo   .\paksh.bat security --online       routine safety check: space, copies, holds, keys, website
echo   .\paksh.bat essentials E:           encrypted copy of program, decisions and records to a stick
echo   .\paksh.bat approve-release         let exactly the present program go public on Cloudflare, once, within a day
echo.
exit /b 0

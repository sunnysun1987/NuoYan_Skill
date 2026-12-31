@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "VERSION=2.3.2"
set "EXPECTED=a13cd366cd4d736afdba247ad3d25b8ff15b979ee68bbb0156f6267095a27a74"
set "SIZE=714941728"
set "NAME=nuoyan-windows-offline-installer-%VERSION%.zip"
set "FINAL=%~dp0%NAME%"
set "PART=%FINAL%.part"
set "PUBLIC=https://github.com/sunnysun1987/NuoYan_Skill/releases/download/v%VERSION%/%NAME%"
set "URL=%PUBLIC%"
if defined NUOYAN_MIRROR set "URL=%NUOYAN_MIRROR%/%NAME%"
set "CURL=%SystemRoot%\System32\curl.exe"
if exist "%FINAL%" goto existing
if not exist "%CURL%" (
  echo Windows curl.exe is missing. Use the browser or ask IT for the offline ZIP.
  goto fail
)
set /a attempt=0
:retry
set /a attempt+=1
if exist "%PART%" for %%F in ("%PART%") do if %%~zF GEQ %SIZE% goto verify
if %attempt% GTR 6 goto fail
if %attempt% GEQ 3 set "URL=%PUBLIC%"
echo Downloading %NAME% - attempt %attempt% of 6. Keep the .part file to resume.
"%CURL%" -q -fL --proto "=https" --proto-redir "=https" --connect-timeout 30 --speed-limit 1024 --speed-time 90 -C - -o "%PART%" "%URL%"
if not errorlevel 1 goto verify
if %attempt% LSS 6 "%SystemRoot%\System32\timeout.exe" /t 5 /nobreak >nul
goto retry

:verify
set "CHECK=%PART%"
call :hash
if errorlevel 1 goto corrupt
ren "%PART%" "%NAME%" || goto fail
goto done

:existing
set "CHECK=%FINAL%"
call :hash
if errorlevel 1 goto corrupt
:done
echo SHA-256 verified. Extract %NAME% and run INSTALL_NUOYAN.cmd.
if not defined NUOYAN_NONINTERACTIVE pause
exit /b 0

:hash
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $sha=[Security.Cryptography.SHA256]::Create(); $stream=[IO.File]::OpenRead($env:CHECK); try { $digest=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') } finally { $stream.Dispose(); $sha.Dispose() }; if ($digest -ne $env:EXPECTED) { exit 1 }"
exit /b %errorlevel%

:corrupt
echo Verification failed. Do not install. Move the following file aside before retrying:
echo "%CHECK%"
goto stop
:fail
echo Download incomplete. Retry in the same folder or ask IT for the verified offline ZIP.
:stop
if not defined NUOYAN_NONINTERACTIVE pause
exit /b 1

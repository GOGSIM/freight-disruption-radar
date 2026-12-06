@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not defined FDR_PROJECT set "FDR_PROJECT=freight-radar"
set "ACTION=%~1"
if not defined ACTION set "ACTION=start"
if not "%~2"=="" goto usage_error
if "%ACTION%"=="help" goto help
if "%ACTION%"=="start" goto preflight
if "%ACTION%"=="basic" goto preflight
if "%ACTION%"=="check" goto preflight
if "%ACTION%"=="check-full" goto preflight
if "%ACTION%"=="status" goto preflight
if "%ACTION%"=="logs" goto preflight
if "%ACTION%"=="stop" goto preflight
goto usage_error
:preflight
call docker compose version >nul 2>&1
if errorlevel 1 (
  echo Docker Compose v2 is required. Install Docker Desktop and start it.
  goto failed
)
call docker info >nul 2>&1
if errorlevel 1 (
  echo Docker is not running. Start Docker Desktop with Linux containers, then retry.
  goto failed
)
if "%ACTION%"=="status" (call :compose ps --all & goto result)
if "%ACTION%"=="logs" (call :compose logs --tail=100 bootstrap api frontend & goto result)
if "%ACTION%"=="stop" (call :compose down & goto result)
if "%ACTION%"=="check" (call :compose run --rm --no-deps -T check & goto result)
if "%ACTION%"=="check-full" (call :compose run --rm --no-deps -T check python -m scripts.quickstart check --full & goto result)
echo Starting project %FDR_PROJECT%. Existing database and source caches are preserved.
call :compose up --build --detach --wait --wait-timeout 600 db bootstrap api frontend
if errorlevel 1 goto failed
if "%ACTION%"=="basic" goto core_check
echo Loading verified EU sources. First download may require GITHUB_TOKEN or a local archive.
call :compose run --rm --no-deps -T prepare-eu
if errorlevel 1 goto failed
call :compose run --rm --no-deps -T check python -m scripts.quickstart check --full
if errorlevel 1 goto failed
goto ready
:core_check
call :compose run --rm --no-deps -T check
if errorlevel 1 goto failed
echo Basic mode: this command does not import EU analytics. Run radar.cmd for the full import.
:ready
for /f "delims=" %%P in ('docker compose -p "%FDR_PROJECT%" -f compose.yml -f compose.quickstart.yml port frontend 80') do echo Ready: http://%%P/
echo Stop with: radar.cmd stop . Database and source caches will be kept.
popd
exit /b 0
:compose
call docker compose -p "%FDR_PROJECT%" -f compose.yml -f compose.quickstart.yml %*
exit /b %errorlevel%
:result
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
:failed
echo Quickstart failed; success is NOT confirmed. Check the error above and run radar.cmd logs.
echo No database or source volumes have been deleted. Fix the cause and retry the same command.
popd
exit /b 1
:usage_error
echo Unknown command or extra argument.
call :help
exit /b 2
:help
echo Usage: radar.cmd [start^|basic^|check^|check-full^|status^|logs^|stop^|help]
echo Default start: full Demo + EU import. basic: no external source download.
echo Configuration: .env or environment; FDR_PROJECT selects an isolated project.
popd
exit /b 0

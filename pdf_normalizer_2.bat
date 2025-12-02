chcp 65001 >nul
@echo off
setlocal ENABLEDELAYEDEXPANSION

REM --- Usage check ---
if "%~1"=="" (
  echo Drag a PDF onto this .bat to normalize all the pages to 8.5x11.
  echo.
  echo Example: Drop "C:\Documents\Trip\receipts.pdf" here.
  pause
  exit /b 1
)

set "TARGET=%~1"
set "SCRIPT=%~dp0pdf_normalizer_2.py"

if not exist "%SCRIPT%" (
  echo Can't find Python script at: %SCRIPT%
  echo Make sure pdf_normalizer_2.py is in the same folder as this .bat.
  pause
  exit /b 1
)

REM --- Find Python (python > py -3 > py) ---
set "PYTHON="
where python >nul 2>&1 && set "PYTHON=python"
if not defined PYTHON (
  where py >nul 2>&1 && set "PYTHON=py -3"
)
  
if not defined PYTHON (
  echo Could not find Python 3. Install Python 3 or ensure it's on PATH.
  pause
  exit /b 1
)

REM --- Run ---
%PYTHON% "%SCRIPT%" "%TARGET%"
set "RC=%ERRORLEVEL%"

echo.
if "%RC%"=="0" (
  echo Done.
) else (
  echo Finished with errors. Exit code: %RC%
)
pause
exit /b %RC%

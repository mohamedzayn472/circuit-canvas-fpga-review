@echo off
setlocal
set "REPO_ROOT=%~dp0"
set "CLI_SCRIPT=%REPO_ROOT%rtl_gate_estimator\scripts\rtl_review.py"
set "SELECTED_EXE="
set "SELECTED_ARG="
set "TRIED="

if defined AICHD_PYTHON_BIN (
    if not "%AICHD_PYTHON_BIN%"=="" (
        call :probe "%AICHD_PYTHON_BIN%" ""
        if not errorlevel 1 goto :run
    )
)

for %%C in (
    "%REPO_ROOT%.venv\Scripts\python.exe"
    "%REPO_ROOT%.venv\portable\python.exe"
    "%REPO_ROOT%venv\Scripts\python.exe"
    "python"
) do (
    call :probe %%C ""
    if not errorlevel 1 goto :run
)

call :probe "py" "-3"
if not errorlevel 1 goto :run

>&2 echo ERROR: Could not launch any Python interpreter with required package 'pyyaml' for AICHD rtl-review.
>&2 echo Checked candidates:%TRIED%
>&2 echo Set AICHD_PYTHON_BIN or ensure .venv\portable\python.exe is intact.
exit /b 3

:probe
set "CAND_EXE=%~1"
set "CAND_ARG=%~2"
set "CAND_EXT=%~x1"
if "%CAND_ARG%"=="" (
    if /I "%CAND_EXT%"==".cmd" (
        call "%CAND_EXE%" -c "import sys, yaml" >nul 2>nul
    ) else if /I "%CAND_EXT%"==".bat" (
        call "%CAND_EXE%" -c "import sys, yaml" >nul 2>nul
    ) else (
        "%CAND_EXE%" -c "import sys, yaml" >nul 2>nul
    )
) else (
    "%CAND_EXE%" %CAND_ARG% -c "import sys, yaml" >nul 2>nul
)
if errorlevel 1 (
    set "TRIED=%TRIED% %~1"
    exit /b 1
)
set "SELECTED_EXE=%CAND_EXE%"
set "SELECTED_ARG=%CAND_ARG%"
exit /b 0

:run
if "%SELECTED_ARG%"=="" (
    "%SELECTED_EXE%" "%CLI_SCRIPT%" %*
) else (
    "%SELECTED_EXE%" %SELECTED_ARG% "%CLI_SCRIPT%" %*
)
exit /b %ERRORLEVEL%

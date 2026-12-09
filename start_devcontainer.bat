@echo off

rem Builds and starts the dev container if needed, then opens a zsh shell in it.
rem Needs the Dev Container CLI: npm install -g @devcontainers/cli
setlocal

cd /d "%~dp0"

where devcontainer >nul 2>&1
if errorlevel 1 (
    echo devcontainer CLI not found. Install it with: npm install -g @devcontainers/cli 1>&2
    exit /b 1
)

rem devcontainer is a .cmd shim, so it needs "call" to return to this script.
call devcontainer up --workspace-folder .
if errorlevel 1 exit /b %errorlevel%
call devcontainer exec --workspace-folder . zsh

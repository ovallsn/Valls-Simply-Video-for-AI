@echo off
setlocal
set "APP=%~dp0dist\current\VallsSimplifyVideoAI\VallsSimplifyVideoAI.exe"
if exist "%APP%" (
    start "" "%APP%"
    exit /b
)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0run.py"
    exit /b
)
echo Consulta README.md para preparar el entorno de Python.
pause

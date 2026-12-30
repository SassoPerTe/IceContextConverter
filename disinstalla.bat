@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" install.py --uninstall
echo Ora puoi cancellare questa cartella.
pause

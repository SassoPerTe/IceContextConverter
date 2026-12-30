@echo off
setlocal
cd /d "%~dp0"
echo === IceContextConverter: installazione ===
echo Serve la connessione a Internet. La prima volta richiede diversi minuti.
echo.

call :find_python
if not defined PYTHON (
    echo Installo Python 3.12...
    call :winget Python.Python.3.12
    call :find_python
)
if not defined PYTHON goto :error

where ffmpeg >nul 2>nul
if errorlevel 1 if not exist "%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*" (
    echo Installo FFmpeg, per audio e video...
    call :winget Gyan.FFmpeg
)

reg query "HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" /v Installed >nul 2>nul
if errorlevel 1 (
    echo Installo le librerie Microsoft Visual C++...
    call :winget Microsoft.VCRedist.2015+.x64
)

rem Un ambiente copiato da un altro PC non funziona: in quel caso si ricrea.
".venv\Scripts\python.exe" -c "pass" >nul 2>nul
if errorlevel 1 (
    echo Preparo l'ambiente...
    "%PYTHON%" -m venv --clear .venv
    if errorlevel 1 goto :error
)

echo Scarico le librerie...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :error

echo Aggiungo le voci al menu del tasto destro...
".venv\Scripts\python.exe" install.py
if errorlevel 1 goto :error

echo.
echo Fatto. Tasto destro su un file, poi "Mostra altre opzioni".
echo Non spostare questa cartella: in caso, rilancia installa.bat.
pause
exit /b 0

:error
echo.
echo Installazione non riuscita: leggi i messaggi qui sopra.
pause
exit /b 1

:find_python
set "PYTHON="
for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON=%%P"
if not defined PYTHON if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
exit /b 0

:winget
winget install --id %1 --exact --source winget --accept-package-agreements --accept-source-agreements
exit /b 0

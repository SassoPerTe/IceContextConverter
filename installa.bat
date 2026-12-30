@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="--log" goto :install

net session >nul 2>nul
if not errorlevel 1 (
    echo ATTENZIONE: installazione avviata come amministratore.
    echo Le voci del menu vanno solo all'utente che la esegue. Se non e' il tuo,
    echo chiudi questa finestra e apri installa.bat con un normale doppio clic.
    echo.
    pause
)

rem Riesegue lo script mostrando i messaggi e salvandoli in installazione.log
set "IC_SELF=%~f0"
powershell -NoProfile -Command "& $env:IC_SELF --log | ForEach-Object { $_; $_ | Out-File -LiteralPath installazione.log -Append -Encoding utf8 }; exit $LASTEXITCODE"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" echo Per chiedere aiuto manda il file installazione.log che trovi in questa cartella.
pause
exit /b %RESULT%

:install
rem Anche i messaggi di errore devono finire nel log.
call :main 2>&1
exit /b %ERRORLEVEL%

:main
echo.
echo --- %DATE% %TIME% ---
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
exit /b 0

:error
echo.
echo Installazione NON riuscita: leggi i messaggi qui sopra.
exit /b 1

:find_python
set "PYTHON="
for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON=%%P"
if not defined PYTHON if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
exit /b 0

:winget
winget install --id %1 --exact --source winget --accept-package-agreements --accept-source-agreements
exit /b 0

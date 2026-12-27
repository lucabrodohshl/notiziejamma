@echo off
REM Windows launcher for News Scraper GUI
REM Double-click this file to start the application

echo Starting News Scraper GUI...
cd /d "%~dp0"

REM Activate conda environment
call conda activate notizie

python -c "from inviojammaontuscia.gui import main; main()"

REM Se c'è un errore, mostra il messaggio e pausa
if errorlevel 1 (
    echo.
    echo Error starting the application.
    echo Make sure Python is installed and dependencies are met.
    echo.
    pause
)

REM Altrimenti esci (il terminale si chiuderà automaticamente)
exit

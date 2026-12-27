@echo off
SET ENV_NAME=notizie

SET SCRIPT=".\script\scrapJamma.py"



REM Prompt user
SET /P RUN_OPTION=Opzioni (1 = solo una volta, 2 = in loop, 3 = storico): 

IF "%RUN_OPTION%" NEQ "1" IF "%RUN_OPTION%" NEQ "2" IF "%RUN_OPTION%" NEQ "3" (
    ECHO Opzione non valida. Inserire 1, 2 o 3.
    PAUSE
    EXIT /B
)

CALL conda activate %ENV_NAME%

IF "%RUN_OPTION%"=="1" (
    python %SCRIPT% once
) ELSE IF "%RUN_OPTION%"=="2" (
    python %SCRIPT% loop
) ELSE IF "%RUN_OPTION%"=="3" (
    python %SCRIPT% storico
)

PAUSE

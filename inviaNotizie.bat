@echo off
SET ENV_NAME=notizie
SET SCRIPT1="C:\Users\jamma\OneDrive\Documenti\Invio Notizie\scrapAlboPretorio.py"
SET SCRIPT2="C:\Users\jamma\OneDrive\Documenti\Invio Notizie\scrapNovita.py"


CALL conda init
CALL conda activate %ENV_NAME%

python %SCRIPT1%
python %SCRIPT2%

PAUSE
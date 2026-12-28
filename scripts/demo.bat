@echo off
setlocal

REM Uso: demo.bat "testo del messaggio" [chiave-API]

if "%~1"=="" (
    echo Uso: demo.bat "testo del messaggio" [chiave-API]
    exit /b 1
)

REM Configurazione degli indirizzi
if not defined GW set "GW=http://localhost:8000"
if not defined DASH set "DASH=http://localhost:8080"

REM Chiave API: se non specificata, usa chiave-A
set "API_KEY=%~2"
if not defined API_KEY set "API_KEY=chiave-A"

REM File temporanei
set "BODY=%TEMP%\doganarail-body.json"
set "RESP=%TEMP%\doganarail-response.json"

REM Generazione del corpo JSON della richiesta
python -c "import json,sys; print(json.dumps({'model':'demo','messages':[{'role':'user','content':sys.argv[1]}]}))" "%~1" > "%BODY%"

if errorlevel 1 (
    echo Errore nella creazione della richiesta JSON.
    exit /b 1
)

REM Invio della richiesta al gateway
curl.exe -s -o "%RESP%" -w "HTTP %%{http_code}\n" -X POST "%GW%/v1/chat/completions" ^
-H "Content-Type: application/json" ^
-H "Authorization: Bearer %API_KEY%" ^
--data-binary "@%BODY%"

echo.

REM Lettura della risposta JSON
python -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); c=(d.get('choices') or [{}])[0]; print('testo:',c.get('message',{}).get('content')); print('finish_reason:',c.get('finish_reason')); print('doganarail:',d.get('doganarail')); print('errore:',d.get('error') or d.get('detail') or 'nessuno')" "%RESP%"

endlocal

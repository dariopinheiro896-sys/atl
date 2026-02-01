@echo off
title A.T.L Perfumaria - Servidor Flask
setlocal enabledelayedexpansion

REM Ir para a pasta deste arquivo .bat
cd /d "%~dp0"

REM Criar/Ativar venv automaticamente
if not exist "venv\Scripts\python.exe" (
  echo [+] Criando ambiente virtual...
  py -3 -m venv venv
)
call "venv\Scripts\activate"

REM Instalar dependências
if exist requirements.txt (
  echo [+] Instalando dependencias do requirements.txt...
  python -m pip install --upgrade pip >nul 2>&1
  python -m pip install -r requirements.txt
) else (
  echo [+] Instalando dependencias basicas...
  python -m pip install --upgrade pip >nul 2>&1
  python -m pip install flask flask_login sqlalchemy
)

REM Abrir navegador depois de um pequeno atraso
start "" /b cmd /c "ping 127.0.0.1 -n 2 >nul && start http://127.0.0.1:5000/login"

echo [*] Iniciando servidor (logs abaixo)...
python app.py
pause

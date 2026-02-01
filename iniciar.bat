@echo off
cd /d "%~dp0"
title A.T.L Perfumaria - Servidor Flask
echo =====================================
echo Iniciando o sistema A.T.L Perfumaria
echo =====================================

REM 1) Criar/ativar venv
if not exist "venv\" (
  echo [1/4] Criando ambiente virtual...
  python -m venv venv
)
call venv\Scripts\activate

REM 2) Instalar dependencias
echo [2/4] Instalando dependencias...
pip install -r requirements.txt

REM 3) Abrir navegador
echo [3/4] Abrindo navegador...
start http://127.0.0.1:5000

REM 4) Subir servidor
echo [4/4] Subindo Flask (logs abaixo):
echo 🚀 Servidor iniciado — acesse http://127.0.0.1:5000
python app.py

echo.
echo Logs finalizados. Pressione uma tecla para sair.
pause

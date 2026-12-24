@echo off
rem Abre o programa de muro de flexao no PLAXIS 2D (interface no navegador).
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
set PYTHONIOENCODING=utf-8
title Muro de flexao - PLAXIS (deixe esta janela aberta)
%PY% programa_plaxis.py %*
if errorlevel 1 pause

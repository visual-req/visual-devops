@echo off
setlocal

cd /d %~dp0\..\dashboard

call npm install
call npm run dev -- --port 5174

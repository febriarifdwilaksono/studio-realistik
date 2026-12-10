@echo off
chcp 65001 >nul
title Studio Animasi AI
cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
  echo [1/3] uv belum ada, memasang dari astral.sh ...
  powershell -ExecutionPolicy ByPass -NoProfile -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo File .env dibuat dari .env.example. Isi DASHBOARD_PIN kalau mau buka dari HP.
)

echo [2/3] Menyiapkan paket Python ...
uv sync --quiet
if errorlevel 1 (
  echo Gagal menyiapkan paket. Cek koneksi internet lalu coba lagi.
  pause
  exit /b 1
)

echo [3/3] Dashboard menyala di http://localhost:8800  (tutup jendela ini untuk mematikan)
start "" "http://localhost:8800"
uv run uvicorn dashboard.app:app --host 0.0.0.0 --port 8800
pause

# Setup script for Windows (the whole team develops and runs on Windows).
# Usage: powershell -ExecutionPolicy Bypass -File scripts/setup.ps1

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

Write-Host "== 1. Virtual environment =="
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"

Write-Host "== 2. Installing dependencies (LeRobot + Feetech extras, OpenCV) =="
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) {
    Write-Error "L'installation des dépendances a échoué (voir le message pip ci-dessus). Certains extras LeRobot sont mieux testés sous Linux ; consultez docs/quickstart.md si un paquet précis bloque."
    exit 1
}

Write-Host "== 3. Detecting serial ports (leader/follower arms) =="
try {
    & $venvPython -m serial.tools.list_ports
} catch {
    Write-Warning "Impossible d'énumérer les ports série automatiquement. Utilisez 'lerobot-find-port' une fois l'environnement activé pour identifier le port de chaque bras."
}

Write-Host "== 4. Detecting cameras =="
$cameraCheckScript = @"
import cv2
found = 0
for index in range(5):
    cap = cv2.VideoCapture(index)
    if cap.isOpened():
        found += 1
        cap.release()
print(f"{found} caméra(s) détectée(s) (3 Logitech C310 attendues).")
"@
& $venvPython -c $cameraCheckScript

Write-Host ""
Write-Host "Installation terminée. Voir docs/quickstart.md pour le premier lancement."

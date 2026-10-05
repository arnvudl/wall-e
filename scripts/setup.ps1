# Installation du projet sur un PC Windows (toute l'équipe est sous Windows).
# Usage, depuis la racine du projet :
#   powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
#
# Ce que fait le script :
#   1. trouve Python 3.12 (LeRobot 0.6.1 l'exige) et crée .venv ;
#   2. installe le projet (LeRobot, moteurs Feetech, enregistrement, OpenCV) ;
#   3. si une carte NVIDIA est présente : installe PyTorch avec CUDA et les modèles
#      SmolVLA / pi0.5, pour faire tourner les modèles entraînés sur la carte ;
#   4. installe les calibrations des bras versionnées dans le dépôt (ne pas recalibrer).

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

function Test-Python312([string[]]$command) {
    try {
        $exe = $command[0]
        $rest = @()
        if ($command.Length -gt 1) { $rest = $command[1..($command.Length - 1)] }
        & $exe @rest -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 12) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

Write-Host "== 1. Python 3.12 et environnement virtuel =="
$pythonCommand = $null
foreach ($candidate in @(@("py", "-3.12"), @("python"))) {
    if (Test-Python312 $candidate) { $pythonCommand = $candidate; break }
}
if ($null -eq $pythonCommand) {
    Write-Error "Python 3.12 introuvable. Installez-le depuis https://www.python.org/downloads/ (cochez 'Add python.exe to PATH'), puis relancez ce script."
    exit 1
}
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if ((Test-Path $venvPython) -and -not (Test-Python312 @($venvPython))) {
    Write-Error "Le dossier .venv existe mais n'est pas en Python 3.12. Supprimez-le (Remove-Item -Recurse .venv) puis relancez."
    exit 1
}
if (-not (Test-Path $venvPython)) {
    $exe = $pythonCommand[0]
    $rest = @()
    if ($pythonCommand.Length -gt 1) { $rest = $pythonCommand[1..($pythonCommand.Length - 1)] }
    & $exe @rest -m venv .venv
}

Write-Host "== 2. Installation du projet (quelques minutes) =="
& $venvPython -m pip install --upgrade pip
$hasNvidia = $null -ne (Get-Command nvidia-smi -ErrorAction SilentlyContinue)
$extras = "dev"
if ($hasNvidia) { $extras = "dev,models" }
& $venvPython -m pip install -e ".[$extras]"
if ($LASTEXITCODE -ne 0) {
    Write-Error "L'installation a échoué : le message de pip juste au-dessus indique le paquet en cause."
    exit 1
}

if ($hasNvidia) {
    Write-Host "== 3. Carte NVIDIA détectée : PyTorch avec CUDA =="
    # PyPI ne fournit que la version processeur de PyTorch sous Windows.
    & $venvPython -m pip install --force-reinstall --no-deps "torch==2.11.0+cu128" "torchvision==0.26.0+cu128" --index-url https://download.pytorch.org/whl/cu128
    & $venvPython -c "import torch; print('CUDA :', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
} else {
    Write-Host "== 3. Pas de carte NVIDIA : les modèles tourneront sur le processeur (ACT oui, pi0.5 non) =="
}

Write-Host "== 4. Calibrations des bras (celles des enregistrements) =="
& (Join-Path $repoRoot ".venv\Scripts\so101.exe") calibrations

Write-Host ""
Write-Host "Installation terminée. Ensuite :"
Write-Host "  .venv\Scripts\Activate.ps1"
Write-Host "  hf auth login          (jeton Hugging Face de l'équipe, pour les données et les modèles)"
Write-Host "  so101                  puis 1 = Installer ce PC (ports, caméras, moteurs)"
Write-Host "Documentation : docs/roadmap-entrainement.md"

# TaalMel preflight check for Windows PowerShell.
# Run from the repository root:   powershell -ExecutionPolicy Bypass -File scripts\preflight.ps1
# It only READS your system: nothing is installed, changed or deleted.
$ErrorActionPreference = "Continue"
$results = @()
function Check($name, $required, $scriptBlock, $help) {
    try { $out = & $scriptBlock 2>$null } catch { $out = $null }
    if ($out) { $status = "OK"; $detail = ($out | Select-Object -First 1) }
    elseif ($required) { $status = "MISSING"; $detail = $help }
    else { $status = "optional"; $detail = $help }
    $script:results += [pscustomobject]@{ Tool = $name; Status = $status; Detail = "$detail" }
}
Check "Git"        $true  { git --version } "Install Git for Windows: https://git-scm.com/download/win"
Check "Node.js"    $true  { node --version } "Install Node.js 22 LTS: https://nodejs.org (needs 20.19+ or 22.12+)"
Check "npm"        $true  { npm --version } "Comes with Node.js"
Check "Python"     $true  { python --version } "Install Python 3.11 or 3.12 from https://www.python.org/downloads/ (tick 'Add to PATH')"
Check "pip"        $true  { python -m pip --version } "Run: python -m ensurepip --upgrade"
Check "Docker"     $false { docker --version } "Only Diksha needs it (AWS deploy): https://www.docker.com/products/docker-desktop/"
Check "Docker engine running" $false { docker info --format '{{.ServerVersion}}' } "Start Docker Desktop (whale icon) and wait until it says 'running'"
Check "AWS CLI"    $false { aws --version } "Only for AWS work: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
Check "SAM CLI"    $false { sam --version } "Only for AWS deploy: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
$results | Format-Table -AutoSize

$py = (python -c "import sys;print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null)
if ($py -and ($py -ne "3.11") -and ($py -ne "3.12")) { Write-Host "WARNING: Python $py found. Use 3.11 or 3.12 (librosa/numba support)." -ForegroundColor Yellow }
foreach ($port in 5173, 8787) {
    $busy = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($busy) { Write-Host "Port $port is already in use (another dev server?)." -ForegroundColor Yellow } else { Write-Host "Port $port is free." }
}
$drive = (Get-Location).Drive
$freeGB = [math]::Round((Get-PSDrive $drive.Name).Free / 1GB, 1)
Write-Host "Free disk space on ${drive}: $freeGB GB (need about 2 GB without Docker, 6+ GB with Docker)."
if ($results | Where-Object { $_.Status -eq "MISSING" }) { Write-Host "Fix the MISSING items above, then run this again." -ForegroundColor Red; exit 1 }
Write-Host "Required tools are ready." -ForegroundColor Green

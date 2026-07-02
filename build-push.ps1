param(
    [string]$Tag      = "latest",
    [string]$Registry = "docker.io",
    [string]$User     = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $User) {
    $User = (docker info --format '{{.Username}}' 2>$null).Trim()
    if (-not $User) {
        Write-Error "Run docker login first, or pass -User <username>"
        exit 1
    }
}

$BACKEND  = "${Registry}/${User}/finance-backend:${Tag}"
$FRONTEND = "${Registry}/${User}/finance-frontend:${Tag}"

Write-Host "`n=== Building backend ===" -ForegroundColor Cyan
docker build --platform linux/amd64 -t $BACKEND ./backend
if ($LASTEXITCODE -ne 0) { Write-Error "backend build failed"; exit 1 }

Write-Host "`n=== Building frontend ===" -ForegroundColor Cyan
docker build --platform linux/amd64 --build-arg BACKEND_URL=http://finance-backend:8000 -t $FRONTEND ./frontend
if ($LASTEXITCODE -ne 0) { Write-Error "frontend build failed"; exit 1 }

Write-Host "`n=== Pushing images ===" -ForegroundColor Cyan
docker push $BACKEND
docker push $FRONTEND

Write-Host "`nDone!" -ForegroundColor Green
Write-Host "  backend : $BACKEND"
Write-Host "  frontend: $FRONTEND"

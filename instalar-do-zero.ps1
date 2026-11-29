# ============================================================================
# Instalador do ZERO — Garimpeiro de Ofertas (Windows / PowerShell)
# ============================================================================
# Cole UMA linha no PowerShell:
#
#   irm https://raw.githubusercontent.com/smallfiver/Garimpeiro-de-Ofertas/master/instalar-do-zero.ps1 | iex
#
# Instala o que faltar (Git, Python, Node.js, Claude Code), o navegador do
# Playwright e a skill em %USERPROFILE%\.claude\skills\garimpeiro-de-ofertas.
# Rodar de novo = atualizar para a versão mais nova.
# ============================================================================

$ErrorActionPreference = "Stop"
$repo = "https://github.com/smallfiver/Garimpeiro-de-Ofertas.git"
$pasta = Join-Path $env:USERPROFILE "Garimpeiro-de-Ofertas"
$destino = Join-Path $env:USERPROFILE ".claude\skills\garimpeiro-de-ofertas"

function Atualizar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

function Instalar($comando, $id, $nome) {
    if (-not (Get-Command $comando -ErrorAction SilentlyContinue)) {
        Write-Host "[instalando] $nome..." -ForegroundColor Yellow
        winget install -e --id $id --accept-source-agreements --accept-package-agreements
        Atualizar-Path
    } else {
        Write-Host "[ok] $nome" -ForegroundColor Green
    }
}

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "[erro] 'winget' não encontrado. Atualize o 'Instalador de Aplicativo' na Microsoft Store e rode de novo." -ForegroundColor Red
    return
}

Instalar git "Git.Git" "Git"
Instalar python "Python.Python.3.12" "Python"
Instalar node "OpenJS.NodeJS.LTS" "Node.js"

if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Write-Host "[instalando] Claude Code..." -ForegroundColor Yellow
    npm install -g @anthropic-ai/claude-code
    Atualizar-Path
} else {
    Write-Host "[ok] Claude Code" -ForegroundColor Green
}

if (Test-Path (Join-Path $pasta ".git")) {
    Write-Host "[atualizando] $pasta" -ForegroundColor Cyan
    git -C $pasta pull --ff-only
} else {
    Write-Host "[baixando] $repo -> $pasta" -ForegroundColor Cyan
    git clone $repo $pasta
}

Write-Host "[instalando] Playwright + navegador (abre a Biblioteca de Anúncios)..." -ForegroundColor Yellow
python -m pip install --upgrade playwright
python -m playwright install chromium

Write-Host "[instalando] skill em $destino" -ForegroundColor Cyan
if (Test-Path $destino) { Remove-Item -Recurse -Force $destino }
New-Item -ItemType Directory -Force (Split-Path $destino) | Out-Null
Copy-Item -Recurse (Join-Path $pasta "garimpeiro-de-ofertas") $destino

Write-Host ""
Write-Host "== Tudo pronto ==" -ForegroundColor Green
Write-Host "Feche e abra o PowerShell, digite 'claude' e peça: garimpar ofertas de memória no BR"

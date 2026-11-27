$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pnpm = if (Get-Command pnpm.cmd -ErrorAction SilentlyContinue) { "pnpm.cmd" } else { "pnpm" }

function Invoke-Uv {
  param([string[]]$Arguments)

  & uv @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Falha no comando: uv $($Arguments -join ' ')"
  }
}

function Invoke-Pnpm {
  param([string[]]$Arguments)

  & $pnpm @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Falha no comando: $pnpm $($Arguments -join ' ')"
  }
}

Push-Location (Join-Path $root "apps/api")
try {
  Write-Host "== Backend: Ruff, Pyright e pytest =="
  Invoke-Uv @("run", "ruff", "check", ".")
  Invoke-Uv @("run", "ruff", "format", "--check", ".")
  Invoke-Uv @("run", "python", "-m", "pyright")
  Invoke-Uv @("run", "pytest")
}
finally {
  Pop-Location
}

Push-Location $root
try {
  Write-Host "== Frontend: ESLint, Prettier, TypeScript e Vitest =="
  Invoke-Pnpm @("lint")
  Invoke-Pnpm @("format:check")
  Invoke-Pnpm @("typecheck")
  Invoke-Pnpm @("test")
}
finally {
  Pop-Location
}

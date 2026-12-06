# Echelon doctor: checks that this machine is ready to run the stack.
# Prints "OK  <check>" or "FIX <check>: <instruction>" per check; exits 1 if any FIX.
# Works in Windows PowerShell 5.1 with no dependencies. Run from anywhere:
#   .\scripts\doctor.ps1
# If scripts are blocked: powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1

$Root = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $Root '.env'
$Example = Join-Path $Root '.env.example'
$script:Failed = $false

function Write-Ok($msg) { Write-Host "OK  $msg" }
function Write-Fix($check, $msg) { Write-Host "FIX ${check}: $msg"; $script:Failed = $true }
function Write-Warn($msg) { Write-Host "WARN $msg" }

# Read .env as text, tolerating a BOM and CRLF.
function Read-EnvLines {
    if (-not (Test-Path -LiteralPath $EnvFile)) { return @() }
    $bytes = [System.IO.File]::ReadAllBytes($EnvFile)
    $text = [System.Text.Encoding]::UTF8.GetString($bytes).TrimStart([char]0xFEFF)
    return ($text -split "`r?`n")
}

# Value of KEY from .env (handles quotes, trailing comments, "export ").
function Get-EnvValue($key) {
    $value = $null
    foreach ($line in (Read-EnvLines)) {
        if ($line -match ('^\s*(export\s+)?' + [regex]::Escape($key) + '\s*=\s*(.*)$')) {
            $value = $Matches[2]
        }
    }
    if ($null -eq $value) { return '' }
    if ($value -match '^"([^"]*)"') { return $Matches[1] }
    if ($value -match "^'([^']*)'") { return $Matches[1] }
    $value = $value -replace '\s+#.*$', ''
    return $value.Trim()
}

# True if something is listening on the port.
function Test-PortInUse([int]$port) {
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        $conn = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
        return ($null -ne $conn)
    }
    $listener = $null
    try {
        $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Any, $port)
        $listener.Start()
        return $false
    } catch {
        return $true
    } finally {
        if ($null -ne $listener) { $listener.Stop() }
    }
}

# 1. Docker
$dockerOk = $false
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Fix 'docker' 'Install Docker Desktop from https://www.docker.com/products/docker-desktop and start it.'
} else {
    cmd /c "docker info >nul 2>&1"
    if ($LASTEXITCODE -ne 0) {
        Write-Fix 'docker' 'Start Docker Desktop and wait until it says Engine running.'
    } else {
        $dockerOk = $true
        Write-Ok 'docker is installed and the engine is running'
    }
}

# 2. .env
if (Test-Path -LiteralPath $EnvFile) {
    Write-Ok '.env exists'
} else {
    $interactive = [Environment]::UserInteractive -and (-not [Console]::IsInputRedirected)
    if ($interactive -and (Test-Path -LiteralPath $Example)) {
        $answer = Read-Host 'Create .env from .env.example? [Y/n]'
        if ($answer -match '^(n|no)$') {
            Write-Fix '.env' 'copy .env.example to .env (Copy-Item .env.example .env), then run this check again.'
        } else {
            Copy-Item -LiteralPath $Example -Destination $EnvFile
            Write-Ok '.env created from .env.example'
        }
    } else {
        Write-Fix '.env' 'copy .env.example to .env (Copy-Item .env.example .env), then run this check again.'
    }
}

# 3. GROQ_API_KEY
if (-not (Test-Path -LiteralPath $EnvFile)) {
    Write-Fix 'GROQ_API_KEY' 'create .env first, then get a key at https://console.groq.com/keys and paste it into .env.'
} else {
    $key = Get-EnvValue 'GROQ_API_KEY'
    if (($key -eq '') -or ($key -eq 'your_groq_api_key_here')) {
        Write-Fix 'GROQ_API_KEY' 'Get a key at https://console.groq.com/keys and paste it into .env.'
    } else {
        Write-Ok 'GROQ_API_KEY is set'
    }
}

# 4. Ports
$stackUp = $false
if ($dockerOk -and (Test-Path -LiteralPath $EnvFile)) {
    Push-Location $Root
    try {
        $ids = & cmd /c "docker compose ps -q 2>nul"
        if ($ids) { $stackUp = $true }
    } finally {
        Pop-Location
    }
}
function Test-EchelonPort($var, $default) {
    $raw = Get-EnvValue $var
    if ($raw -eq '') { $raw = "$default" }
    $port = 0
    if (-not [int]::TryParse($raw, [ref]$port)) {
        Write-Fix "port $var" "$var=$raw in .env is not a number; use something like $var=$default."
        return
    }
    if (Test-PortInUse $port) {
        $next = $port + 1
        if ($stackUp) {
            Write-Fix "port $port" "Port $port is in use, possibly by the running Echelon stack (stop it with: docker compose down) or another program (set $var=$next in .env)."
        } else {
            Write-Fix "port $port" "Port $port is in use by another program. Set $var=$next in .env."
        }
    } else {
        Write-Ok "port $port is free ($var)"
    }
}
Test-EchelonPort 'ECHELON_WEB_PORT' 3000
Test-EchelonPort 'ECHELON_API_PORT' 8000

# 5. BOM / CRLF (warning only)
if (Test-Path -LiteralPath $EnvFile) {
    $bytes = [System.IO.File]::ReadAllBytes($EnvFile)
    $hasBom = ($bytes.Length -ge 3) -and ($bytes[0] -eq 0xEF) -and ($bytes[1] -eq 0xBB) -and ($bytes[2] -eq 0xBF)
    $hasCr = $bytes -contains 13
    if ($hasBom -or $hasCr) {
        Write-Warn '.env was saved with Windows line endings; Echelon handles this, but other tools may not.'
    } else {
        Write-Ok '.env has plain line endings'
    }
}

if (-not $script:Failed) {
    Write-Host 'All good. Next: docker compose up --build -d'
    exit 0
}
Write-Host 'Fix the lines above, then run this check again.'
exit 1

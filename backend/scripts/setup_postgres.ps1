<#
.SYNOPSIS
  Securely provisions RK-ORBIT PostgreSQL 16 role and databases and writes backend\.env.
  - Reuses the existing PostgreSQL 16 instance on 127.0.0.1:5432.
  - Never prints or logs passwords.
  - Prompts locally via Read-Host -AsSecureString.
  - Creates rk_orbit_app, rk_orbit_dev, and rk_orbit_test only if missing.
#>
$ErrorActionPreference = "Stop"

$PgHost = "127.0.0.1"
$PgPort = 5432
$AdminUser = "postgres"
$AppRole = "rk_orbit_app"
$DevDb = "rk_orbit_dev"
$TestDb = "rk_orbit_test"
$BackendDir = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $BackendDir ".env"

function New-UrlSafeSecret([int]$ByteLength = 32) {
    $bytes = New-Object byte[] $ByteLength
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    $b64 = [Convert]::ToBase64String($bytes)
    return ($b64 -replace '\+', '-' -replace '/', '_' -replace '=', '')
}

Write-Host "=== RK-ORBIT PostgreSQL 16 Local Setup ===" -ForegroundColor Cyan
Write-Host "Target: $PgHost`:$PgPort (reusing existing cluster)"
Write-Host ""

$secAdmin = Read-Host "Enter PostgreSQL '$AdminUser' password (input hidden)" -AsSecureString
$bstrAdmin = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secAdmin)
$adminPlain = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstrAdmin)

function Invoke-PsqlScalar([string]$Database, [string]$Sql) {
    $raw = & psql -h $PgHost -p $PgPort -U $AdminUser -d $Database -tAc $Sql
    if ($LASTEXITCODE -ne 0) {
        throw "psql query failed against database '$Database'."
    }
    if ($null -eq $raw) {
        return ""
    }
    return ([string]::Join("", @($raw))).Trim()
}

$prevPgPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $adminPlain

    # Verify connectivity
    $ver = Invoke-PsqlScalar "postgres" "SELECT version();"
    Write-Host "Connected: $ver" -ForegroundColor Green

    # Check if role exists
    $roleExists = Invoke-PsqlScalar "postgres" "SELECT 1 FROM pg_roles WHERE rolname = '$AppRole';"
    $appPassword = $null
    if ($roleExists -eq "1") {
        Write-Host "Role '$AppRole' already exists." -ForegroundColor Yellow
        $secApp = Read-Host "Enter existing password for '$AppRole' to save into backend\.env (hidden, leave blank to skip .env DB password update)" -AsSecureString
        $bstrApp = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secApp)
        $appPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstrApp)
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstrApp)
        if ([string]::IsNullOrEmpty($appPassword)) {
            throw "Existing password for '$AppRole' is required to configure backend\.env."
        }
    } else {
        $appPassword = New-UrlSafeSecret 24
        & psql -h $PgHost -p $PgPort -U $AdminUser -d postgres -v ON_ERROR_STOP=1 -c "CREATE ROLE $AppRole WITH LOGIN PASSWORD '$appPassword';" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to create role '$AppRole'." }
        Write-Host "Created role '$AppRole' with a newly generated strong password." -ForegroundColor Green
    }

    # Create dev database if missing
    $devExists = Invoke-PsqlScalar "postgres" "SELECT 1 FROM pg_database WHERE datname = '$DevDb';"
    if ($devExists -eq "1") {
        Write-Host "Database '$DevDb' already exists (kept intact)." -ForegroundColor Yellow
    } else {
        & psql -h $PgHost -p $PgPort -U $AdminUser -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE $DevDb OWNER $AppRole;" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to create database '$DevDb'." }
        Write-Host "Created database '$DevDb' owned by '$AppRole'." -ForegroundColor Green
    }

    # Create test database if missing
    $testExists = Invoke-PsqlScalar "postgres" "SELECT 1 FROM pg_database WHERE datname = '$TestDb';"
    if ($testExists -eq "1") {
        Write-Host "Database '$TestDb' already exists (kept intact)." -ForegroundColor Yellow
    } else {
        & psql -h $PgHost -p $PgPort -U $AdminUser -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE $TestDb OWNER $AppRole;" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to create database '$TestDb'." }
        Write-Host "Created database '$TestDb' owned by '$AppRole'." -ForegroundColor Green
    }

    # Ensure privileges on public schema for PostgreSQL 15+
    & psql -h $PgHost -p $PgPort -U $AdminUser -d $DevDb -v ON_ERROR_STOP=1 -c "GRANT ALL ON SCHEMA public TO $AppRole;" | Out-Null
    & psql -h $PgHost -p $PgPort -U $AdminUser -d $TestDb -v ON_ERROR_STOP=1 -c "GRANT ALL ON SCHEMA public TO $AppRole;" | Out-Null

    # Write backend\.env with fresh JWT secret
    $jwtSecret = New-UrlSafeSecret 48
    $encodedPw = [Uri]::EscapeDataString($appPassword)
    $envContent = @"
# RK-ORBIT Backend Environment (DO NOT COMMIT)
APP_NAME=RK-ORBIT
APP_ENV=development
APP_DEBUG=true
APP_HOST=127.0.0.1
APP_PORT=8000
LOG_LEVEL=INFO
API_V1_PREFIX=/api/v1

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DATABASE_URL=postgresql+asyncpg://$AppRole`:$encodedPw@$PgHost`:$PgPort/$DevDb
TEST_DATABASE_URL=postgresql+asyncpg://$AppRole`:$encodedPw@$PgHost`:$PgPort/$TestDb
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_ECHO=false

JWT_SECRET_KEY=$jwtSecret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

REDIS_URL=redis://127.0.0.1:6379/0
REDIS_ENABLED=false

DEFAULT_CLOUD_PROVIDER=synthetic
ENABLE_LIVE_AWS=false
AWS_DEFAULT_REGION=us-east-1

ENABLE_PRODUCTION_WRITES=false
APPROVAL_DEFAULT_TTL_MINUTES=60

AI_PROVIDER_MODE=demo
AI_LLM_API_KEY=
AI_LLM_MODEL=gemini-2.5-flash
AI_LLM_BASE_URL=

ENABLE_METRIC_COLLECTOR=false
METRIC_COLLECTION_INTERVAL_SECONDS=60

SEED_DEMO_DATA=true
DEMO_TENANT_NAME=Acme Cloud Ops
"@
    [System.IO.File]::WriteAllText($EnvFile, $envContent, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "Wrote '$EnvFile' with separate dev/test DB URLs and fresh JWT_SECRET_KEY." -ForegroundColor Green

    # Verify app role connectivity to both DBs
    $env:PGPASSWORD = $appPassword
    & psql -h $PgHost -p $PgPort -U $AppRole -d $DevDb -tAc "SELECT 1;" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Role '$AppRole' failed to connect to '$DevDb'." }
    & psql -h $PgHost -p $PgPort -U $AppRole -d $TestDb -tAc "SELECT 1;" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Role '$AppRole' failed to connect to '$TestDb'." }

    Write-Host "Verified '$AppRole' connectivity to both '$DevDb' and '$TestDb'." -ForegroundColor Green
    Write-Host "Done! Return to chat and confirm setup is complete." -ForegroundColor Cyan
} finally {
    if ($null -eq $prevPgPassword) {
        Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
    } else {
        $env:PGPASSWORD = $prevPgPassword
    }
    if ($bstrAdmin -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstrAdmin)
    }
}

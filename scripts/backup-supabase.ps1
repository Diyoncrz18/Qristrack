# Backup skema Supabase/Postgres dengan pg_dump (format custom).
# Jalankan manual atau dari Task Scheduler. Kode keluar = kode pg_dump.
param(
    [string]$UrlFile = (Join-Path $PSScriptRoot '..\..\data\database-url.txt'),
    [string]$Schema = 'qris',
    [string]$OutDir = (Join-Path $PSScriptRoot '..\..\data\backups'),
    [ValidateRange(1, [int]::MaxValue)]
    [int]$Keep = 14,
    [string]$PgDump = 'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe'
)

if (-not (Test-Path -LiteralPath $UrlFile)) {
    Write-Error "Berkas URL database tidak ditemukan: $UrlFile"
    exit 1
}
$url = (Get-Content -LiteralPath $UrlFile -Raw)
if ($null -ne $url) { $url = $url.Trim() }
if ([string]::IsNullOrEmpty($url)) {
    Write-Error "Berkas URL database kosong: $UrlFile"
    exit 1
}
if (-not (Test-Path -LiteralPath $PgDump)) { $PgDump = 'pg_dump.exe' }
if (-not (Get-Command $PgDump -ErrorAction SilentlyContinue)) {
    Write-Error "pg_dump tidak ditemukan: $PgDump"
    exit 1
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$file = Join-Path $OutDir ('supabase-{0}.dump' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))

# URL tidak pernah dicetak (berisi kata sandi).
& $PgDump --format=custom "--schema=$Schema" --no-owner --file $file $url
$code = $LASTEXITCODE
if ($null -eq $code -or $code -ne 0) {
    if ($null -eq $code) { $code = 1 }
    # Jangan rotasi setelah dump gagal; buang berkas setengah jadi.
    if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force }
    Write-Error "pg_dump gagal dengan kode $code"
    exit $code
}

Get-ChildItem -LiteralPath $OutDir -File -Filter 'supabase-*.dump' |
    Sort-Object Name -Descending |
    Select-Object -Skip $Keep |
    Remove-Item -Force
Write-Host "Backup dibuat: $file"
exit 0

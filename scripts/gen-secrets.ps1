$ErrorActionPreference = 'Stop'

$repositoryRoot = Split-Path -Parent $PSScriptRoot
$outputPath = Join-Path $repositoryRoot '.env.render.local'
if (Test-Path -LiteralPath $outputPath) {
    throw '.env.render.local already exists; move it aside before generating a replacement.'
}

$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $jwtBytes = New-Object byte[] 48
    $dataKeyBytes = New-Object byte[] 32
    $officerPasswordBytes = New-Object byte[] 32
    $adminPasswordBytes = New-Object byte[] 32
    $rng.GetBytes($jwtBytes)
    $rng.GetBytes($dataKeyBytes)
    $rng.GetBytes($officerPasswordBytes)
    $rng.GetBytes($adminPasswordBytes)
}
finally {
    $rng.Dispose()
}

$jwtSecret = [Convert]::ToBase64String($jwtBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
$dataKey = [BitConverter]::ToString($dataKeyBytes).Replace('-', '').ToLowerInvariant()
$officerPassword = [Convert]::ToBase64String($officerPasswordBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
$adminPassword = [Convert]::ToBase64String($adminPasswordBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')

$lines = @(
    "JWT_SECRET=$jwtSecret"
    "DATA_KEY_HEX=$dataKey"
    'BOOTSTRAP_OFFICER_ID=DEMO0001'
    "BOOTSTRAP_OFFICER_PASSWORD=$officerPassword"
    'BOOTSTRAP_OFFICER_NAME=Demo Officer'
    'BOOTSTRAP_OFFICER_ZONE=Demo'
    'BOOTSTRAP_ADMIN_ID=ADMIN001'
    "BOOTSTRAP_ADMIN_PASSWORD=$adminPassword"
    'BOOTSTRAP_ADMIN_NAME=Demo Administrator'
    'BOOTSTRAP_ADMIN_ZONE=Demo'
)

[System.IO.File]::WriteAllLines(
    $outputPath,
    $lines,
    (New-Object System.Text.UTF8Encoding($false))
)
Write-Output 'written'

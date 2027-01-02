$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$script:Failures = 0

function Write-Check {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][bool]$Passed
    )

    if ($Passed) {
        Write-Output "PASS $Name"
    }
    else {
        Write-Output "FAIL $Name"
        $script:Failures += 1
    }
}

$backendUrl = $env:BACKEND_URL
$frontendUrl = $env:FRONTEND_URL
$officerId = $env:OFFICER_ID
$officerPassword = $env:OFFICER_PASSWORD
$inputsValid = -not [string]::IsNullOrWhiteSpace($backendUrl) `
    -and -not [string]::IsNullOrWhiteSpace($frontendUrl) `
    -and -not [string]::IsNullOrWhiteSpace($officerId) `
    -and -not [string]::IsNullOrWhiteSpace($officerPassword)

if (-not $inputsValid) {
    Write-Check 'required environment variables' $false
    foreach ($name in @('health', 'CORS preflight', 'login', 'authenticated read', 'frontend /', 'frontend /login')) {
        Write-Check $name $false
    }
    exit 1
}

$backendUrl = $backendUrl.TrimEnd('/')
$frontendOrigin = ([Uri]$frontendUrl).GetLeftPart([System.UriPartial]::Authority)
$loginToken = $null

$healthOk = $false
for ($attempt = 0; $attempt -lt 12 -and -not $healthOk; $attempt++) {
    try {
        $response = Invoke-WebRequest -Uri "$backendUrl/health" -Method Get -TimeoutSec 10 -UseBasicParsing
        $body = $response.Content | ConvertFrom-Json
        $healthOk = ([int]$response.StatusCode -eq 200 -and $body.status -eq 'ok')
    }
    catch {
        $healthOk = $false
    }
    if (-not $healthOk -and $attempt -lt 11) {
        Start-Sleep -Seconds 5
    }
}
Write-Check 'health' $healthOk

$corsOk = $false
try {
    $headers = @{
        Origin = $frontendOrigin
        'Access-Control-Request-Method' = 'POST'
        'Access-Control-Request-Headers' = 'content-type'
    }
    $response = Invoke-WebRequest -Uri "$backendUrl/auth/login" -Method Options -Headers $headers -TimeoutSec 20 -UseBasicParsing
    $allowedOrigin = [string]$response.Headers['Access-Control-Allow-Origin']
    $corsOk = ([int]$response.StatusCode -in @(200, 204) -and $allowedOrigin -eq $frontendOrigin)
}
catch {
    $corsOk = $false
}
Write-Check 'CORS preflight' $corsOk

$loginOk = $false
try {
    $payload = @{ officer_id = $officerId; password = $officerPassword } | ConvertTo-Json -Compress
    $headers = @{ Origin = $frontendOrigin }
    $response = Invoke-WebRequest -Uri "$backendUrl/auth/login" -Method Post -Headers $headers -ContentType 'application/json' -Body $payload -TimeoutSec 20 -UseBasicParsing
    $body = $response.Content | ConvertFrom-Json
    if ([int]$response.StatusCode -eq 200 -and -not [string]::IsNullOrWhiteSpace($body.token)) {
        $loginToken = [string]$body.token
        $loginOk = $true
    }
}
catch {
    $loginOk = $false
}
Write-Check 'login' $loginOk

$authenticatedReadOk = $false
if ($loginToken) {
    try {
        $response = Invoke-WebRequest -Uri "$backendUrl/me" -Method Get -Headers @{ Authorization = "Bearer $loginToken"; Origin = $frontendOrigin } -TimeoutSec 20 -UseBasicParsing
        $authenticatedReadOk = ([int]$response.StatusCode -eq 200)
    }
    catch {
        $authenticatedReadOk = $false
    }
}
Write-Check 'authenticated read' $authenticatedReadOk

foreach ($path in @('/', '/login')) {
    $frontendOk = $false
    try {
        $response = Invoke-WebRequest -Uri "$frontendOrigin$path" -Method Get -TimeoutSec 20 -UseBasicParsing
        $frontendOk = ([int]$response.StatusCode -eq 200)
    }
    catch {
        $frontendOk = $false
    }
    Write-Check "frontend $path" $frontendOk
}

if ($script:Failures -gt 0) {
    exit 1
}
exit 0

# Calls the running app with good and bad requests and checks each status code.
# Creates a throwaway account and deletes it at the end.
$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8000/api/v1/auth"
$web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$email = "check-$([guid]::NewGuid().ToString('N').Substring(0,8))@example.com"
$password = "temporary-check-password"
$script:failures = 0

function Test-Call($Name, $Expected, $Method, $Path, $Body, $Headers = @{}) {
    $request = @{ Uri = "$base/$Path"; Method = $Method; WebSession = $web; Headers = $Headers; UseBasicParsing = $true }
    if ($null -ne $Body) { $request.Body = ($Body | ConvertTo-Json); $request.ContentType = "application/json" }
    $content = $null
    try {
        $response = Invoke-WebRequest @request
        $status = [int]$response.StatusCode
        $content = $response.Content
    } catch {
        if (-not $_.Exception.Response) { throw "Cannot reach the app. Run scripts\start.ps1 first." }
        $status = [int]$_.Exception.Response.StatusCode
    }
    if ($status -eq $Expected) { Write-Host "[PASS] $Name ($status)" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Name : expected $Expected, got $status" -ForegroundColor Red; $script:failures++ }
    if ($content) { return $content | ConvertFrom-Json }
}

$account = Test-Call "register" 201 POST "register" @{ email = $email; password = $password }
$csrf = @{ "X-CSRF-Token" = $account.csrf_token }
Test-Call "duplicate email" 409 POST "register" @{ email = $email; password = $password } | Out-Null
Test-Call "missing password" 422 POST "register" @{ email = $email } | Out-Null
Test-Call "wrong type" 422 POST "register" @{ email = 5; password = $password } | Out-Null
Test-Call "password too short (9)" 422 POST "register" @{ email = "b@example.com"; password = "123456789" } | Out-Null
Test-Call "who am I" 200 GET "me" | Out-Null
Test-Call "export data" 200 GET "export" | Out-Null
Test-Call "unknown route" 404 GET "users/does-not-exist" | Out-Null
Test-Call "logout without CSRF token" 403 POST "logout" | Out-Null
Test-Call "logout" 204 POST "logout" $null $csrf | Out-Null
Test-Call "signed out" 401 GET "me" | Out-Null
Test-Call "wrong password" 401 POST "login" @{ email = $email; password = "not-the-password" } | Out-Null
$account = Test-Call "login" 200 POST "login" @{ email = $email; password = $password }
$csrf = @{ "X-CSRF-Token" = $account.csrf_token }
Test-Call "delete account" 204 DELETE "me" @{ password = $password } $csrf | Out-Null
Test-Call "deleted account" 401 POST "login" @{ email = $email; password = $password } | Out-Null

if ($script:failures) { throw "$($script:failures) check(s) failed." }
Write-Host "All API checks passed." -ForegroundColor Green

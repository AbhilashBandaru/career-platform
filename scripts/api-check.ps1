# Calls the running app with good and bad requests and checks each status code.
# Creates a throwaway account and deletes it at the end.
$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8000/api/v1/auth"
$web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$email = "check-$([guid]::NewGuid().ToString('N').Substring(0,8))@example.com"
$password = "temporary-check-password"
$script:failures = 0

function Test-Call($Name, $Expected, $Method, $Path, $Body, $Headers = @{}) {
    # A failed check prints in red and the script carries on.
    $request = @{ Uri = "$base/$Path"; Method = $Method; WebSession = $web; Headers = $Headers; UseBasicParsing = $true }
    if ($null -ne $Body) { $request.Body = ($Body | ConvertTo-Json -Depth 10); $request.ContentType = "application/json" }
    $content = $null
    try {
        $response = Invoke-WebRequest @request
        $status = [int]$response.StatusCode
        $content = $response.Content
    } catch {
        if (-not $_.Exception.Response) { throw "Request '$Name' got no answer: $($_.Exception.Message)" }
        $status = [int]$_.Exception.Response.StatusCode
    }
    if ($status -eq $Expected) { Write-Host "[PASS] $Name ($status)" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Name : expected $Expected, got $status" -ForegroundColor Red; $script:failures++ }
    if ($content) { return $content | ConvertFrom-Json }
}

$account = Test-Call "register" 201 POST "register" @{ email = $email; password = $password }
if (-not $account) { throw "Registration failed. Is the latest version of the app running? Restart scripts\start.ps1." }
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

# ---- files ----
$files = "http://127.0.0.1:8000/api/v1/files"
function Send-File($Name, $Expected, $FileName, $Text) {
    $boundary = [guid]::NewGuid().ToString("N")
    $body = "--$boundary`r`nContent-Disposition: form-data; name=`"file`"; filename=`"$FileName`"`r`n" +
            "Content-Type: application/octet-stream`r`n`r`n$Text`r`n--$boundary--`r`n"
    try {
        $response = Invoke-WebRequest -Uri $files -Method POST -WebSession $web -Headers $csrf -UseBasicParsing `
            -ContentType "multipart/form-data; boundary=$boundary" -Body ([Text.Encoding]::ASCII.GetBytes($body))
        $status = [int]$response.StatusCode
    } catch {
        if (-not $_.Exception.Response) { throw "Request '$Name' got no answer: $($_.Exception.Message)" }
        $status = [int]$_.Exception.Response.StatusCode
        $response = $null
    }
    if ($status -eq $Expected) { Write-Host "[PASS] $Name ($status)" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Name : expected $Expected, got $status" -ForegroundColor Red; $script:failures++ }
    if ($response) { return $response.Content | ConvertFrom-Json }
}

$file = Send-File "upload text file" 201 "notes.txt" "Python and SQL"
Send-File "duplicate file" 409 "copy.txt" "Python and SQL" | Out-Null
Send-File "wrong type" 415 "tool.exe" "MZ" | Out-Null
Send-File "fake PDF" 415 "fake.pdf" "not a pdf" | Out-Null
Send-File "empty file" 400 "empty.txt" "" | Out-Null
Send-File "over 5 MB" 413 "big.txt" ("x" * (5 * 1024 * 1024 + 1)) | Out-Null

$id = "files/$($file.id)"
$base = "http://127.0.0.1:8000/api/v1"
$state = $null
foreach ($second in 1..30) {
    $state = (Invoke-RestMethod -Uri "$base/$id" -WebSession $web).status
    if ($state -eq "succeeded" -or $state -eq "failed") { break }
    Start-Sleep -Seconds 1
}
if ($state -eq "succeeded") { Write-Host "[PASS] worker processed the file" -ForegroundColor Green }
else { Write-Host "[FAIL] file status is '$state'. Is the worker window open?" -ForegroundColor Red; $script:failures++ }

Test-Call "read text" 200 GET "$id/text" | Out-Null
Test-Call "retry a good file" 409 POST "$id/retry" $null $csrf | Out-Null
Test-Call "unknown file id" 404 GET "files/00000000-0000-0000-0000-000000000000" | Out-Null
Test-Call "malformed file id" 422 GET "files/123" | Out-Null
Test-Call "list limit too high" 422 GET "files?limit=101" | Out-Null

# ---- resume (uses the real AI model) ----
$base = "http://127.0.0.1:8000/api/v1"
$resumeText = "Asha Verma`nasha@example.com`nSkills: Python, SQL, Git`nProjects: Library API`nWas responsible for testing the library API"
$cv = Send-File "upload sample resume" 201 "sample-resume.txt" $resumeText
foreach ($second in 1..30) {
    if ((Invoke-RestMethod -Uri "$base/files/$($cv.id)" -WebSession $web).status -eq "succeeded") { break }
    Start-Sleep -Seconds 1
}
Test-Call "resume: missing file id" 422 POST "resumes" @{} $csrf | Out-Null
Test-Call "resume: wrong type" 422 POST "resumes" @{ file_id = 5 } $csrf | Out-Null
Test-Call "resume: unknown file" 404 POST "resumes" @{ file_id = "00000000-0000-0000-0000-000000000000" } $csrf | Out-Null
$version = Test-Call "resume: create" 201 POST "resumes" @{ file_id = $cv.id } $csrf
Test-Call "resume: duplicate" 409 POST "resumes" @{ file_id = $cv.id } $csrf | Out-Null
$v = "resumes/versions/$($version.id)"
Write-Host "Waiting for the AI model (up to 4 minutes)..."
foreach ($i in 1..80) {
    $version = Invoke-RestMethod -Uri "$base/$v" -WebSession $web
    if ($version.extraction.status -in "succeeded", "failed") { break }
    Start-Sleep -Seconds 3
}
if ($version.data) { Write-Host "[PASS] AI read the resume (name: $($version.data.name))" -ForegroundColor Green }
else { Write-Host "[FAIL] AI extraction: $($version.extraction.status) $($version.extraction.error)" -ForegroundColor Red; $script:failures++ }
if ($version.data) {
    Test-Call "resume: analyse before review" 409 POST "$v/analyse" $null $csrf | Out-Null
    Test-Call "resume: invalid details" 422 PUT $v @{ name = "x" } $csrf | Out-Null
    Test-Call "resume: save review" 200 PUT $v $version.data $csrf | Out-Null
    $result = Test-Call "resume: analyse" 200 POST "$v/analyse" $null $csrf
    Write-Host "       score: $($result.score)/100"
    Test-Call "resume: apply with nothing accepted" 409 POST "$v/apply" $null $csrf | Out-Null
}
Test-Call "resume: unknown version" 404 GET "resumes/versions/00000000-0000-0000-0000-000000000000" | Out-Null
Test-Call "resume: delete" 204 DELETE "resumes/$($version.resume_id)" $null $csrf | Out-Null
Test-Call "resume: deleted" 404 GET $v | Out-Null

Test-Call "delete file" 204 DELETE $id $null $csrf | Out-Null
Test-Call "deleted file" 404 GET $id | Out-Null
$base = "http://127.0.0.1:8000/api/v1/auth"

Test-Call "delete account" 204 DELETE "me" @{ password = $password } $csrf | Out-Null
Test-Call "deleted account" 401 POST "login" @{ email = $email; password = $password } | Out-Null

if ($script:failures) { throw "$($script:failures) check(s) failed." }
Write-Host "All API checks passed." -ForegroundColor Green

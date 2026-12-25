# Calls the running app with good and bad requests and checks each status code.
# Creates a throwaway account and deletes it at the end.
$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8000/api/v1/auth"
$web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$email = "check-$([guid]::NewGuid().ToString('N').Substring(0,8))@example.com"
$password = "temporary-check-password"
$script:failures = 0

# An app that was not restarted after an update gives confusing 404 errors.
try { $running = (Invoke-RestMethod "http://127.0.0.1:8000/openapi.json").info.version }
catch { throw "Cannot reach the app. Run scripts\start.ps1 first." }
if ($running -ne "1.0.0") { throw "The app is running version $running, not 1.0.0. Stop it and run scripts\start.ps1 again." }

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

# ---- jobs (uses the real AI model) ----
$advert = "Backend Developer at Example Labs. Required skills: Python, PostgreSQL, Docker. Nice to have: React."
Test-Call "job: missing text" 422 POST "jobs" @{} $csrf | Out-Null
Test-Call "job: too short" 422 POST "jobs" @{ text = "Python job" } $csrf | Out-Null
Test-Call "job: wrong type" 422 POST "jobs" @{ text = 5 } $csrf | Out-Null
$job = Test-Call "job: create" 201 POST "jobs" @{ text = $advert } $csrf
$j = "jobs/$($job.id)"
Write-Host "Waiting for the AI model..."
foreach ($i in 1..80) {
    $job = Invoke-RestMethod -Uri "$base/$j" -WebSession $web
    if ($job.extraction.status -in "succeeded", "failed") { break }
    Start-Sleep -Seconds 3
}
if ($job.data) { Write-Host "[PASS] AI read the job (required: $($job.data.required_skills -join ', '))" -ForegroundColor Green }
else { Write-Host "[FAIL] AI reading: $($job.extraction.status) $($job.extraction.error)" -ForegroundColor Red; $script:failures++ }
if ($job.data -and $version.data) {
    # A second resume for matching, because the one above was deleted.
    $cv2 = Send-File "upload resume for matching" 201 "match-resume.txt" "$resumeText`nDocker"
    $base = "http://127.0.0.1:8000/api/v1"
    foreach ($i in 1..30) {
        if ((Invoke-RestMethod -Uri "$base/files/$($cv2.id)" -WebSession $web).status -eq "succeeded") { break }
        Start-Sleep -Seconds 1
    }
    $second = Test-Call "job: second resume" 201 POST "resumes" @{ file_id = $cv2.id } $csrf
    $v2 = "resumes/versions/$($second.id)"
    foreach ($i in 1..80) {
        $second = Invoke-RestMethod -Uri "$base/$v2" -WebSession $web
        if ($second.extraction.status -in "succeeded", "failed") { break }
        Start-Sleep -Seconds 3
    }
    Test-Call "job: match before review" 409 POST "$j/match" @{ version_id = $second.id } $csrf | Out-Null
    Test-Call "job: save review" 200 PUT $j $job.data $csrf | Out-Null
    Test-Call "resume: save second" 200 PUT $v2 $second.data $csrf | Out-Null
    $matched = Test-Call "job: match" 200 POST "$j/match" @{ version_id = $second.id; years = 0 } $csrf
    Write-Host "       match score: $($matched.matches[0].score)/100"
    Test-Call "job: years too high" 422 POST "$j/match" @{ version_id = $second.id; years = 61 } $csrf | Out-Null
    Test-Call "job: unknown resume" 404 POST "$j/match" @{ version_id = "00000000-0000-0000-0000-000000000000" } $csrf | Out-Null
}
# ---- interview (uses the real AI model) ----
if ($job.data -and $second.data) {
    function Wait-Interview($Path) {
        foreach ($i in 1..80) {
            $state = Invoke-RestMethod -Uri "$base/$Path" -WebSession $web
            if ($state.status -ne "preparing" -and -not $state.waiting) { return $state }
            Start-Sleep -Seconds 3
        }
        return $state
    }
    $none = "00000000-0000-0000-0000-000000000000"
    Test-Call "interview: missing fields" 422 POST "interviews" @{} $csrf | Out-Null
    Test-Call "interview: bad type" 422 POST "interviews" @{ job_id = $job.id; version_id = $second.id; kind = "x" } $csrf | Out-Null
    Test-Call "interview: unknown job" 404 POST "interviews" @{ job_id = $none; version_id = $second.id } $csrf | Out-Null
    $talk = Test-Call "interview: start" 201 POST "interviews" @{ job_id = $job.id; version_id = $second.id } $csrf
    $i = "interviews/$($talk.id)"
    Write-Host "Waiting for questions..."
    $talk = Wait-Interview $i
    if ($talk.current_question_id) {
        Write-Host "[PASS] first question: $($talk.questions[0].text)" -ForegroundColor Green
        $q = "$i/questions/$($talk.current_question_id)/answer"
        Test-Call "answer: blank" 422 POST $q @{ answer = "   " } $csrf | Out-Null
        Test-Call "answer: too long" 422 POST $q @{ answer = ("x" * 4001) } $csrf | Out-Null
        Test-Call "answer: unknown question" 404 POST "$i/questions/$none/answer" @{ answer = "x" } $csrf | Out-Null
        Test-Call "answer: send" 202 POST $q @{ answer = "In my library project I built a Python API and tested it with pytest." } $csrf | Out-Null
        $talk = Wait-Interview $i
        $f = $talk.questions[0].feedback
        if ($f) { Write-Host "[PASS] feedback: relevance $($f.relevance), specificity $($f.specificity)" -ForegroundColor Green }
        else { Write-Host "[FAIL] no feedback: $($talk.error)" -ForegroundColor Red; $script:failures++ }
        Test-Call "answer: same question again" 409 POST $q @{ answer = "again" } $csrf | Out-Null
        Test-Call "interview: finish early" 200 POST "$i/finish" $null $csrf | Out-Null
        Test-Call "interview: finish twice" 409 POST "$i/finish" $null $csrf | Out-Null
    }
    else { Write-Host "[FAIL] no questions: $($talk.error)" -ForegroundColor Red; $script:failures++ }
    Test-Call "interview: list" 200 GET "interviews" | Out-Null
    Test-Call "interview: delete" 204 DELETE $i $null $csrf | Out-Null
    Test-Call "interview: deleted" 404 GET $i | Out-Null
}

Test-Call "job: set status" 200 POST "$j/status" @{ status = "applied" } $csrf | Out-Null
Test-Call "job: bad status" 422 POST "$j/status" @{ status = "hired" } $csrf | Out-Null
Test-Call "job: list" 200 GET "jobs" | Out-Null
Test-Call "job: unknown id" 404 GET "jobs/00000000-0000-0000-0000-000000000000" | Out-Null
Test-Call "job: delete" 204 DELETE $j $null $csrf | Out-Null
Test-Call "job: deleted" 404 GET $j | Out-Null

# ---- documents and questions (uses the real search and AI models) ----
function Wait-Idle($Path) {
    foreach ($i in 1..80) {
        $state = Invoke-RestMethod -Uri "$base/$Path" -WebSession $web
        $busy = @($state.documents) + @($state.messages) | Where-Object { $_.status -eq "queued" -or $_.status -eq "running" }
        if (-not $busy) { return $state }
        Start-Sleep -Seconds 3
    }
    return $state
}
$policy = Send-File "upload policy" 201 "policy.txt" "Employees receive 24 days of paid leave every year."
$base = "http://127.0.0.1:8000/api/v1"
foreach ($i in 1..30) {
    if ((Invoke-RestMethod -Uri "$base/files/$($policy.id)" -WebSession $web).status -eq "succeeded") { break }
    Start-Sleep -Seconds 1
}
Test-Call "collection: blank name" 422 POST "collections" @{ name = " " } $csrf | Out-Null
Test-Call "collection: name too long" 422 POST "collections" @{ name = ("x" * 101) } $csrf | Out-Null
$group = Test-Call "collection: create" 201 POST "collections" @{ name = "Policies" } $csrf
$c = "collections/$($group.id)"
Test-Call "question with no documents" 409 POST "$c/questions" @{ question = "How much leave?" } $csrf | Out-Null
Test-Call "document: unknown file" 404 POST "$c/documents" @{ file_id = "00000000-0000-0000-0000-000000000000" } $csrf | Out-Null
Test-Call "document: add" 201 POST "$c/documents" @{ file_id = $policy.id } $csrf | Out-Null
Test-Call "document: duplicate" 409 POST "$c/documents" @{ file_id = $policy.id } $csrf | Out-Null
$state = Wait-Idle $c
if ($state.documents[0].status -eq "succeeded") { Write-Host "[PASS] document prepared for search" -ForegroundColor Green }
else { Write-Host "[FAIL] document: $($state.documents[0].error)" -ForegroundColor Red; $script:failures++ }
Test-Call "question too short" 422 POST "$c/questions" @{ question = "hi" } $csrf | Out-Null
Test-Call "question wrong type" 422 POST "$c/questions" @{ question = 5 } $csrf | Out-Null
Test-Call "question: ask" 202 POST "$c/questions" @{ question = "How many days of paid leave are there?" } $csrf | Out-Null
$state = Wait-Idle $c
$reply = $state.messages[0]
if ($reply.citations.Count -ge 1) { Write-Host "[PASS] answer with source: $($reply.answer)" -ForegroundColor Green }
else { Write-Host "[FAIL] no cited answer: $($reply.answer) $($reply.error)" -ForegroundColor Red; $script:failures++ }
Test-Call "collection: unknown id" 404 GET "collections/00000000-0000-0000-0000-000000000000" | Out-Null
Test-Call "document: remove" 204 DELETE "$c/documents/$($state.documents[0].id)" $null $csrf | Out-Null
Test-Call "collection: delete" 204 DELETE $c $null $csrf | Out-Null
Test-Call "collection: deleted" 404 GET $c | Out-Null

# ---- career roadmap ----
$base = "http://127.0.0.1:8000/api/v1"
$deadline = (Get-Date).AddDays(84).ToString("yyyy-MM-dd")
$goal = @{ target_role = "Backend Developer"; hours_per_week = 10; deadline = $deadline; extra_skills = @("Docker") }
function Copy-Goal($Key, $Value) { $copy = $goal.Clone(); $copy[$Key] = $Value; return $copy }
Test-Call "goal: missing fields" 422 POST "career/goals" @{} $csrf | Out-Null
Test-Call "goal: zero hours" 422 POST "career/goals" (Copy-Goal "hours_per_week" 0) $csrf | Out-Null
Test-Call "goal: too many hours" 422 POST "career/goals" (Copy-Goal "hours_per_week" 61) $csrf | Out-Null
Test-Call "goal: past deadline" 422 POST "career/goals" (Copy-Goal "deadline" "2020-01-01") $csrf | Out-Null
Test-Call "goal: wrong type" 422 POST "career/goals" (Copy-Goal "extra_skills" "Docker") $csrf | Out-Null
$made = Test-Call "goal: create" 201 POST "career/goals" $goal $csrf
$g = "career/goals/$($made.id)"
Write-Host "Waiting for practice tasks..."
foreach ($i in 1..80) {
    $made = Invoke-RestMethod -Uri "$base/$g" -WebSession $web
    if (-not $made.planning -or $made.planning.status -in "succeeded", "failed") { break }
    Start-Sleep -Seconds 3
}
if ($made.items.Count -ge 2 -and $made.planning.status -eq "succeeded") { Write-Host "[PASS] roadmap: $(($made.items | ForEach-Object skill) -join ' -> ')" -ForegroundColor Green }
else { Write-Host "[FAIL] roadmap: $($made.planning.error)" -ForegroundColor Red; $script:failures++ }
Test-Call "goal: mark done" 200 POST "$g/items/$($made.items[0].id)" @{ done = $true } $csrf | Out-Null
Test-Call "goal: done wrong type" 422 POST "$g/items/$($made.items[0].id)" @{ done = "maybe" } $csrf | Out-Null
Test-Call "goal: unknown item" 404 POST "$g/items/00000000-0000-0000-0000-000000000000" @{ done = $true } $csrf | Out-Null
Test-Call "goal: replan" 200 POST "$g/replan" (Copy-Goal "hours_per_week" 5) $csrf | Out-Null
Test-Call "dashboard" 200 GET "career/dashboard" | Out-Null
Test-Call "goal: unknown id" 404 GET "career/goals/00000000-0000-0000-0000-000000000000" | Out-Null
Test-Call "goal: delete" 204 DELETE $g $null $csrf | Out-Null
Test-Call "goal: deleted" 404 GET $g | Out-Null

Test-Call "delete file" 204 DELETE $id $null $csrf | Out-Null
Test-Call "deleted file" 404 GET $id | Out-Null
$base = "http://127.0.0.1:8000/api/v1/auth"

$headers = (Invoke-WebRequest "http://127.0.0.1:8000/api/v1/health/live" -UseBasicParsing).Headers
if ("$($headers['Content-Security-Policy'])" -like "*default-src 'self'*") { Write-Host "[PASS] content security policy sent" -ForegroundColor Green }
else { Write-Host "[FAIL] content security policy missing" -ForegroundColor Red; $script:failures++ }
Test-Call "request too large" 413 POST "login" @{ email = "a@example.com"; password = ("x" * 210000) } | Out-Null

Test-Call "delete account" 204 DELETE "me" @{ password = $password } $csrf | Out-Null
Test-Call "deleted account" 401 POST "login" @{ email = $email; password = $password } | Out-Null

if ($script:failures) { throw "$($script:failures) check(s) failed." }
Write-Host "All API checks passed." -ForegroundColor Green

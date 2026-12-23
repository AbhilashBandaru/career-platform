# Reports what is installed. Changes nothing.
function Show-Tool([string]$Name, [scriptblock]$Command, [string]$Install) {
    try {
        $output = & $Command 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $output) { throw "missing" }
        Write-Host "[ OK ] $Name : $(@($output)[0])" -ForegroundColor Green
    } catch {
        Write-Host "[MISS] $Name : $Install" -ForegroundColor Red
    }
}
Show-Tool "Python 3.12"  { py -3.12 --version }     "winget install Python.Python.3.12"
Show-Tool "Node.js"      { node --version }         "winget install OpenJS.NodeJS.LTS  (need 22.12 or newer)"
Show-Tool "Git"          { git --version }          "winget install Git.Git"
Show-Tool "Docker"       { docker --version }       "winget install Docker.DockerDesktop"
Show-Tool "Docker running" { docker info --format "{{.ServerVersion}}" } "Start Docker Desktop"
Show-Tool "Ollama"       { ollama --version }       "winget install Ollama.Ollama"

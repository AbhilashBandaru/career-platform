# Checks installed packages against published security advisories. Needs the internet.
. "$PSScriptRoot\common.ps1"
Set-Location $Root
& $Python -m pip install --quiet pip-audit; Assert-Ok "Installing pip-audit"
# Accepted risk (docs\QUALITY.md): a pillow flaw in image arithmetic. This app processes no
# images and no fixed version existed when this was written. Remove once one is released.
& $Python -m pip_audit -r backend\requirements.txt --ignore-vuln CVE-2026-137940; $backend = $LASTEXITCODE
Set-Location "$Root\frontend"
npm audit; $frontend = $LASTEXITCODE
if ($backend -or $frontend) { throw "Advisories found. Send the output above to be reviewed." }
Write-Host "No known vulnerabilities." -ForegroundColor Green

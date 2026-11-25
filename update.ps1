
$ErrorActionPreference = 'Stop'

$app = $PSScriptRoot
$repo = 'zxcvasdfqwer1234/AccountingSystemReleases'
$tmp = Join-Path $env:TEMP 'AccountingSystem_Update'
$log = Join-Path $app 'update.log'

try {
    Start-Transcript -Path $log -Append

    Write-Host '=========================================='
    Write-Host '       ACCOUNTING SYSTEM UPDATER'
    Write-Host '=========================================='

    Write-Host "`n[1/5] Checking latest GitHub release..."

    $release = Invoke-RestMethod `
        -Uri "https://api.github.com/repos/$repo/releases/latest" `
        -Headers @{'User-Agent'='AccountingSystem-Updater'}

    $asset = $release.assets |
        Where-Object {
            $_.name -match '^AccountingSystem_v(\d{8}_\d{6})\.zip$'
        } |
        Select-Object -First 1

    if (!$asset) {
        throw 'No valid release ZIP found.'
    }

    $version = [regex]::Match(
        $asset.name,
        '^AccountingSystem_v(\d{8}_\d{6})\.zip$'
    ).Groups[1].Value

    $currentFile = Join-Path $app '.version'
    $current = ''

    if (Test-Path $currentFile) {
        $current = (Get-Content $currentFile -Raw).Trim()
    }

    Write-Host "Installed version: $(if ($current) {$current} else {'None'})"
    Write-Host "Latest version:    $version"

    if (
        $current -match '^\d{8}_\d{6}$' -and
        [long]($version -replace '_','') -le
        [long]($current -replace '_','')
    ) {
        Write-Host "`nAlready up to date." -ForegroundColor Green
        return
    }

    Write-Host "`n[2/5] Downloading release..."

    if (Test-Path $tmp) {
        Remove-Item $tmp -Recurse -Force
    }

    New-Item -ItemType Directory -Path $tmp -Force | Out-Null

    $zip = Join-Path $tmp 'release.zip'

    Invoke-WebRequest `
        -Uri $asset.browser_download_url `
        -OutFile $zip `
        -Headers @{'User-Agent'='AccountingSystem-Updater'}

    Write-Host "Downloaded: $($asset.name)"

    Write-Host "`n[3/5] Extracting release..."

    $extract = Join-Path $tmp 'extracted'

    Expand-Archive -Path $zip -DestinationPath $extract -Force

    Write-Host "`n[4/5] Copying updated files..."

    $copyArgs = @(
        $extract,
        $app,
        '/E',
        '/R:2',
        '/W:2',
        '/XF',
        'update.bat',
        'update.ps1',
        '.version'
    )

    if (Test-Path (Join-Path $app '.env')) {
        Write-Host 'Existing .env detected. Preserving configuration.'
        $copyArgs += '.env'
    } else {
        Write-Host 'No existing .env. Release template will be copied.'
    }

    $copyArgs += @('/XD', '.git')

    & robocopy @copyArgs

    $copyResult = $LASTEXITCODE

    Write-Host "Robocopy exit code: $copyResult"

    if ($copyResult -ge 8) {
        throw "File copy failed. Robocopy exit code: $copyResult"
    }

    Write-Host "`n[5/5] Saving version..."

    Set-Content `
        -Path $currentFile `
        -Value $version `
        -NoNewline `
        -Encoding ASCII

    Write-Host "`nUPDATE COMPLETED SUCCESSFULLY: $version" -ForegroundColor Green

    Remove-Item $tmp -Recurse -Force
}
catch {
    Write-Host "`nUPDATE ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    exit 1
}
finally {
    try {
        Stop-Transcript
    } catch {}
}

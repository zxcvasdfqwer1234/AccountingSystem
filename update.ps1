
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

    # Get SHA256 from GitHub
    $githubHash = $asset.digest

    if (!$githubHash -or $githubHash -notmatch '^sha256:([a-fA-F0-9]{64})$') {
        throw 'GitHub release does not contain a valid SHA256 digest.'
    }

    $githubHash = $Matches[1].ToUpper()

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

    # Prepare temporary directory without deleting existing ZIP
    if (!(Test-Path $tmp)) {
        New-Item -ItemType Directory -Path $tmp -Force | Out-Null
    }

    $zip = Join-Path $tmp 'release.zip'

    Write-Host "`n[2/5] Checking existing ZIP..."

    $useExisting = $false

    if (Test-Path $zip) {
        $localHash = (
            Get-FileHash -Path $zip -Algorithm SHA256
        ).Hash.ToUpper()

        if ($localHash -eq $githubHash) {
            Write-Host 'Existing ZIP SHA256 matches GitHub.' -ForegroundColor Green
            Write-Host 'Reusing existing ZIP. Skipping download.'
            $useExisting = $true
        } else {
            Write-Host 'Existing ZIP SHA256 does not match GitHub.' -ForegroundColor Yellow
            Write-Host 'Downloading latest release instead.'
            Remove-Item $zip -Force
        }
    }

    if (!$useExisting) {
        Write-Host "`nDownloading release..."

        Invoke-WebRequest `
            -Uri $asset.browser_download_url `
            -OutFile $zip `
            -Headers @{'User-Agent'='AccountingSystem-Updater'}

        Write-Host "Downloaded: $($asset.name)"

        # Verify downloaded ZIP
        Write-Host "`nVerifying downloaded ZIP SHA256..."

        $localHash = (
            Get-FileHash -Path $zip -Algorithm SHA256
        ).Hash.ToUpper()

        if ($localHash -ne $githubHash) {
            throw @"
SHA256 VERIFICATION FAILED!

GitHub SHA256:    $githubHash
Downloaded SHA256: $localHash

ZIP has been retained for inspection.
"@
        }

        Write-Host 'SHA256 verification successful!' -ForegroundColor Green
    }

    Write-Host "`n[3/5] Extracting release..."

    $extract = Join-Path $tmp 'extracted'

    if (Test-Path $extract) {
        Remove-Item $extract -Recurse -Force
    }

    New-Item -ItemType Directory -Path $extract -Force | Out-Null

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

    # Delete temporary files only after successful update
    Remove-Item $tmp -Recurse -Force

    Write-Host 'Temporary release files removed.'

}
catch {
    Write-Host "`nUPDATE ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    Write-Host "`nDownloaded ZIP has been retained, if available." -ForegroundColor Yellow
    exit 1
}
finally {
    try {
        Stop-Transcript
    } catch {}
}

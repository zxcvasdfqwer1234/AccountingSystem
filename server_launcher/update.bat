
@echo off
setlocal
title Accounting System Updater
cd /d "%~dp0"

echo.
echo ==========================================
echo       ACCOUNTING SYSTEM UPDATER
echo ==========================================
echo.

set "UPDATER_APP=%~dp0"
set "UPDATER_BAT=%~f0"
set "PSFILE=%TEMP%\AccountingSystem_Updater_%RANDOM%.ps1"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$content = Get-Content -LiteralPath $env:UPDATER_BAT -Raw; $marker = '# POWERSHELL_SCRIPT_START'; $index = $content.LastIndexOf($marker); if ($index -lt 0) { throw 'PowerShell script marker not found.' }; $code = $content.Substring($index + $marker.Length); $code = $code -replace '^\r?\n',''; Set-Content -LiteralPath $env:PSFILE -Value $code -Encoding UTF8"

if errorlevel 1 (
    echo ERROR: Could not extract PowerShell updater.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PSFILE%"

set "RESULT=%ERRORLEVEL%"

del "%PSFILE%" >nul 2>&1

echo.
if not "%RESULT%"=="0" (
    echo UPDATE FAILED. Error code: %RESULT%
) else (
    echo UPDATE PROCESS FINISHED.
)

echo.
pause
endlocal
exit /b %RESULT%

# POWERSHELL_SCRIPT_START
$ErrorActionPreference = 'Stop'

$app = $env:UPDATER_APP.TrimEnd('\')
$repo = 'zxcvasdfqwer1234/AccountingSystem'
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
        exit 0
    }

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
        '.version'
    )

    foreach ($file in @('.env', 'web.config')) {
        if (Test-Path (Join-Path $app $file)) {
            Write-Host 'Existing $file detected. Preserving configuration.'
            $copyArgs += $file
        } else {
            Write-Host 'No existing $file. Release template will be copied.'
        }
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

    Write-Host 'Temporary release files removed.'

    exit 0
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

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv-windows\Scripts\python.exe'
$OutputDirectory = Join-Path $ProjectRoot 'output\combraca'
$BuildLog = Join-Path $OutputDirectory 'pyinstaller-build.log'
$SelfTestLog = Join-Path $OutputDirectory 'build-self-test.log'
$TemporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ('combraca-' + [guid]::NewGuid().ToString('N'))
$LocationPushed = $false

try {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
        throw 'Python nao encontrado. Crie a .venv-windows na raiz do projeto antes de compilar.'
    }
    New-Item -ItemType Directory -Path $TemporaryRoot -Force | Out-Null
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    # O diretorio local evita os problemas do PyInstaller ao trabalhar em UNC.
    Push-Location -LiteralPath $TemporaryRoot
    $LocationPushed = $true

    Write-Host 'Validando dependencias do servidor e do PyInstaller...'
    & $Python -c 'import PyInstaller, flask, waitress, yaml, playwright.sync_api'
    if ($LASTEXITCODE -ne 0) {
        throw 'Instale as dependencias com .\.venv-windows\Scripts\python.exe -m pip install pyinstaller -r combraca/requirements.txt'
    }

    Write-Host 'Preparando o Combraca em uma pasta isolada...'
    $StagedCombraca = Join-Path $TemporaryRoot 'combraca'
    foreach ($File in (Get-ChildItem -LiteralPath $PSScriptRoot -Recurse -File -Filter '*.py')) {
        $RelativePath = $File.FullName.Substring($PSScriptRoot.Length).TrimStart('\')
        $Target = Join-Path $StagedCombraca $RelativePath
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        Copy-Item -LiteralPath $File.FullName -Destination $Target
    }
    # Somente o utilitario de caminhos compartilhado; nenhum modulo do ERP.
    foreach ($Directory in @('static')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot "app\$Directory") -Destination (Join-Path $StagedCombraca 'app') -Recurse
    }
    $StagedApp = Join-Path $TemporaryRoot 'app'
    New-Item -ItemType Directory -Path $StagedApp -Force | Out-Null
    foreach ($Name in @('__init__.py', 'runtime_paths.py')) {
        Copy-Item -LiteralPath (Join-Path $ProjectRoot "app\$Name") -Destination $StagedApp
    }

    $Arguments = @(
        '-m', 'PyInstaller', '--noconfirm', '--onefile', '--console',
        '--name', 'Combraca', '--paths', $TemporaryRoot,
        '--distpath', (Join-Path $TemporaryRoot 'dist'),
        '--workpath', (Join-Path $TemporaryRoot 'work'),
        '--specpath', (Join-Path $TemporaryRoot 'spec'),
        '--collect-all', 'playwright',
        '--add-data', ((Join-Path $StagedCombraca 'app\static') + ';combraca/app/static'),
        (Join-Path $StagedCombraca 'build_entry.py')
    )
    Write-Host 'Gerando Combraca.exe. O log fica em output\combraca\pyinstaller-build.log.'
    $PreviousPreference = $ErrorActionPreference
    try {
        # Mensagens INFO do PyInstaller tambem sao escritas em stderr.
        $ErrorActionPreference = 'Continue'
        & $Python @Arguments *> $BuildLog
        $BuildExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $PreviousPreference
    }
    if ($BuildExitCode -ne 0) {
        Get-Content -LiteralPath $BuildLog -Tail 40
        throw "PyInstaller terminou com codigo $BuildExitCode. Consulte $BuildLog"
    }

    $BuiltExecutable = Join-Path $TemporaryRoot 'dist\Combraca.exe'
    if (-not (Test-Path -LiteralPath $BuiltExecutable -PathType Leaf)) {
        throw 'PyInstaller nao produziu Combraca.exe.'
    }
    Write-Host 'Validando API e dependencias compiladas, sem abrir Chrome ou enviar mensagens...'
    & $BuiltExecutable --build-self-test *> $SelfTestLog
    if ($LASTEXITCODE -ne 0) {
        Get-Content -LiteralPath $SelfTestLog -Tail 40
        throw "O diagnostico do executavel falhou. Consulte $SelfTestLog"
    }

    $Executable = Join-Path $OutputDirectory 'Combraca.exe'
    Copy-Item -LiteralPath $BuiltExecutable -Destination $Executable -Force
    $SourceConfig = Join-Path $ProjectRoot 'config.yaml'
    $OutputConfig = Join-Path $OutputDirectory 'config.yaml'
    if (-not (Test-Path -LiteralPath $OutputConfig -PathType Leaf)) {
        Copy-Item -LiteralPath $SourceConfig -Destination $OutputConfig
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md') -Destination $OutputDirectory -Force
    Write-Host "Build concluido: $Executable" -ForegroundColor Green
    Write-Host 'Mantenha config.yaml ao lado do .exe. Uma configuracao existente e preservada.'
    Write-Host 'O servidor precisa do Chrome instalado e da sessao WhatsApp autenticada.'
}
catch {
    Write-Host "BUILD COMBRACA FALHOU: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Logs: $OutputDirectory"
    exit 1
}
finally {
    if ($LocationPushed) { Pop-Location }
    if (Test-Path -LiteralPath $TemporaryRoot) {
        $ResolvedTemporaryRoot = [IO.Path]::GetFullPath($TemporaryRoot)
        $ExpectedParent = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
        if ((Split-Path -Parent $ResolvedTemporaryRoot) -eq $ExpectedParent -and
            (Split-Path -Leaf $ResolvedTemporaryRoot) -match '^combraca-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $ResolvedTemporaryRoot -Recurse -Force
        }
        else {
            Write-Warning "Pasta temporaria inesperada, preservada: $TemporaryRoot"
        }
    }
}

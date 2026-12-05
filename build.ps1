[CmdletBinding()]
param(
    [string]$Python = (Join-Path $PSScriptRoot '.venv-win-python3-15\Scripts\python.exe')
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$ProjectRoot = $PSScriptRoot
$OutputDirectory = Join-Path $ProjectRoot 'output\RecadoRapido-Windows'
$BuildLog = Join-Path $OutputDirectory 'pyinstaller-build.log'
$SelfTestLog = Join-Path $OutputDirectory 'build-self-test.log'
$TemporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ('recado-rapido-' + [guid]::NewGuid().ToString('N'))
$LocationPushed = $false

try {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
        throw "Python nao encontrado: $Python"
    }
    $Python = (Resolve-Path -LiteralPath $Python).Path
    New-Item -ItemType Directory -Path $TemporaryRoot -Force | Out-Null
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    # O diretorio local evita os problemas do PyInstaller ao trabalhar em UNC.
    Push-Location -LiteralPath $TemporaryRoot
    $LocationPushed = $true

    Write-Host 'Validando dependencias do servidor e do PyInstaller...'
    & $Python -c 'import PyInstaller, flask, waitress, yaml, pymysql, playwright.sync_api'
    if ($LASTEXITCODE -ne 0) {
        throw "Instale as dependencias de requirements.txt e o PyInstaller no ambiente de $Python."
    }

    Write-Host 'Preparando o RecadoRapido em uma pasta isolada...'
    $StagedProject = Join-Path $TemporaryRoot 'RecadoRapido'
    $SourceFiles = Get-Item -LiteralPath (Join-Path $ProjectRoot '__init__.py'), (Join-Path $ProjectRoot 'build_entry.py')
    $SourceFiles += Get-ChildItem -LiteralPath (Join-Path $ProjectRoot 'app') -Recurse -File -Filter '*.py'
    foreach ($File in $SourceFiles) {
        $RelativePath = $File.FullName.Substring($PSScriptRoot.Length).TrimStart('\')
        $Target = Join-Path $StagedProject $RelativePath
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        Copy-Item -LiteralPath $File.FullName -Destination $Target
    }
    foreach ($Directory in @('static')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot "app\$Directory") -Destination (Join-Path $StagedProject 'app') -Recurse
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'app\data\migrations') -Destination (Join-Path $StagedProject 'app\data') -Recurse

    $Arguments = @(
        '-m', 'PyInstaller', '--noconfirm', '--onefile', '--console',
        '--name', 'RecadoRapido', '--paths', $StagedProject,
        '--distpath', (Join-Path $TemporaryRoot 'dist'),
        '--workpath', (Join-Path $TemporaryRoot 'work'),
        '--specpath', (Join-Path $TemporaryRoot 'spec'),
        '--collect-data', 'playwright',
        '--add-data', ((Join-Path $StagedProject 'app\static') + ';app/static'),
        '--add-data', ((Join-Path $StagedProject 'app\data\migrations') + ';app/data/migrations'),
        (Join-Path $StagedProject 'build_entry.py')
    )
    Write-Host 'Gerando RecadoRapido.exe. O log fica em output\RecadoRapido-Windows\pyinstaller-build.log.'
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

    $BuiltExecutable = Join-Path $TemporaryRoot 'dist\RecadoRapido.exe'
    if (-not (Test-Path -LiteralPath $BuiltExecutable -PathType Leaf)) {
        throw 'PyInstaller nao produziu RecadoRapido.exe.'
    }
    Write-Host 'Validando API e dependencias compiladas, sem abrir Chrome ou enviar mensagens...'
    try {
        $ErrorActionPreference = 'Continue'
        & $BuiltExecutable --build-self-test *> $SelfTestLog
        $SelfTestExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $PreviousPreference
    }
    if ($SelfTestExitCode -ne 0) {
        Get-Content -LiteralPath $SelfTestLog -Tail 40
        throw "O diagnostico do executavel falhou. Consulte $SelfTestLog"
    }

    $Executable = Join-Path $OutputDirectory 'RecadoRapido.exe'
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
    Write-Host "BUILD RECADO RAPIDO FALHOU: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Logs: $OutputDirectory"
    exit 1
}
finally {
    if ($LocationPushed) { Pop-Location }
    if (Test-Path -LiteralPath $TemporaryRoot) {
        $ResolvedTemporaryRoot = [IO.Path]::GetFullPath($TemporaryRoot)
        $ExpectedParent = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
        if ((Split-Path -Parent $ResolvedTemporaryRoot) -eq $ExpectedParent -and
            (Split-Path -Leaf $ResolvedTemporaryRoot) -match '^recado-rapido-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $ResolvedTemporaryRoot -Recurse -Force
        }
        else {
            Write-Warning "Pasta temporaria inesperada, preservada: $TemporaryRoot"
        }
    }
}

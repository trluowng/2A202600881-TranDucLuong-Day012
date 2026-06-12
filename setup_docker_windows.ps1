$ErrorActionPreference = "Stop"

function Write-Step([string]$Message) {
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

if (-not $isAdmin) {
    Start-Process powershell.exe -Verb RunAs -ArgumentList @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`""
    )
    exit
}

Write-Step "Enabling Windows Subsystem for Linux"
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart

Write-Step "Enabling Virtual Machine Platform"
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart

Write-Step "Configuring the Windows hypervisor to start automatically"
bcdedit /set hypervisorlaunchtype auto

Write-Step "Updating and stopping WSL"
wsl --update
wsl --shutdown

Write-Step "Checking firmware virtualization"
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$firmwareEnabled = [bool]$cpu.VirtualizationFirmwareEnabled

if (-not $firmwareEnabled) {
    Write-Host "`nWindows configuration is complete, but hardware virtualization is disabled in BIOS/UEFI." -ForegroundColor Yellow
    Write-Host "Enable Intel VT-x/VMX or AMD SVM/AMD-V in BIOS, then restart Windows." -ForegroundColor Yellow
    Write-Host "Task Manager > Performance > CPU must show: Virtualization: Enabled." -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 2
}

Write-Host "Hardware virtualization is enabled." -ForegroundColor Green

$dockerDesktop = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
$dockerCli = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"

if (-not (Test-Path -LiteralPath $dockerDesktop)) {
    Write-Host "Docker Desktop is not installed at the standard path." -ForegroundColor Red
    Write-Host "Install it from: https://docs.docker.com/desktop/setup/install/windows-install/"
    Read-Host "Press Enter to close"
    exit 3
}

Write-Step "Starting Docker Desktop"
Start-Process -FilePath $dockerDesktop

if (Test-Path -LiteralPath $dockerCli) {
    Write-Step "Waiting for Docker Engine"
    $ready = $false
    for ($attempt = 1; $attempt -le 60; $attempt++) {
        & $dockerCli info *> $null
        if ($LASTEXITCODE -eq 0) {
            $ready = $true
            break
        }
        Start-Sleep -Seconds 2
    }

    if ($ready) {
        Write-Host "Docker Engine is running." -ForegroundColor Green
        & $dockerCli version
    } else {
        Write-Host "Docker Desktop started, but the engine is not ready yet." -ForegroundColor Yellow
        Write-Host "If Windows Features were just enabled, restart Windows and open Docker Desktop again."
    }
}

Read-Host "Press Enter to close"

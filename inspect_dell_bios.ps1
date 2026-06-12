$ErrorActionPreference = "Continue"
$outputPath = Join-Path $PSScriptRoot "dell_bios_inspection.txt"

$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

if (-not $isAdmin) {
    Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`""
    )
    exit
}

"Dell BIOS inspection - $(Get-Date -Format o)" | Set-Content -Path $outputPath -Encoding UTF8

function Add-Result([string]$Title, $Value) {
    "`r`n===== $Title =====" | Add-Content -Path $outputPath -Encoding UTF8
    $Value | Out-String -Width 300 | Add-Content -Path $outputPath -Encoding UTF8
}

try {
    $cpu = Get-CimInstance Win32_Processor | Select-Object Name, VirtualizationFirmwareEnabled, VMMonitorModeExtensions, SecondLevelAddressTranslationExtensions
    Add-Result "CPU" $cpu
} catch {
    Add-Result "CPU ERROR" $_
}

try {
    $features = foreach ($name in @("VirtualMachinePlatform", "Microsoft-Windows-Subsystem-Linux", "Microsoft-Hyper-V-All")) {
        Get-WindowsOptionalFeature -Online -FeatureName $name | Select-Object FeatureName, State
    }
    Add-Result "WINDOWS FEATURES" $features
} catch {
    Add-Result "FEATURE ERROR" $_
}

foreach ($namespace in @("root/dcim/sysman/biosattributes", "root/dcim/sysman", "root/wmi")) {
    try {
        $classes = Get-CimClass -Namespace $namespace -ErrorAction Stop | Select-Object CimClassName
        Add-Result "CLASSES $namespace" $classes
    } catch {
        Add-Result "NAMESPACE ERROR $namespace" $_
    }
}

foreach ($query in @(
    @{ Namespace = "root/dcim/sysman/biosattributes"; ClassName = "EnumerationAttribute" },
    @{ Namespace = "root/dcim/sysman/biosattributes"; ClassName = "IntegerAttribute" },
    @{ Namespace = "root/dcim/sysman"; ClassName = "DCIM_BIOSEnumeration" },
    @{ Namespace = "root/wmi"; ClassName = "Dell_BIOSAttributes" }
)) {
    try {
        $items = Get-CimInstance -Namespace $query.Namespace -ClassName $query.ClassName -ErrorAction Stop |
            Where-Object {
                ($_.AttributeName -match "Virtual|VT|VMX|SVM") -or
                ($_.ElementName -match "Virtual|VT|VMX|SVM") -or
                ($_.Name -match "Virtual|VT|VMX|SVM")
            } |
            Format-List *
        Add-Result "MATCHES $($query.Namespace) $($query.ClassName)" $items
    } catch {
        Add-Result "QUERY ERROR $($query.Namespace) $($query.ClassName)" $_
    }
}

Add-Result "BCD" (& bcdedit /enum "{current}" 2>&1)
"Done" | Add-Content -Path $outputPath -Encoding UTF8

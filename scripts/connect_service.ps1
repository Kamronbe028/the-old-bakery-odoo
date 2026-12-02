# The Old Bakery custom modullarini asosiy Odoo xizmatiga (8069-port) ulaydi.
# Administrator huquqi bo'lmasa, o'zini administrator sifatida qayta ochadi (Windows ruxsat so'raydi).
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Start-Process powershell -Verb RunAs -ArgumentList @(
        '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    return
}
$ErrorActionPreference = 'Stop'
$conf = 'C:\Program Files\Odoo 19.0.20260910\server\odoo.conf'
$custom = 'C:\Users\User\Desktop\Humo bot\old-bakery\custom_addons'

$lines = Get-Content $conf
$line = $lines | Where-Object { $_ -like 'addons_path*' }
if ($line -like "*$custom*") {
    Write-Host 'Papka allaqachon ulangan.'
} else {
    Copy-Item $conf "$conf.bak" -Force
    $lines = $lines | ForEach-Object { if ($_ -like 'addons_path*') { "$_,$custom" } else { $_ } }
    Set-Content -Path $conf -Value $lines -Encoding ascii
    Write-Host "Ulandi. Zaxira nusxa: $conf.bak"
}
Restart-Service 'odoo-server-19.0'
Write-Host 'Odoo qayta ishga tushdi: http://localhost:8069'

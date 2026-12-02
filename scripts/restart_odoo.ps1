# Odoo xizmatini qayta ishga tushiradi (Python kodi o'zgargandan keyin kerak).
# Administrator huquqi bo'lmasa, o'zini administrator sifatida qayta ochadi (Windows ruxsat so'raydi).
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Start-Process powershell -Verb RunAs -ArgumentList @('-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    return
}
Restart-Service 'odoo-server-19.0'
Write-Host 'Odoo qayta ishga tushdi: http://localhost:8069'
Start-Sleep -Seconds 3

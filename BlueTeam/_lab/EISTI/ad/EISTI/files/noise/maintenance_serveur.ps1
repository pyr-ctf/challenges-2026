# EISTI - maintenance de routine de FILESERVER (bruit de fond realiste du range PYR-CTF 2026)
#
# Lance toutes les 20 min (+ alea) par la tache planifiee SYSTEM "EISTI-MaintenanceServeur"
# (EISTI/ansible/pyrctf2026.yml) : verifications qu'un script de supervision ferait (services,
# disque, journaux IIS, synchro horaire, joignabilite du DC). Rien qui ressemble a l'attaque :
# pas de whoami/net/tasklist, pas d'acces a lsass, aucune lecture du Partage_Direction.

$ErrorActionPreference = 'SilentlyContinue'
$journal = 'C:\ProgramData\EISTI\Supervision\maintenance.log'
New-Item -ItemType Directory -Force -Path (Split-Path $journal) | Out-Null

$etat = @()
$etat += 'W3SVC=' + (Get-Service W3SVC).Status
$etat += 'LanmanServer=' + (Get-Service LanmanServer).Status
$c = Get-PSDrive C
$etat += 'C_libre_Go=' + [Math]::Round($c.Free / 1GB, 1)
$logs = Get-ChildItem 'C:\inetpub\logs\LogFiles' -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$etat += 'dernier_log_IIS=' + $logs.Name
if ((Get-Random -Maximum 3) -eq 0) { $null = & w32tm.exe /query /status }
if ((Get-Random -Maximum 3) -eq 0) { $etat += 'DC_445=' + (Test-NetConnection -ComputerName SINGLEDC -Port 445 -InformationLevel Quiet) }
if ((Get-Random -Maximum 4) -eq 0) { $null = & ipconfig.exe /all }
if ((Get-Random -Maximum 6) -eq 0) { $null = Get-HotFix | Select-Object -Last 3 }
Add-Content -Path $journal -Value ((Get-Date -Format s) + ' ' + ($etat -join ' '))

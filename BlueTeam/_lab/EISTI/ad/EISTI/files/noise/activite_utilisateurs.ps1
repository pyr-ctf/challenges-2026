# EISTI - activite des utilisateurs (bruit de fond realiste du range PYR-CTF 2026)
#
# Lance toutes les 5 min (+ alea) par la tache planifiee SYSTEM "EISTI-ActiviteUtilisateurs" sur
# SINGLEDC (EISTI/ansible/pyrctf2026.yml). A chaque passage, 1 a 3 collaborateurs "travaillent" :
#   - navigation sur l'intranet IIS (pronote.eisti.pyr) avec un user-agent de navigateur ;
#   - ouverture de documents sur les partages de FILESERVER (Commun ; Partage_Direction pour la
#     Direction), avec LEURS identifiants (ouverture de session reseau sur FILESERVER) ;
#   - recherche dans l'annuaire (LDAP authentifie).
# Garde-fous scenario (ne casse aucune question) : jamais christophe ni iis_user, aucun POST sur
# /televersement.ashx, aucune modification de l'annuaire, aucune commande de reconnaissance.
# Moins d'activite la nuit et le week-end.

$ErrorActionPreference = 'SilentlyContinue'
$Domaine = 'EISTI'
$Intranet = 'http://pronote.eisti.pyr'
$Serveur = 'FILESERVER'

$Personnes = @(
    @{ u = 'm.lefebvre'; p = 'Dir!Lefebvre-2026#'; role = 'direction' },
    @{ u = 'l.girard';   p = 'Assist@Girard-77pz'; role = 'direction' },
    @{ u = 'j.martin';   p = 'Daf#Martin-2026!q'; role = 'direction' },
    @{ u = 's.bernard';  p = 'Rh-Bernard!2026xw'; role = 'staff' },
    @{ u = 't.petit';    p = 'Compta#Petit-91kz'; role = 'staff' },
    @{ u = 'a.moreau';   p = 'Info!Moreau-2026vv'; role = 'it' }
)

$Agents = @(
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0'
)
$Pages = @('/', '/index.html', '/actualites.html', '/planning.html', '/annuaire.html', '/upload.html', '/favicon.ico')

function Pause-Humaine([int]$min, [int]$max) { Start-Sleep -Seconds (Get-Random -Minimum $min -Maximum $max) }

function Get-Cred($pers) {
    $s = ConvertTo-SecureString $pers.p -AsPlainText -Force
    New-Object System.Management.Automation.PSCredential("$Domaine\$($pers.u)", $s)
}

function Naviguer {
    $ua = Get-Random -InputObject $Agents
    $n = Get-Random -Minimum 1 -Maximum 5
    foreach ($page in (Get-Random -InputObject $Pages -Count $n)) {
        try { Invoke-WebRequest -UseBasicParsing -Uri ($Intranet + $page) -UserAgent $ua -TimeoutSec 15 | Out-Null } catch { }
        Pause-Humaine 3 40
    }
}

function Ouvrir-Documents($pers, [string]$partage, [int]$max) {
    $lecteur = 'N' + (Get-Random -Minimum 1000 -Maximum 9999)
    try {
        New-PSDrive -Name $lecteur -PSProvider FileSystem -Root "\\$Serveur\$partage" -Credential (Get-Cred $pers) -ErrorAction Stop | Out-Null
        $docs = @(Get-ChildItem "$($lecteur):\" -File)
        if ($docs.Count -gt 0) {
            foreach ($d in (Get-Random -InputObject $docs -Count ([Math]::Min($max, $docs.Count)))) {
                $null = [System.IO.File]::ReadAllBytes($d.FullName)
                Pause-Humaine 5 60
            }
        }
    } catch { } finally { Remove-PSDrive -Name $lecteur -Force -ErrorAction SilentlyContinue }
}

function Chercher-Annuaire($pers) {
    try {
        $racine = New-Object System.DirectoryServices.DirectoryEntry('LDAP://eisti.pyr', "$Domaine\$($pers.u)", $pers.p)
        $q = New-Object System.DirectoryServices.DirectorySearcher($racine)
        $q.Filter = Get-Random -InputObject @(
            "(sAMAccountName=$($pers.u))",
            '(&(objectClass=group)(cn=Direction))',
            '(&(objectCategory=person)(objectClass=user)(department=*))')
        $q.SizeLimit = 50
        $null = $q.FindAll()
    } catch { }
}

# Moins d'activite hors heures de bureau (heure locale) et le week-end.
$h = (Get-Date).Hour
$jour = (Get-Date).DayOfWeek
$proba = if ($jour -in 'Saturday', 'Sunday') { 15 } elseif ($h -ge 8 -and $h -lt 19) { 90 } else { 25 }
if ((Get-Random -Maximum 100) -ge $proba) { exit 0 }

Pause-Humaine 0 90
foreach ($pers in (Get-Random -InputObject $Personnes -Count (Get-Random -Minimum 1 -Maximum 4))) {
    switch ($pers.role) {
        'direction' {
            if ((Get-Random -Maximum 2) -eq 0) { Naviguer }
            Ouvrir-Documents $pers 'Partage_Direction' (Get-Random -Minimum 1 -Maximum 3)
            if ((Get-Random -Maximum 3) -eq 0) { Ouvrir-Documents $pers 'Commun' 1 }
        }
        'staff' {
            Naviguer
            Ouvrir-Documents $pers 'Commun' (Get-Random -Minimum 1 -Maximum 3)
        }
        'it' {
            Chercher-Annuaire $pers
            if ((Get-Random -Maximum 2) -eq 0) { Naviguer }
            Ouvrir-Documents $pers 'Commun' 1
        }
    }
    if ((Get-Random -Maximum 2) -eq 0) { Chercher-Annuaire $pers }
    Pause-Humaine 10 120
}

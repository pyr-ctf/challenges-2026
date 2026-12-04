# Simulation - POC lab

## Sum up

### Reconnaissance

Scans noise (nmap, dirb)

### Initial access

LFI allow to read a "web.config"

### Execution

Credentials used to connect using psexec

### Discovery

Enumeration of users, services, 

Commands:
whoami /priv
sc qc
wmic service list


### Privilege Escalation

unquoted service path
drop a meterpreter beacon to temp folder (maybe something else)
restart service

### Persistence

Scheduled task
RunOnce registry key

### Credential Access

Kerberoasting, 1 account crackable
Account is DA, game over

### Lateral movement

obtained account allowed on dc01, pivot using winrm

### Persistence (Domain)

Create DA account
(bonus) craft golden ticket

### exfiltration

acces a des pdfs sur partage reseau sensible
envoie en POST sur un serveur bidon

### impact (2026-12-02)

LockBit.exe (powershell renommé) déposé + lancé en SYSTEM par tâche planifiée
`SystemMaintenanceHost` via WinRM (`christophe`), note de rançon sur le bureau public
(`phases/impact.sh`). Q8 (note) et Q12 (valeurs en RAM) ; avant, le provisioning les posait.
## PYR-CTF 2026 : chronologie, bruit de fond

- **Chronologie** (`run.sh`) : attente de `START_DELAY` (1 h) après le lancement, puis pause
  aléatoire de `PHASE_GAP_MIN`-`PHASE_GAP_MAX` (10-20 min) entre les 9 phases : l'attaque
  s'étale sur ~2 h 15. Test rapide : `DELAY=30 START_DELAY=0 ./run.sh`. La tâche Ansible
  (`roles/simulation`) tourne en asynchrone (jusqu'à 6 h).
- **Bruit de fond** (`ansible/pyrctf2026.yml`, scripts `ad/EISTI/files/noise/`), actif dès le
  provisioning :
  - `EISTI-ActiviteUtilisateurs` (SINGLEDC, SYSTEM, toutes les 5 min) : 6 comptes métier
    (Direction, RH, compta, informatique) naviguent sur l'intranet IIS, ouvrent des documents
    des partages `Commun` et `Partage_Direction` de FILESERVER avec leurs identifiants, et
    interrogent l'annuaire ; moins la nuit et le week-end.
  - `EISTI-MaintenanceServeur` (FILESERVER, SYSTEM, toutes les 20 min) : vérifications de
    routine (services, disque, journaux IIS, w32tm, joignabilité du DC).
  - Garde-fous : jamais `christophe` ni `iis_user`, aucun POST sur `/televersement.ashx`, aucune
    modification de l'annuaire, pas de commandes de reconnaissance.
- **Exfiltration** (Q15) : compression sur FILESERVER des csv/xlsx/pdf de `Partage_Direction`
  dans `C:\Windows\Temp\WinUpdate_KB5048667.zip`, récupération par `C$`, suppression, POST HTTP
  (vers la Kali elle-même : répond 501, sans effet sur les logs).
- **Impact** (Q8, Q12) : `LockBit.exe` + note de rançon déposés par l'attaquant en dernière phase.
  Faire la capture RAM APRÈS l'attaque (les valeurs sont tirées au lancement du processus).

### Lancer l'attaque

Voir `BlueTeam/README.md` (playbook `simulation.yml`, qui copie ce dossier sur la Kali puis lance
`setup.sh` et `run.sh`). Si l'étape ne progresse pas, regarder `ps` sur la Kali (un `apt-get`
bloqué sur une question debconf, par exemple).

### Après l'attaque : valeurs qui dépendent du run

| Question | Quoi |
|---|---|
| Q3 | IP de l'attaquant (`10.<range>.80.10`) |
| Q6, Q11 | horodatages à la seconde (requêtes dans les README) |
| Q8 | note créée par `wsmprovhost.exe` (phase impact), contenu lisible par `FileFinder` |
| Q12 | capture RAM + import Volweb (pstree, mutantscan, envars, netscan + exploration), 3 valeurs |
| Q14 | Logon ID du DCSync + port source (4662 → 4624) |
| Q15 | 4663 par `wsmprovhost.exe` avant la création du zip, décompte 2 csv / 1 pdf / 3 xlsx |
| Tous | les requêtes des README renvoient des résultats ; le bruit ne crée pas de faux positif (Q3, Q10, Q11, Q13) |

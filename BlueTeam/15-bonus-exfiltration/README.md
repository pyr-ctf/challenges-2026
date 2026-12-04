# [BONUS] Exfiltration

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 200
- **Outil(s)** : Kibana (4663, Sysmon 11 / Defend fichiers) ; Velociraptor en appui
- **Prérequis** : [12/12] Analyse mémoire
- **Flag** : `pyr-ctf{2csv_1pdf_3xlsx_WinUpdate_KB5048667.zip}` (stable : fichiers de `Partage_Direction` et nom d'archive fixes)

## Résolution

Scénario : en WinRM sur FILESERVER avec `christophe`,
l'attaquant compresse **seulement** les `*.csv`, `*.xlsx`, `*.pdf` de `C:\Shares\Partage_Direction`
(pas les `.docx` ni les `.txt`) dans `C:\Windows\Temp\WinUpdate_KB5048667.zip`, la récupère par le
partage administratif `C$`, puis l'efface (`simulation/phases/exfiltration.sh` ; l'envoi HTTP
final reste sur la Kali, il n'apparaît dans aucun log). Contenu du partage (`EISTI/ad/EISTI/files/srv01/Partage_Direction`) :
2 csv, 3 xlsx, 1 pdf (emportés) ; 2 docx, 2 txt (laissés).

Télémétrie posée par `pyrctf2026.yml` : audit *File System* + SACL (Everyone, ReadData) sur le
dossier → un **4663** par fichier lu, avec le processus et le compte ; audit *File Share* /
*Detailed File Share* → 5140/5145 pour les accès SMB. Bruit de fond : la Direction
(`m.lefebvre`, `l.girard`, `j.martin`) ouvre régulièrement des fichiers du partage **par SMB**
(processus `System`, depuis le DC), donc « tous les fichiers lus » n'est pas la réponse.

1. Repérer l'archive (création puis suppression dans `C:\Windows\Temp`) :
   ```
   host.name : "fileserver" and file.extension : "zip"
   ```
   → `C:\Windows\Temp\WinUpdate_KB5048667.zip` : création (`endpoint.events.file`, Defend)
   par `wsmprovhost.exe` (session WinRM), utilisateur `christophe` ; ~1 min plus tard un 5145
   (`network-share-object-access-checked`, accès par `C$`) ; puis la suppression, même processus.
2. Les lectures juste avant la création de l'archive :
   ```
   event.code : "4663" and winlog.event_data.ObjectName : *Partage_Direction* and winlog.event_data.SubjectUserName : "christophe"
   ```
   → même processus (`process.name : wsmprovhost.exe`), dans la ou les
   secondes qui précèdent la création du zip : 6 fichiers distincts (un fichier peut être lu
   plusieurs fois : compter les noms distincts). Les 4663 de la Direction (processus `System`,
   comptes `m.lefebvre`, `l.girard`, `j.martin`) sont du bruit.
3. Compter par extension et ordonner : `csv` (2), `pdf` (1), `xlsx` (3), puis le nom de l'archive.

Variante : Velociraptor ne retrouve plus l'archive (effacée) ; `Windows.Search.FileFinder` sur
`C:\Shares\Partage_Direction\*` liste les 10 fichiers du partage, pas ceux qui ont été pris.

Les 4663 du compte d'Ansible (`localuser`, sommes de contrôle de `win_copy`) tombent pendant le
provisioning, bien avant l'attaque.

Sur le run de l'événement (2026-12-02 UTC) : 4663 de `christophe` / `wsmprovhost.exe` entre
01:45:58.239 et .541 (12 : les 6 fichiers + 6 sur le dossier), création du zip à 01:45:58.566,
5145 via `C$` à 01:47:18, suppression à 01:47:29. Bruit : 4663 de `j.martin` et `l.girard` (8).
L'archive contient 6 fichiers : 2 csv, 1 pdf, 3 xlsx.

Pièges : lectures de la Direction (bruit) ; sonde d'écriture de `nxc --shares` (un `.txt`
aléatoire créé/supprimé dans le partage) ; lectures à l'ouverture du dossier (le dossier
lui-même apparaît dans les 4663) ; fichiers lus plusieurs fois.

Flag : `pyr-ctf{2csv_1pdf_3xlsx_WinUpdate_KB5048667.zip}`

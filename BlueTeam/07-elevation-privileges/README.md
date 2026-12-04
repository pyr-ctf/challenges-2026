# [7/12] Élévation de privilèges

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana / Defend + Velociraptor
- **Prérequis** : [6/12] Premier contact
- **Flag** : `pyr-ctf{GodPotato}` (stable)

## Résolution

Préalable commun (Kibana) : se connecter sur https://elastic.pyr-ctf.fr avec les identifiants de
l'équipe (page https://ctfd.pyr-ctf.fr/team), on arrive sur **Discover** (data view `logs-*`).
**Régler la plage de temps** (sélecteur en haut à droite → *Absolute*) sur
`2026-12-01 23:30` → `2026-12-02 06:30` **UTC** — par défaut Kibana affiche les 15 dernières
minutes et donc aucun log de l'attaque. Kibana affiche l'heure du navigateur (UTC+1 en France) :
pour lire de l'UTC, *Stack Management → Advanced Settings → `dateFormat:tz` = UTC* dans l'espace
de l'équipe, ou retrancher 1 h.

Run de l'événement (range 26) : attaque du 2026-12-01 23:42 au 2026-12-02 01:47 UTC (phases espacées
de 10 à 20 min), puis rançon (phase impact) le 2026-12-02 à 06:12 UTC. Les horodatages et compteurs
ci-dessous viennent de ce run et changent à chaque déploiement.

1. Alertes EDR (Elastic Defend) — Discover, requête KQL :
   ```
   data_stream.dataset : "endpoint.alerts"
   ```
   → 18 alertes ; champ `rule.name` : **`Windows.Hacktool.GodPotato`** (2), `Privilege Escalation
   via SeImpersonatePrivilege` (1), et le reste (webshell IIS, WMI, PowerShell, comsvcs).
   Variante (chemin suggéré par l'énoncé) : sélecteur d'espace en haut à gauche → **Default**
   → *Security → Alerts* (régler la plage de temps ; bandeau « Insufficient privileges » attendu,
   c'est le rappel Kibana des droits d'écriture absents, les alertes s'affichent quand même.
   L'alerte EDR y est promue sous le nom générique **`Malware Detection Alert`** (2, 2026-12-02
   00:37:12 UTC, `file.name : gp.exe`) : ouvrir le détail → `rule.name : Windows.Hacktool.GodPotato`.)
   Lecture seule pour les joueurs ; les règles de détection
   tournent dans l'espace Default ; le module Security est masqué dans l'espace d'équipe (sa page
   Alerts y était vide).
2. Le binaire : `process.name : "gp.exe"` → `C:\Windows\Temp\gp.exe -cmd "whoami"`, parent
   `cmd.exe` (lancé depuis le webshell, utilisateur `DefaultAppPool`), 2026-12-02 00:37:12 UTC ;
   champ **`process.pe.original_file_name` = `GodPotato.exe`** (le fichier a été renommé).

Flag : `pyr-ctf{GodPotato}`

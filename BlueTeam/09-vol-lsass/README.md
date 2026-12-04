# [9/12] Vol de secrets LSASS

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana / Defend
- **Prérequis** : [8/12] La note de rançon
- **Flag** : `pyr-ctf{comsvcs.dll}` (stable)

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

1. Discover, requête KQL :
   ```
   process.command_line : *lsass*
   ```
   ou directement `process.command_line : *comsvcs*` → 6 documents (process, Sysmon, alertes).
2. Ligne de commande (fileserver, 2026-12-02 00:55:30 UTC, parent `w3wp.exe` = le webshell) :
   `cmd.exe /c for /f "tokens=2" %p in ('tasklist ^| findstr /i lsass.exe') do rundll32.exe
   C:\Windows\System32\comsvcs.dll, MiniDump %p C:\Windows\Temp\lsass.dmp full`
3. Alerte associée : `data_stream.dataset : "endpoint.alerts"` → `rule.name` =
   `Credential Access via Known Utilities`.

Flag : `pyr-ctf{comsvcs.dll}`

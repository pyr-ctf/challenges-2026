# [BONUS] Golden Ticket

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana (4662 → 4624)
- **Prérequis** : [11/12] Pivot vers le DC
- **Flag** : `pyr-ctf{0x154e1f7_36366}` (dépend du déploiement : Logon ID et port source du run de l'événement)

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

Le ticket forgé (`golduser`, impacket `ticketer`) n'est jamais utilisé par la simulation : la
question demande de **corréler** le DCSync avec la session qui l'a mené.

1. Le DCSync = accès de réplication de l'annuaire, événement **4662** sur le DC :
   ```
   event.code : "4662" and winlog.event_data.SubjectUserName : "christophe"
   ```
   → `winlog.event_data.Properties` contient *Control Access* avec les GUID
   `1131f6aa-9c07-11d1-f79f-00c04fc2dcd2` (DS-Replication-Get-Changes) et
   `1131f6ad-…` (DS-Replication-Get-Changes-All), à 2026-12-02 01:25:58 UTC. Un compte utilisateur (et non un
   compte machine `SINGLEDC$`) qui réplique = DCSync. Champ **`winlog.event_data.SubjectLogonId`**
   = **`0x154e1f7`** (le 4662 de 01:25:56, AccessMask 0x20, session `0x154428d`, est une autre session : piège).
2. La session : ouverture **4624** avec ce Logon ID :
   ```
   event.code : "4624" and winlog.event_data.TargetLogonId : "0x154e1f7"
   ```
   → type 3 (réseau), NTLM, depuis `source.ip : 10.26.80.10`, **`source.port : 36366`** (et le 4634
   de fermeture 60 ms plus tard).

Flag : `pyr-ctf{0x154e1f7_36366}` (dépend du run ; Logon ID en minuscules, tel qu'affiché)

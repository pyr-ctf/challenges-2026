# [10/12] Compte à hauts privilèges

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana
- **Prérequis** : [9/12] Vol de secrets LSASS
- **Flag** : `pyr-ctf{christophe}` (stable)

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

1. Après le dump LSASS, chercher les comptes utilisés depuis la machine de l'attaquant :
   ```
   event.code : "4624" and source.ip : "10.26.80.10"
   ```
2. Champ `user.name` → top values : `-` (20), **`christophe`** (13), `ANONYMOUS LOGON` (6),
   `iis_user` (2), `DefaultAppPool` (1).
   Le seul nouveau compte nommé est `christophe`, avec des logons Network sur `singledc` (le DC)
   à partir de 2026-12-02 01:06:31 UTC.
3. Confirmer qu'il est administrateur de domaine :
   `event.code : "4728" and winlog.event_data.MemberName : *christophe*` (ajout à *Domain Admins*
   lors du provisioning), ou ses événements `4672` (privilèges spéciaux) sur le DC.
4. La « tâche planifiée » de l'énoncé : `user.name : "christophe" and winlog.logon.type : "Batch"`
   → logons Batch récurrents (~100 dans la plage).

La tâche planifiée tourne « dans le domaine » (ses logons Batch sont sur **singledc**), ce qui
prépare le piège de la Q11.

Flag : `pyr-ctf{christophe}`

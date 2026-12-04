# [BONUS] Compte fantôme

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana (4720/4732)
- **Prérequis** : [10/12] Compte à hauts privilèges
- **Flag** : `pyr-ctf{svc_backup}` (stable)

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

1. Discover, requête KQL — créations de comptes :
   ```
   event.code : "4720"
   ```
   → 13 résultats (plage élargie au 2026-12-01) ; ignorer ceux du provisioning, l'après-midi
   du 2026-12-01 (`krbtgt`, `WDAGUtilityAccount`, `christophe`, `iis_user`, les comptes
   métier `m.lefebvre`, `l.girard`, `j.martin`, `s.bernard`, `t.petit`, `a.moreau`… créés par
   `localuser` / `Administrator`). Dans la plage de l'attaque, un seul :
   **`svc_backup`** créé le 2026-12-02 à 01:25:56 UTC sur singledc par **`christophe`**
   (champs `user.target.name`, `winlog.event_data.SubjectUserName`).
2. Confirmer l'ajout aux admins :
   ```
   event.code : "4728" and group.name : "Domain Admins"
   ```
   → `CN=svc_backup,CN=Users,DC=EISTI,DC=PYR` ajouté à 01:25:56 par `christophe` (même seconde).

Flag : `pyr-ctf{svc_backup}`

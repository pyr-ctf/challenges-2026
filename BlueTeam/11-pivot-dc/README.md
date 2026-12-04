# [11/12] Pivot vers le DC

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Kibana (4624)
- **Prérequis** : [10/12] Compte à hauts privilèges
- **Flag** : `pyr-ctf{2026-12-02_01:06:31}` (dépend du déploiement : valeur du run de l'événement)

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
   event.code : "4624" and user.name : "christophe" and host.name : "singledc"
   ```
   → champ `winlog.logon.type` : `Batch` (la tâche planifiée légitime, quelques-uns par heure,
   le compteur grossit avec le temps) et **`Network`** (13).
2. Filtrer sur le type 3 :
   ```
   event.code : "4624" and user.name : "christophe" and host.name : "singledc" and winlog.logon.type : "Network"
   ```
   → toutes depuis `source.ip : 10.26.80.10`, authentification `NTLM`. **Trier par
   `@timestamp` croissant** (clic sur l'en-tête de colonne) → la première est à **2026-12-02 01:06:31.958 UTC**.
3. Garder la seconde (tronquer les millisecondes), en UTC.

Pièges : les logons Batch ; le tri par défaut de Discover (décroissant → on lit la dernière) ; le
fuseau horaire (02:06 en heure française).

Flag : `pyr-ctf{2026-12-02_01:06:31}` (dépend du run)

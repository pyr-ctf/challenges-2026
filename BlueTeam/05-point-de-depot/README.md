# [5/12] Le point de dépôt

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 100
- **Outil(s)** : Kibana (IIS)
- **Prérequis** : [4/12] Identifiants fuités
- **Flag** : `pyr-ctf{televersement.ashx}` (stable)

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

Sur le run de l'événement : 3 POST en tout (`/sdk` 404 à 23:42:12 UTC, puis le
2026-12-02 `/televersement.ashx` 401 à 00:01:04 et 200 à 00:01:06).

1. Discover, requête KQL :
   ```
   data_stream.dataset : "iis.access" and http.request.method : "POST"
   ```
2. Colonnes à ajouter (icône **+** sur le champ) : `url.path`, `http.response.status_code`,
   `user.name`, `user_agent.original`. POST attendus : `/sdk` (404, Nmap), puis
   **`/televersement.ashx`** en 401 (anonyme) puis en **200 avec `user.name : iis_user`** (curl) :
   c'est la seule page de l'application protégée par authentification.
3. Le webshell déposé apparaît ensuite sous `/uploads/<guid>_webshell.aspx`.

Piège : le nom n'est pas devinable (pas `upload.ashx`) — il faut lire les logs.

Flag : `pyr-ctf{televersement.ashx}`

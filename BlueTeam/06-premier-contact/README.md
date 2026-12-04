# [6/12] Premier contact

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 100
- **Outil(s)** : Kibana (IIS)
- **Prérequis** : [5/12] Le point de dépôt
- **Flag** : `pyr-ctf{2026-12-02_00:01:06}` (dépend du déploiement : valeur du run de l'événement)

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

1. Discover, requête KQL — les écritures sur le serveur web :
   ```
   data_stream.dataset : "iis.access" and http.request.method : "POST"
   ```
   → `/sdk` (404, sonde Nmap), `/televersement.ashx` → 401 (essai anonyme) puis
   **`/televersement.ashx` → 200** (`user.name : iis_user`) à **2026-12-02 00:01:06 UTC**, `curl`, depuis
   `10.26.80.10`. C'est le **200** qui compte.
2. Confirmer que c'est bien le dépôt du webshell :
   ```
   data_stream.dataset : "iis.access" and url.path : *webshell*
   ```
   → `/uploads/<guid>_webshell.aspx?cmd=whoami` appelé à partir de 00:18:26 (18 requêtes, phase suivante).
3. Lire le timestamp du POST en UTC (voir préalable), à la seconde (sans les millisecondes).

Pièges : le fuseau horaire (Kibana affiche 01:01 en heure française) ; ne pas prendre la première
requête du scan (2026-12-01 23:42:12), ni le premier appel au webshell (00:18:26). Le POST refusé en 401
(00:01:04) précède de 2 s : ce n'est pas le dépôt.

Flag : `pyr-ctf{2026-12-02_00:01:06}` (dépend du run)

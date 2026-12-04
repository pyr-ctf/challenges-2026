# [3/12] L'attaquant

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 50
- **Outil(s)** : Kibana (IIS)
- **Prérequis** : [2/12] La cible
- **Flag** : `pyr-ctf{10.26.80.10}` (dépend du déploiement : `10.<range>.80.10`)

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
   data_stream.dataset : "iis.access"
   ```
2. Barre de gauche → champ **`source.address`** → top values : **`10.26.80.10`**
   (90 278 requêtes sur 90 293, la rafale ffuf entre 23:42:17 et 23:42:38 UTC le 2026-12-01).
3. Confirmer la « rafale » : champ `user_agent.original` → `Fuzz Faster U Fool v2.3.0` (ffuf,
   90 243 requêtes), `Mozilla/5.0 (compatible; Nmap Scripting Engine…)`, `curl/8.23.0`.
   Raccourci : `user_agent.original : *Fuzz*`.

Remarque : le seul autre client est `10.26.120.30` (15 requêtes, navigateurs Firefox/Chrome des
utilisateurs du domaine sur l'intranet, bruit de fond) ; l'attaquant ressort à ~100 %.

Flag : `pyr-ctf{10.26.80.10}` (dépend du numéro de range : `10.<N>.80.10`)

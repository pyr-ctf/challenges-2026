# [2/12] La cible

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 50
- **Outil(s)** : Kibana (IIS)
- **Prérequis** : [1/12] Cartographie du domaine
- **Flag** : `pyr-ctf{FILESERVER}` (stable)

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
   → 90 293 requêtes.
2. Barre de gauche → champ **`host.hostname`** (ou `host.name`) → top values : 100 %
   **`FILESERVER`** (`fileserver` en minuscules dans `host.name`, le flag est insensible à la casse).

Pièges : deux autres « hôtes » apparaissent dans `logs-*` — `pyrctf-dc01` / `pyrctf-srv01` (les
mêmes VMs avant leur renommage, 27/10 vers 23:55 UTC, hors plage) et `OUT_OF_SCOPE` (le Fleet
Server dans son conteneur, sans rapport avec le scénario).

Flag : `pyr-ctf{FILESERVER}`

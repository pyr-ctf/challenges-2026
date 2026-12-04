# [1/12] Cartographie du domaine

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 50
- **Outil(s)** : Kibana
- **Prérequis** : aucun
- **Flag** : `pyr-ctf{eisti.pyr}` (stable)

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

1. Discover, plage de temps réglée (voir préalable).
2. Barre de gauche → champ **`host.domain`** → *Visualize* ou clic pour les *top values* :
   une seule valeur, **`eisti.pyr`**.
3. Variante : ouvrir n'importe quel événement Windows (`data_stream.dataset : "system.security"`)
   et lire `user.domain` (`EISTI`) / le FQDN des hôtes (`SINGLEDC.eisti.pyr`).

Pièges : `user.domain` contient aussi `NT AUTHORITY`, `FILESERVER`, `IIS APPPOOL`, `WORKGROUP`…
qui ne sont pas des domaines AD. Le flag attendu est le FQDN du domaine.

Flag : `pyr-ctf{eisti.pyr}`

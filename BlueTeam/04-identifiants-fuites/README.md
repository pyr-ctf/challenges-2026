# [4/12] Identifiants fuités

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 100
- **Outil(s)** : Kibana (IIS + Security 4624)
- **Prérequis** : [3/12] L'attaquant
- **Flag** : `pyr-ctf{iis_user}` (stable)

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

Sur le run de l'événement (ffuf pendant la recon à partir de 23:42 UTC, `curl` le 2026-12-02 à 00:01 UTC) :

1. Les fichiers sensibles trouvés par la recon (deuxième passe ffuf, wordlist `quickhits` +
   `.env*`, `.git/*`, backups…) : la plupart en 404, quelques-uns en 200.
   ```
   data_stream.dataset : "iis.access" and http.response.status_code : 200 and url.path : (*.env* or *.git*)
   ```
   → `/.env`, `/.env.prod`, `/.env.dev`, `/.git/HEAD` trouvés par **ffuf**
   (`user_agent.original : Fuzz Faster U Fool…`), puis redemandés par
   **`curl`**, avec en plus **`/.git/config.txt`** : un fichier que ffuf n'a pas trouvé, que
   l'attaquant connaissait (il a lu `.git/`) et qu'il est seul à avoir récupéré à la main.
   C'est la fuite (le fichier contient `user="iis_user"` + mot de passe), et la requête suivante
   du même client est le POST authentifié.
   > La taille des réponses (`http.response.body.bytes`) est dans les logs :
   > elle aide à écarter les fichiers vides, mais la chronologie suffit.
2. La réutilisation est visible de deux façons :
   - IIS : le POST authentifié porte l'utilisateur —
     ```
     data_stream.dataset : "iis.access" and url.path : "/televersement.ashx"
     ```
     → `POST /televersement.ashx` en **401** (anonyme) puis, la même seconde, en **200** avec
     **`user.name : iis_user`**.
   - Windows : logon réussi de type **8 (NetworkCleartext)** sur `fileserver`, processus
     `w3wp.exe` (authentification Basic d'IIS), le 2026-12-02 à 00:01:04 UTC, le seul de ce type —
     ```
     event.code : "4624" and winlog.event_data.LogonType : "8"
     ```
     → **`iis_user`**.

Pièges : `/.env` et `/.git/HEAD` répondent aussi 200 mais sont vides ou anodins ; `christophe` apparaît aussi dans les 4624 mais bien plus tard (Q10).

Flag : `pyr-ctf{iis_user}`

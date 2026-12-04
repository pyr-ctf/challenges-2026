# [BONUS] L'outil de reconnaissance

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 50
- **Outil(s)** : Kibana (IIS)
- **Prérequis** : [3/12] L'attaquant (bonus facultatif : Premier contact se débloque en même temps, sans dépendre de celui-ci)
- **Flag** : `pyr-ctf{ffuf}` (stable)

## Résolution

Préalable commun (Kibana) : se connecter sur https://elastic.pyr-ctf.fr avec les identifiants de
l'équipe (page https://ctfd.pyr-ctf.fr/team), on arrive sur **Discover** (data view `logs-*`).
**Régler la plage de temps** (sélecteur en haut à droite → *Absolute*) sur
`2026-12-01 23:30` → `2026-12-02 06:30` **UTC** — par défaut Kibana affiche les 15 dernières
minutes et donc aucun log de l'attaque.

1. Discover, requête KQL :
   ```
   data_stream.dataset : "iis.access" and source.address : "10.26.80.10"
   ```
2. Barre de gauche → champ **`user_agent.original`** → top values :
   - **`Fuzz Faster U Fool v2.3.0`** : 90 243 requêtes (≈ 100 %) → c'est **ffuf** ;
   - `curl/8.23.0` : 27 (dépôt et appels du webshell) ;
   - `Mozilla/5.0 (compatible; Nmap Scripting Engine; …)` : 4 (scan de ports/services, pas
     l'énumération du site).
3. « Fuzz Faster U Fool » est le nom long de l'outil, la commande est `ffuf`.

Pièges : prendre Nmap (présent mais marginal) ou curl (utilisé après la reconnaissance).
Le flag est insensible à la casse ; seul `ffuf` est accepté (pas le nom long).

Flag : `pyr-ctf{ffuf}`

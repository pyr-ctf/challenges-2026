# [12/12] Analyse mémoire

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 200
- **Outil(s)** : Volweb (Volatility 3 : pstree, mutantscan, envars, netscan)
- **Prérequis** : [11/12] Pivot vers le DC
- **Flag** : `pyr-ctf{<MUTEX>_<PASS>_<PORT>}` (dépend du déploiement : valeurs tirées au lancement du faux rançongiciel)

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

Scénario : `LockBit.exe` est un `powershell.exe` renommé que
l'attaquant dépose et lance en SYSTEM via la tâche planifiée `SystemMaintenanceHost` (phase
*impact*, `EISTI/simulation/phases/impact.sh`, WinRM de `christophe`, le 2026-12-02 à 06:12:59 UTC). À son
lancement il tire des valeurs aléatoires et ne les laisse **qu'en mémoire** :
1. **mutex** `Global\LB3-<8 hex>` (marqueur anti double infection) ;
2. **mot de passe d'accès** `LB3_PASS=<16 hex>` dans son environnement (le vrai LockBit 3.0 exige
   un `-pass` pour démarrer ; ici passé par l'environnement pour échapper aux logs de ligne de
   commande) ;
3. **socket UDP en écoute** `0.0.0.0:<40000-59999>` (port de coordination entre chiffreurs),
   sans aucun trafic.

Kibana voit le processus, sa ligne de commande (`-EncodedCommand` : une fois décodé, le script dit
quoi chercher, pas les valeurs) et l'alerte Defend « Execution via Renamed Signed Binary Proxy ».
Les trois valeurs ressortent dans Volweb, aucune n'apparaît dans Elastic.

Chemin prévu (Volweb, sur la capture RAM de FILESERVER) :
1. **`windows.pstree` / `pslist`** : processus `LockBit.exe` (parent `svchost.exe`, service
   Schedule), noter son **PID**.
2. **Marqueur** : **`windows.mutantscan`**, chercher `LB3-` → `LB3-<8 hex>` (garder les 8 hex).
3. **Mot de passe** : **`windows.envars`**, filtrer sur le PID → `LB3_PASS`.
4. **Port** : **`windows.netscan`**, filtrer sur le PID (ou `LockBit`) → `UDPv4 0.0.0.0:<port>`.
5. Flag : `pyr-ctf{<8 hex>_<pass>_<port>}`.

Variante : dump de la mémoire de `LockBit.exe` (action *dump maps* de Volweb) puis
`strings`/YARA en local.

Pièges : mutantscan liste ~1 200 mutex et netscan ~150 sockets (filtrer) ; envars de tous les
processus (filtrer sur le PID) ; toutes les valeurs changent à chaque démarrage : la réponse est
celle de la capture.

Préparation de la capture (organisateurs, après la phase impact) : collecte Velociraptor
`Windows.Memory.Acquisition` sur FILESERVER (~7 min, ~9 Go), import du `.raw` dans Volweb et
pré-calcul des plugins (`pstree`, `mutantscan`, `envars`, `netscan` indispensables, plus ceux
utiles à l'exploration : pslist, psscan, cmdline, dlllist, filescan, handles, malfind, sessions,
svcscan). Pendant l'événement, les joueurs ne pouvaient que consulter ces résultats et lancer
quelques actions de dump, pas de nouveaux plugins.

Valeurs de la capture de l'événement (2026-12-02) : `LockBit.exe` PID 5456 (lancé à 06:12:59 UTC, parent PID 1812
= svchost Schedule), mutex `LB3-6CA66AE2`, `LB3_PASS=92fa4ed0aa9cd5a9`, `UDPv4 0.0.0.0:41323`.

Flag : `pyr-ctf{6CA66AE2_92fa4ed0aa9cd5a9_41323}` (dépend du run)

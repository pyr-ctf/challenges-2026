# [8/12] La note de rançon

- **Catégorie** : BlueTeam (investigation, range partagé)
- **Points** : 150
- **Outil(s)** : Velociraptor
- **Prérequis** : [7/12] Élévation de privilèges
- **Flag** : `pyr-ctf{EISTI-7F3A}` (stable : texte de la note posée par `EISTI/ansible/pyrctf2026.yml`)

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

Pourquoi Velociraptor : le **contenu** de la note n'est dans aucun log : Kibana
ne montre que la création du fichier (`endpoint.events.file`), il faut le récupérer sur le disque.

1. Trouver la note dans Kibana (Discover) : lister les fichiers `.txt` créés sur le serveur
   compromis pendant la plage de l'attaque :
   ```
   host.name : "fileserver" and data_stream.dataset : "endpoint.events.file" and event.action : "creation" and file.extension : "txt"
   ```
   (ajouter la colonne `file.path`, éventuellement `process.name` / `user.name`). Sur le run de
   référence : 9 résultats, dont `C:\gctEevUWVw.txt` (+ copies dans `C:\Windows`, `C:\Shares\Commun`,
   `C:\Shares\Partage_Direction` : probablement le test d'écriture sur les partages d'un outil d'énumération SMB), des fichiers de
   l'index Windows Search / `empty.txt` sous `localuser` (bruit système), et
   → `C:\Users\Public\Desktop\LockBit_Restore-My-Files.txt`, créée par `wsmprovhost.exe`
   (session WinRM de `christophe`) le 2026-12-02 à 06:14:18 UTC, phase *impact* de l'attaque
   (`simulation/phases/impact.sh`), ~4 h 30 après l'exfiltration. Ou directement dans
   Velociraptor (glob plus large ci-dessous) : `FileFinder` + `Upload_File` remonte la note
   (251 octets).
2. https://velociraptor.pyr-ctf.fr → barre de recherche → `FILESERVER` → cliquer sur le client ID
   (`C.…`).
3. Icône **Collected artifacts** (fiole) → **+** (*New collection*) → artefact
   **`Windows.Search.FileFinder`** ; paramètres : `SearchFilesGlob` =
   `C:\Users\Public\Desktop\*.txt` (ou `C:\Users\*\Desktop\*`), cocher **`Upload_File`** →
   *Launch*.
4. Onglet **Uploaded files** → télécharger `LockBit_Restore-My-Files.txt` → lire :
   ```
   To recover them, contact us with your company ID: EISTI-7F3A.
   ```

Pièges : la note nomme le groupe (LockBit) : assumé (note réaliste) ; la Q12 demande trois
valeurs laissées seulement en RAM, pas le nom du groupe. Pendant l'événement, les comptes joueurs
ne pouvaient lancer que les artefacts *basic* (dont `Windows.Search.FileFinder`), et les
collectes étaient supprimées au bout de 5 minutes.

Flag : `pyr-ctf{EISTI-7F3A}`

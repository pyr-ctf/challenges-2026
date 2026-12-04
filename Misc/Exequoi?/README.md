# Exequoi ?

Misc, 200 points. Chaque équipe reçoit sa propre image Exegol (`kyrd0x/exegol:pyrctf-2026-<20 hex>`)
via sa propre page d'instructions : l'instance à la demande du challenge. Son flag,
`pyr-ctf{exequoi-<12 hex>}`, est découpé en 6 parties de 2 caractères hex, dans l'ordre :

| Partie | Où | Comment la trouver |
|--------|----|--------------------|
| 1 | workspace | chaque nouveau zsh l'écrit dans `/workspace/flag1.txt` (ligne ajoutée à `/root/.zshrc`) |
| 2 | historique | `nmap -p 80 fbi.org -l F_LAG2=<p2>` dans l'historique du shell (Ctrl+R `nmap`, ou `/opt/.exegol_history`) |
| 3 | identifiants | `exh set creds` (TUI) ou `exegol-history export creds --format CSV` : utilisateur `flag3`, domaine `PYRCTF.lan`, mot de passe = la partie |
| 4 | liste des outils | `exegol-resources`/`/.exegol/installed_tools.csv`, entrée `flag4` : sa description se termine par la partie, encodée en base64 |
| 5 | alias | `alias fl5` / lancer `fl5` (décode la partie depuis le base64) |
| 6 | fond d'écran | fond d'écran du bureau (`--desktop`, ou `/usr/share/backgrounds/exegol/default.png`) : "Flag 6 : <p6>" |

Flag = `pyr-ctf{exequoi-` + p1..p6 concaténées + `}`.

Raccourci connu : les 6 cachettes sont exactement les fichiers de la dernière couche de l'image
(`docker history`, `dive`). Les valeurs ne sont pas dans les métadonnées de cette couche (ni ARG
ni ENV), le joueur doit quand même les lire dans chaque fichier.

## Lancer le challenge

Le challenge est une image Exegol propre à l'équipe : on la construit par-dessus l'image officielle
`nwodtuhs/exegol:free` (hôte amd64 avec [Exegol](https://exegol.com) installé, environ 70 Go de disque).

```sh
echo 'pyr-ctf{exequoi-0123456789ab}' > team/flag.txt
DOCKER_BUILDKIT=1 docker build -t nwodtuhs/exegol:pyrctf-2026 team/
exegol start pyrctf pyrctf-2026 --accept-eula --desktop
```

`--build-arg BASE=<image>` change l'image de base (par exemple une image construite avec
`_local/base/build.sh`, plus légère : c'était celle de l'événement, où chaque équipe tirait sa
propre image depuis Docker Hub).

## Exegol dans une VM (bureau pour la partie 6)

Par défaut, `--desktop` expose le bureau sur `127.0.0.1` de l'hôte Docker : un joueur qui fait
tourner Exegol dans une VM (ou via SSH) ne peut donc pas l'ouvrir depuis son propre navigateur.
Deux solutions :

- **Tunnel SSH**, bureau laissé sur localhost :
  ```sh
  ssh -L 6080:127.0.0.1:6080 user@<vm>
  exegol start pyrctf pyrctf-2026 --accept-eula --desktop --desktop-config http:127.0.0.1:6080
  ```
  puis http://127.0.0.1:6080 sur la machine du joueur.
- **Écoute sur toutes les interfaces** (uniquement pour une VM sur un réseau de confiance) :
  ```sh
  exegol start pyrctf pyrctf-2026 --accept-eula --desktop --desktop-config http:0.0.0.0:6080
  ```
  puis http://<ip-de-la-vm>:6080 (ouvrir le port dans le pare-feu de la VM si besoin).

Le réglage du bureau est figé à la création du conteneur : pour le changer, `exegol remove pyrctf`
puis de nouveau `exegol start` (rien n'est perdu, les parties sont dans l'image). Identifiant et
mot de passe : `exegol info pyrctf`. Sans bureau du tout, la partie 6 reste lisible dans
`/usr/share/backgrounds/exegol/default.png` (la copier hors du conteneur avec `docker cp`).

Piège côté joueur vu pendant le même test : des identifiants Docker Hub périmés dans
`~/.docker/config.json` font échouer le pull public avec `authentication required - incorrect
username or password` ; `docker logout` règle le problème.

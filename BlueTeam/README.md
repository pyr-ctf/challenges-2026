# BlueTeam - investigation sur le lab EISTI

Pendant l'événement, toutes les équipes enquêtaient sur **un même lab Active Directory** (domaine
`eisti.pyr`) déjà attaqué : un attaquant a scanné le serveur web, déposé un webshell, est passé
SYSTEM, a volé des identifiants, pivoté vers le contrôleur de domaine, exfiltré des documents puis
lancé un faux rançongiciel. Les joueurs disposaient d'un SOC : **Kibana** (Elastic + Elastic
Defend + Sysmon), **Velociraptor** (collecte sur les postes) et **Volweb** (Volatility 3 sur une
capture RAM).

Chaque dossier `NN-.../` est une question (énoncé dans `config.yml`, solution dans `README.md`).
Les questions s'enchaînent dans l'ordre ; les `bonus` sont facultatives.

| # | Question | Outil |
|---|---|---|
| 01 | Cartographie du domaine | Kibana |
| 02 | La cible | Kibana |
| 03 | L'attaquant | Kibana |
| 03b | [BONUS] L'outil de reconnaissance | Kibana |
| 04 | Identifiants fuités | Kibana |
| 05 | Le point de dépôt | Kibana |
| 06 | Premier contact | Kibana |
| 07 | Élévation de privilèges | Kibana |
| 08 | La note de rançon | Velociraptor |
| 09 | Vol de secrets LSASS | Kibana |
| 10 | Compte à hauts privilèges | Kibana |
| 11 | Pivot vers le DC | Kibana |
| 12 | Analyse mémoire | Volweb |
| 13 | [BONUS] Compte fantôme | Kibana |
| 14 | [BONUS] Golden ticket | Kibana |
| 15 | [BONUS] Exfiltration | Kibana |

Les write-ups citent les adresses de l'événement (`elastic.pyr-ctf.fr`, `ctfd.pyr-ctf.fr/team`, ...)
et les valeurs du run du 2026-12-01 sur le range n°26 : ces services n'existent plus.

## Flags qui changent à chaque déploiement

Le scénario est rejoué par un script ; certaines réponses dépendent donc du run :

- **03** : l'IP de l'attaquant est `10.<numéro du range>.80.10` ;
- **06, 11** : des horodatages à la seconde ;
- **12** : des valeurs tirées au hasard au lancement du faux rançongiciel (mutex, mot de passe, port) ;
- **14** : le Logon ID et le port source du DCSync.

Les `flag.txt` contiennent les valeurs de l'événement ; sur votre propre lab, les requêtes des
write-ups donnent les vôtres.

## Rejouer le lab chez soi

Le lab tourne sur [Ludus](https://ludus.cloud) (Proxmox). Il faut compter environ **74 Go de RAM**
(SOC Elastic/Velociraptor 32 Go, Volweb 16 Go, DC, serveur web, Kali, routeur) et une demi-journée
de déploiement, plus environ 3 h pour l'attaque simulée.

Prérequis :
- un serveur Ludus (Ludus 2.3.10 pendant l'événement) avec les templates `debian-12-x64-server-template`,
  `ubuntu-22.04-x64-server-template`, `win2022-server-x64-template` et `kali-x64-desktop-template` ;
- une machine de contrôle avec `ludus`, `jq`, `ansible` et `pywinrm`, avec une route vers
  `10.<range>.0.0/16` (le WireGuard de Ludus) ;
- `LUDUS_API_KEY` exporté (l'utilisateur Ludus dont on utilise le range).

Dans `_lab/` :

```sh
cd BlueTeam/_lab
./ludus_requirements.sh            # rôles Ludus tiers (Velociraptor, Volweb, Elastic), versions figées
./install_roles.sh                 # collections Ansible du provisioning (EISTI/ansible/collections)
cp .env.blueteam_admin.example .env.blueteam_admin   # puis mettre vos mots de passe
./deploy.sh                        # range Ludus + snapshot, puis provisioning AD/IIS/bruit de fond/Fleet
```

`./deploy.sh -d` ne fait que le déploiement Ludus, `./deploy.sh -a` que le provisioning
(`START_AT=<playbook.yml> ./deploy.sh -a` pour reprendre après une erreur). Le provisioning installe
aussi une activité utilisateur de fond (navigation sur l'intranet, ouverture de documents,
maintenance) pour que l'attaque ne soit pas seule dans les logs.

Ensuite, l'attaque, depuis la Kali (`EISTI/simulation/`, environ 1 h d'attente puis 2 h d'attaque,
phases espacées de 10 à 20 min) :

```sh
RANGE=<numéro de votre range>
INV=$(mktemp --suffix=.ini)
sed "s/RANGENUMBER/$RANGE/g" EISTI/ad/EISTI/providers/ludus/inventory.yml > "$INV"
cd EISTI/ansible && ansible-playbook -i ../ad/EISTI/data/inventory -i "$INV" simulation.yml
```

Les journaux de l'attaque sont sur la Kali dans `/opt/naust/simulation/logs/`. Pour une attaque
rapide (sans attente), lancer à la main sur la Kali, dans `/opt/naust/simulation/` (copié par le playbook) : `DELAY=30 START_DELAY=0 ./run.sh`.

Une fois l'attaque terminée :
- **Kibana** : `https://10.<range>.100.22:5601`, compte `elastic` ; **Velociraptor** :
  `https://10.<range>.100.22:8889`, compte `admin` (mots de passe de `.env.blueteam_admin`).
- **Question 12** : capturer la RAM de FILESERVER **après** la phase `impact` (Velociraptor,
  artefact `Windows.Memory.Acquisition`), puis l'importer dans Volweb (`http://10.<range>.100.23:3000`)
  ou l'analyser directement avec Volatility 3 (`windows.pstree`, `windows.mutantscan`,
  `windows.envars`, `windows.netscan`).

Pendant l'événement, chaque équipe avait son propre compte et son espace Kibana sur ce lab
partagé ; cette partie (comptes, filtrage des actions Volweb) faisait partie de l'infra de
l'événement et n'est pas fournie. Seul sur son lab, on utilise simplement les comptes admin.

Détails du scénario d'attaque : `_lab/EISTI/simulation/README.md` et `_lab/EISTI/simulation/phases/`.

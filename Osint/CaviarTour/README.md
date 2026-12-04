# Caviar Tour (Osint, dynamique on-demand)

## Lancer le challenge

```sh
docker build --build-arg FLAG="pyr-ctf{wh3r3_1s_mY_P1cTuR3-0123456789ab}" -t caviar-tour .
docker run --rm -p 5000:5000 caviar-tour
```

Puis http://localhost:5000. Le flag donné à la fin n'est le vrai (celui du build) que si les 9 réponses sont justes.

## Le challenge (cahier des charges)

- Les joueurs reçoivent **9 photos**. Chacune contient un **élément caviardé** (un panneau,
  la couleur d'un objet, ...).
- Pour chaque photo, une question avec **4 choix**. Le tout forme un **QCM de 9 questions**.
- Pour répondre, il faut **identifier où chaque photo a été prise**, puis aller sur
  **Google Maps / Street View** retrouver ce qui a été caviardé.
- Toute soumission complète affiche un **flag** : le vrai si les **9 réponses** sont justes,
  sinon un **faux flag de même format** (HMAC des réponses, clé = vrai flag), sans dire quelles
  réponses sont fausses. C'est **CTFd** qui valide, avec son **délai progressif** après une
  mauvaise réponse (voir plus bas).
- L'app (photos + QCM + soumission) est une **simple app Flask**.
- Challenge dynamique = **1 instance par équipe**, donc **1 flag par équipe**.
- Toutes les équipes ont les **9 mêmes photos**, mais dans un **ordre aléatoire différent**
  par équipe. La combinaison gagnante est donc **unique à chaque équipe** (inutile de la
  partager).

## Fonctionnement technique

Une image Docker par équipe avec son flag injecté au build
(`--build-arg FLAG=...` → `/app/flag.txt`).

| Fichier | Rôle |
|---|---|
| `questions.yml` | Les 9 questions : photo, texte, 4 choix, index de la bonne réponse. |
| `images/` | Les 9 photos (nom libre, référencé dans `questions.yml`). |
| `quiz.py` | Calcule l'agencement d'une équipe à partir de son flag. |
| `app.py` + `templates/index.html` | L'app Flask (QCM, soumission, affichage du vrai ou d'un faux flag). |

**Ordre aléatoire par équipe.** Seul `FLAG` est passé au `docker build`, pas l'id d'équipe. Comme le flag est unique par équipe
(`pyr-ctf{<flag.txt>-<12 hex>}`), `quiz.py` s'en sert comme graine
(`sha256("CaviarTour/layout|" + flag)`) pour mélanger **l'ordre des 9 photos et l'ordre
des 4 choix de chaque question**. Résultat : stable pour une équipe (même après redémarrage de
son instance) et différent d'une équipe à l'autre.

**Ce qui ne fuit pas vers les joueurs :** les réponses restent côté serveur ; les photos sont
servies sous `/image/<position>` (jamais leur nom de fichier d'origine) ; les métadonnées
(dont le GPS du téléphone, qui donnerait directement la réponse) ont été retirées des
photos de `images/`.

**Délai après une erreur.** Le questionnaire ne valide rien lui-même (après fix :) ) : c'est CTFd qui refusait
les faux flags, avec un délai progressif par équipe (5 min après la 1re erreur, puis 10, 20, 40...).
4^9 ≈ 262 000 combinaisons : impossible à brute-forcer pendant l'événement. En local, rien ne
limite les essais.

## Solution (write-up)

Pour chaque photo : la localiser (indices visibles, recherche d'image inversée), puis retrouver
l'élément caviardé sur Google Street View. Les réponses :

| Photo | Question | Réponse |
|---|---|---|
| `images/image1.jpg` | Quel est l'objet caviardé ? | **Tracteur** |
| `images/image2.jpg` | Quel est l'objet caviardé ? | **Pylône** |
| `images/image3.jpg` | De quelle marque est la voiture blanche caviardée ? | **Volkswagen** |
| `images/image4.jpg` | De quelle couleur est le banc suspendu caviardé ? | **Rouge** |
| `images/image5.jpg` | De quelle couleur est le couvercle de la poubelle caviardée ? | **Bleu** |
| `images/image6.jpg` | Quel bâtiment est dessiné sur le panneau caviardé ? | **Une église** |
| `images/image7.jpg` | De quelles couleurs est le phare caviardé ? | **Blanc et rouge** |
| `images/image8.jpg` | Qu'est-ce qui est caviardé ? | **Un burger** |
| `images/image9.jpg` | Qu'est-ce qui est caviardé ? | **Une fenêtre** |

### Lieux

**Photo 1** (`images/image1.jpg`, l'objet caviardé : un tracteur) : Elciego (Rioja Alavesa, Pays
basque, Espagne), rue Barrihuelo, devant la bodega Valdelana, avec l'église du village au fond.
Coordonnées : 42.51374, -2.61580 ;
[Street View](https://www.google.com/maps/@?api=1&map_action=pano&pano=Qw4QeapTAJm_BH3qN5Xonw&heading=343&pitch=3).
Indices : l'enseigne « Valdelana », « Bodega-Museo », « Viticultor bodeguero » sur le bâtiment de
droite : une recherche donne la bodega Valdelana, à Elciego. L'autocar « Parra » et les panneaux
de signalisation confirment l'Espagne.

**Photo 2** (`images/image2.jpg`, le pylône) : îles Väder (Väderöarna, Suède), archipel au large
de la côte du Bohuslän, sur l'île de Ramnö.
Coordonnées : 58.57712, 11.06760 ;
[photo sphérique Google Maps](https://www.google.com/maps/@58.5771204,11.0676026,3a,75y,18.05h,93.75t/data=!3m7!1e1!3m5!1sCIHM0ogKEICAgID4qo3Y1AE!2e10!3e11!7i8704!8i4352) (une photo 360° publiée par un utilisateur).
Indices : maisons de bois rouge de Falun, rochers de granite polis par la mer et îlots nus : la côte
ouest de la Suède ; le petit port isolé, sans route, oriente vers une île de l'archipel.

**Photo 3** (`images/image3.jpg`, la voiture blanche) : La Chapelle-Montligeon (Orne, France),
avenue de la Basilique, devant la basilique Notre-Dame de Montligeon.
Coordonnées : 48.48302, 0.65405 ;
[Street View](https://www.google.com/maps/@?api=1&map_action=pano&pano=0RRAggJpXIUGkHYQjw6WoA&heading=46&pitch=4).
Indices : la basilique néogothique à deux flèches, reconnue directement par une recherche d'image
inversée (Google Lens).

**Photo 4** (`images/image4.jpg`, le banc suspendu) : Tartu (Estonie), quartier de Supilinn,
rue Oa (le bâtiment de la photo porte le numéro 43-3), au bord de la rivière Emajõgi.
Coordonnées : 58.39079, 26.71074 ;
[Street View](https://www.google.com/maps/@?api=1&map_action=pano&pano=bLNkI5wu4EjTM9JdoKrDSQ&heading=31&pitch=-3).
Indices : la camionnette « Maaküte » porte l'adresse `maakyte.ee`, un domaine estonien, et le
numéro `43-3` sur la façade aide à retrouver la rue.

**Photo 5** (`images/image5.jpg`, la poubelle) : Aurigny (Alderney, îles Anglo-Normandes), baie de
Crabby, près du port de Braye.
Coordonnées : 49.72043, -2.22126 ;
[photo sphérique Google Maps](https://www.google.com/maps/@49.7204315,-2.2212638,3a,90y,154.7h,92.84t/data=!3m7!1e1!3m5!1sCIHM0ogKEICAgIC489CYyQE!2e10!3e11!7i10000!8i5000) (une photo 360° publiée par un utilisateur).
Indices : le long mur de fortification en pierre sur la crête, côte rocheuse à marée basse et
landes rases : les forts victoriens qui ceinturent Aurigny.

**Photo 6** (`images/image6.jpg`, le panneau à l'église) : Hel (Pologne), à l'extrémité de la
péninsule de Hel, rue Dworcowa, le long de la voie ferrée.
Coordonnées : 54.61764, 18.80318 ;
[Street View](https://www.google.com/maps/@?api=1&map_action=pano&pano=RJx8jcuBEe_c8vELi-qPRA&heading=157&pitch=-3).
Indices : barrière de passage à niveau et bornes de bord de route rouge et blanc (typiques de la
Pologne), pinède sur sol sableux, route qui longe une voie ferrée unique en pleine forêt : la
péninsule de Hel, où route et voie ferrée la parcourent côte à côte.

**Photo 7** (`images/image7.jpg`, le phare) : Marseillan (Hérault, France), sur la rive de l'étang
de Thau, près de la plage du Castellas (le lido entre la mer et l'étang). Le phare caviardé est au
loin, sur la rive.
Coordonnées : 43.33743, 3.53815 ;
[photo sphérique Google Maps](https://www.google.com/maps/@43.3374265,3.5381499,3a,75y,325.64h,85.76t/data=!3m7!1e1!3m5!1sCIHM0ogKEICAgIDq88D3Ww!2e10!3e11!7i5376!8i2688) (une photo 360° publiée par un utilisateur, pas une vue Street View de Google).
Indices : eau calme et peu profonde, piquets de pêche et barque : une lagune méditerranéenne
plutôt que la mer.

**Photo 8** (`images/image8.jpg`, le burger) : Deal (Kent, Angleterre), le restaurant The Lane,
dans le centre-ville, à côté de South Court.
Coordonnées : 51.22291, 1.40306 ;
[fiche Google Maps](https://www.google.com/maps/place/The+Lane/@51.2229125,1.4030605,17z) (la photo vient des photos du lieu, pas de Street View).
Indices : l'enseigne « the LANE », les briques et les pancartes de pub en anglais : une recherche
« The Lane » + café/restaurant au Royaume-Uni, puis comparer les devantures.

**Photo 9** (`images/image9.jpg`, l'enseigne avec Louis de Funès) : Chișinău (Moldavie), le
Retro Cinema Pub, rue Mihai Eminescu, dans le centre-ville.
Coordonnées : 47.02321, 28.83835 ;
[fiche Google Maps](https://www.google.com/maps/place/Retro+Cinema+Pub/@47.0232121,28.838349,17z) (la photo vient des photos du lieu, pas de Street View).
Indices : l'enseigne « Retro-Cinema Gastropub » : une recherche du nom donne le pub de Chișinău, et
ses photos sur Google Maps montrent cette enseigne.

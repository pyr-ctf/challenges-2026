# Fresque (Stegano, 150 pts)

## Lancer le challenge

Rien à lancer : le fichier à analyser est `fresque.png` (flag de démo
`pyr-ctf{lsb_s0us_l4_fr3sQue-0123456789ab}`).

## Player-facing challenge

`fresque.png` : un pixel-art 800x800, en gros pixels de 20x20. Le flag est caché dans les
bits de poids faible (LSB), un bit par canal et par gros pixel.

## Solve

1. Les gros pixels sont un indice : l'image « réelle » fait 40x40. `zsteg fresque.png`
   sur l'image 800x800 ne donne rien de lisible (chaque bit est répété 20 fois par ligne).
2. Réduire l'image à 40x40 sans interpolation, par exemple :
   `python3 -c "from PIL import Image; Image.open('fresque.png').resize((40, 40), Image.NEAREST).save('small.png')"`
3. `zsteg small.png` : le flag sort en `b1,rgb,lsb,xy` (gros pixels en lignes, R puis G
   puis B, MSB d'abord, ASCII, terminé par un octet nul).

`solve.py fresque.png` fait tout d'un coup (stdlib seule, lit le pixel central de chaque bloc).

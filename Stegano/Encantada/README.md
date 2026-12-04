# L'encantada (Stegano, facile)

## Lancer le challenge

Rien à lancer : le fichier à analyser est `encantada.txt` (flag de démo
`pyr-ctf{dins_lo_blanc_de_las_linhas-0123456789ab}`).

## Player-facing challenge

`encantada.txt` : le texte d'une chanson en nadau. Rien ne se voit à l'écran, mais le texte
cache le flag dans ses fins de ligne.

## Solve

1. Ouvrir le fichier dans un éditeur qui montre les caractères invisibles (espaces et
   tabulations en fin de ligne), par exemple `cat -A encantada.txt` ou `vim`
   (`:set list`).
2. Lire la fin de chaque ligne non vide : un espace vaut `0`, une tabulation vaut `1`.
   Concaténer les bits dans l'ordre du fichier, MSB first, par paquets de 8.
3. Le résultat est une chaîne base64 : la décoder donne le flag.

`solve.py encantada.txt` fait tout d'un coup.

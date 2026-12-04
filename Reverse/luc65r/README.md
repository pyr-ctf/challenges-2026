# hcm (Reverse)

**Auteur :** [luc65r](https://github.com/luc65r)

## Lancer le challenge

Le binaire se compile depuis `src/` avec nix, dans un conteneur (hôte x86_64 ; la première
compilation construit toute la chaîne GHC statique et prend du temps) :

```sh
mkdir -p out
docker run --rm -v "$PWD/src":/src:ro -v "$PWD/out":/out nixos/nix:2.28.3 sh -c \
  "cp -r /src /build && cd /build && nix --extra-experimental-features 'nix-command flakes' \
   --option sandbox false build -L path:. && cp -L result/bin/hcm /out/hcm"
./out/hcm test; echo $?        # rien, code 1
```

Pendant l'événement, chaque équipe avait son propre mot de passe, écrit dans le binaire après la
compilation ; celui de `src/` est `hcm-0123456789ab` (flag `pyr-ctf{hcm-0123456789ab}`).

## Le challenge côté joueur

`hcm` : un binaire Linux x86-64 statique (Haskell, Parsec), unique pour chaque équipe.
`./hcm <argument>` affiche `OK` pour le bon argument et sinon quitte silencieusement avec le
code 1. Flag : `pyr-ctf{<argument>}`, soit `pyr-ctf{hcm-<12 hex>}` (argument de 16 caractères),
généré pour chaque équipe par la chaîne des challenges statiques à partir de `flag.txt` (`hcm`).

## Solution

Canal auxiliaire. Le parseur vérifie l'argument caractère par caractère et s'arrête à la première
différence : le travail effectué augmente donc avec la longueur du préfixe correct. Le runtime GHC
le donne : `./hcm <essai> +RTS -s -RTS` affiche "bytes allocated in the heap" sur stderr. On
allonge le préfixe avec le caractère qui alloue le plus, jusqu'à obtenir `OK` : `./solve.py ./hcm`
(quelques secondes). Compter les instructions exécutées (qemu, perf, valgrind) marche aussi bien.

Autre solution : reverser le binaire. Le mot de passe est stocké XORé dans un emplacement de
48 octets (un octet de longueur + le mot de passe, clé `0xA5 + 0x3B*i`, voir `src/app/Main.hs`).

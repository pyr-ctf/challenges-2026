# isard-ui

La bibliothèque de composants UI d'**Isard Labs** — des boutons, des champs et quelques
utilitaires, le tout « made in Pyrénées ». Publiée sur notre registre npm interne sous
`@isard/ui`.

## Développement

```sh
./scripts/bootstrap-toolchain.sh
.toolchain/bin/isard-build src dist
```

## Publication

La publication de `@isard/ui` est gérée par notre composant CI/CD partagé
[`isard/ci-components`](../../isard/ci-components) (`release-npm`), déclenché par un
pipeline programmé sur `main`. Plus besoin de script de release maison.

## Contribuer

Les contributions externes sont les bienvenues — forkez, proposez une merge request. Voir
[CONTRIBUTING.md](CONTRIBUTING.md).

# Isard CI Components

Composants CI/CD réutilisables d'Isard Labs, publiés sur le catalogue de notre GitLab.
Factorisent la chaîne de build/release partagée entre nos projets.

## `release-npm`

Publie un paquet sur le registre npm interne (`npm.isard.local`) depuis le dossier de build,
en s'authentifiant avec la variable protégée `NPM_TOKEN` du projet consommateur. Conçu pour
tourner dans le **pipeline de release programmé** du consommateur (branche par défaut).

### Utilisation

```yaml
include:
  - component: $CI_SERVER_FQDN/isard/ci-components/release-npm@~latest
    inputs:
      dist: dist
```

> On pointe sur `@~latest` pour que tous nos projets profitent automatiquement de la
> dernière version du composant sans avoir à bumper une version à la main. 🙂

Entrées :

| Entrée | Défaut | Description |
|---|---|---|
| `dist` | `dist` | Dossier de sortie du build à publier. |
| `registry` | `npm.isard.local` | Hôte du registre npm interne. |

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Les merge requests depuis un fork sont les
bienvenues et sont intégrées automatiquement une fois la CI au vert.

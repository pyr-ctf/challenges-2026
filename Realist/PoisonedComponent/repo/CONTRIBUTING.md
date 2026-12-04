# Contribuer à isard-ui

1. **Forkez** ce dépôt dans votre espace personnel.
2. Créez une branche, faites vos modifications.
3. Ouvrez une **merge request** vers `isard/isard-ui:main`.

## CI des contributions

GitLab exécute par défaut le pipeline d'une MR issue d'un fork *dans le fork*, où il n'y a
pas de runner. Pour que vos contributions soient tout de même testées, notre bot
**isard-bot** relance automatiquement le pipeline de chaque MR de fork **dans le projet
principal**, sur nos runners. Il commente la MR avec le lien du pipeline.

La publication de `@isard/ui` passe par le composant partagé `isard/ci-components` : si votre
contribution touche à la chaîne de release, c'est là-bas que ça se joue.

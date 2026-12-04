# Contribuer à isard-ui

1. **Forkez** ce dépôt dans votre espace personnel.
2. Créez une branche, faites vos modifications.
3. Ouvrez une **merge request** vers `isard/isard-ui:main`.

## CI des contributions

GitLab exécute par défaut le pipeline d'une MR issue d'un fork *dans le fork*, où il n'y a
pas de runner. Pour que vos contributions soient tout de même testées, notre bot
**isard-bot** relance automatiquement le pipeline de chaque MR de fork **dans le projet
principal**, sur nos runners (et avec notre cache de toolchain, pour que ça aille vite). Il
commente la MR avec le lien du pipeline.

Merci de garder les changements de toolchain (`toolchain.lock`) dans des MR séparées.

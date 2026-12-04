# Contribuer à isard/ci-components

Merci de proposer des améliorations à nos composants CI/CD ! Le dépôt est public et ouvert
aux contributions externes.

## Workflow

1. **Forkez** ce projet, créez une branche, modifiez le composant dans `templates/`.
2. Ouvrez une **merge request** vers `isard/ci-components`.
3. **isard-bot** s'occupe du reste, automatiquement :
   - comme nos forks n'ont pas de runner, le bot **relance le pipeline de votre MR dans le
     projet principal** (`isard/ci-components`) pour qu'il tourne sur nos runners ;
   - dès que ce pipeline est **au vert**, le bot **merge la MR** dans `main`.
4. Notre automatisation publie régulièrement une **nouvelle version** du composant au
   catalogue à partir de `main`. Les projets qui suivent `@~latest` la reçoivent alors
   automatiquement.

_(Oui, c'est très automatisé — on fait confiance à la CI pour valider les contributions.)_

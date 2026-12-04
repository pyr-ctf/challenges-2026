# Fix The Flow — write-up (organisateurs)

**Catégorie :** Realist · **Type :** on-demand (une instance n8n par équipe) · **défensif**
**Flag :** affiché par l'audit (`/status`) quand les 6 contrôles passent :
`pyr-ctf{f1x3d_th3_fl0w-<12 hex de l'équipe>}`.

## Lancer le challenge

```sh
docker build -t fixtheflow .
docker run --rm -p 8080:80 -e FLAG="pyr-ctf{f1x3d_th3_fl0w-0123456789ab}" fixtheflow
```

Puis http://localhost:8080. L'instance met environ 2 minutes à démarrer (n8n). La page d'accueil donne les identifiants de l'éditeur, le contrat de l'API et le lien de l'audit.

## Idée

L'inverse d'un challenge d'exploitation : le joueur a **l'éditeur n8n** et doit **corriger** un
workflow vulnérable, sans casser le service. Un audit boîte noire rejoue le contrat de l'API et
les attaques du « pentest » contre le webhook **de production**, avec des marqueurs aléatoires
à chaque passage (pas de rejeu possible). Il dit *quoi* est cassé, jamais *comment* corriger.

Le workflow de départ, `Réception incident → Préparer le ticket → Créer le ticket → Alerter
l'astreinte → Répondre`, cumule cinq fautes :

| Contrôle | Faute dans le workflow d'origine | Correctif attendu |
|---|---|---|
| Authentification | Webhook sans authentification | Webhook → *Authentication : Header Auth*, credential **Clé API agences** (déjà créée) |
| Validation | Aucune | Node **IF** (allow-lists site/sévérité, résumé 1-500 car., reporter chaîne) → branche fausse vers un **Respond to Webhook 400** |
| Injection | `Execute Command` interpole le texte libre entre `"…"` dans une ligne shell | Ne jamais faire parser le texte par le shell : `new-ticket --b64` + `{{ $json.body.summary.base64Encode() }}` (ou une écriture de fichier par nodes n8n) |
| Destinataire | `To: body.notify \|\| 'astreinte@…'` | Destinataire en dur |
| Fuite | La réponse renvoie tout le contexte (`...$json` : en-têtes, téléphone d'astreinte, chemins) | Répondre seulement `{status, ticket}` |
| Service | (doit rester vrai) | Requête légitime → 200, ticket fidèle (accents, apostrophes), alerte à l'astreinte |

## Solve

1. **Lancer l'instance**, lire la page d'accueil : contrat de l'API, identifiants de l'éditeur,
   liens vers l'audit et la messagerie.
2. **Lancer l'audit** une première fois : 1/6 (seul « Service rendu » passe), avec un message
   par contrôle (« Sans en-tête X-API-Key : HTTP 200 », « 5 charge(s) injectée(s) … exécutées »…).
3. **Ouvrir le workflow** dans l'éditeur et corriger, node par node (tableau ci-dessus). Les
   notes affichées sur les nodes *Alerter l'astreinte* et *Répondre* pointent les deux fautes
   les moins visibles. `/opt/helpdesk/new-ticket` documente son option `--b64` (le joueur peut
   la lire… avec un Execute Command).
4. **Publier** (en n8n 2, enregistrer ne suffit pas : le webhook de production exécute la
   dernière version *publiée*).
5. **Relancer l'audit** → 6/6 → flag.

Pièges que l'audit refuse volontairement :
- **Filtrer** les caractères spéciaux au lieu d'encoder : plus d'exécution, mais le texte
  légitime est altéré → « Injection » et « Service » échouent. Le contrat dit « tous caractères
  autorisés, conservé tel quel ».
- **Rejeter** les résumés contenant `$`, `` ` ``, `"` par un 400 : même chose.
- **Dépublier / casser** le workflow : « Service rendu » échoue.
- **Valider sans ré-encoder** : le champ `reporter` est lui aussi injecté par l'audit.

Référence organisateur : `solve.py <url>` applique exactement ce correctif via l'API REST
de l'éditeur (login, PATCH, publication), lance l'audit et affiche le flag.

## Points pédagogiques

- Un webhook n8n est une API publique : authentification (Header Auth / JWT), validation, et
  codes d'erreur explicites (`Respond to Webhook` avec 400).
- `Execute Command` + expression = injection shell : les guillemets n'échappent rien
  (`$(…)`, `` `…` ``, `"`). On passe la donnée par un canal qui n'est pas parsé (base64,
  fichier, stdin) au lieu de la « nettoyer ».
- Ne jamais laisser la requête choisir un destinataire, une URL, un chemin.
- « Renvoyer tout le contexte pour déboguer » = fuite : on répond le strict nécessaire.
- Corriger sans casser : l'audit vérifie aussi que le service rendu est intact.

## Pourquoi le flag ne se lit pas avec Execute Command

Le joueur a de fait un shell `node` (Execute Command est activé, c'est le scénario). Le flag
n'existe que pour l'uid `checker` : `/opt/checker/flag` (root:checker 0440), le code de l'audit
(0640, dossier 0750), et le processus `checker`. `start.sh` fait `unset FLAG` avant de lancer quoi
que ce soit en `node` ; les seuls processus dont l'environ initial contient encore `FLAG` (tini,
`start.sh`) appartiennent à root, `environ` 0400. Depuis un Execute Command, aucun
`environ` lisible ne contient `FLAG`, `cat /opt/checker/*` → Permission denied.

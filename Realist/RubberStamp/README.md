# Rubber Stamp - write-up (organisateurs)

**Catégorie :** Realist · **Type :** on-demand (une instance n8n par équipe)
**Flag :** le « code d'ouverture du coffre » envoyé quand la demande #1041 est approuvée, soit
`pyr-ctf{rubb3r_st4mp_1d0r-<12 hex de l'équipe>}`.

## Lancer le challenge

```sh
docker build -t rubberstamp .
docker run --rm -p 8080:80 -e FLAG="pyr-ctf{rubb3r_st4mp_1d0r-0123456789ab}" rubberstamp
```

Puis http://localhost:8080. L'instance met environ 2 minutes à démarrer (n8n).

## Idée

Un process métier **human-in-the-loop** automatisé dans n8n : formulaire de demande d'accès →
e-mail au référent avec un **lien de validation en un clic** (lien « à capacité » : l'URL vaut
autorisation, pas de login) → notification automatique du demandeur. Trois erreurs de
conception classiques, enchaînées :

1. **Fuite du lien à capacité** : le récapitulatif envoyé au demandeur contient une « copie pour
   information » du mail du référent, lien de validation compris.
2. **Jeton prévisible (IDOR)** : `t = md5(id)`, et les id sont séquentiels. On forge le lien de
   n'importe quelle demande.
3. **Paramètre de confiance côté client** : le destinataire de la notification (`notify_to`)
   est un champ caché du formulaire de validation, et le workflow lui fait confiance au lieu
   de relire l'adresse du demandeur dans ses données.

Le joueur n'a **jamais accès à l'éditeur n8n** (le Caddy interne ne route que le portail,
`/form/*`, `/webhook/*` et `/mail/`) : tout se déduit du comportement de l'appli.

## Solve

1. **Lancer l'instance**, ouvrir le portail. Deux liens : « Faire une demande » (formulaire n8n)
   et « Ma messagerie » (Mailpit, la boîte du prestataire : tout mail vers une adresse
   *externe* y arrive ; les adresses `@transpyr.local` sont « internes » et n'y arrivent jamais).
2. **Faire une demande** (n'importe quelle ressource sauf le coffre, refusé d'office aux non-DSI),
   avec une adresse externe quelconque. Réponse : « Demande #1043 enregistrée ».
3. **Lire le récapitulatif** dans Ma messagerie. Il contient le lien de suivi et, « pour
   information », la copie du mail du référent avec son lien :
   `/webhook/acces/decision?id=1043&t=b9141aff1412dc76340b3822d9ea6c72`.
   On peut auto-valider sa propre demande (on reçoit « approuvée ») : la faille est confirmée,
   mais ça ne donne rien.
4. **Comprendre le jeton** : 32 hex = MD5 ? `md5("1043") = b9141aff…` → **`t = md5(id)`**.
   (Deux demandes successives, 1043 et 1044, confirment des id séquentiels.)
5. **Énumérer** les demandes précédentes avec `/webhook/acces/suivi?id=<n>&t=md5(<n>)` pour
   n = 1037…1042. La **#1041** : Romain Bousquet (DSI), *Coffre-fort des secrets (DSI)*,
   **en attente**.
6. **Ouvrir la page de validation de #1041** (lien forgé) et approuver. La page répond
   « Notification remise en interne à r.bousquet@transpyr.local » : le code est parti chez le
   demandeur, pas chez nous.
7. **Rediriger la notification** : le formulaire de validation contient un champ caché
   `notify_to` pré-rempli avec l'adresse du demandeur. Le modifier (devtools, ou rejouer le POST)
   pour mettre son adresse externe. Sur une demande déjà traitée, la page propose « Renvoyer la
   notification au demandeur » (`decision=resend`) : rien n'est perdu si on a approuvé avant de
   comprendre l'étape 7.
   ```sh
   curl -d 'id=1041&t=d736bb10d83a904aefc1d6ce93dc54b8&decision=resend&notify_to=moi@presta.fr' \
     https://<instance>/webhook/acces/decision
   ```
8. **Ma messagerie** : « Demande d'accès #1041 approuvée - Code d'ouverture du coffre :
   `pyr-ctf{…}` ».

Référence organisateur scriptée : `solve.sh <url>`.

## Points pédagogiques

- Un lien « magique » (validation, reset, invitation) est un **secret** : il ne doit jamais
  être copié à un tiers, et doit être **imprévisible** (aléa cryptographique, pas un hash d'une
  donnée connue) et à usage unique.
- Hasher un identifiant n'est pas signer : il aurait fallu un HMAC avec une clé secrète, ou un
  jeton aléatoire stocké côté serveur.
- Les champs cachés sont contrôlés par le client : le workflow doit relire le destinataire dans
  ses propres données (`r.email`), jamais dans le body.
- Correctifs dans n8n : jeton `crypto.randomBytes` stocké avec la demande, comparaison
  constante, page de validation derrière l'authentification n8n (Form Trigger « n8n user
  auth »), destinataire jamais pris de la requête.

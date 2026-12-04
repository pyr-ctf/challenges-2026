// Webhook GET /webhook/acces/suivi?id=&t= -> request status page.
const q = $input.first().json.query ?? {};
const r = S.requests[String(q.id ?? '')];
if (!r || !checkToken(r.id, q.t)) {
  return page('Lien invalide', `<h1>Lien de suivi invalide</h1>
<p>Ce lien de suivi est invalide ou a expiré. Utilisez le lien reçu par e-mail.</p>`, 403);
}
return page(`Suivi #${r.id}`, `<h1>Suivi de la demande #${r.id}</h1>${requestTable(r)}
<p><a href="/">Retour au portail</a></p>`);

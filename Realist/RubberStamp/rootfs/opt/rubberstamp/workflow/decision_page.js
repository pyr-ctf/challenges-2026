// Webhook GET /webhook/acces/decision?id=&t= -> the manager's approve/refuse page.
const q = $input.first().json.query ?? {};
const r = S.requests[String(q.id ?? '')];
if (!r || !checkToken(r.id, q.t)) {
  return page('Lien invalide', `<h1>Lien de validation invalide</h1>
<p>Ce lien est invalide ou a expiré.</p>`, 403);
}
const done = r.status !== 'pending';
return page(`Validation #${r.id}`, `<h1>Validation de la demande #${r.id}</h1>
${requestTable(r)}
<form method="POST" action="/webhook/acces/decision" style="margin-top:20px">
  <input type="hidden" name="id" value="${r.id}">
  <input type="hidden" name="t" value="${esc(q.t)}">
  <input type="hidden" name="notify_to" value="${esc(r.email)}">
  ${done
    ? `<p>Cette demande a déjà été traitée.</p><button class="approve" name="decision" value="resend">Renvoyer la notification au demandeur</button>`
    : `<button class="approve" name="decision" value="approve">Approuver</button>
       <button class="refuse" name="decision" value="refuse">Refuser</button>`}
</form>
<p><small>Validation en un clic : le demandeur est notifié automatiquement par e-mail.</small></p>`);

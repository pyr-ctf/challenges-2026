// Webhook POST /webhook/acces/decision (form: id, t, decision, notify_to) -> apply + notify.
const b = $input.first().json.body ?? {};
const r = S.requests[String(b.id ?? '')];
if (!r || !checkToken(r.id, b.t)) {
  return page('Lien invalide', `<h1>Lien de validation invalide</h1>
<p>Ce lien est invalide ou a expiré.</p>`, 403);
}

let note = '';
if (r.status === 'pending') {
  if (b.decision === 'approve') {
    r.status = 'approved';
  } else if (b.decision === 'refuse') {
    r.status = 'refused';
  } else {
    return page('Décision inconnue', '<h1>Décision inconnue</h1>', 400);
  }
  r.decided = `par ${MANAGER} le ${now()}`;
} else {
  note = '<p>Cette demande avait déjà été traitée : la notification a été renvoyée.</p>';
}

// Who to notify: the form posts the requester's address (pre-filled hidden field).
const to = String(b.notify_to || r.email).trim();

let content;
if (r.status === 'approved' && r.resource === VAULT && DSI_MEMBERS.includes(r.email.toLowerCase())) {
  content = `<p>Bonjour ${esc(r.name)},</p><p>Votre accès au <b>${VAULT}</b> est accordé.</p>
<p>Code d'ouverture du coffre (personnel, ne pas diffuser) :</p>
<p style="font-size:1.2em"><code>${esc(S.vaultCode)}</code></p><p>- La DSI Transpyr</p>`;
} else if (r.status === 'approved') {
  content = `<p>Bonjour ${esc(r.name)},</p><p>Votre demande <b>#${r.id}</b> (${esc(r.resource)}) a été
<b>approuvée</b>. Vos identifiants vous seront communiqués par votre référent.</p><p>- La DSI Transpyr</p>`;
} else {
  content = `<p>Bonjour ${esc(r.name)},</p><p>Votre demande <b>#${r.id}</b> (${esc(r.resource)}) a été
<b>refusée</b>.</p><p>- La DSI Transpyr</p>`;
}

const external = await sendMail(to,
  `[Transpyr DSI] Demande d'accès #${r.id} ${r.status === 'approved' ? 'approuvée' : 'refusée'}`, content);

return page(`Décision #${r.id}`, `<h1>Demande #${r.id} : ${STATUS_LABEL[r.status].toLowerCase()}</h1>
${note}
<p>${external
    ? `Notification envoyée à <b>${esc(to)}</b>.`
    : `Notification remise en interne à <b>${esc(to)}</b> (messagerie Transpyr).`}</p>
${requestTable(r)}`);

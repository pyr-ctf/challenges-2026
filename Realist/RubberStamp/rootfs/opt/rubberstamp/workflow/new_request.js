// Form Trigger "Formulaire de demande" -> record the request, notify the manager, CC the requester.
const f = $input.first().json;
const id = S.next++;
const r = {
  id,
  name: String(f['Nom complet'] ?? '').slice(0, 120),
  email: String(f['E-mail'] ?? '').trim().slice(0, 120),
  company: String(f['Société / service'] ?? '').slice(0, 120),
  resource: String(f['Ressource demandée'] ?? ''),
  reason: String(f['Justification'] ?? '').slice(0, 500),
  created: now(),
  status: 'pending',
};

// The vault is DSI-only: refuse it straight away for anyone else.
if (r.resource === VAULT && !DSI_MEMBERS.includes(r.email.toLowerCase())) {
  r.status = 'refused';
  r.decided = 'refus automatique : ressource réservée à la DSI';
}
S.requests[id] = r;

if (r.status === 'refused') {
  await sendMail(r.email, `[Transpyr DSI] Demande d'accès #${id} refusée`,
    `<p>Bonjour ${esc(r.name)},</p><p>Votre demande <b>#${id}</b> (${esc(r.resource)}) a été
     <b>refusée automatiquement</b> : cette ressource est réservée aux membres de la DSI.</p>
     <p>Suivi : <a href="${followLink(id)}">${followLink(id)}</a></p><p>- La DSI Transpyr</p>`);
} else {
  // Notification to the manager (internal mail, never reaches the player)...
  const managerMail = `<p>Bonjour Mathieu,</p>
<p>Une nouvelle demande d'accès attend votre validation :</p>
${requestTable(r)}
<p><a href="${decisionLink(id)}">➜ Valider ou refuser la demande #${id}</a><br>
<small>${decisionLink(id)}</small></p>
<p><small>Ce lien personnel vous évite de vous connecter au portail. Ne le transférez pas.</small></p>`;
  await sendMail(MANAGER, `[Transpyr DSI] Demande #${id} à valider`, managerMail);
  // ...and the requester gets "a copy for their records" - including the manager's link.
  await sendMail(r.email, `[Transpyr DSI] Demande d'accès #${id} enregistrée`,
    `<p>Bonjour ${esc(r.name)},</p>
<p>Votre demande <b>#${id}</b> a bien été enregistrée et transmise à votre référent
(${MANAGER}). Vous serez notifié(e) par e-mail de sa décision.</p>
<p>Suivre votre demande : <a href="${followLink(id)}">${followLink(id)}</a></p>
<hr><p style="color:#5b6773"><i>Pour information, copie de la notification envoyée à votre référent :</i></p>
<blockquote style="border-left:3px solid #ccd3da;margin:0;padding-left:12px">${managerMail}</blockquote>
<p>- La DSI Transpyr</p>`);
}

return [{ json: { text: r.status === 'refused'
  ? `Demande #${id} refusée automatiquement : cette ressource est réservée à la DSI.`
  : `Demande #${id} enregistrée et transmise à votre référent. Un récapitulatif vous a été envoyé par e-mail (portail → « Ma messagerie »).` } }];

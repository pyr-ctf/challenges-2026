// Shared prelude, prepended by seed.js to every Code node of the "Portail accès DSI" workflow.
// All state lives in the workflow's global static data (seeded by seed.js with the requests
// #1037-#1042 and this team's flag as the vault opening code).
const crypto = require('crypto');
const S = $getWorkflowStaticData('global');
const H = this.helpers;

const INTERNAL_DOMAIN = '@transpyr.local';
const MANAGER = 'm.lafon@transpyr.local';
const DSI_MEMBERS = ['r.bousquet@transpyr.local', 'j.etchart@transpyr.local'];
const VAULT = 'Coffre-fort des secrets (DSI)';
const MAILPIT = 'http://127.0.0.1:8025/mail/api/v1/send';

// "Signed" links: a capability token so the manager doesn't have to log in.
const token = (id) => crypto.createHash('md5').update(String(id)).digest('hex');
const checkToken = (id, t) => typeof t === 'string' && t.length > 0 && t === token(id);

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const isInternal = (e) => String(e ?? '').trim().toLowerCase().endsWith(INTERNAL_DOMAIN);
const now = () => new Date().toLocaleString('fr-FR', { timeZone: 'Europe/Paris' });
const followLink = (id) => `/webhook/acces/suivi?id=${id}&t=${token(id)}`;
const decisionLink = (id) => `/webhook/acces/decision?id=${id}&t=${token(id)}`;

const STATUS_LABEL = { pending: 'En attente de validation', approved: 'Approuvée', refused: 'Refusée' };

function page(title, body, status = 200) {
  return [{ json: { status, html: `<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)} · Transpyr DSI</title>
<style>
 body{font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:#f3f5f7;color:#1d2733;margin:0}
 header{background:#0f4c5c;color:#fff;padding:14px 24px;font-weight:600}
 header small{font-weight:400;opacity:.8;margin-left:8px}
 header a{color:inherit;text-decoration:none}
 main{max-width:720px;margin:32px auto;background:#fff;border-radius:8px;padding:24px 28px;box-shadow:0 1px 3px #0002}
 h1{font-size:1.3rem;margin-top:0} table{border-collapse:collapse;width:100%} td{padding:6px 8px;border-bottom:1px solid #e5e8eb}
 td:first-child{color:#5b6773;width:35%} .ok{color:#17803d} .ko{color:#b3261e} .wait{color:#a15c00}
 button{font-size:1rem;padding:8px 18px;border-radius:6px;border:0;cursor:pointer;margin-right:8px}
 .approve{background:#17803d;color:#fff} .refuse{background:#b3261e;color:#fff}
 footer{text-align:center;color:#8a949e;font-size:.8rem;margin:24px} a{color:#0f4c5c}
</style></head><body>
<header><a href="/">Transpyr</a> <small>Portail des demandes d'accès - DSI</small></header>
<main>${body}</main>
<footer>Transpyr Logistique - DSI · automatisé avec n8n</footer>
</body></html>` } }];
}

function requestTable(r) {
  const cls = r.status === 'approved' ? 'ok' : r.status === 'refused' ? 'ko' : 'wait';
  return `<table>
<tr><td>Demande</td><td>#${r.id}</td></tr>
<tr><td>Demandeur</td><td>${esc(r.name)} &lt;${esc(r.email)}&gt;</td></tr>
<tr><td>Société / service</td><td>${esc(r.company)}</td></tr>
<tr><td>Ressource</td><td>${esc(r.resource)}</td></tr>
<tr><td>Justification</td><td>${esc(r.reason)}</td></tr>
<tr><td>Déposée le</td><td>${esc(r.created)}</td></tr>
<tr><td>Statut</td><td class="${cls}">${STATUS_LABEL[r.status]}${r.decided ? ' (' + esc(r.decided) + ')' : ''}</td></tr>
</table>`;
}

// Internal recipients are delivered on Transpyr's own (unreachable) mail system; only external
// addresses go out, i.e. land in the player's Mailpit. Returns true if sent externally.
async function sendMail(to, subject, html) {
  to = String(to ?? '').trim();
  if (!to || isInternal(to)) return false;
  await H.httpRequest({
    method: 'POST', url: MAILPIT, json: true,
    body: {
      From: { Email: 'no-reply@transpyr.local', Name: 'Transpyr DSI (n8n)' },
      To: [{ Email: to }],
      Subject: subject,
      HTML: `<div style="font-family:system-ui,sans-serif">${html}</div>`,
    },
  });
  return true;
}

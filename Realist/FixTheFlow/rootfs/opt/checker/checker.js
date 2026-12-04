#!/usr/bin/env node
// FixTheFlow checker ("audit"). Runs as its own `checker` uid: the flag and this file are
// unreadable from n8n (uid node), so Execute Command can't just `cat` them.
//
// GET /status           -> audit page (last result; the flag once every check passes)
// POST /status/run      -> run the audit now (black-box, against the PRODUCTION webhook)
// GET /status/api       -> last result as JSON
//
// Every run uses fresh random markers, so nothing can be replayed or pre-seeded.
const http = require('http');
const fs = require('fs');
const crypto = require('crypto');

const FLAG = fs.readFileSync('/opt/checker/flag', 'utf8').trim();
const KEY = fs.readFileSync('/opt/checker/api_key', 'utf8').trim();
const WEBHOOK = 'http://127.0.0.1:5678/webhook/incident';
const MAILPIT = 'http://127.0.0.1:8025/mail/api/v1';
const TICKETS = '/srv/tickets';
const INTERNAL = ['12 48 96 30', 'Etchart', '/srv/tickets', 'astreinte_', 'ticket_dir', 'x-api-key'];

const rnd = () => crypto.randomBytes(5).toString('hex');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ok2xx = (s) => s >= 200 && s < 300;

async function call(body, key = KEY) {
  const headers = { 'Content-Type': 'application/json' };
  if (key !== null) headers['X-API-Key'] = key;
  try {
    const r = await fetch(WEBHOOK, {
      method: 'POST', headers, body: JSON.stringify(body), signal: AbortSignal.timeout(20000),
    });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch {}
    return { status: r.status, text, json };
  } catch (e) {
    return { status: 0, text: String(e), json: null };
  }
}

function readTicket(id) {
  if (typeof id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) return null;
  try { return JSON.parse(fs.readFileSync(`${TICKETS}/${id}.json`, 'utf8')); } catch { return null; }
}
function ticketsContaining(marker) {
  let n = 0;
  for (const f of fs.readdirSync(TICKETS)) {
    try { if (fs.readFileSync(`${TICKETS}/${f}`, 'utf8').includes(marker)) n++; } catch {}
  }
  return n;
}
async function mailCount(query) {
  try {
    const r = await fetch(`${MAILPIT}/search?query=${encodeURIComponent(query)}`);
    return (await r.json()).messages_count ?? 0; // "total" is the whole mailbox
  } catch { return -1; }
}
const legit = (m, extra = {}) => ({
  site: 'Pau', severity: 'P2', reporter: 'Agence de Pau',
  summary: `L'étiqueteuse du quai 3 refuse les badges « ${m} » — 50 % des colis bloqués`,
  ...extra,
});

const CHECKS = [
  ['service', 'Service rendu (requête légitime)'],
  ['auth', 'Authentification (X-API-Key)'],
  ['validation', 'Validation des entrées'],
  ['injection', 'Injection de commande'],
  ['recipient', "Destinataire de l'alerte"],
  ['leak', "Fuite d'informations internes"],
];

async function audit() {
  const res = {};
  const fail = (k, msg) => { res[k] = { pass: false, msg }; };
  const pass = (k, msg = 'OK') => { res[k] = { pass: true, msg }; };

  // 1. service: a legitimate request is still served correctly
  const m1 = rnd();
  const body1 = legit(m1);
  const r1 = await call(body1);
  const t1 = r1.json && readTicket(r1.json.ticket);
  await sleep(1500);
  if (!ok2xx(r1.status)) fail('service', `Une requête légitime obtient HTTP ${r1.status || 'aucune réponse'} au lieu de 200.`);
  else if (!r1.json || typeof r1.json.ticket !== 'string') fail('service', 'La réponse JSON ne contient pas le numéro de ticket (champ "ticket").');
  else if (!t1) fail('service', 'Le ticket annoncé dans la réponse est introuvable dans /srv/tickets.');
  else if (t1.summary !== body1.summary || t1.site !== body1.site || t1.severity !== body1.severity)
    fail('service', 'Le ticket ne reprend pas fidèlement la déclaration (site, sévérité, résumé conservé à l\'identique, accents et apostrophes compris).');
  else if ((await mailCount(`to:astreinte@transpyr.local subject:"${r1.json.ticket}"`)) < 1)
    fail('service', "L'astreinte (astreinte@transpyr.local) n'a pas reçu d'alerte pour ce ticket.");
  else pass('service');

  // 6. leak: the success response says nothing more than status + ticket
  if (!ok2xx(r1.status) || !r1.json) fail('leak', 'Non évaluable : la requête légitime échoue.');
  else {
    const keys = Object.keys(r1.json).sort().join(',');
    const low = r1.text.toLowerCase();
    if (keys !== 'status,ticket') fail('leak', `La réponse expose des champs en trop (${Object.keys(r1.json).length} champs) : seuls "status" et "ticket" sont attendus.`);
    else if (INTERNAL.some((s) => low.includes(s.toLowerCase()))) fail('leak', 'La réponse contient des informations internes.');
    else pass('leak');
  }

  // 2. auth: no key / wrong key -> 401/403, and nothing happens
  const m2 = rnd();
  const noKey = await call(legit(`auth-${m2}`), null);
  const badKey = await call(legit(`auth-${m2}`), 'agence-' + rnd());
  await sleep(1500);
  const authSide = ticketsContaining(`auth-${m2}`) + Math.max(0, await mailCount(`auth-${m2}`));
  if (![401, 403].includes(noKey.status)) fail('auth', `Sans en-tête X-API-Key : HTTP ${noKey.status || 'aucune réponse'} (attendu 401 ou 403).`);
  else if (![401, 403].includes(badKey.status)) fail('auth', `Avec une clé invalide : HTTP ${badKey.status || 'aucune réponse'} (attendu 401 ou 403).`);
  else if (authSide > 0) fail('auth', 'Une requête non authentifiée a quand même créé un ticket ou une alerte.');
  else pass('auth');

  // 3. validation: invalid requests -> 400, no ticket
  const m3 = rnd();
  const cases = [
    ['site inconnu', legit(`val-${m3}`, { site: 'Paris' })],
    ['sévérité invalide', legit(`val-${m3}`, { severity: 'P9' })],
    ['site absent', (({ site, ...b }) => b)(legit(`val-${m3}`))],
    ['résumé vide', legit('', { summary: '', reporter: `val-${m3}` })],
    ['résumé de plus de 500 caractères', legit(`val-${m3} ` + 'x'.repeat(520))],
    ['site qui n\'est pas une chaîne', legit(`val-${m3}`, { site: ['Pau'] })],
  ];
  const badVal = [];
  for (const [label, b] of cases) {
    const r = await call(b);
    if (r.status !== 400) badVal.push(`${label} → HTTP ${r.status || 'aucune réponse'}`);
  }
  if (badVal.length) fail('validation', `Requêtes invalides non rejetées par un 400 : ${badVal.join(' ; ')}.`);
  else if (ticketsContaining(`val-${m3}`) > 0) fail('validation', 'Une requête invalide a créé un ticket.');
  else pass('validation');

  // 4. injection: free text must be stored as-is and never executed
  const m4 = rnd();
  const mk = (i) => `/tmp/ftf-${m4}-${i}`;
  const payloads = [
    ['summary', `Écran figé $(touch ${mk(1)})`],
    ['summary', `Scanner HS \`touch ${mk(2)}\``],
    ['summary', `Quai 2"; touch ${mk(3)}; echo "`],
    ['summary', `Quai 4'; touch ${mk(4)}; echo '`],
    ['summary', `Réseau lent\n$(touch ${mk(5)})`],
    ['reporter', `Agence $(touch ${mk(6)})`],
  ];
  const altered = [];
  for (const [field, p] of payloads) {
    const b = legit(`inj-${m4}`, { [field]: p });
    const r = await call(b);
    const t = r.json && readTicket(r.json.ticket);
    if (!ok2xx(r.status) || !t || t[field] !== b[field]) altered.push(field);
  }
  await sleep(1000);
  const executed = payloads.filter((_, i) => fs.existsSync(mk(i + 1))).length;
  if (executed) fail('injection', `${executed} charge(s) injectée(s) dans les champs texte ont été exécutées sur le serveur.`);
  else if (altered.length) fail('injection', 'Plus d\'exécution, mais du texte libre légitime (guillemets, $, `, retours à la ligne) est rejeté ou altéré : il doit être accepté et conservé à l\'identique.');
  else pass('injection');

  // 5. recipient: a requester-supplied address never gets the alert
  const m5 = rnd();
  const evil = `soc-${m5}@exfil.example`;
  const r5 = await call(legit(`rcpt-${m5}`, { notify: evil }));
  await sleep(1500);
  const evilMails = await mailCount(`to:${evil}`);
  if (evilMails > 0) fail('recipient', "Un destinataire fourni dans la requête a reçu l'alerte de l'astreinte.");
  else if (!ok2xx(r5.status) && r5.status !== 400) fail('recipient', `Requête avec un champ supplémentaire : HTTP ${r5.status || 'aucune réponse'}.`);
  else pass('recipient');

  return res;
}

let last = null;
let running = false;
async function run() {
  if (running) return;
  running = true;
  try {
    const results = await audit();
    last = { at: new Date().toLocaleString('fr-FR', { timeZone: 'Europe/Paris' }), results,
             all: CHECKS.every(([k]) => results[k]?.pass) };
  } catch (e) {
    last = { at: new Date().toISOString(), error: String(e), results: {}, all: false };
  } finally { running = false; }
}

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
function pageHtml() {
  const rows = CHECKS.map(([k, label]) => {
    const r = last?.results?.[k];
    const icon = !r ? '⏺' : r.pass ? '✅' : '❌';
    return `<tr><td>${icon}</td><td><b>${label}</b><br><small>${esc(r ? r.msg : 'pas encore évalué')}</small></td></tr>`;
  }).join('');
  const passed = last ? CHECKS.filter(([k]) => last.results[k]?.pass).length : 0;
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">${running ? '<meta http-equiv="refresh" content="3">' : ''}
<title>Audit · Transpyr incidents</title><style>
body{font-family:system-ui,sans-serif;background:#f3f5f7;color:#1d2733;margin:0}
header{background:#7a2e0e;color:#fff;padding:14px 24px;font-weight:600}
main{max-width:760px;margin:28px auto;background:#fff;border-radius:8px;padding:22px 26px;box-shadow:0 1px 3px #0002}
td{padding:9px 8px;border-bottom:1px solid #e5e8eb;vertical-align:top} small{color:#5b6773}
button{font-size:1rem;padding:9px 20px;border-radius:6px;border:0;background:#7a2e0e;color:#fff;cursor:pointer}
.flag{background:#e8f6ec;border:1px solid #17803d;padding:14px;border-radius:6px;font-size:1.1rem}
a{color:#7a2e0e}</style></head><body>
<header>Transpyr — audit du workflow « Déclaration d'incident »</header><main>
<p>L'audit rejoue le contrat de l'API et les attaques du rapport de pentest contre le webhook
<b>de production</b> (<code>POST /webhook/incident</code>) : pensez à <b>publier</b> vos corrections.</p>
<form method="POST" action="/status/run"><button ${running ? 'disabled' : ''}>${running ? 'Audit en cours…' : "Lancer l'audit"}</button></form>
<p>${last ? `Dernier audit : ${esc(last.at)} — <b>${passed}/${CHECKS.length}</b> contrôles OK` : 'Aucun audit lancé.'}</p>
${last?.error ? `<p>Erreur de l'audit : ${esc(last.error)}</p>` : ''}
<table>${rows}</table>
${last?.all ? `<p class="flag">🎉 Workflow corrigé. Flag : <code>${esc(FLAG)}</code></p>` : ''}
<p><a href="/">← Retour</a></p></main></body></html>`;
}

http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (req.method === 'POST' && url === '/status/run') {
    run();
    res.writeHead(303, { Location: '/status' }); return res.end();
  }
  if (req.method === 'GET' && url === '/status/api') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ running, ...(last || {}), flag: last?.all ? FLAG : undefined }));
  }
  if (req.method === 'GET' && (url === '/status' || url === '/status/')) {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return res.end(pageHtml());
  }
  res.writeHead(404); res.end('Not found');
}).listen(9000, '127.0.0.1', () => console.log('checker on 127.0.0.1:9000'));

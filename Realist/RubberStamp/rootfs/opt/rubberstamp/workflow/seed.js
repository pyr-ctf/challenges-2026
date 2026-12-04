#!/usr/bin/env node
// Builds the "Portail accès DSI" workflow JSON from the Code node sources next to this file,
// with this team's flag (argv[2]) seeded into the workflow's static data, and writes it to
// argv[3] for `n8n import:workflow`. Runs once, on first boot (start.sh).
const fs = require('fs');
const path = require('path');

const [, , flag, out] = process.argv;
if (!flag || !out) {
  console.error('usage: seed.js <flag> <out.json>');
  process.exit(2);
}
const dir = __dirname;
const common = fs.readFileSync(path.join(dir, 'common.js'), 'utf8');
const code = (f) => common + '\n// ---- ' + f + '\n' + fs.readFileSync(path.join(dir, f), 'utf8');

// Fixed ids: same workflow/webhook ids on every instance (nothing secret about them).
const WF_ID = 'TrpAccesDSI00001';
const respond = 'Répondre (HTML)';

const webhook = (name, method, p, webhookId, y) => ({
  id: webhookId, name, type: 'n8n-nodes-base.webhook', typeVersion: 2, position: [0, y], webhookId,
  parameters: { httpMethod: method, path: p, responseMode: 'responseNode', options: {} },
});
const codeNode = (name, file, y) => ({
  id: 'code-' + file.replace('.js', ''), name, type: 'n8n-nodes-base.code', typeVersion: 2,
  position: [260, y], parameters: { mode: 'runOnceForAllItems', jsCode: code(file) },
});

const nodes = [
  {
    id: '7d0f1c2e-0b1a-4c55-9a40-6f2b1e0c0001', name: 'Formulaire de demande',
    type: 'n8n-nodes-base.formTrigger', typeVersion: 2.1, position: [0, 0],
    webhookId: '7d0f1c2e-0b1a-4c55-9a40-6f2b1e0c0001',
    parameters: {
      path: 'demande-acces',
      formTitle: "Demande d'accès - Transpyr DSI",
      formDescription: "Prestataires et salariés : demandez ici l'ouverture d'un accès. " +
        'Votre référent DSI valide la demande, vous êtes notifié par e-mail.',
      responseMode: 'responseNode',
      formFields: {
        values: [
          { fieldLabel: 'Nom complet', requiredField: true, placeholder: 'Prénom Nom' },
          { fieldLabel: 'E-mail', fieldType: 'email', requiredField: true, placeholder: 'vous@exemple.fr' },
          { fieldLabel: 'Société / service', placeholder: 'ex. Prestataire Acme' },
          {
            fieldLabel: 'Ressource demandée', fieldType: 'dropdown', requiredField: true,
            fieldOptions: { values: [
              { option: 'VPN prestataires' }, { option: 'Wiki interne' },
              { option: 'GitLab Transpyr' }, { option: 'Coffre-fort des secrets (DSI)' },
            ] },
          },
          { fieldLabel: 'Justification', fieldType: 'textarea' },
        ],
      },
      options: { appendAttribution: false, buttonLabel: 'Envoyer la demande' },
    },
  },
  codeNode('Enregistrer la demande', 'new_request.js', 0),
  webhook('Suivi', 'GET', 'acces/suivi', '7d0f1c2e-0b1a-4c55-9a40-6f2b1e0c0002', 200),
  codeNode('Lire la demande', 'follow.js', 200),
  webhook('Page de validation', 'GET', 'acces/decision', '7d0f1c2e-0b1a-4c55-9a40-6f2b1e0c0003', 400),
  codeNode('Afficher la validation', 'decision_page.js', 400),
  webhook('Décision', 'POST', 'acces/decision', '7d0f1c2e-0b1a-4c55-9a40-6f2b1e0c0004', 600),
  codeNode('Appliquer la décision', 'decision_submit.js', 600),
  {
    // The form page expects JSON back: {formSubmittedText} is shown in place of the form.
    id: 'respond-form', name: 'Répondre (formulaire)', type: 'n8n-nodes-base.respondToWebhook',
    typeVersion: 1.1, position: [520, 0],
    parameters: { respondWith: 'json', responseBody: '={{ JSON.stringify({ formSubmittedText: $json.text }) }}', options: {} },
  },
  {
    id: 'respond-html', name: respond, type: 'n8n-nodes-base.respondToWebhook', typeVersion: 1.1,
    position: [520, 300],
    parameters: {
      respondWith: 'text', responseBody: '={{ $json.html }}',
      options: {
        responseCode: '={{ $json.status }}',
        responseHeaders: { entries: [{ name: 'Content-Type', value: 'text/html; charset=utf-8' }] },
      },
    },
  },
];

const link = (to) => ({ main: [[{ node: to, type: 'main', index: 0 }]] });
const connections = {
  'Formulaire de demande': link('Enregistrer la demande'),
  'Suivi': link('Lire la demande'),
  'Page de validation': link('Afficher la validation'),
  'Décision': link('Appliquer la décision'),
  'Enregistrer la demande': link('Répondre (formulaire)'),
  'Lire la demande': link(respond),
  'Afficher la validation': link(respond),
  'Appliquer la décision': link(respond),
};

// Pre-existing requests. #1041 is the target: a DSI member's pending vault request.
const seed = [
  [1037, 'Inès Garcia', 'i.garcia@transpyr.local', 'Exploitation Tarbes', 'VPN prestataires',
    'Astreinte week-end', '03/11/2026 08:41:12', 'approved', 'par m.lafon@transpyr.local le 03/11/2026 09:02:40'],
  [1038, 'Lucas Martin', 'lucas.martin@sudtrans.fr', 'Prestataire SudTrans', 'GitLab Transpyr',
    'Intégration API transporteurs', '06/11/2026 14:17:55', 'refused', 'par m.lafon@transpyr.local le 06/11/2026 16:30:03'],
  [1039, 'Chloé Bernard', 'c.bernard@transpyr.local', 'Commercial Pau', 'Wiki interne',
    'Nouvelle arrivée', '12/11/2026 10:05:31', 'approved', 'par m.lafon@transpyr.local le 12/11/2026 10:12:09'],
  [1040, 'Paul Lacoste', 'p.lacoste@pyrenet-conseil.fr', 'Prestataire Pyrenet', 'VPN prestataires',
    'Audit réseau entrepôt Lannemezan', '18/11/2026 17:48:20', 'pending'],
  [1041, 'Romain Bousquet', 'r.bousquet@transpyr.local', 'DSI', 'Coffre-fort des secrets (DSI)',
    'Renouvellement des certificats du portail transporteurs', '20/11/2026 09:13:44', 'pending'],
  [1042, 'Emma Roux', 'e.roux@transpyr.local', 'RH', 'Wiki interne',
    'Mise à jour des fiches de poste', '20/11/2026 11:26:02', 'approved', 'par m.lafon@transpyr.local le 20/11/2026 11:40:51'],
];
const requests = {};
for (const [id, name, email, company, resource, reason, created, status, decided] of seed) {
  requests[id] = { id, name, email, company, resource, reason, created, status, ...(decided && { decided }) };
}

const workflow = [{
  id: WF_ID,
  name: 'Portail accès DSI',
  active: false,
  nodes,
  connections,
  settings: { executionOrder: 'v1', saveDataSuccessExecution: 'none' },
  staticData: { global: { next: 1043, vaultCode: flag, requests } },
  pinData: {},
}];
fs.writeFileSync(out, JSON.stringify(workflow, null, 2));
console.log(`workflow ${WF_ID} written to ${out}`);

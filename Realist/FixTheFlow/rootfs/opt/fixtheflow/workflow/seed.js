#!/usr/bin/env node
// Writes the deliberately vulnerable "Déclaration d'incident" workflow and the "Clé API agences"
// Header Auth credential (value = argv[2], the per-instance API key the checker also knows) as
// JSON files for `n8n import:workflow` / `n8n import:credentials`. Runs once, on first boot.
//
// The flag is NOT here: n8n (and therefore anything the player runs in it, Execute Command
// included) never sees it. Only the checker holds it.
const fs = require('fs');

const [, , apiKey, wfOut, credOut] = process.argv;
if (!apiKey || !wfOut || !credOut) {
  console.error('usage: seed.js <api-key> <workflow.json> <credentials.json>');
  process.exit(2);
}

const WF_ID = 'TrpIncidents0001';
const CRED_ID = 'TrpCleAgences001';
const P = "$('Préparer le ticket').item.json";

const nodes = [
  {
    id: 'b5f3a1d0-6c1e-4f7a-8d2b-000000000001', name: 'Réception incident',
    type: 'n8n-nodes-base.webhook', typeVersion: 2, position: [0, 0],
    webhookId: 'b5f3a1d0-6c1e-4f7a-8d2b-000000000001',
    parameters: { httpMethod: 'POST', path: 'incident', responseMode: 'responseNode', options: {} },
  },
  {
    id: 'set-ticket', name: 'Préparer le ticket', type: 'n8n-nodes-base.set', typeVersion: 3.4,
    position: [240, 0],
    parameters: {
      includeOtherFields: true,
      assignments: { assignments: [
        { id: 'a1', name: 'ticket', type: 'string', value: '=INC-{{ $execution.id }}' },
        { id: 'a2', name: 'astreinte_nom', type: 'string', value: 'Julien Etchart' },
        { id: 'a3', name: 'astreinte_tel', type: 'string', value: '+33 6 12 48 96 30' },
        { id: 'a4', name: 'ticket_dir', type: 'string', value: '/srv/tickets' },
      ] },
      options: {},
    },
  },
  {
    id: 'exec-ticket', name: 'Créer le ticket', type: 'n8n-nodes-base.executeCommand', typeVersion: 1,
    position: [480, 0],
    parameters: {
      command: '=/opt/helpdesk/new-ticket "{{ $json.ticket }}" "{{ $json.body.site }}" ' +
        '"{{ $json.body.severity }}" "{{ $json.body.summary }}" "{{ $json.body.reporter }}"',
    },
  },
  {
    id: 'http-astreinte', name: "Alerter l'astreinte", type: 'n8n-nodes-base.httpRequest',
    typeVersion: 4.2, position: [720, 0],
    notes: "Mail à l'astreinte. Une agence peut indiquer un autre destinataire (champ notify).",
    notesInFlow: true,
    parameters: {
      method: 'POST',
      url: 'http://127.0.0.1:8025/mail/api/v1/send',
      sendBody: true,
      specifyBody: 'json',
      jsonBody: `={{ JSON.stringify({
  From: { Email: 'incidents@transpyr.local', Name: 'Incidents agences (n8n)' },
  To: [{ Email: ${P}.body.notify || 'astreinte@transpyr.local' }],
  Subject: '[' + ${P}.body.severity + '] ' + ${P}.ticket + ' — ' + ${P}.body.site,
  Text: 'Nouvel incident ' + ${P}.ticket + '\\n\\nSite : ' + ${P}.body.site +
        '\\nSévérité : ' + ${P}.body.severity + '\\nDéclarant : ' + ${P}.body.reporter +
        '\\n\\n' + ${P}.body.summary +
        '\\n\\nAstreinte : ' + ${P}.astreinte_nom + ' (' + ${P}.astreinte_tel + ')'
}) }}`,
      options: {},
    },
  },
  {
    id: 'respond', name: 'Répondre', type: 'n8n-nodes-base.respondToWebhook', typeVersion: 1.1,
    position: [960, 0],
    notes: "Renvoie tout le contexte du ticket : pratique pour déboguer l'appli des agences.",
    notesInFlow: true,
    parameters: {
      respondWith: 'json',
      responseBody: `={{ JSON.stringify({ status: 'ok', ...${P} }) }}`,
      options: {},
    },
  },
];

const link = (to) => ({ main: [[{ node: to, type: 'main', index: 0 }]] });
const workflow = [{
  id: WF_ID,
  name: "Déclaration d'incident (agences)",
  active: false,
  nodes,
  connections: {
    'Réception incident': link('Préparer le ticket'),
    'Préparer le ticket': link('Créer le ticket'),
    'Créer le ticket': link("Alerter l'astreinte"),
    "Alerter l'astreinte": link('Répondre'),
  },
  settings: { executionOrder: 'v1' },
  staticData: null,
  pinData: {},
}];

const credentials = [{
  id: CRED_ID,
  name: 'Clé API agences',
  type: 'httpHeaderAuth',
  data: { name: 'X-API-Key', value: apiKey },
}];

fs.writeFileSync(wfOut, JSON.stringify(workflow, null, 2));
fs.writeFileSync(credOut, JSON.stringify(credentials, null, 2));
console.log(`workflow ${WF_ID} + credential ${CRED_ID} written`);

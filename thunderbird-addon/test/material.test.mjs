// node --test thunderbird-addon/test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as m from '../lib/material.js';
import { loadMaterial } from '../lib/erpnext.js';

const KNOWLEDGE = `# Wissensdatei

## 1. Tonfall und Form
Duzen ist die Regel.

## 2. Fakten und Standardangaben
Abholung in der Schongauer Str. 7.

## 3. Standardantworten je Anliegen

### 3.1 Anfrage Balkonkraftwerk
Aufbau: Dank, Fotos erbitten, Preise nennen.

### 3.2 Terminabsprache
Termin bestätigen, Handynummer nennen.

## 4. Was das Team üblicherweise zurückfragt
Fotos vom Balkon.

## 5. Unklar
Prüfliste.
`;

test('addresses', () => {
  assert.equal(m.addressOf('Anna Meier <Anna@Example.org>'), 'anna@example.org');
  assert.equal(m.nameOf('"Meier, Anna" <anna@example.org>'), 'Meier, Anna');
  assert.equal(m.nameOf('anna@example.org'), '');
  assert.equal(m.domainOf('x@mail.bremer-solidarstrom.de'), 'bremer-solidarstrom.de');
  assert.ok(m.isTeam('mia.muster@bremer-solidarstrom.de'));
  assert.ok(m.isExternal('anna@example.org'));
  assert.ok(!m.isExternal('noreply@shop.example.org'));
  assert.equal(m.nameFromAddress('mia.muster@bremer-solidarstrom.de'), 'Mia Muster');
  assert.equal(m.effectiveSender('moin@bremer-solidarstrom.de', 'Anna Meier <anna@example.org>'), 'Anna Meier <anna@example.org>');
  assert.equal(m.effectiveSender('anna@example.org', ''), 'anna@example.org');
  assert.equal(m.effectiveSender('anna@example.org', 'noreply@example.org'), 'anna@example.org');
});

test('quotes and signatures', () => {
  assert.equal(m.stripQuotes('Hi,\npasst.\nAm 18.08.25 um 11:42 schrieb\nAnna:\n> alt'), 'Hi,\npasst.');
  assert.equal(m.stripQuotes('Moin\nVon: X <x@y.de>\nGesendet: Montag\nAn: z'), 'Moin');
  assert.equal(m.stripQuotes('Von: Max\nE-Mail: max@example.org'), 'Von: Max\nE-Mail: max@example.org');
  assert.equal(m.stripSignature('Hi\n-- \nMia Muster\nBremer SolidarStrom'), 'Hi');
  assert.equal(m.stripSignature('Hi\nSonnige Grüße\nM. Eng. Mia Muster\nBremer SolidarStrom\nTel', ['Mia Muster']), 'Hi\nSonnige Grüße');
  assert.equal(m.htmlToText('<style>x{}</style><p>Hallo,<br>Zeile &amp; 2</p><div>drei</div>'), 'Hallo,\nZeile & 2\ndrei');
  assert.equal(m.ownText({ content: '<p>Hallo<br>LG Mia</p><p>Mia Muster<br>Bremer SolidarStrom</p>',
    sender: 'mia.muster@bremer-solidarstrom.de', sender_full_name: '' }), 'Hallo\nLG Mia');
});

test('knowledge sections and matching', () => {
  const k = new m.Knowledge(KNOWLEDGE);
  assert.ok(k.stable.includes('## 1. Tonfall') && k.stable.includes('## 4. Was') && !k.stable.includes('Prüfliste'));
  assert.deepEqual(k.answers.map(a => a[0]), ['3.1 Anfrage Balkonkraftwerk', '3.2 Terminabsprache']);
  assert.equal(k.matchingAnswers('Anfrage Balkonkraftwerk Preise')[0][0], '3.1 Anfrage Balkonkraftwerk');
  assert.deepEqual(k.matchingAnswers('xyz'), []);
});

test('similar examples prefer the author', () => {
  const corpus = [
    { question: 'Was kostet ein Balkonkraftwerk mit zwei Modulen?', answer: 'A', author: 'x@bremer-solidarstrom.de' },
    { question: 'Was kostet ein Balkonkraftwerk mit zwei Modulen?', answer: 'B', author: 'mia@bremer-solidarstrom.de' },
    { question: 'Rechnung für die Solaranlage', answer: 'C', author: 'mia@bremer-solidarstrom.de' },
  ];
  assert.deepEqual(m.similarExamples(corpus, 'Balkonkraftwerk kostet Module', 'mia@bremer-solidarstrom.de', 2).map(e => e.answer), ['B', 'A']);
});

test('prompt and request', () => {
  const mail = { name: 'displayed', sender: 'Anna Meier <anna@example.org>', sender_full_name: 'Anna Meier',
    subject: 'Balkonkraftwerk', communication_date: '2026-03-01 10:00:00', content: 'Was kostet ein Balkonkraftwerk?' };
  const earlier = { name: 'c0', sender: 'mia.muster@bremer-solidarstrom.de', sender_full_name: 'Mia Muster',
    subject: 'Re: Hallo', communication_date: '2026-02-01 10:00:00', content: '<p>Frühere Mail</p>' };
  const req = m.claudeRequest('m', new m.Knowledge(KNOWLEDGE), mail, [earlier], [{ date: '2026-01-01', question: 'Balkonkraftwerk Preis', answer: 'A', author_name: 'Mia Muster' }], 'mia.muster@bremer-solidarstrom.de', 'Mia');
  assert.equal(req.model, 'm');
  assert.equal(req.max_tokens, m.MAX_TOKENS);
  assert.equal(req.system[0].text, m.SYSTEM);
  assert.deepEqual(req.system[1].cache_control, { type: 'ephemeral', ttl: '1h' });
  const prompt = req.messages[0].content;
  assert.ok(prompt.includes('### 3.1 Anfrage Balkonkraftwerk'));
  assert.ok(prompt.includes('Antwort von Mia:\nA'));
  assert.ok(prompt.includes('# Bisheriger Verlauf mit anna@example.org') && prompt.includes('Team (Mia Muster) am 2026-02-01'));
  assert.ok(prompt.includes('Von: Anna Meier <anna@example.org>') && prompt.endsWith('Schreibe die Antwort als Mia.'));
});

test('attachments go in front of the prompt', () => {
  const mail = { name: 'displayed', sender: 'anna@example.org', sender_full_name: '', subject: 'Dach',
    communication_date: '2026-03-01 10:00:00', content: 'Fotos anbei.' };
  const k = new m.Knowledge(KNOWLEDGE);
  assert.equal(typeof m.claudeRequest('m', k, mail, [], [], 'x@bremer-solidarstrom.de', 'Mia').messages[0].content, 'string');
  const img = { type: 'image', source: { type: 'base64', media_type: 'image/jpeg', data: 'AAAA' } };
  const req = m.claudeRequest('m', k, mail, [], [], 'x@bremer-solidarstrom.de', 'Mia',
    { names: ['dach.jpg', 'logo.png', 'plan.pdf'], blocks: [img] });
  const content = req.messages[0].content;
  assert.equal(content.length, 2);
  assert.deepEqual(content[0], img);
  assert.ok(content[1].text.includes('Anhänge: dach.jpg, logo.png, plan.pdf (1 davon liegt dieser Anfrage bei)'));
  assert.equal(m.attachmentText({ names: [], blocks: [] }), '');
});

test('draft html', () => {
  assert.equal(m.draftHtml('Hallo Anna,\n\nja & nein.\n- a\n\nLG\nMia'), '<p>Hallo Anna,</p><p>ja &amp; nein.<br>- a</p><p>LG<br>Mia</p>');
  assert.equal(m.hintHtml('a < b'), '<p class="antwortentwurf-hinweis" style="color:#b00000;border:1px solid #b00000;padding:.4em">a &lt; b</p>');
  assert.equal(m.draftBlock('<p>x</p>'), '<div id="antwortentwurf"><p>x</p></div>');
  assert.equal(m.draftText('<p>Hallo Anna,</p><p>ja &amp; nein.<br>- a</p><p>LG<br>Mia</p>'), 'Hallo Anna,\n\nja & nein.\n- a\n\nLG\nMia');
});

test('square brackets stand out', () => {
  const text = 'Hallo Anna,\n\nder Termin ist [bitte prüfen: Dienstag 14 Uhr], Preis [bitte prüfen].';
  const mark = s => `<span style="${m.MARK_STYLE}">${s}</span>`;
  assert.equal(m.draftHtml(text), `<p>Hallo Anna,</p><p>der Termin ist ${mark('[bitte prüfen: Dienstag 14 Uhr]')}, Preis ${mark('[bitte prüfen]')}.</p>`);
  assert.ok(m.MARK_STYLE.includes('font-weight:bold') && m.MARK_STYLE.includes('font-size:130%'));
  assert.equal(m.bracketCount(text), 2);
  assert.equal(m.bracketHint(text), '2 Stellen in [eckigen Klammern] sind vor dem Senden zu klären (gelb markiert).');
  assert.equal(m.bracketHint('a [x] b'), 'Eine Stelle in [eckigen Klammern] ist vor dem Senden zu klären (gelb markiert).');
  assert.equal(m.bracketHint('nichts offen'), '');
  assert.equal(m.draftHtml('a [x]', false), '<p>a [x]</p>');
  assert.equal(m.draftHtml('a [] b [zwei\nZeilen]'), '<p>a [] b [zwei<br>Zeilen]</p>');
});

const MAIL = { name: 'displayed', sender: 'Anna Meier <anna@example.org>', sender_full_name: 'Anna Meier',
  subject: 'Balkonkraftwerk', communication_date: '2026-03-01 10:00:00', content: 'Wann könnt ihr kommen?' };

test('instruction for this reply', () => {
  const k = new m.Knowledge(KNOWLEDGE);
  const req = m.claudeRequest('m', k, MAIL, [], [], 'mia.muster@bremer-solidarstrom.de', 'Mia', null,
    { instruction: ' Termin am Dienstag um 14 Uhr vorschlagen ' });
  const prompt = req.messages[0].content;
  assert.ok(prompt.endsWith('# Vorgaben von Mia für diese Antwort\n\nTermin am Dienstag um 14 Uhr vorschlagen\n\nSchreibe die Antwort als Mia.'));
  assert.equal(req.messages.length, 1);
  assert.equal(req.system.length, 2);
  const plain = m.claudeRequest('m', k, MAIL, [], [], 'mia.muster@bremer-solidarstrom.de', 'Mia').messages[0].content;
  assert.ok(!plain.includes('Vorgaben von'));
  assert.ok(m.SYSTEM.includes('Vorgaben für diese Antwort') && m.SYSTEM.includes('[bitte prüfen: Liefertermin]'));
});

test('revision of a draft', () => {
  const k = new m.Knowledge(KNOWLEDGE);
  const req = m.claudeRequest('m', k, MAIL, [], [], 'mia.muster@bremer-solidarstrom.de', 'Mia', null,
    { revision: { draft: 'Hallo Anna,\n\nwir melden uns.\n\nLG\nMia\n', instruction: 'Dienstag 14 Uhr vorschlagen' } });
  assert.deepEqual(req.messages.map(x => x.role), ['user', 'assistant', 'user']);
  assert.equal(req.messages[1].content, 'Hallo Anna,\n\nwir melden uns.\n\nLG\nMia');
  assert.ok(req.messages[2].content.startsWith('Mia hat den Entwurf gelesen') && req.messages[2].content.includes('\n\nDienstag 14 Uhr vorschlagen\n\n'));
  const empty = m.claudeRequest('m', k, MAIL, [], [], 'mia.muster@bremer-solidarstrom.de', 'Mia', null,
    { revision: { draft: '  ', instruction: 'kurz zusagen' } });
  assert.deepEqual(empty.messages.map(x => x.role), ['user', 'user']);
  assert.ok(empty.messages[1].content.startsWith('Mia gibt für die Antwort vor:\n\nkurz zusagen'));
});

test('hints of the team', () => {
  const note = m.feedbackNote('Nicht nach dem Zählerschrank fragen.\nImmer duzen.', 'Mia', 'Betreff: Re: Anfrage\nEntwurf …',
    new Date(2026, 11, 9, 14, 3));
  assert.equal(note.title, 'Antwortentwurf-Hinweis 2026-12-09 14:03 Mia');
  assert.equal(note.public, 1);
  assert.equal(note.content, '<p>Nicht nach dem Zählerschrank fragen.<br>Immer duzen.</p>' +
    '<p>--- Kontext (nicht Teil des Hinweises) ---<br>Betreff: Re: Anfrage<br>Entwurf …</p>');
  assert.deepEqual(m.feedbackOf(note), { date: '2026-12-09', author: 'Mia', text: 'Nicht nach dem Zählerschrank fragen.\nImmer duzen.' });
  assert.equal(m.feedbackNote('x [y]', 'Mia').content, '<p>x [y]</p>');
  // as ERPNext returns them: newest first; a title edited by hand falls back to the creation date
  const notes = [{ title: 'Antwortentwurf-Hinweis Preise', content: '<div class="ql-editor"><p>Preise immer brutto.</p></div>', creation: '2026-12-10 09:00:00' },
    note, { title: 'Antwortentwurf-Hinweis 2026-12-01 08:00 Ole', content: '<p></p>' }];
  assert.equal(m.feedbackText(notes), '# Aktuelle Hinweise des Teams zu den Entwürfen\n\nSie gelten für jeden Entwurf und gehen der ' +
    'Wissensdatei und den Beispielen vor; widersprechen sich zwei, gilt der jüngere.\n\n' +
    '- 2026-12-09, Mia: Nicht nach dem Zählerschrank fragen. Immer duzen.\n- 2026-12-10: Preise immer brutto.');
  assert.equal(m.feedbackText([]), '');
  const long = Array.from({ length: 5 }, (_, i) => ({ title: `Antwortentwurf-Hinweis 2026-12-0${i + 1} 08:00 Mia`, content: `<p>${String(i).repeat(2500)}</p>` }));
  const kept = m.feedbackText(long).split('\n- ').slice(1);
  assert.deepEqual(kept.map(l => l.slice(0, 10)), ['2026-12-04', '2026-12-05']);       // the oldest go first
  const k = new m.Knowledge(KNOWLEDGE);
  const req = m.claudeRequest('m', k, MAIL, [], [], 'mia.muster@bremer-solidarstrom.de', 'Mia', null, { feedback: [note] });
  assert.equal(req.system.length, 3);
  assert.deepEqual(req.system[1].cache_control, { type: 'ephemeral', ttl: '1h' });
  assert.ok(req.system[2].text.includes('Zählerschrank') && !req.system[2].text.includes('Kontext') && !req.system[2].cache_control);
});

test('material cache', async () => {
  const store = {};
  const storage = { get: async () => ({ ...store }), set: async (v) => Object.assign(store, v), remove: async (k) => delete store[k] };
  let fetched = 0;
  const erp = {
    materialFile: async (name) => ({ file_url: '/private/files/' + name, modified: '2026-11-05 10:00:00' }),
    fileText: async (url) => { fetched++; return url.endsWith('.json') ? '[{"question":"q"}]' : '# Wissensdatei\n## 1. Ton\nx'; },
  };
  const first = await loadMaterial(erp, storage, 1000);
  assert.equal(first.corpus.length, 1);
  assert.equal(fetched, 2);
  await loadMaterial(erp, storage, 2000);                       // fresh: no fetch
  assert.equal(fetched, 2);
  await loadMaterial(erp, storage, 1000 + 25 * 3600 * 1000);     // stale but unchanged: only the File rows
  assert.equal(fetched, 2);
  erp.materialFile = async (name) => ({ file_url: '/private/files/' + name, modified: '2026-11-06 10:00:00' });
  await loadMaterial(erp, storage, 1000 + 50 * 3600 * 1000);     // changed: reloaded
  assert.equal(fetched, 4);
});

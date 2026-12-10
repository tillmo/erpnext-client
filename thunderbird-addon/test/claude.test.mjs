// node --test thunderbird-addon/test/claude.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { complete, networkError, usageText } from '../lib/claude.js';
import { ErpNext } from '../lib/erpnext.js';

const realFetch = globalThis.fetch;

test('claude: network failure and API error become one sentence', async (t) => {
  t.after(() => { globalThis.fetch = realFetch; });
  globalThis.fetch = async () => { throw new TypeError('NetworkError when attempting to fetch resource.'); };
  await assert.rejects(complete('k', {}), /^Error: Claude nicht erreichbar: NetworkError/);
  globalThis.fetch = async () => ({ ok: false, status: 529, json: async () => ({ error: { message: 'Overloaded' } }) });
  await assert.rejects(complete('k', {}), /^Error: Claude 529: Overloaded$/);
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ content: [{ type: 'text', text: ' Hallo ' }], usage: {}, model: 'm' }) });
  const r = await complete('k', {});
  assert.equal(r.text, 'Hallo');
  assert.equal(r.stopReason, undefined);
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ stop_reason: 'max_tokens',
    content: [{ type: 'thinking', thinking: '' }, { type: 'text', text: 'Hallo Herr' }], model: 'm',
    usage: { input_tokens: 10, output_tokens: 400, output_tokens_details: { thinking_tokens: 300 } } }) });
  const cut = await complete('k', {});
  assert.equal(cut.stopReason, 'max_tokens');
  assert.equal(usageText(cut.usage, 'm'), 'm: 10 Eingabe-, 400 Ausgabe-Tokens (davon 300 Nachdenken)');
});

test('claude: timeout', async (t) => {
  t.after(() => { globalThis.fetch = realFetch; });
  // AbortSignal.timeout's timer does not keep node alive, so the mock holds its own timer.
  globalThis.fetch = (url, { signal }) => new Promise((_, reject) => {
    const keep = setTimeout(() => reject(new Error('nicht abgebrochen')), 5000);
    signal.addEventListener('abort', () => { clearTimeout(keep); reject(signal.reason); });
  });
  await assert.rejects(complete('k', {}, 20), /keine Antwort nach 0 s/);
  assert.equal(networkError({ name: 'TimeoutError' }, 180000), 'keine Antwort nach 180 s');
});

test('erpnext: a failed fetch names the usual causes', async (t) => {
  t.after(() => { globalThis.fetch = realFetch; });
  globalThis.fetch = async () => { throw new TypeError('NetworkError when attempting to fetch resource.'); };
  const erp = new ErpNext('https://erp.example.org/', 'k', 's');
  await assert.rejects(erp.loggedUser(), /ERPNext nicht erreichbar bei \/api\/method\/frappe.auth.get_logged_user: NetworkError.*nicht erlaubt/);
  globalThis.fetch = async () => ({ ok: false, status: 403, text: async () => 'Forbidden' });
  await assert.rejects(erp.fileText('/private/files/x.md'), /^Error: ERPNext 403 beim Laden von \/private\/files\/x.md$/);
});

test('erpnext: hints of the team are public notes with the prefix', async (t) => {
  t.after(() => { globalThis.fetch = realFetch; });
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: new URL(url), options });
    return { ok: true, json: async () => ({ data: options.method === 'POST' ? { name: 'abc123' } : [{ name: 'n1', title: 'Antwortentwurf-Hinweis 2026-12-09 14:03 Mia' }] }) };
  };
  const erp = new ErpNext('https://erp.example.org/', 'k', 's');
  const notes = await erp.feedbackNotes();
  assert.equal(notes.length, 1);
  assert.equal(calls[0].url.pathname, '/api/resource/Note');
  assert.deepEqual(JSON.parse(calls[0].url.searchParams.get('filters')), [['title', 'like', 'Antwortentwurf-Hinweis%'], ['public', '=', 1]]);
  const saved = await erp.addFeedback({ title: 'Antwortentwurf-Hinweis 2026-12-09 14:03 Mia', public: 1, content: '<p>x</p>' });
  assert.equal(saved.name, 'abc123');
  assert.equal(calls[1].options.method, 'POST');
  assert.equal(calls[1].options.headers['Content-Type'], 'application/json');
  assert.equal(calls[1].options.headers.Authorization, 'token k:s');
  assert.equal(JSON.parse(calls[1].options.body).public, 1);
  globalThis.fetch = async () => ({ ok: false, status: 403, text: async () => 'No permission for Note' });
  await assert.rejects(erp.addFeedback({}), /ERPNext 403 bei \/api\/resource\/Note: No permission/);
});

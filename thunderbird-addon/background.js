// "Antwort entwerfen" in the message header: draft a reply to the displayed message with Claude
// and open it as a reply (In-Reply-To set by Thunderbird), the draft above the quoted original.
// Problems are shown the same way: as a red box in a reply window, since notifications are easy
// to miss; details go to the add-on's console (about:debugging, "Untersuchen").

import { ErpNext, loadMaterial } from './lib/erpnext.js';
import { complete, usageText, DEFAULT_MODEL } from './lib/claude.js';
import { Knowledge, claudeRequest, draftHtml, hintHtml, addressOf, nameOf, isExternal, nameFromAddress, effectiveSender,
  MAX_IMAGES, MAX_DOCUMENTS, MAX_DOCUMENT_BYTES, MIN_IMAGE_BYTES, IMAGE_SIDE } from './lib/material.js';

const storage = messenger.storage.local;
const TITLE = 'Antwort entwerfen';
const BUSY_TITLE = 'Entwurf läuft …';

async function notify(message, title = TITLE) {
  try {
    await messenger.notifications.create({ type: 'basic', iconUrl: 'icon.svg', title, message });
  } catch (e) {
    console.warn('Benachrichtigung fehlgeschlagen', e);
  }
}

async function settings() {
  const s = await storage.get(['server', 'apiKey', 'apiSecret', 'claudeKey', 'model', 'sender', 'name']);
  const missing = ['server', 'apiKey', 'apiSecret', 'claudeKey', 'sender'].filter(k => !s[k]);
  if (missing.length) throw new Error('Bitte in den Add-on-Einstellungen eintragen: ' + missing.join(', '));
  let origin;
  try {
    origin = new URL(s.server).origin + '/*';
  } catch (e) {
    throw new Error(`Der ERPNext-Server „${s.server}“ ist keine gültige Adresse`);
  }
  if (!(await messenger.permissions.contains({ origins: [origin] }))) {
    throw new Error(`Der Zugriff auf ${s.server} ist dem Add-on nicht erlaubt: in den Add-on-Einstellungen „Speichern“ drücken`);
  }
  s.model = s.model || DEFAULT_MODEL;
  s.name = s.name || nameFromAddress(s.sender).split(' ')[0];
  return s;
}

// The displayed message as a Communication-like object: sender, subject, date, text.
async function displayedMail(tab) {
  const header = await messenger.messageDisplay.getDisplayedMessage(tab.id);
  if (!header) throw new Error('Keine Nachricht angezeigt');
  const full = await messenger.messages.getFull(header.id);
  const replyTo = ((full.headers || {})['reply-to'] || [])[0] || '';
  const sender = effectiveSender(header.author, replyTo);
  return {
    id: header.id,
    name: 'displayed',
    sender,
    sender_full_name: nameOf(sender),
    subject: header.subject,
    communication_date: localDateTime(new Date(header.date)),      // ERPNext stores server-local time
    content: bodyOf(full),
  };
}

function localDateTime(d) {
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

function sameMail(m, mail) {
  // The ERPNext copy of the displayed mail: same sender, received within two minutes.
  const t = Date.parse((m.communication_date || '').replace(' ', 'T'));
  return addressOf(m.sender) === addressOf(mail.sender) &&
    Math.abs(t - Date.parse(mail.communication_date.replace(' ', 'T'))) < 120000;
}

function bodyOf(part) {
  // Prefer text/plain, else text/html (material.js converts), from the first matching leaf part.
  const leaves = [];
  (function walk(p) { if (p.parts && p.parts.length) p.parts.forEach(walk); else leaves.push(p); })(part);
  const plain = leaves.find(p => (p.contentType || '').startsWith('text/plain') && p.body);
  if (plain) return plain.body;
  const html = leaves.find(p => (p.contentType || '').startsWith('text/html') && p.body);
  return html ? html.body : '';
}

// The mail's attachments for Claude: photos as JPEG scaled to the API's size, PDFs as documents;
// everything else only by name. An attachment that cannot be read is listed by name as well.
async function attachmentsOf(messageId) {
  const list = await messenger.messages.listAttachments(messageId);
  const names = list.map(a => a.name).filter(Boolean);
  const blocks = [];
  let images = 0, documents = 0;
  for (const a of list) {
    const type = (a.contentType || '').toLowerCase();
    try {
      if (type.startsWith('image/') && images < MAX_IMAGES && a.size >= MIN_IMAGE_BYTES) {
        const file = await messenger.messages.getAttachmentFile(messageId, a.partName);
        blocks.push({ type: 'image', source: { type: 'base64', media_type: 'image/jpeg', data: await scaledJpeg(file) } });
        images++;
      } else if (type === 'application/pdf' && documents < MAX_DOCUMENTS && a.size <= MAX_DOCUMENT_BYTES) {
        const file = await messenger.messages.getAttachmentFile(messageId, a.partName);
        blocks.push({ type: 'document', source: { type: 'base64', media_type: 'application/pdf', data: base64Of(await file.arrayBuffer()) },
          title: a.name || 'Anhang' });
        documents++;
      }
    } catch (e) {
      console.warn('Anhang nicht gelesen', a.name, e);
    }
  }
  return { names, blocks };
}

async function scaledJpeg(file) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, IMAGE_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = new OffscreenCanvas(Math.round(bitmap.width * scale), Math.round(bitmap.height * scale));
  canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await canvas.convertToBlob({ type: 'image/jpeg', quality: 0.85 });
  return base64Of(await blob.arrayBuffer());
}

function base64Of(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

// The Thunderbird identity with the configured sender address, or null.
async function ownIdentity(sender) {
  if (!sender) return null;
  const address = addressOf(sender);
  const identities = await messenger.identities.list();
  return identities.find(i => addressOf(i.email) === address) || null;
}

// A reply to the mail with `html` above Thunderbird's quote of the original, from the own identity
// to the (effective) sender. Thunderbird itself addresses a reply to a mail from one of the own
// identities (web form mails come from moin@) as if it were a sent mail: wrong From, the customer
// only in Reply-To. Identity and addresses are set first, so that the signature is the right one.
async function openReply(mail, html, sender) {
  const composeTab = await messenger.compose.beginReply(mail.id, 'replyToSender');
  const addressing = { to: [mail.sender], replyTo: [] };
  const own = await ownIdentity(sender);
  if (own) addressing.identityId = own.id;
  await messenger.compose.setComposeDetails(composeTab.id, addressing);
  const details = await messenger.compose.getComposeDetails(composeTab.id);
  const quoted = details.isPlainText ? '' : (details.body || '');
  await messenger.compose.setComposeDetails(composeTab.id, { isPlainText: false, body: html + quoted });
}

async function draft(mail) {
  const s = await settings();
  const address = addressOf(mail.sender);
  if (!isExternal(address)) throw new Error(`Absender ${address} ist das Team oder ein Automat`);
  const erp = new ErpNext(s.server, s.apiKey, s.apiSecret);
  const material = await loadMaterial(erp, storage);
  const knowledge = new Knowledge(material.knowledgeText);
  const thread = (await erp.conversation(address, undefined, mail.communication_date)).filter(m => !sameMail(m, mail));
  const later = await erp.laterMails(address, mail.communication_date);
  let hint = '';
  if (later.length) {
    const last = later[later.length - 1];
    hint = `Hinweis: Es gibt ${later.length === 1 ? 'eine neuere Mail' : later.length + ' neuere Mails'} dieses Absenders, ` +
      `zuletzt vom ${(last.communication_date || '').slice(0, 16)} („${last.subject || ''}“). Der Entwurf kennt sie nicht. ` +
      'Diesen Hinweis vor dem Senden löschen.';
    console.log(hint);
  }
  const attachments = await attachmentsOf(mail.id);
  if (attachments.names.length) console.log('Anhänge', attachments.names.join(', '), '- gesendet:', attachments.blocks.length);
  const request = claudeRequest(s.model, knowledge, mail, thread, material.corpus || [], s.sender, s.name, attachments);
  const result = await complete(s.claudeKey, request);
  if (result.stopReason === 'max_tokens') {
    hint += (hint ? ' ' : '') + 'Der Entwurf wurde am Token-Limit abgeschnitten.';
  }
  await openReply(mail, (hint ? hintHtml(hint) : '') + draftHtml(result.text), s.sender);
  console.log('Antwortentwurf', usageText(result.usage, result.model), result.stopReason);
}

async function showError(mail, e, sender) {
  const text = 'Antwortentwurf fehlgeschlagen: ' + String((e && e.message) || e) +
    ' – Details in der Konsole des Add-ons. Diesen Kasten löschen oder das Fenster schließen.';
  if (mail) {
    try {
      await openReply(mail, hintHtml(text), sender);
      return;
    } catch (e2) {
      console.error('Antwortfenster für die Fehlermeldung nicht geöffnet', e2);
    }
  }
  await notify(text, 'Antwortentwurf fehlgeschlagen');
}

async function setTitle(tab, title) {
  try {
    await messenger.messageDisplayAction.setTitle({ tabId: tab.id, title });
  } catch (e) {
    console.warn('Knopftitel nicht gesetzt', e);
  }
}

let runningSince = 0;

messenger.messageDisplayAction.onClicked.addListener(async (tab) => {
  if (runningSince) {
    await notify(`Ein Entwurf läuft noch, seit ${Math.round((Date.now() - runningSince) / 1000)} s.`);
    return;
  }
  runningSince = Date.now();
  let mail = null;
  try {
    await setTitle(tab, BUSY_TITLE);
    mail = await displayedMail(tab);
    await draft(mail);
  } catch (e) {
    console.error(e);
    await showError(mail, e, (await storage.get('sender')).sender);
  } finally {
    runningSince = 0;
    await setTitle(tab, TITLE);
  }
});

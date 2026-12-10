// Pure functions of the reply draft: text of a mail without quotes and signature, the knowledge
// file split into its sections, the choice of matching model answers and similar corpus pairs,
// the prompt for Claude and the HTML of the draft. Ported from reply_corpus.py / reply_draft.py
// of the ERPNext client; no Thunderbird or network access here, so node can test it.

export const OWN_DOMAINS = ['bremer-solidarstrom.de', 'solidarische-oekonomie-bremen.de', 'cafe-sunshine.de'];
export const MODEL_ANSWERS = 3;
export const EXAMPLES = 4;
export const MAX_MAIL_CHARS = 3000;
export const STABLE_SECTIONS = ['1.', '2.', '4.'];

const QUOTE_START = /^\s*(Am .{6,80} schrieb(\s.*)?|On .{6,80} wrote:|-{2,}\s*(Ursprüngliche|Original|Weitergeleitete|Forwarded)\b.*)\s*$/i;
const OUTLOOK_FROM = /^\s*(Von|From):\s*\S/i;
const OUTLOOK_SENT = /^\s*(Gesendet|Sent|Datum|Date):\s*\S/i;
const SIGNATURE_SEPARATOR = /^-- ?$/;
const ORGANISATION = /Bremer SolidarStrom|Solidarische Ökonomie|Café Sunshine/i;
const AUTOMATIC = /mailer-daemon|no-?reply|do-?not-?reply|postmaster|notification|newsletter|mattermost|wordpress|^termine@/i;

const STOPWORDS = new Set(('aber alle also auch bitte dann dass dein deine dem den der des die dies diese doch durch eine ' +
  'einem einen einer eines euch euer eure für gern gerne gibt grüße habe haben hallo hatte ich ihr ihre ihnen ist kann ' +
  'können liebe lieber mal mehr mein meine mich mir mit moin nach nicht noch nur oder schon sehr sein sich sie sind und ' +
  'uns unser unsere viele vielen vom von war was wenn wie wir wird wurde würde zum zur über dank danke freundlichen beste ' +
  'sonnige herzliche solidarstrom bremer solar mail email anfrage').split(' '));

export const SYSTEM = `Du entwirfst E-Mail-Antworten für das Team von Bremer SolidarStrom (Solidarische Ökonomie Bremen e.V.). \
Du schreibst im Namen der Person, die dir genannt wird, in deren Tonfall, wie er in der Wissensdatei und den \
Beispielen zu sehen ist. Regeln:
- Antworte nur mit dem Mailtext: Anrede, Text, Grußformel und Vorname. Kein Betreff, keine Erklärungen, keine Signatur \
mit Adresse (die fügt Thunderbird an).
- Du oder Sie wie im bisherigen Verlauf; bei Erstkontakt wie in der Wissensdatei beschrieben.
- Erfinde keine Fakten, Preise, Termine oder Zusagen. Was nicht in der Wissensdatei, dem Verlauf, den Beispielen oder \
den Vorgaben für diese Antwort steht, formulierst du als Rückfrage an die Person oder markierst es für das Team in \
eckigen Klammern, z. B. [bitte prüfen: Liefertermin]. Eckige Klammern nur dafür: das Team sieht sie hervorgehoben und \
klärt sie vor dem Senden.
- Vorgaben für diese Antwort stammen von der Person, in deren Namen du schreibst. Setze sie um; was dort steht (ein \
Termin, ein Preis, eine Zusage), gilt als geprüft und bekommt keine eckigen Klammern. Sie gehen Musterantworten und \
Beispielen vor.
- Hinweise des Teams gelten für alle Entwürfe und gehen der Wissensdatei und den Beispielen vor.
- Beantworte alles, was in der Mail gefragt wird, und frage nach, was das Team üblicherweise braucht.
- Kurz und konkret, Aufzählungen bei mehreren Punkten, keine Floskelketten.
- Jeder Absatz ist eine Zeile; Absätze werden durch eine Leerzeile getrennt. Keine Zeilenumbrüche innerhalb eines Absatzes.
- Wenn aus der Mail nicht klar hervorgeht, was die Person will, deute nichts hinein und unterstelle nichts: frage \
freundlich nach, worum es geht. Keine Absage auf Verdacht.
- Was die Mail schon mitschickt (Fotos, Unterlagen, Angaben), nicht noch einmal erbitten. Beigefügte Bilder und \
Dokumente sind die Anhänge der Mail: sieh sie dir an und beziehe dich auf das, was darauf zu sehen ist.
- In den Beispielen stehen Platzhalter wie [Name], [Telefon], [Straße Nr.] oder [E-Mail] für die Angaben früherer \
Kund*innen. Übernimm nie einen Platzhalter: Name und Angaben kommen aus der aktuellen Mail und dem Verlauf.`;

// ---- addresses -------------------------------------------------------------------------------
export function addressOf(text) {
  const m = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/.exec(text || '');
  return m ? m[0].toLowerCase() : '';
}

export function nameOf(text) {
  // 'Anna Meier <anna@example.org>' -> 'Anna Meier'; a bare address gives ''.
  const m = /^\s*"?([^"<]+?)"?\s*<[^>]+>\s*$/.exec(text || '');
  return m ? m[1].trim() : '';
}

export function domainOf(address) {
  const addr = addressOf(address);
  const host = addr.split('@')[1] || '';
  return host.split('.').slice(-2).join('.');
}

export function isTeam(address) {
  return OWN_DOMAINS.includes(domainOf(address));
}

export function isExternal(address) {
  const addr = addressOf(address);
  return Boolean(addr) && !isTeam(addr) && !AUTOMATIC.test(addr);
}

// Whom a reply goes to: the Reply-To address when it is an external one (web form mails come
// from the team's own address with the customer in Reply-To; ERPNext stores them that way too).
export function effectiveSender(author, replyTo) {
  return replyTo && isExternal(replyTo) ? replyTo : (author || '');
}

export function nameFromAddress(address) {
  const local = addressOf(address).split('@')[0];
  return local.split(/[._-]+/).filter(Boolean).map(p => p[0].toUpperCase() + p.slice(1)).join(' ');
}

// ---- mail text -------------------------------------------------------------------------------
export function stripQuotes(text) {
  const lines = (text || '').replace(/\r/g, '').split('\n');
  const kept = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (QUOTE_START.test(line)) break;
    if (OUTLOOK_FROM.test(line) && lines.slice(i + 1, i + 4).some(l => OUTLOOK_SENT.test(l))) break;
    if (line.trimStart().startsWith('>')) continue;
    kept.push(line.trimEnd());
  }
  return kept.join('\n').trim();
}

export function stripSignature(text, authorNames = []) {
  const lines = text.split('\n');
  const names = authorNames.map(n => (n || '').trim()).filter(Boolean);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (SIGNATURE_SEPARATOR.test(lines[i])) return lines.slice(0, i).join('\n').trim();
    if (names.some(n => line.endsWith(n)) && lines.slice(i + 1, i + 4).some(l => ORGANISATION.test(l))) {
      return lines.slice(0, i).join('\n').trim();
    }
  }
  return text.trim();
}

export function htmlToText(html) {
  // Block elements and <br> become line breaks; tags and entities go. Good enough for mails.
  let t = html || '';
  t = t.replace(/<(style|script)[\s\S]*?<\/\1>/gi, '');
  t = t.replace(/<br\s*\/?>/gi, '\n');
  t = t.replace(/<\/(p|div|tr|li|h[1-6]|blockquote|pre)>/gi, '\n');
  t = t.replace(/<[^>]+>/g, '');
  t = t.replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'").replace(/&amp;/g, '&');
  return t.split('\n').map(l => l.replace(/[ \t]+/g, ' ').trim()).join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

export function ownText(mail) {
  // mail: {content (html or text), sender, sender_full_name}
  const text = /<[a-z][\s\S]*>/i.test(mail.content || '') ? htmlToText(mail.content) : (mail.content || '');
  return stripSignature(stripQuotes(text), [mail.sender_full_name || '', nameFromAddress(mail.sender)]).slice(0, MAX_MAIL_CHARS);
}

// ---- knowledge file --------------------------------------------------------------------------
function splitOn(text, marker) {
  const parts = text.split(new RegExp('^' + marker, 'm')).slice(1);
  return parts.map(p => {
    const nl = p.indexOf('\n');
    return nl < 0 ? [p.trim(), ''] : [p.slice(0, nl).trim(), p.slice(nl + 1)];
  });
}

export function words(text) {
  const out = new Set();
  for (const w of (text || '').toLowerCase().match(/[a-zäöüß]{4,}/g) || []) {
    if (!STOPWORDS.has(w)) out.add(w);
  }
  return out;
}

export function similarity(a, b) {
  if (!a.size || !b.size) return 0;
  let shared = 0;
  for (const w of a) if (b.has(w)) shared++;
  return shared / (a.size + b.size - shared);
}

export class Knowledge {
  constructor(text) {
    this.stable = '';
    this.answers = [];
    for (const [heading, body] of splitOn(text, '## ')) {
      if (STABLE_SECTIONS.some(s => heading.startsWith(s))) this.stable += '## ' + heading + '\n' + body;
      else if (heading.startsWith('3.')) this.answers = splitOn(body, '### ');
    }
  }

  matchingAnswers(text, n = MODEL_ANSWERS) {
    const request = words(text);
    return this.answers
      .map(([h, b]) => [similarity(request, words(h)) * 3 + similarity(request, words(b)), h, b])
      .filter(s => s[0] > 0)
      .sort((x, y) => y[0] - x[0])
      .slice(0, n)
      .map(s => [s[1], s[2]]);
  }
}

export function similarExamples(entries, text, author = '', n = EXAMPLES) {
  const request = words(text);
  return entries
    .map(e => {
      let score = similarity(request, words(e.question || ''));
      if (score && author && e.author === author) score += 0.1;
      return [score, e];
    })
    .filter(s => s[0] > 0)
    .sort((x, y) => y[0] - x[0])
    .slice(0, n)
    .map(s => s[1]);
}

// ---- prompt ----------------------------------------------------------------------------------
function who(mail) {
  const addr = addressOf(mail.sender);
  const name = mail.sender_full_name || nameOf(mail.sender) || addr;
  return isTeam(addr) ? `Team (${name})` : `Absender*in (${name})`;
}

export function conversationText(mails) {
  return mails.map(m => `--- ${who(m)} am ${(m.communication_date || '').slice(0, 10)}: ${m.subject || ''}\n${ownText(m)}`)
    .join('\n\n');
}

// Attachments of the mail for Claude: {names: [...all names], blocks: [image/document content blocks]}.
export const MAX_IMAGES = 6;
export const MAX_DOCUMENTS = 2;
export const MAX_DOCUMENT_BYTES = 10 * 1024 * 1024;
export const MIN_IMAGE_BYTES = 30 * 1024;      // smaller images are logos and icons of signatures
export const IMAGE_SIDE = 1568;                // what the API scales images down to anyway
// Opus 5.5 thinks before it answers and the thinking counts against max_tokens; with photos it
// runs to a few thousand tokens. Only used tokens are paid, so leave ample room.
export const MAX_TOKENS = 8000;

export function attachmentText(attachments) {
  const names = (attachments && attachments.names) || [];
  if (!names.length) return '';
  const sent = (attachments.blocks || []).length;
  return `Anhänge: ${names.join(', ')}` + (sent ? ` (${sent === 1 ? '1 davon liegt' : sent + ' davon liegen'} dieser Anfrage bei)` : '');
}

export function userPrompt(mail, thread, answers, examples, authorName, attachments = null, instruction = '') {
  const parts = [];
  if (answers.length) {
    parts.push('# Passende Musterantworten aus der Wissensdatei\n\n' +
      answers.map(([h, b]) => '### ' + h + '\n' + b.trim()).join('\n\n'));
  }
  if (examples.length) {
    parts.push('# Ähnliche frühere Anfragen und die Antworten des Teams\n\n' +
      examples.map(e => `Anfrage (${(e.date || '').slice(0, 10)}):\n${(e.question || '').slice(0, 1500)}\n\n` +
        `Antwort von ${((e.author_name || e.author || '').split(/\s+/)[0])}:\n${e.answer || ''}`).join('\n\n'));
  }
  const earlier = thread.filter(m => m.name !== mail.name);
  if (earlier.length) parts.push(`# Bisheriger Verlauf mit ${addressOf(mail.sender)}\n\n${conversationText(earlier)}`);
  parts.push(`# Zu beantwortende Mail\n\nVon: ${mail.sender_full_name || nameOf(mail.sender)} <${addressOf(mail.sender)}>\n` +
    `Datum: ${(mail.communication_date || '').slice(0, 16)}\nBetreff: ${mail.subject || ''}\n` +
    (attachmentText(attachments) ? attachmentText(attachments) + '\n' : '') + `\n${ownText(mail)}`);
  if ((instruction || '').trim()) parts.push(`# Vorgaben von ${authorName} für diese Antwort\n\n${instruction.trim()}`);
  parts.push(`Schreibe die Antwort als ${authorName}.`);
  return parts.join('\n\n');
}

// ---- hints of the team -------------------------------------------------------------------------
// A colleague's remark on the drafts in general is an ERPNext Note (public, title with this prefix).
// It goes into every prompt until someone has worked it into the knowledge file and closed the Note
// (reply_feedback.py). The Note also keeps the draft that prompted the remark, below a marker line;
// that context is for whoever edits the knowledge file and never goes into a prompt.
export const FEEDBACK_PREFIX = 'Antwortentwurf-Hinweis';
export const FEEDBACK_MARK = '--- Kontext (nicht Teil des Hinweises) ---';
export const MAX_FEEDBACK_NOTES = 40;
export const MAX_FEEDBACK_CHARS = 6000;

export function feedbackNote(text, authorName, context = '', now = new Date()) {
  const p = n => String(n).padStart(2, '0');
  const stamp = `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())} ${p(now.getHours())}:${p(now.getMinutes())}`;
  const body = text.trim() + (context.trim() ? `\n\n${FEEDBACK_MARK}\n${context.trim()}` : '');
  return { title: `${FEEDBACK_PREFIX} ${stamp} ${authorName}`, public: 1, content: draftHtml(body, false) };
}

// {date, author, text} of a Note row {title, content, creation}; the context is cut off.
export function feedbackOf(note) {
  const m = new RegExp('^' + FEEDBACK_PREFIX + '\\s+(\\d{4}-\\d{2}-\\d{2})(?:\\s+\\d{2}:\\d{2})?\\s*(.*)$').exec(note.title || '');
  const text = htmlToText(note.content || '').split(FEEDBACK_MARK)[0].trim();
  return { date: m ? m[1] : (note.creation || '').slice(0, 10), author: m ? m[2].trim() : '', text };
}

// The system block with the team's hints, newest last (the newer one wins), or '' if there are none.
export function feedbackText(notes) {
  const hints = (notes || []).map(feedbackOf).filter(h => h.text)
    .sort((a, b) => a.date.localeCompare(b.date)).slice(-MAX_FEEDBACK_NOTES);
  while (hints.length > 1 && hints.reduce((n, h) => n + h.text.length, 0) > MAX_FEEDBACK_CHARS) hints.shift();
  if (!hints.length) return '';
  return '# Aktuelle Hinweise des Teams zu den Entwürfen\n\nSie gelten für jeden Entwurf und gehen der Wissensdatei und ' +
    'den Beispielen vor; widersprechen sich zwei, gilt der jüngere.\n\n' +
    hints.map(h => `- ${h.date}${h.author ? ', ' + h.author : ''}: ${h.text.replace(/\n+/g, ' ')}`).join('\n');
}

// extra: {instruction} for this reply; {feedback} the team's Notes; {revision: {draft, instruction}}
// to rework a draft that is already in the reply window.
export function claudeRequest(model, knowledge, mail, thread, corpus, author, authorName, attachments = null, extra = {}) {
  const request = (mail.subject || '') + '\n' + ownText(mail);
  const text = userPrompt(mail, thread, knowledge.matchingAnswers(request), similarExamples(corpus, request, author),
    authorName, attachments, extra.instruction || '');
  const blocks = (attachments && attachments.blocks) || [];
  const system = [
    { type: 'text', text: SYSTEM },
    { type: 'text', text: '# Wissensdatei\n\n' + knowledge.stable, cache_control: { type: 'ephemeral', ttl: '1h' } },
  ];
  const hints = feedbackText(extra.feedback);
  if (hints) system.push({ type: 'text', text: hints });       // after the cached block, so the cache stays valid
  // Images and documents go in front of the text, as the API recommends; text only stays a string.
  const messages = [{ role: 'user', content: blocks.length ? [...blocks, { type: 'text', text }] : text }];
  if (extra.revision) {
    if ((extra.revision.draft || '').trim()) messages.push({ role: 'assistant', content: extra.revision.draft.trim() });
    messages.push({ role: 'user', content: revisionPrompt(extra.revision, authorName) });
  }
  return { model, max_tokens: MAX_TOKENS, system, messages };
}

export function revisionPrompt(revision, authorName) {
  const has = (revision.draft || '').trim();
  return (has ? `${authorName} hat den Entwurf gelesen (und vielleicht schon bearbeitet; oben steht der jetzige Stand) ` +
      'und möchte ihn geändert haben' : `${authorName} gibt für die Antwort vor`) +
    `:\n\n${(revision.instruction || '').trim()}\n\n` +
    'Gib die vollständige Antwort neu aus, nur den Mailtext. Ändere, was die Vorgabe verlangt, und lass das Übrige stehen.';
}

// ---- draft as HTML -----------------------------------------------------------------------------
export function escapeHtml(s) {
  return (s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// A visible hint at the top of the draft, to be deleted before sending.
export const HINT_CLASS = 'antwortentwurf-hinweis';
export function hintHtml(text) {
  return `<p class="${HINT_CLASS}" style="color:#b00000;border:1px solid #b00000;padding:.4em">` + escapeHtml(text) + '</p>';
}

// What Claude leaves for the team to settle stands in square brackets; in the reply window it must
// not be overlooked: bold, larger, red on yellow.
const BRACKETS = /\[[^\[\]\n]{1,300}\]/g;
export const MARK_STYLE = 'font-size:130%;font-weight:bold;color:#b00000;background-color:#fff2a8';

export function bracketCount(text) {
  return ((text || '').match(BRACKETS) || []).length;
}

export function draftHtml(text, highlight = true) {
  const mark = s => (highlight ? s.replace(BRACKETS, m => `<span style="${MARK_STYLE}">${m}</span>`) : s);
  return text.trim().split(/\n\s*\n/).map(block => '<p>' + mark(escapeHtml(block)).replace(/\n/g, '<br>') + '</p>').join('');
}

export function bracketHint(text) {
  const n = bracketCount(text);
  if (!n) return '';
  return (n === 1 ? 'Eine Stelle' : `${n} Stellen`) + ' in [eckigen Klammern] ' + (n === 1 ? 'ist' : 'sind') +
    ' vor dem Senden zu klären (gelb markiert).';
}

// The draft in the reply window is one block, so that "Entwurf anpassen" finds and replaces it.
export const DRAFT_ID = 'antwortentwurf';
export function draftBlock(html) {
  return `<div id="${DRAFT_ID}">${html}</div>`;
}

// The text of a draft block as Claude wrote it: paragraphs separated by an empty line.
export function draftText(html) {
  return htmlToText((html || '').replace(/<\/p>/gi, '</p><br>'));
}

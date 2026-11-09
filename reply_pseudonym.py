"""Pseudonymise the reply corpus: personal details of the people who write to the team are
replaced by placeholders before a pair is stored.

The corpus pairs (``reply_corpus.py``) go to Claude as examples of the team's tone and live in
the private mytools repository. Neither needs the customers' names, addresses, phone or account
numbers, so ``pseudonymize_entry`` replaces them: e-mail addresses outside the team's domains ->
[E-Mail], phone numbers -> [Telefon], IBANs -> [IBAN], other numbers of seven digits or more
(meters, customer numbers) -> [Nummer], street and house number -> [Straße Nr.], postal codes ->
[PLZ] (the town stays), and names -> [Name]: the sender's name (display name and the letters of
the address), everyone addressed as Herr/Frau/Familie, the names in greeting lines, the name
lines under the closing, and the values of web form and signature fields such as "Name:",
"Telefon:" or "Geschäftsführer:". Team members keep their names where they act as the team
(greeted in a customer's mail, signing a reply); every text listed in ``mytools/pseudonym-keep.txt``
(one per line, e.g. the organisation's own address) is never touched.

The result is pseudonymous, not anonymous: free text may still mention a person, and the
Communication names and the Lead point to the full mail in ERPNext, where access is controlled.

    python3 reply_pseudonym.py FILE        pseudonymises an existing corpus file in place
"""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Any, Iterable

import lead_rules
import settings

KEEP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mytools', 'pseudonym-keep.txt')

NAME, EMAIL, PHONE, IBAN, NUMBER, STREET, PLZ = ('[Name]', '[E-Mail]', '[Telefon]', '[IBAN]', '[Nummer]',
                                                '[Straße Nr.]', '[PLZ]')

EMAIL_RE = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
IBAN_RE = re.compile(r'\b[A-Z]{2}\d{2}(?:\s?\d{4}){3,6}(?:\s?\d{1,4})?\b')
# A candidate starts with + or 0 followed by a digit; _check_phone sorts out dates and times.
PHONE_RE = re.compile(r'(?<![\w.,/-])(?:\+\d{1,3}[\s().\-/]*|\(?0[ \t]?)\d[\d\s().\-/]{4,}\d(?![\w-])')
NOT_PHONE_RE = re.compile(r'\d\.\d|\d{1,2}:\d{2}')
NUMBER_RE = re.compile(r'(?<!\d)\d{7,}(?!\d)')
PLZ_RE = re.compile(r'\b(?:D-)?\d{5}(?=[ \t]+[A-ZÄÖÜ][a-zäöüßA-ZÄÖÜ])')
PLZ_FIELD_RE = re.compile(r'(?i)\b(PLZ|Postleitzahl)[ \t]*:?[ \t]*\d{5}\b')

_UP = 'A-ZÄÖÜÀ-ÖØ-Þ'
_LOW = 'a-zäöüßà-öø-ÿ'
_W = '[' + _UP + r'][\w' + _LOW + ']*'
_SUFFIX = (r'(?:straße|strasse|str\.|str\b|weg|platz|allee|gasse|damm|ring|ufer|chaussee|markt|hof|kamp|wall|'
           r'deich|steig|stieg|twiete|brink|moor|heide|horst|feld|wiese|berg|busch|garten|zeile|promenade|'
           r'dorf|kirchweg|landstraße|landstrasse)')
_UNITS = r'(?i:%|€|Euro|kW|kWp|Wp|kWh|Module?|Stück|Uhr|Jahre?|Wochen?|Tage?|Monate?|Personen|Mal|x\b|m\b|cm|mm)'
_HOUSE = r'[ \t]*\d{1,4}(?:[ \t]?[a-zA-Z]\b|\b)(?:[ \t]?[/-][ \t]?\d{1,4}[a-zA-Z]?\b)?(?![ \t]*' + _UNITS + ')'
STREET_RE = re.compile(r'\b(?!(?i:' + _SUFFIX + r')[ \t]*\d)(?:' + _W + r'[.-]?[ \t]?){0,3}[\w' + _LOW + r']*?(?i:' + _SUFFIX + r')[ \t]*\n?' + _HOUSE)
STREET_LOWER_RE = re.compile(r'\b[' + _LOW + r'][\w' + _LOW + r'-]*?(?:straße|strasse|str\.|weg|platz|allee|damm|gasse)' + _HOUSE)
STREET2_RE = re.compile(r'\b(?:Am|An der|An den|Im|In der|In den|Auf dem|Auf der|Hinter dem|Hinter der|Vor dem|'
                        r'Vor der|Unter den|Unter der|Zum|Zur|Beim|Bei der|Bei den|Alter?|Neuer?|Große[rn]?|'
                        r'Kleine[rn]?|Hohe[rn]?|Lange[rn]?|Obere[rn]?|Untere[rn]?)[ \t]+' + _W +
                        r'(?:[ \t-]' + _W + r')?' + _HOUSE)

_TITLE = r'(?:Dr\.|Prof\.|Dipl\.-Ing\.|Dipl\.-Kfm\.|Ing\.|Med\.|Mag\.|M\.\s?Eng\.|M\.\s?Sc\.|B\.\s?Sc\.|M\.A\.|B\.A\.)'
_PARTICLE = r'(?:van|von|vom|de|der|den|zu|zur|ter|ten|te|op|da|di|la|le|del|dos|el)'
_JOIN = r'(?:und|oder|&|\+|,)'
_NAME_WORD = '[' + _UP + '][' + _LOW + _UP + "'-]+"
_NAME = r'(?:' + _TITLE + r'[ \t]*\s)*' + _NAME_WORD + r'(?:[ \t]+(?:' + _PARTICLE + r'[ \t]+)?' + _NAME_WORD + r'){0,3}'
_NAMES = _NAME + r'(?:[ \t]*' + _JOIN + r'[ \t]*' + _NAME + r')?'
SALUTATION_RE = re.compile(r'\b(Herrn?|Frau|Fräulein|Familie|Fam\.|Eheleute|Ehepaar)[ \t]*\s(' + _NAME + r')')
GREETING = (r'(?:Hallo|Hallöchen|Moin|Moinsen|Liebe|Lieber|Liebes|Sehr geehrte|Sehr geehrter|Werte|Werter|Guten Tag|'
            r'Guten Morgen|Guten Abend|Hi|Hey|Servus|Huhu|Ahoi|Tach|Grüß Gott|Grüezi|Salut|Hallo zusammen)')
_RUN_WORD = r'(?:Herrn?|Frau|Familie|' + _TITLE + r'|' + _PARTICLE + r'|' + _JOIN + r'|lieber?|liebes|meine?|' + _NAME_WORD + r')'
GREETING_RE = re.compile(r'^[ \t]*' + GREETING + r'[ \t]+((?:' + _RUN_WORD + r'(?:[ \t]+|(?=[,!.;:]|[ \t]*$)))+)', re.M)
GREETING_LOWER_RE = re.compile(r'^[ \t]*' + GREETING + r'[ \t]+([' + _LOW + '][' + _LOW + r'-]{2,})[ \t]*[,!]', re.M | re.I)
CLOSING_RE = re.compile(r'(?i)\b(?:grüße|gruesse|grüsse|gruß|gruss|grüßen|gruessen|grüssen|lg|vg|mfg|mlg|glg|hg|hlg|'
                        r'ciao|tschüss|tschüß|bis dann|bis bald|dank|danke)\b')
CLOSING_NAME_RE = re.compile(r'^(.*?\b(?:Grüße|Gruesse|Grüsse|Gruß|Gruss|Grüßen|Gruessen|Grüssen|LG|VG|MfG|mlG|GLG|HG|'
                             r'lg|vg|mfg|glg)\b[,!.]?)[ \t]+(' + _NAMES + r')[ \t]*[,.!]?[ \t]*$')
NAME_LINE_RE = re.compile(r'^[ \t]*(' + _NAMES + r')[ \t]*[,.]?[ \t]*$')
FORM_FIELD_RE = re.compile(r'(?im)^[ \t]*(Name|Vorname|Nachname|Von|Absender(?:in)?|Kontakt|Ansprechpartner(?:in)?|'
                           r'Geschäftsführer(?:in)?|Geschäftsführung|Inhaber(?:in)?|Vertreten durch|Vorstand|'
                           r'Telefon(?:nummer)?|Tel\.?|Handy|Mobil|Adresse|Anschrift|Straße|Strasse|E-?Mail(?:adresse)?)'
                           r'[ \t]*:[ \t]*(\S.*)$')
FORM_PLACEHOLDER = {'telefon': PHONE, 'telefonnummer': PHONE, 'tel': PHONE, 'tel.': PHONE, 'handy': PHONE,
                    'mobil': PHONE, 'adresse': STREET, 'anschrift': STREET, 'straße': STREET, 'strasse': STREET,
                    'email': EMAIL, 'e-mail': EMAIL, 'emailadresse': EMAIL, 'e-mailadresse': EMAIL}

# Capitalised words that look like names in a greeting or on a line of their own but are none.
STOP_WORDS = {'herr', 'herrn', 'frau', 'familie', 'damen', 'herren', 'team', 'teams', 'zusammen', 'alle', 'allerseits',
              'ihr', 'sie', 'du', 'euch', 'liebe', 'lieber', 'liebes', 'leute', 'freunde', 'freundinnen', 'nachbarn',
              'kollegen', 'kolleginnen', 'mitstreiter', 'menschen', 'welt', 'grüße', 'gruß', 'grüsse', 'gruss', 'dank',
              'danke', 'vielen', 'herzlichen', 'beste', 'besten', 'viele', 'sonnige', 'freundliche', 'freundlichen',
              'mit', 'und', 'oder', 'anhang', 'anbei', 'ps', 'pps', 'p.s.', 'ok', 'okay', 'hallo', 'moin', 'nochmal',
              'ihnen', 'dir', 'vorstand', 'geschäftsführung', 'geschäftsführer', 'geschäftsführerin', 'inhaber',
              'inhaberin', 'sekretariat', 'buchhaltung', 'verwaltung', 'hausverwaltung', 'eigentümer', 'mieter',
              'kunde', 'kundin', 'interessent', 'interessentin', 'deutschland', 'germany', 'bremen', 'hamburg',
              'berlin', 'hannover', 'oldenburg', 'niedersachsen', 'wir', 'ich', 'bitte', 'dies', 'das', 'die', 'der',
              'es', 'hier', 'gerne', 'leider', 'wie', 'was', 'wenn', 'ja', 'nein', 'auch', 'nun', 'nach', 'vor', 'seit',
              'heute', 'morgen', 'gestern', 'schön', 'montag', 'dienstag', 'mittwoch', 'donnerstag', 'freitag',
              'samstag', 'sonntag', 'januar', 'februar', 'märz', 'april', 'mai', 'juni', 'juli', 'august',
              'september', 'oktober', 'november', 'dezember'}
# Words from e-mail local parts and display names that are not names (info@, praxis-mueller@).
STOP_LOCAL = STOP_WORDS | {'info', 'mail', 'post', 'kontakt', 'office', 'buero', 'büro', 'service', 'admin',
                           'webmaster', 'praxis', 'kanzlei', 'haus', 'solar', 'strom', 'energie', 'energy', 'anfrage',
                           'rechnung', 'shop', 'verkauf', 'vertrieb', 'support', 'hilfe', 'datenschutz', 'zentrale',
                           'redaktion', 'presse', 'mobil', 'handy', 'web', 'online', 'home', 'privat', 'studio',
                           'atelier', 'agentur', 'gmbh', 'verein', 'schule', 'kita', 'kirche', 'gemeinde', 'pfarramt',
                           'garten', 'wohnen', 'elektro', 'technik', 'consulting', 'dipl', 'balkon', 'photovoltaik',
                           'kraftwerk', 'projekt', 'projekte', 'nachhaltig', 'klima', 'umwelt', 'natur', 'sonne',
                           'sun', 'green', 'power', 'netz', 'werk', 'werke', 'stadtwerke', 'hotel', 'cafe', 'café'}
ORGANISATION_RE = re.compile(r'(?i)team|solar|sunshine|solidar|bremer|gmbh|\be\.? ?v\.|\bag\b|\bug\b|\bkg\b|\bohg\b|'
                             r'stiftung|verein|genossenschaft|\beg\b|stadtwerke|energie|kirche|schule|verband')
TITLE_RE = re.compile(_TITLE)
NAME_WORD_RE = re.compile(_NAME_WORD)
PARTICLE_RE = re.compile(_PARTICLE)
JOIN_RE = re.compile(_JOIN)


def _check_phone(candidate: str) -> bool:
    digits = re.sub(r'\D', '', candidate)
    return 7 <= len(digits) <= 15 and not NOT_PHONE_RE.search(candidate)


def _lower(words: Iterable[str]) -> set[str]:
    return {w.lower() for w in words if w}


class Pseudonymizer:
    """Replaces personal details in texts. ``keep`` are the names of the team members; they stay
    where the team is meant (a customer's greeting, the team's sign-off) and are replaced where
    the customer is meant. ``keep_texts`` are strings that are never touched (the own address)."""

    def __init__(self, keep: Iterable[str] = (), keep_texts: Iterable[str] | None = None) -> None:
        self.keep = _lower(keep)
        self.keep_texts = [t for t in (keep_texts if keep_texts is not None else load_keep_texts()) if t.strip()]

    # ---- names -------------------------------------------------------------------------------
    def is_name_word(self, word: str, customer: bool = False) -> bool:
        """A capitalised word that may be a name: not a stop word, a title or an organisation,
        and not a kept (team) name unless the word denotes the customer."""
        w = word.strip(",.!;:").lower()
        if not w or w in STOP_WORDS or TITLE_RE.fullmatch(word.strip(',;:!')) or ORGANISATION_RE.search(w):
            return False
        return customer or w not in self.keep

    def name_part(self, text: str, customer: bool = False) -> str:
        """A run of words -> the run with each group of name words replaced by one placeholder;
        titles, Herr/Frau and connectors stay ("Dr. Anna Müller und Max" -> "Dr. [Name] und [Name]")."""
        out: list[str] = []
        in_name = False
        for tok in text.split():
            core = tok.rstrip(',.!;:')
            tail = tok[len(core):]
            if PARTICLE_RE.fullmatch(core) and in_name:
                continue
            if TITLE_RE.fullmatch(tok.rstrip(',;:!')):
                out.append(tok)
                in_name = False
            elif NAME_WORD_RE.fullmatch(core) and self.is_name_word(core, customer):
                if in_name:
                    out[-1] = NAME + tail
                else:
                    out.append(NAME + tail)
                in_name = not tail
            else:
                out.append(tok)
                in_name = False
        return ' '.join(out)

    def is_name_run(self, run: str, customer: bool = False) -> bool:
        """Every capitalised word of the run is a name (not an organisation, not a stop word)."""
        words = [w.strip(',.!;:') for w in run.split()]
        names = [w for w in words if NAME_WORD_RE.fullmatch(w) and not PARTICLE_RE.fullmatch(w) and not JOIN_RE.fullmatch(w)]
        return bool(names) and all(self.is_name_word(w, customer) for w in names)

    def _salutations(self, text: str) -> str:
        return SALUTATION_RE.sub(lambda m: m.group(1) + ' ' + self.name_part(m.group(2)), text)

    def _greetings(self, text: str, customer: bool) -> str:
        def repl(m: re.Match[str]) -> str:
            run = m.group(1)
            return m.group(0)[:-len(run)] + self.name_part(run.rstrip(), customer) + run[len(run.rstrip()):]
        text = GREETING_RE.sub(repl, text)

        def repl_lower(m: re.Match[str]) -> str:
            word = m.group(1)
            if word.lower() in STOP_LOCAL or (not customer and word.lower() in self.keep):
                return m.group(0)
            return m.group(0).replace(word, NAME, 1)
        return GREETING_LOWER_RE.sub(repl_lower, text)

    def _sign_off(self, text: str, customer: bool) -> str:
        """Name lines among the last six lines, up to the closing; a name after the closing word."""
        lines = text.split('\n')
        seen = 0
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i]
            if not line.strip():
                continue
            seen += 1
            if seen > 6:
                break
            m = CLOSING_NAME_RE.match(line)
            if m and self.is_name_run(m.group(2), customer):
                lines[i] = m.group(1) + ' ' + self.name_part(m.group(2), customer) + line[m.end(2):]
                break
            if CLOSING_RE.search(line):
                break
            m = NAME_LINE_RE.match(line)
            if m and self.is_name_run(m.group(1), customer):
                lines[i] = line[:m.start(1)] + self.name_part(m.group(1), customer) + line[m.end(1):]
        return '\n'.join(lines)

    def _form_fields(self, text: str) -> str:
        def repl(m: re.Match[str]) -> str:
            placeholder = FORM_PLACEHOLDER.get(m.group(1).lower())
            value = placeholder or self.name_part(m.group(2), True)
            return m.group(0)[:m.start(2) - m.start(0)] + value
        return FORM_FIELD_RE.sub(repl, text)

    @staticmethod
    def _known(text: str, names: Iterable[str]) -> str:
        words = sorted({n for n in names if len(n) > 1}, key=len, reverse=True)
        if not words:
            return text
        return re.compile(r'\b(?:' + '|'.join(re.escape(w) for w in words) + r')s?\b').sub(NAME, text)

    # ---- the whole text ------------------------------------------------------------------------
    def text(self, text: str, names: Iterable[str] = (), by_customer: bool = False) -> str:
        """``names``: words known to be the customer's name, replaced wherever they occur with that
        capitalisation. ``by_customer``: the customer wrote the text (its sign-off is the customer,
        its greeting the team); otherwise the team wrote it (the greeting is the customer, the
        sign-off the team member and stays)."""
        if not text:
            return text
        text = text.replace('\xa0', ' ')
        holes = [k for k in self.keep_texts if k in text]
        for i, keep in enumerate(holes):
            text = text.replace(keep, '\x00%d\x00' % i)
        text = IBAN_RE.sub(IBAN, text)
        text = EMAIL_RE.sub(lambda m: m.group(0) if lead_rules.domain_of(m.group(0)) in settings.OWN_DOMAINS else EMAIL, text)
        text = PHONE_RE.sub(lambda m: PHONE if _check_phone(m.group(0)) else m.group(0), text)
        text = NUMBER_RE.sub(NUMBER, text)
        text = STREET2_RE.sub(STREET, text)
        text = STREET_RE.sub(STREET, text)
        text = STREET_LOWER_RE.sub(STREET, text)
        text = PLZ_FIELD_RE.sub(lambda m: m.group(1) + ': ' + PLZ, text)
        text = PLZ_RE.sub(PLZ, text)
        text = self._form_fields(text)
        text = self._salutations(text)
        text = self._greetings(text, customer=not by_customer)
        if by_customer:                                  # a reply is signed by the team member
            text = self._sign_off(text, customer=True)
        text = self._known(text, names)
        text = re.sub(r'\[Name\](?:[ \t]+\[Name\])+', NAME, text)
        for i, keep in enumerate(holes):
            text = text.replace('\x00%d\x00' % i, keep)
        return text


def load_keep_texts(path: str = KEEP_FILE) -> list[str]:
    try:
        with open(path, encoding='utf-8') as f:
            return [line.rstrip('\n') for line in f if line.strip() and not line.startswith('#')]
    except OSError:
        return []


def name_words(full_name: str | None, address: str | None, keep: Iterable[str] = ()) -> list[str]:
    """The words of a person's name as they may appear in a text: the display name's words (titles
    and organisation words left out) and the letters of the address's local part, capitalised."""
    words: list[str] = []
    if ORGANISATION_RE.search(full_name or ''):          # a company as sender: its name is no person
        full_name = ''
    for w in re.split(r'[\s,;/()]+', full_name or ''):
        w = w.strip('"\'.')
        if len(w) > 1 and not TITLE_RE.fullmatch(w + '.') and w.lower() not in STOP_LOCAL \
                and not ORGANISATION_RE.search(w) and '@' not in w and re.fullmatch(r"[\w'-]+", w) and not w.isdigit():
            words.append(w)
    local = lead_rules.address_of(address).split('@')[0]
    for w in re.split(r'[._\-+\d]+', local):
        if len(w) >= 4 and w.lower() not in STOP_LOCAL:
            words.append(w.capitalize())
    kept = _lower(keep)
    return [w for w in words if w.lower() not in kept]


def team_names(entries: Iterable[dict[str, Any]]) -> set[str]:
    """First and last names of the team members who wrote the replies."""
    names: set[str] = set()
    for e in entries:
        text = (e.get('author_name') or '') + ' ' + lead_rules.address_of(e.get('author')).split('@')[0]
        names.update(w for w in re.split(r'[\s.@_-]+', text) if len(w) > 1 and w.isalpha())
    return names


def pseudonymize_entry(entry: dict[str, Any], p: Pseudonymizer, full_name: str | None = None,
                       address: str | None = None) -> dict[str, Any]:
    """The corpus entry without the addressee's details: question, answer and subject
    pseudonymised, ``to`` and ``domain`` removed."""
    names = name_words(full_name, address or entry.get('to'), p.keep)
    out = dict(entry)
    out['question'] = p.text(entry.get('question') or '', names, by_customer=True)
    out['answer'] = p.text(entry.get('answer') or '', names)
    out['subject'] = p.text(entry.get('subject') or '', names)
    out.pop('to', None)
    out.pop('domain', None)
    return out


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print(__doc__.strip().split('\n')[-1])
        return 2
    with open(args[0], encoding='utf-8') as f:
        entries = json.load(f)
    p = Pseudonymizer(team_names(entries))
    entries = [pseudonymize_entry(e, p) for e in entries]
    with open(args[0], 'w', encoding='utf-8') as f:
        json.dump(entries, f, ensure_ascii=False, indent=1)
    print('{} Einträge pseudonymisiert: {}'.format(len(entries), args[0]))
    return 0


if __name__ == '__main__':
    sys.exit(main())

# Client for ERPNext

## installation on Debian / Ubuntu:
* download `install-ubuntu.sh` and run `sh install-ubuntu.sh`

## installation on Windows:
* Install [Python](https://www.python.org/downloads/windows/)
* Install the [Xpdf command line tools](https://www.xpdfreader.com/download.html) by unpacking [this zip archive](https://dl.xpdfreader.com/xpdf-tools-win-4.04.zip) into some folder in the PATH, e.g. C:\Users\<your name>\AppData\Local\Microsoft\WindowsApps 
* Install [Git](https://git-scm.com/download/win)
* Install [Firefox](https://www.mozilla.org/firefox/): the client shows the PDF of a pre-invoice in it (found under `C:\Program Files\Mozilla Firefox`; without Firefox the PDF opens with the program Windows has registered for PDFs). On Linux the viewer is evince.
* Open a [terminal](https://en.wikipedia.org/wiki/Windows_Terminal) or [console](https://en.wikipedia.org/wiki/Windows_Console), and in some folder of your choice, enter the following commands:
  * git clone https://github.com/tillmo/erpnext-client.git
  * cd erpnext-client
  * pip3 install -r requirements.txt

You now can start the client with `python3 erpnext.py` (or, in Windows 10, with `erpnext`)

The GUI uses [FreeSimpleGUI](https://github.com/spyoungtech/FreeSimpleGUI), the free fork of PySimpleGUI 4;
existing settings in `~/.config/PySimpleGUI/settings/erpnext.json` keep working.

## features
* GUI for ERPNext bank reconciliation and purchase invoice creation
  * accesses ERPNext via the API
* read in purchase invoices from some companies, store them in ERPNext
  * can be easily extended for more companies
* read in bank statements from some banks, store bank transactions in ERPNext
  * can be easily extended for more banks
* process bank transactions, create journal or payment entries
* submit or delete journal entries, payment entries, purchase invoices
* handle this for multiple companies
* process leads created from incoming e-mails: assign them to lead owners or mark them
  "Do Not Contact" (see below)
* currently, texts are in German only

## leads marked "Do Not Contact"
Frappe reopens a lead on every received e-mail, so leads marked "Do Not Contact" had to be
marked again and again. `lead_dnc_setup.py` installs a check field `custom_nicht_kontaktieren`
on Lead and a server script that keeps flagged leads closed; the client sets the flag when a
lead is marked "Do Not Contact". Run it once per instance (without `--apply` it only reports):

    python3 lead_dnc_setup.py --server URL --key KEY --secret SECRET --apply

The script is idempotent and also flags the leads that were marked manually before.

## sorting leads automatically
`lead_rules.py` decides for each open lead whether it can be marked "Do Not Contact" without
asking: sender domains and addresses on a block list (custom doctype "Lead Absenderregel",
maintained in ERPNext), e-mail domains of suppliers (field `custom_email_domains` on Supplier,
filled from invoice PDFs and updated whenever an invoice is read in) combined with a
transactional subject, and newsletter wording from bulk senders. Everything else is shown in the
dialog, where a suggestion is preselected. Automatic decisions leave a comment on the lead.
Rules with effect "Lead" protect a sender from automatic marking.

`lead_rules_setup.py` installs the doctype and the supplier field, derives the initial block list
from the decisions made so far, extracts the supplier domains and reports with `--backtest` how
the rules would have decided the leads decided manually before a given date:

    python3 lead_rules_setup.py --server URL --key KEY --secret SECRET --backtest
    python3 lead_rules_setup.py --server URL --key KEY --secret SECRET --apply

## contact data and vCard for real leads
When a lead is assigned to a lead owner, `lead_contact.py` extracts name, phone numbers and
address from the lead's e-mails (web form labels, signature, "PLZ Ort" lines; quoted earlier
mails are ignored), shows them in an editable dialog, fills the empty lead fields, creates a
linked Address if there is none, and attaches a vCard (`<lead>.vcf`, private) to the lead.
The lead owners open the lead in the ERPNext app on the phone and tap the vCard to add the
contact. The menu item "Kontaktdaten nachtragen" does the same for existing real leads without
a phone number.

## vCards of assigned leads in Nextcloud (CardDAV)
`vcard_export.py` mirrors the leads assigned to a lead owner into that owner's Nextcloud address
book (`settings.NEXTCLOUD_ADDRESSBOOK`, one book per owner). The phones subscribe to it via
CardDAV (DAVx5 on Android, CardDAV on iOS), so an assigned lead shows up in the contacts without
any import. A lead is exported as soon as it is assigned, even when name, phone number or address
are still missing - the display name then falls back to the e-mail address, and the owner can call
and complete the data later. The lead id is the card's UID, so a later export replaces the card
instead of duplicating it, `CATEGORIES:ERPNext Lead` marks the cards the export manages (other
cards in the book are never touched), and a lead that is no longer assigned or was marked
"Do Not Contact" loses its card again. The client exports at the end of "Leads bearbeiten" and
"Kontaktdaten nachtragen", and on demand via "Lead - vCards exportieren".

Credentials go in once under "Einstellungen - Nextcloud" (URL, the user owning the address books,
and an app password); the address books have to be shared with the lead owners in Nextcloud once.
The same export also runs standalone, e.g. from cron, with the credentials in
NEXTCLOUD_URL, NEXTCLOUD_USER and NEXTCLOUD_PASSWORD:

    python3 vcard_export.py --server URL --key KEY --secret SECRET
    python3 vcard_export.py --server URL --key KEY --secret SECRET --apply --create --delete

Without `--apply` it only reports what it would write. `cron/vcard_export.sh` wraps this for a
cron job on a server: it needs only python3 with `requests` (no GUI - `gui.py` provides headless
stand-ins when tkinter is missing), takes the credentials from
`~/.config/erpnext-client/vcard-export.env` (template `cron/vcard-export.env.example`) and is
meant to run every 15 minutes under `flock`; the crontab line is in the script's header.
On erpnext.bremer-solidarstrom.de it runs as user `docker` from `~/erpnext-client`, logging to
`~/logs/vcard-export.log`, which `cron/logrotate.conf` rotates monthly (twelve months kept).
 
## reading purchase invoices: e-invoice XML, Claude, fixed parsers
`purchase_invoice.parse_invoice` tries, in this order:

1. **Embedded e-invoice** (`einvoice.py`): if the PDF carries a ZUGFeRD / Factur-X / XRechnung XML
   (CII or UBL), totals per VAT rate, line items, shipping charges and the early-payment discount
   are taken from the XML - exact and free. Krannich, Memodo and Wagner Solar already send these.
   Prepayment lines ("Vorkasse", "Anzahlung") are deductions on a final invoice and ignored; if every
   line is one, it is a prepayment invoice (Wagner: "Vorkasse (100%) für 1 Palette Artikelnr. ...")
   and the lines become the items, with article number and quantity taken from the line text and the
   article description and freight lines from the PDF text below the line. Quantities in pallets are
   converted to pieces (`settings.PALLET_SIZE`, 30 modules per pallet) for every reader.
2. **Claude** (`claude_parser.py`): otherwise, if an Anthropic API key is configured, the PDF goes to
   Claude as a document (text and page images, so scans work too) and the answer is forced into the
   client's purchase-data schema; totals are checked arithmetically with one correction round. The
   key is entered under "Einstellungen - Claude" in the menu, passed once with `--claude-key KEY`
   (stored in the settings like the ERPNext key) or set as `ANTHROPIC_API_KEY`; the model can be
   overridden there as well or with `--claude-model` (default `settings.CLAUDE_MODEL`). Roughly
   2-5 cents per invoice. Clearing the key falls back to the parsers below.
3. The supplier-specific text parsers and the generic parser as before. (The Google Document AI
   processor used until September 2026 has been shut down and removed from the client.)

The confirmation dialog stays in every case. Both new paths fill the invoice via
`PurchaseInvoice.apply_purchase_data`; the supplier printed on the invoice is matched to the
ERPNext suppliers by VAT id or by name, tolerating legal forms and address suffixes in the
ERPNext name (`Api.find_supplier`). Claude additionally gets the list of ERPNext supplier names
as a cached part of the prompt and returns the matching name directly.

## micro inverters: item by the number of modules
When a stock-relevant invoice is read in (PreRechnung or PDF), a line that is a micro inverter gets its
ERPNext item from its nominal power instead of the item dialog (`supplier_item.micro_inverter_code`,
items in `settings.MICRO_INVERTER_ITEMS`): below 800 W "Wechselrichter für 1 Modul", from 800 W
"Balkonwechselrichter für 2 Module", from 1200 W "Balkonwechselrichter für 3-4 Module". An inverter
throttled to 800 W counts with its nominal power ("HMS 1600W gedrosselt auf 800W" is one for 3-4
modules), so the largest wattage in the line decides; Wp of modules does not count. A line is a
micro inverter if it says so (Mikro-/Micro-/Modul-/Balkonwechselrichter, Microinverter) or names a
Hoymiles model (HMS-1600-4T, whose number is the power). The rule comes before the supplier article
numbers learned earlier. Lines that start with an accessory, a throttling service, a kit or a storage
system and only mention the inverter afterwards ("Anschlusskabel ... für Mikrowechselrichter"), and
lines without a recognisable power, go to the item dialog as before.

## mails that stall the lead import (Frappe 14)
Frappe 14 stops the whole mail pull when a mail embeds an image Pillow cannot decode ("Truncated
File Read" in the Error Log), until that mail is moved out of the inbox by hand. `cron/mail_quarantine.py`
checks the new inbox mails shortly before every pull - inside the ERPNext backend container, with
the Pillow Frappe uses - and moves mails with a broken embedded image to the folder "Fehlerhaft";
`cron/mail_quarantine.sh` wraps it for cron (credentials in `~/.config/erpnext-client/mail-quarantine.env`,
template `cron/mail-quarantine.env.example`, log in `~/logs/mail-quarantine.log`). Frappe 15 catches
the error itself, so the job can go with the update.

## account suggestions for bank transactions
When a bank transaction is booked against an account, `bank.score_accounts` ranks the accounts of
the company from the booked journal entries: the purpose is cleaned of SEPA references, IBAN/BIC,
dates and amounts, compared with the purposes of all earlier entries (the whole history is loaded
at start), with a bonus for the same counterparty IBAN and the same amount; each account counts
with its best entry. Keyword rules in `settings.ACCOUNT_KEYWORDS` (regex -> account number, e.g.
"spende" -> 2502, "mitgliedsbeitrag" -> 4380) add to the score of their account, which covers the
one-off bookings the history cannot know. The dialog shows the suggestions first with their score
and preselects an open invoice or bank transaction with exactly the amount, otherwise the best
suggestion. Backtest on the 2026 entries: 94% first suggestion right, 96% within three (before:
78%, as only the last 100 account rows were loaded).

"Banktransaktionen einzeln" first collects the transactions that can be booked without asking
(`bank.automatic_account`): recurring ones (at least three earlier entries of the same counterparty,
nine of ten on the same account, one of them with exactly this amount - rent, insurance, car
sharing, fees) and those with a single suggestion rated 100 %. They are booked in one go after a
confirmation checklist in which single ones can be unticked; the rest is asked one by one as
before. Backtest on the 2026 entries: 40% recurring (no errors) plus 33% at 100 % (3 errors, all
manual tax corrections that never come from the bank).

## server and client scripts in ERPNext
Four rules run in ERPNext itself and are kept as reference copies in `server_scripts/` (see the
README there): the income account of every sales invoice item follows the business and the VAT of
the invoice, purchase invoices with stock items but without stock update are refused, the
sales invoice form ticks Balkonmodul when SBKW is ticked, which sets project, stock update, VAT
and payment terms, and newsletter sign-ups are filtered. The website's sign-up form calls the
guest endpoint, so it stays open; bots fill the form with strangers' addresses (always from
English browsers) and scanners probe it with reserved example and test domains. Until the form
has a CAPTCHA, only sign-ups from German browsers to real domains get a confirmation mail.

## reply corpus: the team's own answers as examples for Claude
The central inbox gets a copy of every mail the team sends, so ERPNext holds the team's replies
to customers and suppliers as Communications, each linked by In-Reply-To to the mail it answers.
`reply_corpus.py --server URL --key KEY --secret SECRET` pairs them: a team reply (sender in
`settings.OWN_DOMAINS`) with the external mail it answers, both without quoted mails and without
the signature; internal mails, forwards, replies to automatic senders and empty replies are left
out. Before a pair is stored, `reply_pseudonym.py` replaces the customer's details by placeholders:
e-mail addresses outside the own domains ([E-Mail]), phone numbers ([Telefon]), IBANs, numbers of
seven digits or more ([Nummer]), street and house number ([Straße Nr.]), postal codes ([PLZ], the
town stays) and names ([Name]: the sender's name, everyone addressed as Herr/Frau, greeting lines,
the name lines under the closing, web form fields such as "Name:"); the addressee is dropped. Team
members keep their names, and texts listed in `mytools/pseudonym-keep.txt` (the own address) are
never touched. The pairs, with author, date, lead, Communication names and supplier, go to
`mytools/reply-corpus.json` (the private mytools repository, never this one: the result is
pseudonymous, not anonymous). They are the material for drafting replies in the team's words: the
most similar earlier pairs serve as examples in the prompt. `python3 reply_pseudonym.py FILE`
pseudonymises an existing corpus file in place. First run on 2026-11-05: 4245 pairs from 7506 team
mails since 2024; pseudonymised since 2026-11-09.

## knowledge file for replies: drafted by Claude from the corpus
`reply_knowledge.py` sends a stratified sample of the corpus (default 250 pairs since 2025, no
author above 70 %, 15 % supplier pairs) to Claude and writes `mytools/reply-knowledge.md`: tone
and form per author, facts and standard details with the date they stem from, model answers per
kind of request, what the team asks back, and a checklist of outdated or contradictory points.
A draft that hits the output limit is continued automatically (`--resume` continues an earlier
cut-off file). Greeting lines in model answers are reduced to "[Vorname]"; the team reads the
draft, corrects it and removes any remaining personal detail before it is used. The first draft
(2026-11-05, 250 pairs, two rounds) cost about 390k input and 38k output tokens.

## reply drafts in Thunderbird
"Lead - Antwort entwerfen" (`reply_draft.py`) offers the newest incoming mail of every external
sender of the last three weeks. For the chosen mail the client collects the conversation with that
sender from ERPNext (mails sent by or to the address, quotes and signatures stripped), the two or
three model answers of the knowledge file that match the request and the four most similar pairs
of the reply corpus, and asks Claude for the reply in the user's words. The draft opens as a new
mail in Thunderbird (`thunderbird -compose` with recipient, subject, the text as HTML
paragraphs in the standard font, and the quoted original) and is edited and sent there;
Thunderbird's command line cannot set In-Reply-To, so the reply threads by subject. The stable parts of the knowledge file (tone, facts, what to ask back)
go as a cached system prompt, so a draft costs roughly 25k input tokens, a few cents. Settings
under "Einstellungen - Antworten": own sender address (the Thunderbird identity; it also selects
the own earlier replies as examples), optional name for the closing, Thunderbird program. The
knowledge file and the corpus come from the private mytools repository, cloned as `mytools/`
inside the client directory.

## Thunderbird add-on: reply drafts without the client
`thunderbird-addon/` is a MailExtension with the same logic as "Antwort entwerfen": a button in
the message header fetches the conversation with the sender from ERPNext, the knowledge file and
the reply corpus (private files in the ERPNext folder "Home/Antworten", uploaded with
`reply_material_upload.py`), asks Claude and opens the draft as a proper reply (In-Reply-To,
quote and signature by Thunderbird). It needs only Thunderbird, an ERPNext API key and a Claude
key, see `thunderbird-addon/README.md` (German, for the team). `thunderbird-addon/build.sh`
packs the `.xpi`; `node --test thunderbird-addon/test/material.test.mjs thunderbird-addon/test/claude.test.mjs` tests the logic.

The button asks for optional instructions for this one reply ("propose Tuesday 2 pm"); what they
state counts as checked. Whatever Claude leaves for the team to settle stands in square brackets
and is shown bold, larger and red on yellow, with a count in the red box above the draft. In the
reply window "Entwurf anpassen" reworks the draft as it stands after a further instruction, or
stores a remark on the drafts in general as a hint of the team: a public Note in ERPNext titled
"Antwortentwurf-Hinweis <date> <name>", with the draft it was made on as context below a marker
line. All open hints go into every prompt (not the context) and take precedence over the
knowledge file. `reply_feedback.py --server URL --key KEY --secret SECRET [--context]` lists
them; once they are worked into the knowledge file and that is uploaded, `--close NAME …` renames
the Notes to "Erledigt: …" and the add-on stops sending them.

## VAT transfers (SKR03)
Per SKR03 the input VAT accounts (1571, 1576, 1577) and the output VAT accounts (1771, 1776,
1787) are transferred to 1780 "Umsatzsteuer-Vorauszahlung" at the end of every declaration
period; the payment or refund from the tax office then clears 1780. `vat_catchup.py` catches up
the transfers that are missing since 2023: every quarter from 2024 on at its quarter end to 1780,
and everything before 2024 in one entry dated 2024-01-01 to 1791 "Umsatzsteuer frühere Jahre" -
the periods before 2024 cannot be reconstructed quarter by quarter (a catch-up transfer in the
first quarter of 2023 mixed periods, the advance payments on 1718 shifted VAT across the year
boundary) and the fiscal years up to 2023 are closed by Period Closing Vouchers.

The menu item "USt-Voranmeldung" (Steuer) sums the input VAT of the quarter without these
transfers, so it shows the full amount for the declaration even after the quarter was transferred.

    python3 vat_catchup.py --server URL --key KEY --secret SECRET
    python3 vat_catchup.py --server URL --key KEY --secret SECRET --apply [--submit]

Without `--apply` it only reports. `--apply` creates drafts, `--submit` books them as well. The
script is idempotent (a period whose entry exists is skipped), covers all companies with VAT
balances unless `--company` restricts it, and stops at the last completed quarter unless
`--until 2026-Q3` says otherwise. What is left on 1780 and 1791 afterwards is the reconciliation
with the tax office's account, which the tax advisor has to do.

## mytools
* the `mytools/` directory holds private helper scripts, kept in a separate non-public repository
* it is not needed for using the client: no code in this repository depends on it, and the directory is git-ignored here

## running tests
The test suite lives in `tests/` and is split into offline tests (no ERPNext needed),
read-only tests against an ERPNext instance, and write tests against a dedicated test instance:

    python3 -m pytest tests/offline

See [tests/README.md](tests/README.md) for the environment variables that enable the online
tests, for the safety measures (no GUI dialogs, read-only guard, automatic cleanup) and for the
list of known findings documented as `xfail`.



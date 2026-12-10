# ERPNext Antwortentwurf – Thunderbird-Add-on

Ein Knopf „Antwort entwerfen“ in der Nachrichtenansicht. Er holt den bisherigen Mailverlauf mit
dem Absender aus ERPNext, die Wissensdatei und ähnliche frühere Antworten des Teams, lässt Claude
eine Antwort im eigenen Tonfall entwerfen und öffnet sie als normale Antwort-Mail (mit
In-Reply-To, Zitat und Signatur wie gewohnt). Der Entwurf wird wie jede Mail gelesen,
nachbearbeitet und gesendet; nichts geht automatisch raus.

## Voraussetzungen

- Thunderbird 128 oder neuer.
- Ein ERPNext-Benutzer mit API-Zugang: in ERPNext oben rechts „Meine Einstellungen“, Abschnitt
  „API-Zugang“, „Schlüssel erzeugen“. API Key und API Secret notieren.
- Ein Anthropic-API-Schlüssel (console.anthropic.com).
- In ERPNext müssen die Wissensdatei und der Antwortkorpus als private Dateien im Ordner
  „Home/Antworten“ liegen. Das erledigt `reply_material_upload.py` aus dem Client (einmalig und
  nach jeder Änderung der Wissensdatei).

## Installation

1. `thunderbird-addon/build.sh` erzeugt `antwortentwurf.xpi` (oder den Ordnerinhalt selbst als
   ZIP packen und in `.xpi` umbenennen).
2. Thunderbird: Menü „Add-ons und Themes“, Zahnrad, „Add-on aus Datei installieren“, die `.xpi`
   wählen. Alternativ zum Ausprobieren ohne Paket: „Add-ons debuggen“, „Temporäres Add-on laden“,
   die `manifest.json` wählen.
3. In den Add-on-Einstellungen eintragen: ERPNext-Server, API-Schlüssel und -Secret,
   Anthropic-Schlüssel, eigene Absenderadresse (sie wählt die eigenen früheren Antworten als
   Beispiele), optional Modell und Vorname. „Speichern“ fragt einmal nach der Erlaubnis, den
   ERPNext-Server anzusprechen. „Verbindung testen“ prüft Zugang und Wissensdatei, „Wissensdatei
   neu laden“ holt sie sofort (sonst wird einmal täglich auf eine neue Fassung geprüft).

## Benutzung

Mail öffnen, in der Kopfzeile der Nachricht auf „Antwort entwerfen“ klicken. Es erscheint ein
kleines Feld für Vorgaben zu dieser einen Antwort, etwa „Termin am Dienstag um 14 Uhr vorschlagen“
oder „freundlich absagen, wir sind bis März ausgebucht“. Die Eingabetaste startet den Entwurf
(Umschalt+Eingabe macht eine neue Zeile); ohne Vorgaben entsteht der übliche Entwurf. Was in den
Vorgaben steht, gilt für Claude als geprüft. Solange der Entwurf entsteht, heißt der Knopf
„Entwurf läuft …“; nach 10 bis 30 Sekunden öffnet sich das Antwortfenster mit dem Entwurf über
dem zitierten Original. Gibt es neuere Mails des Absenders in ERPNext, die der Entwurf nicht
kennt, steht ein roter Hinweis darüber.

Was Claude nicht weiß und das Team vor dem Senden klären muss, steht im Entwurf in eckigen
Klammern, etwa [bitte prüfen: Liefertermin]. Diese Stellen sind fett, größer und rot auf gelb
gesetzt, und der rote Kasten über dem Entwurf nennt ihre Zahl. Die Hervorhebung ist normale
Formatierung: Wer die Klammer durch die richtige Angabe ersetzt, löscht am besten die ganze
markierte Stelle und schreibt neu, sonst bleibt der neue Text gelb.

### Entwurf anpassen

Im Antwortfenster gibt es den Knopf „Entwurf anpassen“ mit zwei Feldern:

- **Diese Antwort anpassen:** eine Vorgabe eintragen („kürzer“, „den Preis für 4 Module nennen:
  1.150 €“) und „Neu entwerfen“ drücken. Claude überarbeitet den Entwurf, wie er gerade im
  Fenster steht, eigene Änderungen eingeschlossen, und ersetzt ihn. Zitat und Signatur bleiben.
  Das geht auch in einer Antwort, die man selbst begonnen hat: dann zählt der Text über dem Zitat
  als Entwurf. Das Fenster muss im HTML-Modus sein.
- **Hinweis für alle künftigen Entwürfe:** eine allgemeine Rückmeldung eintragen („Bei
  Balkonkraftwerken nicht nach dem Zählerschrank fragen“) und „Hinweis speichern“ drücken. Der
  Hinweis gilt ab dem nächsten Entwurf für das ganze Team. Bitte allgemein formulieren und keine
  Kundennamen nennen.

Ein Hinweis wird in ERPNext als öffentliche Notiz gespeichert (Titel „Antwortentwurf-Hinweis
Datum Name“), zusammen mit dem Entwurf, zu dem er geschrieben wurde. Alle offenen Hinweise gehen
bei jedem Entwurf an Claude, der Entwurf aus der Notiz nicht. Sie haben Vorrang vor Wissensdatei
und Beispielen; bei Widersprüchen gilt der jüngere. Ansehen, korrigieren und löschen lassen sie
sich in ERPNext unter „Notiz“ (der Link steht im Feld). Wer die Wissensdatei pflegt, arbeitet
die Hinweise von Zeit zu Zeit dort ein und schließt sie mit `reply_feedback.py` aus dem Client;
dann heißen sie „Erledigt: …“ und werden nicht mehr mitgeschickt. Mehr als 40 Hinweise oder
6.000 Zeichen gehen nicht mit, die ältesten fallen zuerst weg.

Schlägt etwas fehl (fehlende Einstellung, Absender ist das Team, ERPNext oder Claude nicht
erreichbar, Zeitüberschreitung), öffnet sich ebenfalls das Antwortfenster, mit der Fehlermeldung
im roten Kasten statt eines Entwurfs. ERPNext-Aufrufe brechen nach 60 Sekunden ab (Dateien nach
5 Minuten), der Claude-Aufruf nach 3 Minuten. Einzelheiten stehen in der Konsole des Add-ons:
„Add-ons und Themes“, Zahnrad, „Add-ons debuggen“ (oder `about:debugging` in der Adresszeile),
beim Add-on „Untersuchen“, Reiter „Konsole“. Der Knopf ist nur für Mails von außen gedacht;
interne Mails und Automaten lehnt er ab. Mails des Webformulars kommen von der eigenen
Adresse mit der Kundenadresse im Reply-To; die zählt dann als Absender, so wie in ERPNext.

Die Antwort geht von der eingestellten Absenderadresse an den Absender der Mail (bei
Webformular-Mails an die Reply-To-Adresse), auch wenn Thunderbird die Mail wegen moin@ für eine
eigene gesendete Mail hält. Dafür braucht das Add-on Lesezugriff auf die Konten (Identitäten).

Anhänge der Mail gehen mit: bis zu sechs Fotos (auf 1568 Pixel verkleinert, kleine Bilder wie
Logos bleiben weg) und bis zu zwei PDFs bis 10 MB. Alle Anhänge stehen mit Namen im Prompt, damit
der Entwurf nicht erbittet, was schon da ist. Ein Foto kostet grob 1.500 Eingabe-Tokens, eine
PDF-Seite ähnlich viel.

Ein temporär geladenes Add-on verschwindet beim Beenden von Thunderbird; nach Änderungen am
Code genügt dort „Neu laden“. Die Einstellungen bleiben erhalten. Ein aus der Datei
installiertes Add-on bleibt, aktualisiert sich aber nicht selbst: eine neue Fassung wird auf
demselben Weg noch einmal installiert.

## Was an Claude geht und was es kostet

Stilregeln, Fakten und Rückfragen der Wissensdatei als gecachter System-Prompt, die offenen
Hinweise des Teams, die Vorgaben für diese Antwort, dazu die zwei bis
drei passenden Musterantworten, die vier ähnlichsten früheren Anfrage-Antwort-Paare, die letzten
zwölf Mails mit dem Absender (ohne Zitate und Signaturen), die Mail selbst und ihre Fotos und PDFs.
Rund 20.000 bis 30.000 Eingabe-Tokens, ein paar Cent pro Entwurf; der Verbrauch steht in der
Konsole des Add-ons. Claude denkt vor der Antwort nach (bei Fotos einige tausend Ausgabe-Tokens,
etwa 2 bis 5 Cent); das Limit liegt bei 8.000 Ausgabe-Tokens, ein abgeschnittener Entwurf wird im
roten Kasten gemeldet.
Anthropic trainiert laut API-Bedingungen nicht mit diesen Daten. Die Beispielpaare aus dem Korpus sind
pseudonymisiert: Namen, Adressen, Telefonnummern und Kontonummern früherer Kund*innen stehen dort
nur als Platzhalter ([Name], [Telefon] …). Die aktuelle Mail und der Verlauf mit der Absenderin gehen
im Klartext an Claude, denn darauf soll die Antwort eingehen.

## Entwicklung

- `lib/material.js`: reine Logik (Zitate entfernen, Wissensdatei zerlegen, Auswahl, Prompt,
  HTML), 1:1 aus `reply_corpus.py` und `reply_draft.py` des Clients übertragen.
- `lib/erpnext.js`: REST-Zugriff und Zwischenspeicher für Wissensdatei und Korpus.
- `lib/claude.js`: der Aufruf der Messages-API.
- `lib/composedoc.js`: den Entwurf im HTML des Antwortfensters finden und ersetzen.
- `background.js`: die Arbeit hinter den Knöpfen; `popup.*`: Vorgaben beim Entwerfen;
  `compose.*`: „Entwurf anpassen“ im Antwortfenster; `options.*`: Einstellungen.
- Tests: `node --test thunderbird-addon/test/material.test.mjs thunderbird-addon/test/claude.test.mjs`.

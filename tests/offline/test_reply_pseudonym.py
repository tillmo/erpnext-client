"""Tests for reply_pseudonym.py: placeholders for the personal details in corpus texts."""
from __future__ import annotations

import json
from pathlib import Path

import reply_pseudonym as rp

TEAM = {"Mia", "Muster", "Ole", "Beispiel"}


def p(keep_texts: list[str] | None = None) -> rp.Pseudonymizer:
    return rp.Pseudonymizer(TEAM, keep_texts or [])


class TestContactDetails:
    def test_external_addresses_only(self) -> None:
        text = "Schreib an anna@example.org oder an mia.muster@bremer-solidarstrom.de."
        assert p().text(text) == "Schreib an [E-Mail] oder an mia.muster@bremer-solidarstrom.de."

    def test_phone_numbers_not_dates(self) -> None:
        text = "Tel. 0421 12 34-5 67, mobil +49 (0) 171 1234567, am 23.09.2024 um 08.00 - 10.00 Uhr, Termin 16.5. 14 Uhr"
        assert p().text(text) == "Tel. [Telefon], mobil [Telefon], am 23.09.2024 um 08.00 - 10.00 Uhr, Termin 16.5. 14 Uhr"

    def test_iban_and_long_numbers(self) -> None:
        text = "IBAN DE02 1203 0000 0000 2020 51, Zähler 1ISK0012345678, Kundennummer 12345678, Rechnung 2024-00082"
        assert p().text(text) == "IBAN [IBAN], Zähler 1ISK[Nummer], Kundennummer [Nummer], Rechnung 2024-00082"

    def test_streets_and_postcodes(self) -> None:
        text = ("Musterstr. 15, 28203 Bremen; Konsul-Beispiel-Str. 41; Am Wall 172/173, 28195 Bremen; "
                "Schongauer Str. 7; Alter Postweg 59 b\nBeispielstraße\n131-137\nin der musterstr. 33")
        assert p().text(text) == ("[Straße Nr.], [PLZ] Bremen; [Straße Nr.]; [Straße Nr.], [PLZ] Bremen; "
                                  "[Straße Nr.]; [Straße Nr.]\n[Straße Nr.]\nin der [Straße Nr.]")

    def test_quantities_are_no_house_numbers(self) -> None:
        text = "auf dem Weg 3 Module, Im Zeitfenster\n15 Uhr, 2 kWp, PLZ: 28215, Platz 2 der Liste"
        assert p().text(text) == "auf dem Weg 3 Module, Im Zeitfenster\n15 Uhr, 2 kWp, PLZ: [PLZ], Platz 2 der Liste"

    def test_kept_text_survives(self) -> None:
        text = "Abholung in der Schongauer Str. 7, 28219 Bremen; Lieferung an Musterweg 3."
        assert p(["Schongauer Str. 7, 28219 Bremen"]).text(text) == \
            "Abholung in der Schongauer Str. 7, 28219 Bremen; Lieferung an [Straße Nr.]."


class TestNames:
    def test_salutations(self) -> None:
        assert p().text("Hallo Herr Dr. Meier, Frau Schulze-Lehmann und Herr\nFischer") == \
            "Hallo Herr Dr. [Name], Frau [Name] und Herr [Name]"
        assert p().text("Herr Muster hat gesagt") == "Herr Muster hat gesagt"   # team member

    def test_greeting_in_customer_mail_keeps_the_team(self) -> None:
        text = "Hallo Mia,\nich hätte eine Frage.\nViele Grüße\nAnna Meier"
        assert p().text(text, by_customer=True) == "Hallo Mia,\nich hätte eine Frage.\nViele Grüße\n[Name]"

    def test_greeting_in_reply_addresses_the_customer(self) -> None:
        text = "Hi Max Mustermann und Erika,\nja das geht.\nLG\nMia"
        assert p().text(text) == "Hi [Name] und [Name],\nja das geht.\nLG\nMia"
        assert p().text("Lieber Herr Beispiel!\nAnbei.") == "Lieber Herr [Name]!\nAnbei."   # a reply greets the customer
        assert p().text("Hallo Mia Meier,\nmoin.") == "Hallo [Name],\nmoin."   # a customer with a team first name

    def test_greetings_without_names(self) -> None:
        for line in ("Sehr geehrte Damen und Herren,", "Hallo zusammen,", "Liebe Grüße", "Moin Zusammen,",
                     "Hallo, Wie geht es?", "Guten Tag, ich habe eine Frage", "Hallo liebes Team,"):
            assert p().text(line) == line, line
        assert p().text("hey erika,\nmoin.", by_customer=True) == "hey [Name],\nmoin."
        assert p().text("Hallo lieber Max,") == "Hallo lieber [Name],"

    def test_sign_off(self) -> None:
        assert p().text("Danke.\nVG Erika", by_customer=True) == "Danke.\nVG [Name]"
        assert p().text("Danke.\nMit freundlichen Grüßen\nDr. Max Mustermann\nGeschäftsführer", by_customer=True) == \
            "Danke.\nMit freundlichen Grüßen\nDr. [Name]\nGeschäftsführer"
        assert p().text("Passt.\nLG\nErika und Max", by_customer=True) == "Passt.\nLG\n[Name] und [Name]"
        assert p().text("Beste Grüße\nMax Mustermann\nmusterfirma", by_customer=True) == \
            "Beste Grüße\n[Name]\nmusterfirma"
        assert p().text("ok.\nBeste Grüße\nChris") == "ok.\nBeste Grüße\nChris"      # the team signs its reply
        assert p().text("Hallo Herr Dr.\nMeier, Frau Anna ten Brink", by_customer=True) == "Hallo Herr Dr. [Name], Frau [Name]"
        assert p().text("Ruf an: 0 173 - 16 90 757", by_customer=True) == "Ruf an: [Telefon]"
        assert p().text("Danke!\nBeispiel Solar GmbH\nBremen", by_customer=True) == "Danke!\nBeispiel Solar GmbH\nBremen"

    def test_form_fields(self) -> None:
        text = "Von: Max Mustermann\nE-Mail: max@example.org\nTelefon: 0171 1234567\nStraße/Nr: Musterweg 3\nOrt: Bremen\nNachricht: Hallo"
        assert p().text(text, by_customer=True) == \
            "Von: [Name]\nE-Mail: [E-Mail]\nTelefon: [Telefon]\nStraße/Nr: [Straße Nr.]\nOrt: Bremen\nNachricht: Hallo"
        assert p().text("Geschäftsführer: Max Mustermann, Erika Musterfrau und Anna Meier") == \
            "Geschäftsführer: [Name], [Name] und [Name]"

    def test_known_names_everywhere(self) -> None:
        text = "Hallo, hier ist Max Mustermann, Mustermanns Balkon ist 3 m breit."
        names = rp.name_words("Max Mustermann", "mustermann1779@example.org", TEAM)
        assert names == ["Max", "Mustermann", "Mustermann"]
        assert p().text(text, names, by_customer=True) == "Hallo, hier ist [Name], [Name] Balkon ist 3 m breit."
        assert rp.name_words("Dr. Anna Müller", "dr.anna.mueller@example.org") == ["Anna", "Müller", "Anna", "Mueller"]
        assert rp.name_words("Beispiel Solar GmbH", "kontakt@beispiel-solar.example") == []

    def test_team_names(self) -> None:
        entries = [{"author": "mia.muster@bremer-solidarstrom.de", "author_name": "Mia Muster"},
                   {"author": "ole.beispiel@bremer-solidarstrom.de", "author_name": ""}]
        assert rp.team_names(entries) == {"Mia", "Muster", "mia", "muster", "ole", "beispiel"}


class TestEntry:
    def test_entry(self, tmp_path: Path) -> None:
        entry = {"reply": "r1", "parent": "p1", "author": "mia.muster@bremer-solidarstrom.de", "author_name": "Mia Muster",
                 "to": "anna.meier@example.org", "domain": "example.org", "subject": "Re: Anfrage Anna Meier",
                 "question": "Hallo Mia,\nmeine Nummer: 0171 1234567.\nLG Anna", "answer": "Hallo Anna,\nich rufe an.\nLG Mia"}
        out = rp.pseudonymize_entry(entry, p(), "Anna Meier", "anna.meier@example.org")
        assert "to" not in out and "domain" not in out
        assert out["subject"] == "Re: Anfrage [Name]"
        assert out["question"] == "Hallo Mia,\nmeine Nummer: [Telefon].\nLG [Name]"
        assert out["answer"] == "Hallo [Name],\nich rufe an.\nLG Mia"
        path = tmp_path / "corpus.json"
        path.write_text(json.dumps([entry]), encoding="utf-8")
        assert rp.main([str(path)]) == 0
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved[0]["answer"] == "Hallo [Name],\nich rufe an.\nLG Mia" and "to" not in saved[0]

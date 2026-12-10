"""Tests for reply_feedback.py: the team's hints on the reply drafts as ERPNext Notes."""
from __future__ import annotations

from pathlib import Path

import pytest

import reply_feedback as rf
from tests.support.fakes import FakeFrappeClient

CONTENT = ('<p>Nicht nach dem Zählerschrank fragen.<br>Immer duzen.</p>'
           '<p>--- Kontext (nicht Teil des Hinweises) ---<br>Betreff: Re: Anfrage<br>Entwurf …</p>')


@pytest.fixture
def notes(fake_api: FakeFrappeClient) -> FakeFrappeClient:
    fake_api.add("Note", name="n2", title="Antwortentwurf-Hinweis 2026-12-10 09:00 Ole", public=1, owner="ole@example.org",
                 creation="2026-12-10 09:00:00", content="<p>Preise immer brutto.</p>")
    fake_api.add("Note", name="n1", title="Antwortentwurf-Hinweis 2026-12-09 14:03 Mia", public=1, owner="mia@example.org",
                 creation="2026-12-09 14:03:00", content=CONTENT)
    fake_api.add("Note", name="n0", title="Erledigt: Antwortentwurf-Hinweis 2026-12-01 08:00 Mia", public=1,
                 creation="2026-12-01 08:00:00", content="<p>alt</p>")
    fake_api.add("Note", name="x", title="Einkaufsliste", public=1, creation="2026-12-02 08:00:00", content="<p>Kaffee</p>")
    return fake_api


def test_constants_match_the_addon() -> None:
    source = (Path(rf.__file__).parent / "thunderbird-addon" / "lib" / "material.js").read_text(encoding="utf-8")
    assert "FEEDBACK_PREFIX = '{}'".format(rf.PREFIX) in source
    assert "FEEDBACK_MARK = '{}'".format(rf.MARK) in source


def test_open_hints(notes: FakeFrappeClient) -> None:
    hints = rf.open_hints()
    assert [h["name"] for h in hints] == ["n1", "n2"]
    assert hints[0]["text"] == "Nicht nach dem Zählerschrank fragen.\nImmer duzen."
    assert hints[0]["context"] == "Betreff: Re: Anfrage\nEntwurf …"
    assert hints[1]["text"] == "Preise immer brutto." and hints[1]["context"] == ""


def test_listing(notes: FakeFrappeClient) -> None:
    text = rf.listing(rf.open_hints())
    assert text.startswith("n1  Antwortentwurf-Hinweis 2026-12-09 14:03 Mia  (mia@example.org)\nNicht nach dem Zählerschrank fragen.")
    assert "Entwurf …" not in text
    assert "    Betreff: Re: Anfrage\n    Entwurf …" in rf.listing(rf.open_hints(), with_context=True)
    assert rf.listing([]) == "Keine offenen Hinweise."


def test_close(notes: FakeFrappeClient) -> None:
    assert rf.close(["n1"]) == ["Erledigt: Antwortentwurf-Hinweis 2026-12-09 14:03 Mia"]
    assert [h["name"] for h in rf.open_hints()] == ["n2"]
    assert notes.docs("Note")["n1"]["content"] == CONTENT
    with pytest.raises(ValueError):
        rf.close(["x"])
    with pytest.raises(ValueError):
        rf.close(["n1"])

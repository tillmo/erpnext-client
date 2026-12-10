"""The team's hints on the reply drafts: list them, close those worked into the knowledge file.

In the Thunderbird add-on ("Entwurf anpassen" in the reply window) a colleague can store a remark
on the drafts in general. It becomes a public Note in ERPNext, titled "Antwortentwurf-Hinweis
<date> <name>", and the add-on sends all such Notes with every prompt. The Note also holds the
draft the remark was made on, below a marker line; that context is for whoever edits the
knowledge file. This script prints the open hints. Once a hint is part of the knowledge file
(edit it, then ``reply_material_upload.py``), ``--close`` renames its Note to "Erledigt: ...",
so the add-on stops sending it and the Note stays as a record.

Usage:
    python3 reply_feedback.py --server URL --key KEY --secret SECRET [--context] [--close NAME ...]
"""
from __future__ import annotations

import argparse
import sys
from typing import Any

import utils
from api import Api
from frappeclient import FrappeClient

PREFIX = 'Antwortentwurf-Hinweis'                        # as in thunderbird-addon/lib/material.js
MARK = '--- Kontext (nicht Teil des Hinweises) ---'
CLOSED = 'Erledigt: '


def open_hints() -> list[dict[str, Any]]:
    """The open hints, oldest first: {name, title, owner, creation, text, context}."""
    rows = Api.api.get_list('Note', fields=['name', 'title', 'owner', 'creation', 'content'],
                            filters=[['title', 'like', PREFIX + '%']], order_by='creation asc', limit_page_length=500)
    for row in rows:
        text, _, context = utils.html_to_text(row.pop('content', None) or '').partition(MARK)
        row['text'], row['context'] = text.strip(), context.strip()
    return rows


def close(names: list[str]) -> list[str]:
    """Rename the Notes' titles so that they no longer count as open; returns the new titles."""
    titles = []
    for name in names:
        note = Api.api.get_doc('Note', name)
        if not (note.get('title') or '').startswith(PREFIX):
            raise ValueError('{} ist kein offener Hinweis: {}'.format(name, note.get('title')))
        note['title'] = CLOSED + note['title']
        Api.api.update(note)
        titles.append(note['title'])
    return titles


def listing(hints: list[dict[str, Any]], with_context: bool = False) -> str:
    if not hints:
        return 'Keine offenen Hinweise.'
    blocks = []
    for h in hints:
        block = '{}  {}  ({})\n{}'.format(h['name'], h['title'], h.get('owner') or '', h['text'])
        if with_context and h['context']:
            block += '\n    ' + h['context'].replace('\n', '\n    ')
        blocks.append(block)
    return '\n\n'.join(blocks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    parser.add_argument('--server', required=True)
    parser.add_argument('--key', required=True)
    parser.add_argument('--secret', required=True)
    parser.add_argument('--context', action='store_true', help='also print the draft each hint was made on')
    parser.add_argument('--close', nargs='+', metavar='NAME', help='names of the Notes that are worked in')
    args = parser.parse_args(argv)
    Api.api = FrappeClient(args.server, api_key=args.key, api_secret=args.secret)
    if args.close:
        for title in close(args.close):
            print('geschlossen:', title)
        return 0
    print(listing(open_hints(), args.context))
    return 0


if __name__ == '__main__':
    sys.exit(main())

// The draft inside the HTML of a reply window. Works on a parsed document only (no Thunderbird
// API), so that it can be tried in any browser.

import { draftText, DRAFT_ID, HINT_CLASS } from './material.js';

const BELOW_DRAFT = '.moz-cite-prefix, blockquote[type="cite"], .moz-signature, .moz-forward-container';

// The draft block written by the add-on; without one (a reply the user began by hand, or the block
// was deleted) what stands above Thunderbird's quote and signature counts as the draft so far.
// Returns {block, nodes, text}: the block or null, else the nodes above the quote, and the text
// without the red hint boxes.
export function draftIn(doc) {
  const block = doc.getElementById(DRAFT_ID);
  if (block) {
    const copy = block.cloneNode(true);
    copy.querySelectorAll('.' + HINT_CLASS).forEach(n => n.remove());
    return { block, nodes: [], text: draftText(copy.innerHTML) };
  }
  const nodes = [];
  for (const n of Array.from(doc.body.childNodes)) {
    if (n.nodeType === 1 && n.matches(BELOW_DRAFT)) break;
    nodes.push(n);
  }
  const holder = doc.createElement('div');
  nodes.forEach(n => holder.appendChild(n.cloneNode(true)));
  return { block: null, nodes, text: draftText(holder.innerHTML) };
}

// Puts `html` in place of the draft (or, with keepOld, in front of it) and returns the document
// as a string for compose.setComposeDetails.
export function putDraft(doc, found, html, keepOld = false) {
  let block = found.block;
  if (!block) {
    block = doc.createElement('div');
    block.id = DRAFT_ID;
    doc.body.insertBefore(block, doc.body.firstChild);
    if (!keepOld) found.nodes.forEach(n => n.remove());
  }
  block.innerHTML = keepOld ? html + block.innerHTML : html;
  return '<!DOCTYPE html>' + doc.documentElement.outerHTML;
}

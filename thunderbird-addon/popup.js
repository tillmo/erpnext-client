// Popup of "Antwort entwerfen": optional instructions for this reply, then the background drafts.

const text = document.getElementById('text');
const status = document.getElementById('status');

async function go() {
  try {
    const [tab] = await messenger.tabs.query({ active: true, currentWindow: true });
    await messenger.runtime.sendMessage({ action: 'draft', tabId: tab.id, text: text.value });
    window.close();                                      // the draft opens as a reply window
  } catch (e) {
    status.className = 'error';
    status.textContent = 'Fehler: ' + (e.message || e);
  }
}

document.getElementById('go').addEventListener('click', go);
text.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    go();
  }
});
text.focus();

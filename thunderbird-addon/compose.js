// Popup of "Entwurf anpassen" in the reply window: rework this draft after an instruction, or
// store a remark on the drafts in general as a hint of the team. The background does the work.

const status = document.getElementById('status');
const buttons = [document.getElementById('revise'), document.getElementById('save')];

function show(message, error = false) {
  status.className = error ? 'error' : '';
  status.textContent = message;
}

async function ask(action, field, running, done) {
  const text = document.getElementById(field).value.trim();
  if (!text) return show('Bitte erst etwas eintragen.', true);
  buttons.forEach(b => { b.disabled = true; });
  show(running);
  try {
    const [tab] = await messenger.tabs.query({ active: true, currentWindow: true });
    const answer = await messenger.runtime.sendMessage({ action, tabId: tab.id, text });
    if (answer && answer.error) throw new Error(answer.error);
    return done();
  } catch (e) {
    return show('Fehler: ' + (e.message || e), true);
  } finally {
    buttons.forEach(b => { b.disabled = false; });
  }
}

const instruction = document.getElementById('instruction');
const revise = () => ask('revise', 'instruction', 'Claude überarbeitet den Entwurf … Das Fenster kann offen bleiben.',
  () => window.close());
document.getElementById('revise').addEventListener('click', revise);
instruction.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    revise();
  }
});
document.getElementById('save').addEventListener('click', () => ask('feedback', 'feedback', 'Speichere …', () => {
  document.getElementById('feedback').value = '';
  show('Gespeichert. Der Hinweis gilt ab dem nächsten Entwurf für alle.');
}));
document.getElementById('hints').addEventListener('click', async (e) => {
  e.preventDefault();
  const answer = await messenger.runtime.sendMessage({ action: 'hints' });
  if (answer && answer.error) show('Fehler: ' + answer.error, true);
});
instruction.focus();

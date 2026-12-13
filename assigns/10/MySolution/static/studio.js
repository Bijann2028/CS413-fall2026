import {StorageAdapter} from './adapter.js';
import {LanguageAdapter, runCollection} from './runner.js';
import {auth} from './auth.js';

const storage = new StorageAdapter();
const $ = id => document.getElementById(id);
let program = null, collection = null, caseId = null;
const dirty = {program: false, collection: false, case: false};
let pending = false, running = false, conflictTarget = null;
let draftOwner = null;

function accountView(user) {
  if (user) $('username').value = user.username;
  $('auth-form').hidden = !!user;
  $('signed-in').hidden = !user;
  $('account-status').textContent = user ? `Signed in as ${user.username}.` : 'Sign in to continue. Editor drafts remain on this page.';
}
auth.addEventListener('expired', () => {
  accountView(null);
  $('account-status').textContent = 'Your session ended. Sign in again. Your unsaved edits are preserved.';
  $('username').focus();
});
$('auth-form').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    const {user} = await auth.login($('username').value, $('password').value);
    $('password').value = '';
    // Drafts from another account must not become updates to that account's IDs.
    if (draftOwner && draftOwner !== user.id) {
      program = collection = null; caseId = null;
      $('results').replaceChildren();
      status('Different account: drafts retained as new records. Save explicitly to this library.');
    }
    draftOwner = user.id; accountView(user); await refresh(); states();
  } catch(error) { $('account-status').textContent = error.message; }
});
$('register').addEventListener('click', async () => {
  try { await auth.bootstrap(); const result = await auth.register($('username').value,$('password').value);
    $('account-status').textContent = result.message; $('password').value = '';
  } catch(error) { $('account-status').textContent = error.message; }
});
$('sign-out').addEventListener('click', async () => {
  try { await auth.logout(); accountView(null); options('program-list',[],'Sign in first'); options('collection-list',[],'Sign in first'); }
  catch(error) { $('account-status').textContent = error.message; }
});
$('password-form').addEventListener('submit', async event => {
  event.preventDefault();
  try { await auth.change($('current-password').value,$('new-password').value);
    event.target.reset(); $('account-status').textContent = 'Password changed. Other sessions were revoked.';
  } catch(error) { $('account-status').textContent = error.message; }
});

function status(message, error = false) {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
}
function states() {
  for (const kind of ['program', 'collection', 'case']) {
    const revision = kind === 'program' ? program?.record.revision : collection?.record.revision;
    $(`${kind}-state`).textContent = `${kind === 'case' ? (caseId ? 'Existing case' : 'New case') :
      (kind === 'program' ? program : collection) ? `Revision ${revision}` : `New ${kind}`} · ${dirty[kind] ? 'unsaved edits' : 'saved'}`;
  }
}
function fillProgram(saved) {
  program = saved;
  for (const key of ['name', 'source', 'description']) $('program-' + key).value = saved?.record[key] || '';
  dirty.program = false;
  states();
}
function fillCase(test = null) {
  caseId = test?.id || null;
  for (const key of ['name', 'source', 'description']) $('case-' + key).value = test?.[key] || '';
  $('expected-kind').value = test?.expected.kind === 'error' ? test.expected.category : 'value';
  $('expected-value').value = test?.expected.value ?? '3';
  dirty.case = false;
  states();
}
function options(id, records, prompt, selected = '') {
  const select = $(id);
  select.replaceChildren(new Option(prompt, ''), ...records.map(record => new Option(record.name, record.id)));
  select.value = selected;
}
function fillCollection(saved, selectedCase = null) {
  collection = saved;
  for (const key of ['name', 'description']) $('collection-' + key).value = saved?.record[key] || '';
  options('case-list', saved?.record.cases || [], 'Choose a test case', selectedCase || '');
  dirty.collection = false;
  fillCase(saved?.record.cases.find(test => test.id === selectedCase));
}
async function refresh() {
  const [programs, collections] = await Promise.all([storage.all('programs'), storage.all('collections')]);
  options('program-list', programs, 'Choose a program', program?.record.id);
  options('collection-list', collections, 'Choose a collection', collection?.record.id);
}
function input(kind) {
  const data = {name: $(kind + '-name').value, description: $(kind + '-description').value};
  if (kind !== 'collection') data.source = $(kind + '-source').value;
  if (kind === 'case') data.expected = $('expected-kind').value === 'value' ?
    {kind: 'value', value: $('expected-value').value} : {kind: 'error', category: $('expected-kind').value};
  return data;
}
async function save(kind) {
  if (kind === 'program') {
    fillProgram(await storage.save('programs', program?.record.id, input(kind), program?.etag));
  } else if (kind === 'collection') {
    const selected = caseId;
    const saved = await storage.save('collections', collection?.record.id, input(kind), collection?.etag);
    // Saving metadata must not discard a case draft.
    collection = saved;
    dirty.collection = false;
    options('case-list', saved.record.cases, 'Choose a test case', selected || '');
    states();
  } else {
    if (!collection) throw new Error('Save a collection before adding cases.');
    if (dirty.collection) await save('collection');
    const before = new Set(collection.record.cases.map(test => test.id));
    const saved = await storage.saveCase(collection.record.id, caseId, input('case'), collection.etag);
    const savedId = caseId || saved.record.cases.find(test => !before.has(test.id)).id;
    fillCollection(saved, savedId);
  }
  await refresh();
  status(`${kind} saved.`);
}
async function confirmChanges(kind) {
  if (!dirty[kind]) return true;
  const choice = await new Promise(resolve => {
    const dialog = $('unsaved-dialog');
    $('unsaved-message').textContent = `Save your ${kind} edits before replacing them?`;
    const close = value => { dialog.close(); resolve(value); };
    $('unsaved-save').onclick = () => close('save');
    $('unsaved-discard').onclick = () => close('discard');
    $('unsaved-cancel').onclick = () => close('cancel');
    dialog.oncancel = event => { event.preventDefault(); close('cancel'); };
    dialog.showModal();
  });
  if (choice === 'cancel') return false;
  if (choice === 'save') await save(kind);
  return true;
}
function requireSaved(value, kind) {
  if (!value) throw new Error(`Choose or save a ${kind} first.`);
}
function report(error, target) {
  status(error.message, true);
  if (error.code === 'revision_conflict') {
    conflictTarget = target === 'program' ? 'program' : 'collection';
    $('conflict').hidden = false;
    status(`Revision conflict: server revision ${error.currentRevision}. Your unsaved edits are preserved.`, true);
  }
}
function action(id, target, work) {
  $(id).addEventListener('click', async () => {
    if (pending) return;
    pending = true;
    $('run-collection').disabled = true;
    // Keep the dialog outside disabled fieldsets, so save/discard/cancel works.
    $('program-editor').disabled = $('collection-editor').disabled = true;
    try { await work(); }
    catch (error) { report(error, target); }
    finally {
      pending = false;
      $('run-collection').disabled = running;
      $('program-editor').disabled = $('collection-editor').disabled = false;
    }
  });
}
for (const kind of ['program', 'collection', 'case']) {
  const ids = kind === 'collection' ? ['name', 'description'] : ['name', 'description', 'source'];
  for (const suffix of ids) $(kind + '-' + suffix).addEventListener('input', () => { dirty[kind] = true; states(); });
  action('save-' + kind, kind, () => save(kind));
}
for (const id of ['expected-kind', 'expected-value']) $(id).addEventListener('input', () => {dirty.case = true; states();});

for (const kind of ['program', 'collection']) {
  const current = () => kind === 'program' ? program : collection;
  const fill = saved => kind === 'program' ? fillProgram(saved) : fillCollection(saved);
  const confirm = async () => kind === 'collection' ?
    (await confirmChanges('case') && await confirmChanges('collection')) : confirmChanges('program');
  action('new-' + kind, kind, async () => { if (await confirm()) fill(null); });
  action('open-' + kind, kind, async () => {
    const id = $(kind + '-list').value;
    requireSaved(id, kind);
    if (await confirm()) { fill(await storage.get(kind + 's', id)); status(`${kind} opened.`); }
  });
  action('reload-' + kind, kind, async () => {
    requireSaved(current(), kind);
    if (await confirm()) { fill(await storage.get(kind + 's', current().record.id)); status(`${kind} reloaded.`); }
  });
  action('delete-' + kind, kind, async () => {
    requireSaved(current(), kind);
    if (!await confirm() || !window.confirm(`Delete this ${kind}${kind === 'collection' ? ' and all its cases' : ''}?`)) return;
    await storage.remove(kind + 's', current().record.id, current().etag);
    fill(null); await refresh(); status(`${kind} deleted.`);
  });
}
action('new-case', 'collection', async () => { if (await confirmChanges('case')) fillCase(); });
action('open-case', 'collection', async () => {
  const id = $('case-list').value;
  const test = collection?.record.cases.find(test => test.id === id);
  requireSaved(test, 'case');
  if (await confirmChanges('case')) fillCase(test);
});
action('copy-source', 'collection', async () => {
  if (await confirmChanges('case')) {
    fillCase(); $('case-source').value = $('program-source').value; dirty.case = true; states();
  }
});
action('delete-case', 'collection', async () => {
  requireSaved(caseId, 'case');
  if (!await confirmChanges('case') || !window.confirm('Delete this test case?')) return;
  if (dirty.collection) await save('collection');
  fillCollection(await storage.removeCase(collection.record.id, caseId, collection.etag));
  status('Case deleted.');
});
action('reload-conflict', 'collection', async () => {
  const kind = conflictTarget;
  const saved = kind === 'program' ? program : collection;
  if (!window.confirm('Discard local edits and reload the server copy?')) return;
  const latest = await storage.get(kind + 's', saved.record.id);
  if (kind === 'program') fillProgram(latest); else fillCollection(latest);
  $('conflict').hidden = true; conflictTarget = null; await refresh(); status('Server copy reloaded.');
});

$('run-collection').addEventListener('click', async () => {
  if (running || pending) return;
  running = true; $('run-collection').disabled = true;
  try {
    requireSaved(collection, 'collection');
    const selectedId = collection.record.id;
    const endpoint = $('language-url').value;
    const saved = await storage.get('collections', selectedId);
    const language = new LanguageAdapter(endpoint);
    $('results').replaceChildren();
    $('run-summary').textContent = `Running ${saved.record.cases.length} saved cases from revision ${saved.record.revision}…`;
    let passed = 0, finished = 0;
    await runCollection(saved.record, source => language.execute(source), result => {
      finished++; if (result.passed) passed++;
      const row = document.createElement('li');
      row.className = result.passed ? 'pass' : 'fail';
      const title = document.createElement('strong');
      title.textContent = `${result.passed ? 'PASS' : 'FAIL'} · ${result.name}`;
      const details = document.createElement('pre');
      details.textContent = `Case ${result.caseId} · collection revision ${result.collectionRevision}\nSource: ${result.source}\nExpected: ${JSON.stringify(result.expected)}\nActual: ${JSON.stringify(result.actual)}`;
      row.append(title, details); $('results').append(row);
      $('run-summary').textContent = `${finished}/${saved.record.cases.length} completed · ${passed} passed · ${finished - passed} failed`;
    });
    if (!finished) $('run-summary').textContent = '0 cases · 0 passed · 0 failed';
  } catch (error) { report(error, 'collection'); $('run-summary').textContent = `Run failed: ${error.message}`; }
  finally { running = false; $('run-collection').disabled = false; }
});
window.addEventListener('beforeunload', event => {
  if (Object.values(dirty).some(Boolean)) { event.preventDefault(); event.returnValue = ''; }
});
states();
auth.me().then(async ({user}) => {draftOwner = user.id; accountView(user); await auth.bootstrap(); await refresh(); status('Library connected.');})
  .catch(() => {accountView(null); status('Sign in or register to open your library.');});

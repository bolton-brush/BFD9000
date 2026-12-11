/* Browser runtime for the proposed dental-model workflow, not a scanner integration.
 * Implements synthetic queues, timed status changes and browser-local resumption.
 * No network requests are made. Refresh pauses simulated work until reconnection.
 */
(() => {
  'use strict';
  const STORAGE_KEY = 'bfd9000.dental-model-scanning.mockup.v1';
  const inventory = {
    'A:2': [
      { id: 'a2-l', subject: 'R190', age: '11y1m', arch: 'Lower', term: 'mandibular' },
      { id: 'a2-u', subject: 'R190', age: '11y1m', arch: 'Upper', term: 'maxillary' },
      { id: 'a2-l2', subject: 'R190', age: '12y1m', arch: 'Lower', term: 'mandibular' },
      { id: 'a2-u2', subject: 'R190', age: '12y1m', arch: 'Upper', term: 'maxillary' }
    ],
    'B:1': [
      { id: 'b1-l', subject: 'R190', age: '13y1m', arch: 'Lower', term: 'mandibular' },
      { id: 'b1-u', subject: 'R190', age: '13y1m', arch: 'Upper', term: 'maxillary' }
    ]
  };
  const fresh = () => ({ version: 1, stage: 'location', location: null, current: null, outcomes: {}, failNext: false, returned: false });
  let state = fresh();
  let view = 'records';
  let connected = false;
  let timer = null;
  let changeFrom = null;
  let storageAvailable = true;
  const screen = document.querySelector('#screen');
  const dialog = document.querySelector('#disposition-dialog');
  const escape = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    const stages = ['location', 'place', 'acquiring', 'saving', 'completed', 'failure', 'empty'];
    if (saved && saved.version === 1 && stages.includes(saved.stage) && saved.outcomes && typeof saved.outcomes === 'object') {
      const validLocation = saved.location === null || (typeof saved.location?.box === 'string' && typeof saved.location?.layer === 'string');
      const validCurrent = saved.current === null || Object.values(inventory).flat().some(item => item.id === saved.current);
      if (validLocation && validCurrent) { state = saved; view = 'workflow'; }
    }
  } catch { storageAvailable = false; }
  const active = () => ['acquiring', 'saving'].includes(state.stage);
  const key = () => state.location ? `${state.location.box}:${state.location.layer}` : '';
  const rows = () => inventory[key()] || [];
  const model = () => rows().find(item => item.id === state.current);
  const locationText = () => state.location ? `Box ${escape(state.location.box)} · Layer ${escape(state.location.layer)}` : 'No location selected';
  const button = (action, label, style = '', disabled = false) => `<button type="button" class="btn btn-sm ${style}" data-action="${action}" ${disabled ? 'disabled' : ''}>${label}</button>`;
  const announce = text => { document.querySelector('#announcer').textContent = text; };
  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }
    catch { storageAvailable = false; }
    document.querySelector('#persistence-note').textContent = storageAvailable
      ? 'Progress is stored only in this browser (localStorage); it is not a durable archive record.'
      : 'Browser storage is unavailable. Progress lasts only until this page is closed or refreshed.';
  }
  function stopTimer() { clearTimeout(timer); timer = null; }
  function schedule() {
    stopTimer();
    if (active() && connected && view === 'workflow') timer = setTimeout(advance, state.stage === 'acquiring' ? 7000 : 5000);
  }
  function nextModel() {
    const next = rows().find(item => !state.outcomes[item.id]);
    state.current = next?.id || null;
    state.stage = next ? 'place' : 'empty';
    state.returned = false;
  }
  function advance() {
    if (!active() || view !== 'workflow' || !connected) return;
    if (state.stage === 'acquiring') state.stage = 'saving';
    else if (state.failNext) { state.stage = 'failure'; state.failNext = false; }
    else {
      state.stage = 'completed';
      state.outcomes[state.current] = { disposition: 'scanned' };
      state.returned = false;
    }
    persist(); render(); schedule();
    announce(state.stage === 'saving' ? 'Acquisition finished. Saving the simulated scan; not yet scanned.' : state.stage === 'failure' ? 'Save failed. Model is not scanned. Retry saving without acquiring again.' : 'Simulated save succeeded. Remove and return the model.');
  }
  function heading(title, description, actions = '') {
    return `<div class="page-heading"><div><div class="eyebrow">Dental study models</div><h1 tabindex="-1">${title}</h1><p class="muted">${description}</p></div><div class="actions">${actions}</div></div>`;
  }
  function identity(item) {
    return `<div class="arch-name">${item.arch} model<small>${item.term} arch</small></div><dl class="identity"><div><dt>Subject · synthetic</dt><dd>${item.subject}</dd></div><div><dt>Age at encounter</dt><dd>${item.age}</dd></div><div class="location"><dt>Original storage location</dt><dd>${locationText()}</dd></div></dl>`;
  }
  function queue() {
    const pending = rows().filter(item => !state.outcomes[item.id] && item.id !== state.current);
    const current = model();
    const queueRows = [...(current ? [current] : []), ...pending].slice(0, 4);
    return `<aside class="card work-card bg-base-100"><div class="card-body"><h2 class="card-title">Next queue</h2><p class="aside-note">${locationText()}<br>Prepare upcoming models while scanning. Keep identities and storage positions paired; load only one model after the current model is returned.</p><div class="queue-wrap"><table class="table table-sm queue-table"><thead><tr><th scope="col">Order</th><th scope="col">Model</th><th scope="col">State</th></tr></thead><tbody>${queueRows.map((item, index) => `<tr class="${item.id === state.current ? 'current' : ''}"><td>${item.id === state.current ? 'Now' : `Next ${current ? index : index + 1}`}</td><td><strong>${item.subject}</strong> · ${item.age}<small>${item.arch} / ${item.term}</small></td><td>${item.id === state.current ? ({ acquiring: 'Acquiring', saving: 'Saving', completed: 'Saved', failure: 'Not saved', place: 'Place model' }[state.stage] || 'Current') : 'Unscanned'}</td></tr>`).join('') || '<tr><td colspan="3">No models waiting.</td></tr>'}</tbody></table></div><p class="aside-note">${rows().filter(item => state.outcomes[item.id]?.disposition === 'scanned').length} saved · ${rows().filter(item => ['missing', 'broken'].includes(state.outcomes[item.id]?.disposition)).length} missing / broken</p>${dispositions()}</div></aside>`;
  }
  function dispositions() {
    const skipped = rows().filter(item => ['missing', 'broken'].includes(state.outcomes[item.id]?.disposition));
    return skipped.length ? `<details><summary>Not-scanned dispositions (${skipped.length})</summary>${skipped.map(item => `<p class="aside-note"><strong>${item.subject} · ${item.age} · ${item.arch}: ${escape(state.outcomes[item.id].disposition)}</strong><br>${escape(state.outcomes[item.id].reason)}</p>`).join('')}</details>` : '';
  }
  function renderRecords() {
    const hasSession = Boolean(state.location) || state.stage !== 'location';
    screen.innerHTML = `${heading('Records', 'Illustrative previous view · synthetic encounter R190 / 11y1m')}
      <section class="card work-card"><div class="card-body"><div class="actions" style="justify-content:space-between"><h2 class="card-title">Encounter records</h2>${button('open', hasSession ? 'Resume dental model scanning' : 'Scan Dental Study Models', 'btn-primary')}</div><p class="draft">Entry-point placement is provisional. This Records view illustrates a possible launch point, not an agreed navigation decision.</p><div class="queue-wrap"><table class="table table-sm"><thead><tr><th>Subject</th><th>Age</th><th>Record type</th><th>Archive status</th></tr></thead><tbody><tr><td>R190</td><td>11y1m</td><td>Dental study models</td><td>No real records loaded</td></tr></tbody></table></div>${hasSession ? `<div class="status-panel"><strong>Local demo session retained</strong><p class="muted">${locationText()} · ${escape(state.stage)}. Resume returns to this stage, without asking for the location again.${active() ? ' Reconnect to continue the existing simulated job; do not start a second acquisition.' : ''}</p></div>` : ''}</div></section>`;
  }
  function renderLocation() {
    screen.innerHTML = `${heading('Select Box & Layer', 'Choose the physical location for this scanning session.', changeFrom ? button('cancel-location', 'Keep current location', 'btn-ghost') : button('exit', 'Finish / return to Records', 'btn-ghost'))}<div class="work-grid"><section class="card work-card"><form id="location-form" class="card-body"><h2 class="card-title">Storage location</h2><div class="form-row"><div><label class="field-label" for="box">Box</label><input id="box" name="box" class="input input-bordered" placeholder="e.g. A" value="${escape(state.location?.box || '')}" maxlength="12" required></div><div><label class="field-label" for="layer">Layer</label><input id="layer" name="layer" class="input input-bordered" placeholder="e.g. 2" value="${escape(state.location?.layer || '')}" maxlength="12" required></div></div><p class="muted">Sample inventory is available only for Box A / Layer 2 and Box B / Layer 1. Other locations show no demo inventory.</p><div class="actions">${button('sample-a', 'Use sample A / 2', 'btn-outline')}${button('sample-b', 'Use sample B / 1', 'btn-outline')}</div><div class="card-actions"><button type="submit" class="btn btn-primary">Find next unscanned model</button></div></form></section><aside class="status-panel"><h2>One location at a time</h2><p class="muted">A resumed session keeps its Box & Layer and current model. Selecting another location preserves earlier local scan outcomes.</p></aside></div>`;
  }
  function placement() {
    return `<h2 class="subheading">Place the model</h2><div class="placement"><div class="schematic" role="img" aria-label="Conceptual scanner table: model facing the operator; table notch on the operator side. Not an anatomical illustration."><span>SCANNER TABLE · TOP VIEW</span><div class="table-top"><div class="model-block">MODEL<br>facing ↓</div></div><span>Notch ↓ toward operator</span><strong>OPERATOR</strong></div><ol class="instruction-list"><li>Identify the subject, age and arch above.</li><li>Place this model on the table with the model facing the operator.</li><li>Orient the table notch toward the operator.</li><li>Close the scanner door before clicking Scan.</li></ol></div><div class="draft"><strong>Draft placement instruction — not a validated handling procedure.</strong> Schematic shows orientation only; scanner-specific positioning and safe handling require review.</div><div class="media-placeholder"><span class="placeholder-symbol" aria-hidden="true">▷</span><div><strong>Instructional GIF / video — placeholder</strong><br>No instructional media has been supplied or approved.</div></div><label class="check-row"><input id="placement-confirm" type="checkbox" class="checkbox checkbox-primary checkbox-sm"><span>I have checked the identity, arch and placement shown above.</span></label><div class="card-actions">${button('missing', 'Missing / broken model', 'btn-outline')}${button('scan', 'Ready — Scan', 'btn-primary', true)}</div>`;
  }
  function status() {
    const currentStage = state.stage === 'acquiring' ? 0 : state.stage === 'saving' ? 1 : 2;
    return `<div class="status-panel"><h2>${state.stage === 'acquiring' ? 'Acquiring model' : 'Saving scan'}</h2><p class="muted">${state.stage === 'acquiring' ? 'Keep the model in position. No scan has been saved.' : 'Acquisition is finished. Waiting for simulated save success before marking this model scanned.'}</p></div><ol class="stage-list">${[['Acquiring', 'Simulated capture · about 7 seconds'], ['Saving', 'Simulated save · about 5 seconds'], ['Completed', 'Only after save succeeds']].map(([label, note], i) => `<li class="${i === currentStage ? 'stage-current' : ''}"><span class="stage-dot">${i < currentStage ? '✓' : i + 1}</span><div><strong>${label}</strong><small>${note}</small></div></li>`).join('')}</ol>${!connected ? `<div class="draft"><strong>Reconnect to existing demo job</strong><br>The simulation paused on exit or refresh. A real reconnection would query the existing job; no backend reconnection is implemented here.</div>${button('reconnect', 'Reconnect to simulated job', 'btn-primary')}` : '<p class="muted">Simulation running. You may prepare the next model, but do not place it on the scanner yet.</p>'}<p class="muted">Changing location and missing/broken actions are unavailable until the active job resolves.</p>`;
  }
  function completed() {
    return `<div class="status-panel"><h2>Scan completed · saved locally in demo</h2><p class="muted">Simulated save succeeded. This does not create an archive record or a scan file.</p></div><h2 class="subheading">Remove & return this model</h2><p>Wait for the scanner's safe-to-open indication, then remove the model and return it to <strong>${locationText()}</strong>, its original storage location.</p><p class="draft"><strong>Draft removal / return instruction.</strong> Safe handling, scanner release and exact storage procedure require approval before use with physical models.</p><label class="check-row"><input id="returned-confirm" type="checkbox" class="checkbox checkbox-primary checkbox-sm" ${state.returned ? 'checked' : ''}><span>I have removed this model and returned it to its original box and layer.</span></label><div class="card-actions">${button('finish', 'Finish / return to Records', 'btn-outline', !state.returned)}${button('next', 'Continue to next model', 'btn-primary', !state.returned)}</div>`;
  }
  function failure() {
    return `<div class="status-panel error-panel" role="alert"><h2>Save failed · not scanned</h2><p class="muted">The simulated acquisition finished, but saving failed. This model is still unscanned. Keep it in place while resolving this demo job.</p></div><p class="muted">Retry saving the existing simulated capture. This does not start another acquisition.</p><div class="actions">${button('retry', 'Retry save', 'btn-primary')}${button('exit', 'Save session & exit', 'btn-outline')}</div><p class="draft">Demo retry uses retained local state only. Real capture recovery and durable job reconnection are not implemented.</p>`;
  }
  function renderWorkflow() {
    if (state.stage === 'location') { renderLocation(); return; }
    const item = model();
    if (state.stage !== 'empty' && !item) { nextModel(); persist(); }
    const isEmpty = state.stage === 'empty';
    const unknown = !Object.hasOwn(inventory, key());
    const title = isEmpty ? (unknown ? 'No demo inventory for this location' : 'Location queue exhausted') : ({ place: 'Prepare the next model', acquiring: 'Scan in progress', saving: 'Scan in progress', completed: 'Return the model', failure: 'Save needs attention' }[state.stage]);
    const topActions = `${!active() && state.stage !== 'completed' && state.stage !== 'failure' ? button('change', 'Change Box & Layer', 'btn-outline') : ''}${button('exit', active() ? 'Save session & exit' : 'Pause / save session & exit', 'btn-ghost')}`;
    screen.innerHTML = `${heading(title, `${locationText()} · ${active() ? 'One active simulated job' : 'Location stays selected throughout this session'}`, topActions)}<div class="work-grid"><section class="card work-card"><div class="card-body">${isEmpty ? `<div class="empty-panel"><h2>${unknown ? 'Inventory unknown' : 'No unscanned models remain'}</h2><p class="muted">${unknown ? 'This mockup has no inventory for the selected location. It does not infer that the physical location is empty. Choose sample A / 2 or B / 1 to try the workflow.' : 'All sample models here have either a successful simulated save or a separate missing / broken disposition. Not-scanned dispositions are not successful scans.'}</p></div><div class="actions">${button('change', 'Change Box & Layer', 'btn-primary')}${button('exit', 'Finish / return to Records', 'btn-outline')}</div>` : `${identity(model())}${state.stage === 'place' ? placement() : active() ? status() : state.stage === 'completed' ? completed() : failure()}`}</div></section>${queue()}</div>`;
  }
  function render(focus = true) {
    if (view === 'records') renderRecords(); else renderWorkflow();
    document.querySelector('#advance-demo').disabled = !(active() && connected && view === 'workflow');
    document.querySelector('#fail-demo').disabled = state.failNext;
    document.querySelector('#demo-note').textContent = state.failNext ? 'The next simulated save will fail. Retry can then succeed.' : 'Automatic timings are illustrative, not scanner performance estimates.';
    if (focus) screen.querySelector('h1')?.focus({ preventScroll: true });
  }
  function exit() {
    stopTimer(); connected = false;
    if (changeFrom) { state.stage = changeFrom; changeFrom = null; }
    view = 'records'; persist(); render();
    announce('Session retained locally. Resume returns to the current stage.');
  }
  screen.addEventListener('click', event => {
    const target = event.target.closest('[data-action]');
    if (!target || target.disabled) return;
    const action = target.dataset.action;
    if (action === 'open') { view = 'workflow'; render(); }
    else if (action === 'exit') exit();
    else if (action === 'change' && !active() && !['completed', 'failure'].includes(state.stage)) { changeFrom = state.stage; state.stage = 'location'; render(); }
    else if (action === 'cancel-location' && changeFrom) { state.stage = changeFrom; changeFrom = null; render(); }
    else if (action === 'sample-a' || action === 'sample-b') { document.querySelector('#box').value = action === 'sample-a' ? 'A' : 'B'; document.querySelector('#layer').value = action === 'sample-a' ? '2' : '1'; }
    else if (action === 'scan' && state.stage === 'place' && document.querySelector('#placement-confirm')?.checked) { state.stage = 'acquiring'; connected = true; persist(); render(); schedule(); announce('Simulated acquisition started.'); }
    else if (action === 'reconnect' && active()) { connected = true; render(); schedule(); announce('Reconnected to the existing simulated job. No new acquisition started.'); }
    else if (action === 'retry' && state.stage === 'failure') { state.stage = 'saving'; connected = true; persist(); render(); schedule(); }
    else if (action === 'missing' && state.stage === 'place') { document.querySelector('#disposition-model').textContent = `${model().subject} · ${model().age} · ${model().arch} / ${model().term}`; document.querySelector('#disposition-reason').value = ''; dialog.showModal(); }
    else if (['next', 'finish'].includes(action) && state.stage === 'completed' && state.returned) { nextModel(); persist(); if (action === 'finish') exit(); else render(); }
  });
  screen.addEventListener('change', event => {
    if (event.target.id === 'placement-confirm') screen.querySelector('[data-action="scan"]').disabled = !event.target.checked;
    if (event.target.id === 'returned-confirm' && state.stage === 'completed') { state.returned = event.target.checked; persist(); screen.querySelectorAll('[data-action="next"],[data-action="finish"]').forEach(el => { el.disabled = !state.returned; }); }
  });
  screen.addEventListener('submit', event => {
    if (event.target.id !== 'location-form') return;
    event.preventDefault();
    const box = document.querySelector('#box').value.trim();
    const layer = document.querySelector('#layer').value.trim();
    if (!box || !layer) return;
    state.location = { box, layer }; changeFrom = null; nextModel(); persist(); render(); announce('Location selected.');
  });
  document.querySelector('#cancel-disposition').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => screen.querySelector('[data-action="missing"]')?.focus());
  document.querySelector('#disposition-form').addEventListener('submit', event => {
    event.preventDefault();
    const reason = document.querySelector('#disposition-reason').value.trim();
    if (!reason || state.stage !== 'place' || active()) return;
    state.outcomes[state.current] = { disposition: document.querySelector('#disposition-type').value, reason };
    dialog.close(); nextModel(); persist(); render(); announce('Disposition recorded locally as not scanned. Next model selected.');
  });
  document.querySelector('#records-nav').addEventListener('click', exit);
  document.querySelector('#advance-demo').addEventListener('click', advance);
  document.querySelector('#fail-demo').addEventListener('click', () => { state.failNext = true; persist(); render(false); announce('Next simulated save will fail.'); });
  document.querySelector('#reset-demo').addEventListener('click', () => {
    if (!window.confirm('Reset all local mockup progress and dispositions? No archive data is affected.')) return;
    stopTimer(); state = fresh(); connected = false; changeFrom = null; view = 'records'; persist(); render(); announce('Demo reset.');
  });
  window.addEventListener('pagehide', stopTimer);
  // Persist the selected workflow stage; a reload must never start another scan.
  persist(); render(false);
})();

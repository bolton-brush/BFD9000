/* Browser-only dental-model wizard: synthetic queues and local resumption.
 * No scanner or archive connection. Exit and refresh pause simulated active work;
 * reconnection continues the same stage, and save retry never scans again.
 */
(() => {
  'use strict';
  const STORAGE_KEY = 'bfd9000.dental-model-scanning.mockup.v1';
  const inventory = {
    'A:2': [
      { id: 'a2-l', subject: 'R190', age: '11y1m', arch: 'Lower', term: 'Mandibular' },
      { id: 'a2-u', subject: 'R190', age: '11y1m', arch: 'Upper', term: 'Maxillary' },
      { id: 'a2-l2', subject: 'R190', age: '12y1m', arch: 'Lower', term: 'Mandibular' },
      { id: 'a2-u2', subject: 'R190', age: '12y1m', arch: 'Upper', term: 'Maxillary' }
    ],
    'B:1': [
      { id: 'b1-l', subject: 'R190', age: '13y1m', arch: 'Lower', term: 'Mandibular' },
      { id: 'b1-u', subject: 'R190', age: '13y1m', arch: 'Upper', term: 'Maxillary' }
    ]
  };
  const fresh = () => ({ version: 1, stage: 'location', location: null, current: null, outcomes: {}, failNext: false, returned: false, view: 'entry', demoPercent: 0, simulatePercent: true });
  let state = fresh();
  let connected = false;
  let timer = null;
  let progressTimer = null;
  let choosing = false;
  let storageAvailable = true;
  const screen = document.querySelector('#screen');
  const dialog = document.querySelector('#disposition-dialog');
  const exitDialog = document.querySelector('#exit-dialog');
  const escape = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    const stages = ['location', 'place', 'acquiring', 'saving', 'completed', 'failure', 'empty'];
    if (saved && saved.version === 1 && stages.includes(saved.stage) && saved.outcomes && typeof saved.outcomes === 'object') {
      const validLocation = saved.location === null || (typeof saved.location?.box === 'string' && typeof saved.location?.layer === 'string');
      const validCurrent = saved.current === null || Object.values(inventory).flat().some(item => item.id === saved.current);
      if (validLocation && validCurrent) state = { ...fresh(), ...saved, view: saved.view || (saved.stage === 'location' ? 'entry' : 'workflow') };
    }
  } catch { storageAvailable = false; }
  const active = () => ['acquiring', 'saving'].includes(state.stage);
  const locked = () => active() || ['completed', 'failure'].includes(state.stage);
  const key = () => state.location ? `${state.location.box}:${state.location.layer}` : '';
  const rows = () => inventory[key()] || [];
  const model = () => rows().find(item => item.id === state.current);
  const locationText = () => state.location ? `Box ${escape(state.location.box)} · Layer ${escape(state.location.layer)}` : 'No location selected';
  const button = (action, label, style = '') => `<button type="button" class="btn ${style}" data-action="${action}">${label}</button>`;
  const primary = (action, label) => button(action, label, 'btn-primary primary-action');
  const heading = title => `<h1 tabindex="-1">${title}</h1>`;
  const announce = text => { document.querySelector('#announcer').textContent = text; };
  function stations(stage = state.stage, problem = false) {
    const current = ({ place: 0, acquiring: 1, saving: 2, failure: 2, completed: 3 })[stage];
    if (current === undefined) return '';
    const labels = ['Prepare', 'Scanning', 'Saving', 'Return'];
    const percent = Math.round(Math.max(0, Math.min(95, Number(state.demoPercent) || 0)));
    const known = state.simulatePercent !== false;
    const error = stage === 'failure' || problem;
    const position = current === 0 ? 0 : current === 3 ? 100
      : known ? (current === 1 ? percent / 2 : 50 + percent / 2)
      : current === 1 ? 33.333 : 66.667;
    return `<div class="route ${error ? 'route-error' : ''}" style="--position:${position}%">
      <div class="route-track" aria-hidden="true"><span class="route-fill"></span><span class="route-dot"></span></div>
      <ol class="station-line" aria-label="Two operator steps with automatic scanning and saving">${labels.map((label, index) => {
        const operator = index === 0 || index === 3;
        const status = index < current ? 'done' : index === current ? (error ? 'error' : 'current') : 'pending';
        const description = index < current ? 'Complete' : index > current ? (operator ? 'Not started' : 'Automatic')
          : error ? 'Needs attention' : operator ? 'Your turn' : known ? `${percent}% · demo` : 'Progress unknown';
        return `<li class="station station-${status} ${operator ? 'operator-stop' : 'automatic-stop'}" data-phase="${index}"${operator ? ` data-step="${index === 0 ? 1 : 2}"` : ''}${index === current ? ' aria-current="step"' : ''}>
          <span class="station-number" aria-hidden="true">${operator ? (index === 0 ? 1 : 2) : ''}</span>
          <span class="station-label">${label}</span><span class="station-state">${description}</span></li>`;
      }).join('')}</ol>
      ${current === 1 || current === 2 ? `<span class="sr-only" role="progressbar" aria-label="${labels[current]}${known ? ' simulated progress' : ''}" aria-valuemin="0" aria-valuemax="100"${known ? ` aria-valuenow="${percent}"` : ''} aria-valuetext="${error ? 'Needs attention' : known ? `${percent} percent, simulation only` : 'Progress unknown'}"></span>` : ''}
    </div>`;
  }
  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }
    catch { storageAvailable = false; }
    document.querySelector('#persistence-note').textContent = storageAvailable
      ? 'Progress stays in this browser only; it is not an archive record.'
      : 'Browser storage unavailable. Progress will be lost on refresh or close.';
  }
  function stopTimer() { clearTimeout(timer); clearInterval(progressTimer); timer = null; progressTimer = null; }
  function schedule() {
    stopTimer();
    if (active() && connected && state.view === 'workflow' && !exitDialog.open) {
      const duration = state.stage === 'acquiring' ? 7000 : 5000;
      const remaining = duration * (1 - (Number(state.demoPercent) || 0) / 100);
      timer = setTimeout(advance, remaining);
      progressTimer = setInterval(() => {
        state.demoPercent = Math.min(95, (Number(state.demoPercent) || 0) + 50000 / duration);
        persist();
        screen.querySelector('.route')?.replaceWith(document.createRange().createContextualFragment(stations()));
      }, 500);
    }
  }
  function nextModel() {
    const next = rows().find(item => !state.outcomes[item.id]);
    state.current = next?.id || null;
    state.stage = next ? 'place' : 'empty';
    state.returned = false;
    state.demoPercent = 0;
  }
  function advance() {
    if (!active() || state.view !== 'workflow' || !connected) return;
    if (state.stage === 'acquiring') { state.stage = 'saving'; state.demoPercent = 0; }
    else if (state.failNext) { state.stage = 'failure'; state.failNext = false; }
    else {
      state.stage = 'completed';
      state.outcomes[state.current] = { disposition: 'scanned' };
      state.returned = false;
    }
    persist(); render(); schedule();
    announce(state.stage === 'saving' ? 'Saving. Not yet marked scanned.' : state.stage === 'failure' ? 'Save failed. Retry saving this capture.' : 'Demo save complete. Return this model before continuing.');
  }
  function identity(item) {
    return `<section class="identity" aria-label="Current model">
      <div class="subject">${item.subject}<small>Age ${item.age}</small></div>
      <div class="arch">${item.arch} model<small>${item.term} = ${item.arch.toLowerCase()} jaw</small></div>
      <div class="location">${locationText()}</div>
    </section>`;
  }
  function locationForm() {
    return `<form id="location-form"><div class="form-row">
      <div><label for="box">Box</label><input id="box" name="box" maxlength="12" value="${escape(state.location?.box || '')}" required></div>
      <div><label for="layer">Layer</label><input id="layer" name="layer" maxlength="12" value="${escape(state.location?.layer || '')}" required></div>
      </div><p class="muted">Demo inventory: Box A / Layer 2 or Box B / Layer 1 only.</p>
      <div class="task-actions">${button('sample-a', 'Use sample A / 2')}${button('sample-b', 'Use sample B / 1')}</div>
      <button type="submit" class="btn btn-primary primary-action">Start scanning this location</button>
      ${state.location ? button('cancel-location', 'Keep current session', 'btn-ghost') : ''}</form>`;
  }
  function renderEntry() {
    const hasSession = Boolean(state.location);
    screen.innerHTML = `<section class="entry">${heading('Dental model scanning')}
      <p class="muted">Illustrative launch view. Its place in BFD9000 navigation is not decided.</p>
      ${hasSession ? `<h2>Current local session</h2><p>${locationText()}${model() ? ` · ${model().subject} · ${model().age} · ${model().arch}` : ''}</p>
      <p>${state.stage === 'completed' ? 'Saved; model still needs to be returned.' : active() ? 'Scan paused. Resume and reconnect to the same job.' : state.stage === 'failure' ? 'Save failed. Resume to retry the same capture.' : 'Resume where you left off.'}</p>
      <div class="task-actions">${primary('open', 'Resume scanning')}${!locked() && !choosing ? button('change', 'Choose a different Box / Layer', 'btn-ghost') : ''}</div>` : '<p>Choose the box and layer you want to scan.</p>'}
      ${!hasSession || choosing ? locationForm() : ''}
      <details class="demo-controls"><summary>Demo controls</summary>
      <p>These controls affect only local examples. Active work pauses on exit or refresh.</p>
      <div class="task-actions">${button('fail-demo', state.failNext ? 'Next save will fail' : 'Fail next save')}
      ${button('percent-demo', state.simulatePercent !== false ? 'Demo percentages: on' : 'Demo percentages: off')}
      ${!locked() ? button('reset-demo', 'Reset demo', 'btn-ghost') : ''}</div>
      ${dispositions()}</details></section>`;
  }
  function dispositions() {
    const skipped = Object.entries(state.outcomes).filter(([, outcome]) => ['missing', 'broken'].includes(outcome.disposition));
    return skipped.map(([id, outcome]) => {
      const item = Object.values(inventory).flat().find(row => row.id === id);
      return item ? `<p>${item.subject} · ${item.age} · ${item.arch}: <strong>${escape(outcome.disposition)}</strong> — ${escape(outcome.reason)}</p>` : '';
    }).join('');
  }
  function placement() {
    const upper = model().arch === 'Upper';
    const outline = upper
      ? 'M 62 45 L 118 45 L 134 61 L 134 94 L 90 132 L 46 94 L 46 61 Z'
      : 'M 62 45 L 118 45 L 134 61 L 134 94 Q 134 132 90 132 Q 46 132 46 94 L 46 61 Z';
    return `<div class="placement">
      <div class="schematic">
        <svg viewBox="0 0 180 190" data-arch="${model().term.toLowerCase()}" role="img" aria-label="Draft ${model().arch.toLowerCase()} model base: ${upper ? 'pointed' : 'rounded'} front faces you; round table notch toward you. Not anatomically accurate.">
          <path class="scanner-table" d="M 82 164 A 78 78 0 1 1 98 164 L 98 153 L 82 153 Z" />
          <path class="cast-outline" d="${outline}" />
          <path class="inner-arch" d="M 65 72 L 65 92 Q 90 122 115 92 L 115 72" />
          <path class="facing-arrow" d="M 90 135 V 146 M 85 141 L 90 146 L 95 141" />
          <text x="90" y="186" text-anchor="middle">Notch ↓ toward you</text>
        </svg><strong>You / operator</strong>
        <span>Draft base outline · verify against this collection; not anatomically accurate</span>
      </div>
      <ol class="instruction-list"><li>Check the subject, age and jaw shown above.</li><li>Place this model facing you; table notch toward you.</li><li>Close the scanner door.</li></ol>
      </div><div class="task-actions">${primary('scan', 'Model placed, door closed — Scan')}
      <button type="button" class="problem" data-action="missing">There’s a problem</button></div>`;
  }
  function queue() {
    const pending = rows().filter(item => !state.outcomes[item.id] && item.id !== state.current).slice(0, 3);
    return `<aside><h2>Prepare next</h2><p class="muted">${locationText()} · Keep each model with its identity. Do not load it yet.</p>
      ${pending.length ? `<table class="queue-table"><thead><tr><th>Order</th><th>Subject / age</th><th>Jaw</th></tr></thead><tbody>
      ${pending.map((item, index) => `<tr><td>Next ${index + 1}</td><td><strong>${item.subject}</strong><small>${item.age}</small></td><td>${item.arch}</td></tr>`).join('')}
      </tbody></table>` : '<p>No more models waiting here.</p>'}</aside>`;
  }
  function status() {
    return `<div class="monitor"><section class="status-panel"><h2>${connected ? 'Keep the door closed' : 'Reconnect to continue'}</h2>
      <p>${state.stage === 'acquiring' ? 'Leave this model in position while scanning.' : 'The capture is finished. Waiting for the save to succeed.'}</p>
      <p>Not marked scanned yet.</p>
      ${!connected ? `<p class="muted">The demo paused on exit or refresh. Continue the same job, not a new scan.</p>${primary('reconnect', 'Reconnect to this job')}` : ''}
      </section>${queue()}</div>`;
  }
  function renderWorkflow() {
    if (state.stage === 'location') { state.view = 'entry'; renderEntry(); return; }
    if (state.stage !== 'empty' && !model()) { nextModel(); persist(); }
    if (state.stage === 'empty') {
      const unknown = !Object.hasOwn(inventory, key());
      screen.innerHTML = `${heading(unknown ? 'No demo inventory here' : 'This location is finished')}
        <p>${locationText()}</p><p>${unknown ? 'This demo does not know what is stored here. It does not mean the physical location is empty.' : 'Every sample model here has been saved or recorded separately as missing or broken.'}</p>
        ${primary('finish', 'Finish')}`;
      return;
    }
    const item = model();
    let content = '';
    if (state.stage === 'place') content = placement();
    else if (active()) content = status();
    else if (state.stage === 'completed') content = `<p>Demo save complete.</p>
      <ol class="instruction-list return-steps"><li>Wait for the scanner’s safe-to-open indication, then open the door.</li><li>Remove this model and return it to <strong>${locationText()}</strong>.</li></ol>
      ${primary('next', 'Model returned — next')}`;
    else content = `<section class="status-panel"><h2>Could not save</h2>
      <p>Keep this model in place. Retry saving the capture already taken; do not scan again.</p>
      ${primary('retry', 'Retry save')}</section>`;
    screen.innerHTML = `<h1 class="sr-only" tabindex="-1">Dental model scanning</h1>${stations()}${identity(item)}${content}`;
  }
  function render(focus = true) {
    if (state.view === 'workflow') renderWorkflow(); else renderEntry();
    document.querySelector('#exit-scanning').hidden = state.view !== 'workflow';
    if (focus) screen.querySelector('h1')?.focus({ preventScroll: true });
  }
  function exit() {
    stopTimer(); connected = false; choosing = false;
    state.view = 'entry'; persist(); render();
    announce('Session retained locally. Resume returns to this stage.');
  }
  function askExit() {
    stopTimer();
    document.querySelector('#exit-stations').innerHTML = stations();
    document.querySelector('#exit-message').textContent = `Your current stage and ${state.location ? `Box ${state.location.box} / Layer ${state.location.layer}` : 'location'} stay saved in this browser only. ${state.stage === 'completed' ? 'This model still needs to be returned. Pause keeps this return screen for later; it does not select the next model.' : active() ? 'The demo pauses this same job. Resume and reconnect; do not start a second scan.' : state.stage === 'failure' ? 'Resume to retry saving the same capture.' : 'Resume to continue from here.'}`;
    document.querySelector('#exit-actions').innerHTML = state.stage === 'completed'
      ? `${button('pause', 'Pause — return later')}${primary('finish-returned', 'Model returned — finish')}`
      : `${button('continue', 'Keep scanning')}${primary('pause', 'Pause and exit')}`;
    exitDialog.showModal();
  }
  document.addEventListener('click', event => {
    const target = event.target.closest('[data-action]');
    if (!target || target.disabled) return;
    const action = target.dataset.action;
    if (action === 'open') { choosing = false; state.view = 'workflow'; persist(); render(); }
    else if (action === 'exit' && state.view === 'workflow') askExit();
    else if (action === 'continue') exitDialog.close();
    else if (action === 'pause') { exit(); exitDialog.close(); }
    else if (action === 'finish-returned' && state.stage === 'completed') { state.returned = true; nextModel(); exit(); exitDialog.close(); }
    else if (action === 'finish' && state.stage === 'empty') exit();
    else if (action === 'change' && state.view === 'entry' && !locked()) { choosing = true; render(); }
    else if (action === 'cancel-location') { choosing = false; render(); }
    else if (action === 'sample-a' || action === 'sample-b') {
      document.querySelector('#box').value = action === 'sample-a' ? 'A' : 'B';
      document.querySelector('#layer').value = action === 'sample-a' ? '2' : '1';
    }
    else if (action === 'scan' && state.stage === 'place') { state.stage = 'acquiring'; state.demoPercent = 0; connected = true; persist(); render(); schedule(); }
    else if (action === 'reconnect' && active()) { connected = true; render(); schedule(); announce('Continuing the same demo job.'); }
    else if (action === 'retry' && state.stage === 'failure') { state.stage = 'saving'; state.demoPercent = 0; connected = true; persist(); render(); schedule(); }
    else if (action === 'next' && state.stage === 'completed') { state.returned = true; nextModel(); persist(); render(); }
    else if (action === 'missing' && state.stage === 'place') {
      document.querySelector('#problem-stations').innerHTML = stations('place', true);
      document.querySelector('#disposition-model').textContent = `${model().subject} · ${model().age} · ${model().arch} · Box ${state.location.box} / Layer ${state.location.layer}`;
      document.querySelector('#disposition-reason').value = ''; dialog.showModal();
    }
    else if (action === 'percent-demo' && state.view === 'entry') { state.simulatePercent = state.simulatePercent === false; persist(); render(false); }
    else if (action === 'fail-demo' && state.view === 'entry') { state.failNext = true; persist(); render(false); announce('Next demo save will fail.'); }
    else if (action === 'reset-demo' && state.view === 'entry' && !locked()) {
      if (!window.confirm('Reset all local demo progress and problem reports? No archive data is affected.')) return;
      state = fresh(); choosing = false; persist(); render();
    }
  });
  screen.addEventListener('submit', event => {
    if (event.target.id !== 'location-form') return;
    event.preventDefault();
    if (locked()) return;
    const box = document.querySelector('#box').value.trim();
    const layer = document.querySelector('#layer').value.trim();
    if (!box || !layer) return;
    state.location = { box, layer }; choosing = false; nextModel();
    state.view = 'workflow'; persist(); render();
  });
  document.querySelector('#cancel-disposition').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => screen.querySelector('[data-action="missing"]')?.focus());
  exitDialog.addEventListener('close', () => {
    if (state.view === 'workflow') document.querySelector('#exit-scanning').focus();
    schedule();
  });
  document.querySelector('#disposition-form').addEventListener('submit', event => {
    event.preventDefault();
    const reason = document.querySelector('#disposition-reason').value.trim();
    if (!reason || state.stage !== 'place') return;
    state.outcomes[state.current] = { disposition: document.querySelector('#disposition-type').value, reason };
    dialog.close(); nextModel(); persist(); render(); announce('Problem recorded locally, not scanned.');
  });
  window.addEventListener('pagehide', stopTimer);
  persist(); render(false);
})();

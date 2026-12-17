const assert = require('node:assert/strict');
const { test } = require('node:test');
const { uploadWithProgress } = require('../../static/archive/js/upload-progress.js');

function setup() {
    const ui = {
        dialog: {
            open: false,
            showModal() { this.open = true; },
            close() { this.open = false; },
        },
        title: {},
        status: {},
        progress: { value: 0, removeAttribute(name) { delete this[name]; } },
    };
    const xhr = {
        upload: {},
        headers: {},
        open(method, url) { this.method = method; this.url = url; },
        setRequestHeader(name, value) { this.headers[name] = value; },
        getResponseHeader() { return null; },
        send(body) { this.body = body; },
    };
    const pending = uploadWithProgress('/upload/', 'form data', 'csrf', 'Uploading record…', ui, () => xhr);
    return { ui, xhr, pending };
}

test('blocks during upload, reports bytes sent, and waits for the server in processing state', async () => {
    const { ui, xhr, pending } = setup();
    assert.equal(ui.dialog.open, true);
    assert.equal(ui.title.textContent, 'Uploading record…');
    assert.equal(ui.status.textContent, '0%');
    assert.equal(xhr.method, 'POST');
    assert.equal(xhr.url, '/upload/');
    assert.equal(xhr.body, 'form data');
    assert.equal(xhr.headers['X-CSRFToken'], 'csrf');
    assert.equal(xhr.responseType, 'blob');
    let prevented = false;
    ui.dialog.oncancel({ preventDefault() { prevented = true; } });
    assert.equal(prevented, true);
    xhr.upload.onprogress({ lengthComputable: true, loaded: 25, total: 100 });
    assert.equal(ui.progress.value, 25);
    assert.equal(ui.status.textContent, '25%');
    xhr.upload.onprogress({ lengthComputable: true, loaded: 100, total: 100 });
    assert.equal(ui.progress.value, undefined);
    assert.equal(ui.status.textContent, 'Processing…');
    assert.equal(ui.dialog.open, true);
    xhr.status = 201;
    xhr.response = new Blob(['{"id":42}'], { type: 'application/json' });
    xhr.onload();
    const response = await pending;
    assert.equal(response.ok, true);
    assert.deepEqual(await response.json(), { id: 42 });
    assert.equal(ui.dialog.open, false);
});

test('an invalid response rejects rather than leaving the dialog stuck', async () => {
    const { ui, xhr, pending } = setup();
    xhr.status = 0;
    xhr.response = new Blob([]);
    xhr.onload();
    await assert.rejects(pending);
    assert.equal(ui.dialog.open, false);
});

for (const event of ['onerror', 'onabort', 'ontimeout']) {
    test(`${event} closes the dialog and rejects so callers can show an error`, async () => {
        const { ui, xhr, pending } = setup();
        xhr[event]();
        await assert.rejects(pending, /retry/i);
        assert.equal(ui.dialog.open, false);
    });
}

test('HTTP errors preserve the JSON body for existing error handling', async () => {
    const { ui, xhr, pending } = setup();
    xhr.status = 400;
    xhr.response = new Blob(['{"error":"Invalid TIFF"}']);
    xhr.onload();
    const response = await pending;
    assert.equal(response.ok, false);
    assert.deepEqual(await response.json(), { error: 'Invalid TIFF' });
    assert.equal(ui.dialog.open, false);
});

test('unknown upload size stays indeterminate until upload completion', async () => {
    const { ui, xhr, pending } = setup();
    xhr.upload.onprogress({ lengthComputable: false, loaded: 10, total: 0 });
    assert.equal(ui.status.textContent, 'Uploading…');
    assert.equal(ui.progress.value, undefined);
    xhr.upload.onload();
    assert.equal(ui.status.textContent, 'Processing…');
    xhr.status = 200;
    xhr.response = new Blob(['png bytes'], { type: 'image/png' });
    xhr.onload();
    assert.equal(await (await (await pending).blob()).text(), 'png bytes');
});

test('a synchronous request setup failure closes the dialog', async () => {
    const { ui, xhr, pending } = setup();
    xhr.onerror();
    await assert.rejects(pending);
    await assert.rejects(uploadWithProgress('/', '', '', 'Uploading…', ui, () => {
        throw new Error('Request setup failed');
    }), /Request setup failed/);
    assert.equal(ui.dialog.open, false);
});

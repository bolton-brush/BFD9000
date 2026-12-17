const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { test } = require('node:test');
const vm = require('node:vm');

// Execute the page's actual handlers; the DOM and network are supplied by the test.
const template = readFileSync(`${__dirname}/../../templates/archive/scan.dj.html`, 'utf8');
const script = template.split('    <script>\n')[1].split('    </script>')[0];

function page() {
    const elements = new Map();
    const document = {
        cookie: 'csrftoken=test-csrf',
        addEventListener() {},
        getElementById(id) {
            if (!elements.has(id)) elements.set(id, {
                value: id === 'record-type' ? 'L' : '2026-12-01',
                classList: { add() {}, remove() {} },
            });
            return elements.get(id);
        },
    };
    const context = vm.createContext({ document, console: { error() {} }, FormData, Blob, setTimeout() {} });
    vm.runInContext(script, context);
    vm.runInContext(`
        state.file = new Blob(['image']);
        state.encounter = { id: 1 };
        state.valuesets.record_types = [{ id: 'L' }];
    `, context);
    return { context, elements, document };
}

test('failed TIFF conversion preserves record type, acquisition date and selected file', async () => {
    const { context, document } = page();
    vm.runInContext('tiffToPreview = async () => { throw new Error("Invalid TIFF"); };', context);
    const file = { name: 'scan.tiff', size: 100 };
    context.event = { target: { files: [file] } };
    await vm.runInContext('handleFileUpload(event)', context);
    assert.equal(document.getElementById('record-type').value, 'L');
    assert.equal(document.getElementById('acquisition-date').value, '2026-12-01');
    assert.equal(vm.runInContext('state.file', context), file);
    assert.match(document.getElementById('submit-status').textContent, /Invalid TIFF/);
});

for (const physical of [false, true]) {
    test(`failed Submit preserves fields and enables retry (${physical ? 'physical record' : 'encounter'})`, async () => {
        const { context, document } = page();
        vm.runInContext(`
            state.physicalRecord = ${physical ? '{ id: 2 }' : 'null'};
            uploadFile = async () => { throw new Error('Network failed'); };
        `, context);
        await vm.runInContext('handleSubmit()', context);
        assert.equal(document.getElementById('record-type').value, 'L');
        assert.equal(document.getElementById('acquisition-date').value, '2026-12-01');
        assert.equal(document.getElementById('submit-button').disabled, false);
        assert.match(document.getElementById('submit-status').textContent, /Network failed/);
        assert.equal(vm.runInContext('state.file.size', context), 5);
    });
}

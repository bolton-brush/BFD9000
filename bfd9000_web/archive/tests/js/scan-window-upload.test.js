const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { test } = require('node:test');
const vm = require('node:vm');
const { uploadWithProgress } = require('../../static/archive/js/upload-progress.js');

const template = readFileSync(`${__dirname}/../../templates/archive/scan.dj.html`, 'utf8');
const script = template.split('    <script>\n')[1].split('    </script>')[0];

for (const physical of [false, true]) {
    test(`server TIFF window survives progress upload and Submit (${physical ? 'physical record' : 'encounter'})`, async () => {
        const elements = new Map();
        const requests = [];
        const document = {
            cookie: '',
            addEventListener() {},
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, {
                    value: id === 'record-type' ? 'L' : '2026-12-01',
                    classList: { add() {}, remove() {} },
                    showModal() {}, close() {}, removeAttribute(name) { delete this[name]; },
                });
                return elements.get(id);
            },
        };
        class UnsupportedTiffError extends Error {}
        class Request {
            upload = {};
            open(method, url) { this.url = url; }
            setRequestHeader() {}
            getResponseHeader(name) {
                return { 'X-Window-Low': '10100', 'X-Window-High': '19900' }[name] ?? null;
            }
            send(body) {
                requests.push({ url: this.url, body });
                this.status = requests.length === 1 ? 200 : 201;
                this.response = new Blob([requests.length === 1 ? 'png' : '{"id":42}']);
                this.onload();
            }
        }
        const window = {
            BFDUploadProgress: {
                uploadWithProgress: (...args) => uploadWithProgress(...args, () => new Request()),
            },
            BFDTiffPreview: {
                UnsupportedTiffError,
                tiffFileToPreviewPng: async () => { throw new UnsupportedTiffError('compressed'); },
            },
        };
        const context = vm.createContext({ document, window, console, FormData, Blob, File, setTimeout() {} });
        vm.runInContext("resizeImage = async () => new Blob(['resized']);", context);
        vm.runInContext(script, context);
        vm.runInContext("resizeImage = async () => new Blob(['resized']);", context);
        const preview = await vm.runInContext("tiffToPreview(new File(['original-bytes'], 'scan.tif'))", context);
        assert.equal(preview.displayWindow.low, 10100);
        assert.equal(preview.displayWindow.high, 19900);
        context.preview = preview;
        vm.runInContext(`
            state.file = new Blob(['original-bytes']);
            state.previewFile = preview;
            state.aiFile = preview;
            state.encounter = { id: 1 };
            state.physicalRecord = ${physical ? '{ id: 2 }' : 'null'};
            state.valuesets.record_types = [{ id: 'L' }];
        `, context);
        await vm.runInContext('handleSubmit()', context);
        assert.equal(requests.length, 2);
        const submitted = requests[1].body;
        assert.equal(submitted.get('window_low'), '10100');
        assert.equal(submitted.get('window_high'), '19900');
        assert.equal(await submitted.get('file').text(), 'original-bytes');
        assert.equal(await submitted.get('thumbnail_preview').text(), 'resized');
        if (physical) assert.equal(submitted.get('physical_record'), '2');
    });
}

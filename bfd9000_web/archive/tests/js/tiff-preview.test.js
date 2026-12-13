// Tests for archive/static/archive/js/tiff-preview.js. Run: node --test archive/tests/js/
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const tiff = require(path.join(__dirname, '../../static/archive/js/tiff-preview.js'));

/**
 * Build a minimal uncompressed grayscale TIFF.
 * @param {object} o width, height, bits (8|16), samples (array), little (bool),
 *   photometric, compression, rowsPerStrip, samplesPerPixel, extraTags [[tag,type,value]]
 */
function makeTiff(o) {
    const little = o.little !== false;
    const bits = o.bits || 16;
    const bps = bits / 8;
    const rowsPerStrip = o.rowsPerStrip || o.height;
    const strips = Math.ceil(o.height / rowsPerStrip);
    const pixelBytes = o.width * o.height * bps;
    const tags = [
        [256, 3, o.width],
        [257, 3, o.height],
        [258, 3, bits],
        [259, 3, o.compression || 1],
        [262, 3, o.photometric === undefined ? 1 : o.photometric],
        [273, 4, null],
        [277, 3, o.samplesPerPixel || 1],
        [278, 3, rowsPerStrip],
        [279, 4, null],
        ...(o.extraTags || []),
    ].sort((a, b) => a[0] - b[0]);
    const ifdOffset = 8;
    const ifdSize = 2 + tags.length * 12 + 4;
    const arraysOffset = ifdOffset + ifdSize;
    const arrayBytes = strips > 1 ? strips * 4 * 2 : 0;
    const dataOffset = arraysOffset + arrayBytes;
    const buf = new ArrayBuffer(dataOffset + pixelBytes);
    const v = new DataView(buf);
    v.setUint16(0, little ? 0x4949 : 0x4d4d, false);
    v.setUint16(2, 42, little);
    v.setUint32(4, ifdOffset, little);
    v.setUint16(ifdOffset, tags.length, little);
    const stripOffsets = [];
    const stripCounts = [];
    for (let s = 0; s < strips; s += 1) {
        const rows = Math.min(rowsPerStrip, o.height - s * rowsPerStrip);
        stripOffsets.push(dataOffset + s * rowsPerStrip * o.width * bps);
        stripCounts.push(rows * o.width * bps);
    }
    tags.forEach(([tag, type, value], i) => {
        const e = ifdOffset + 2 + i * 12;
        v.setUint16(e, tag, little);
        v.setUint16(e + 2, type, little);
        if (tag === 273 || tag === 279) {
            const list = tag === 273 ? stripOffsets : stripCounts;
            v.setUint32(e + 4, list.length, little);
            if (list.length === 1) {
                v.setUint32(e + 8, list[0], little);
            } else {
                const at = arraysOffset + (tag === 273 ? 0 : strips * 4);
                v.setUint32(e + 8, at, little);
                list.forEach((x, k) => v.setUint32(at + k * 4, x, little));
            }
        } else {
            v.setUint32(e + 4, 1, little);
            if (type === 3) v.setUint16(e + 8, value, little);
            else v.setUint32(e + 8, value, little);
        }
    });
    v.setUint32(ifdOffset + 2 + tags.length * 12, 0, little);
    o.samples.forEach((s, i) => {
        if (bits === 16) v.setUint16(dataOffset + i * 2, s, little);
        else v.setUint8(dataOffset + i, s);
    });
    return buf;
}

test('16-bit little-endian stretches between percentiles', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 4, height: 1, samples: [0, 257, 32896, 65535] }));
    assert.deepEqual(Array.from(img.gray), [0, 1, 130, 255]);
});

test('16-bit big-endian', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 2, height: 1, little: false, samples: [0, 65535] }));
    assert.deepEqual(Array.from(img.gray), [0, 255]);
});

test('12-bit values stored in 16-bit samples use their full display range', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 2, height: 1, samples: [1000, 3000] }));
    assert.deepEqual(Array.from(img.gray), [0, 255]);
    assert.deepEqual(img.window, { low: 1020, high: 2980 });
});

test('8-bit samples use the computed display window', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 3, height: 1, bits: 8, samples: [50, 100, 150] }));
    assert.deepEqual(Array.from(img.gray), [0, 128, 255]);
});

test('WhiteIsZero is inverted', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 2, height: 1, bits: 8, photometric: 0, samples: [0, 255] }));
    assert.deepEqual(Array.from(img.gray), [255, 0]);
});

test('WhiteIsZero retains original full-depth window limits', () => {
    const img = tiff.decodeGray8(makeTiff({ width: 2, height: 1, photometric: 0, samples: [10000, 20000] }));
    assert.deepEqual(img.window, { low: 10100, high: 19900 });
    assert.deepEqual(Array.from(img.gray), [255, 0]);
});

test('several strips are read in order', () => {
    const samples = [0, 65535, 0, 65535, 65535, 0];
    const img = tiff.decodeGray8(makeTiff({ width: 2, height: 3, rowsPerStrip: 1, samples }));
    assert.deepEqual(Array.from(img.gray), [0, 255, 0, 255, 255, 0]);
});

test('Orientation tag 1-8 is applied exactly like Pillow (exif_transpose on load)', () => {
    // Expected rows from Pillow 10.4 for a 3x2 image [[0,1,2],[3,4,5]] saved with each
    // Orientation value and loaded with Image.open().load().
    const pillow = {
        1: [[0, 1, 2], [3, 4, 5]],
        2: [[2, 1, 0], [5, 4, 3]],
        3: [[5, 4, 3], [2, 1, 0]],
        4: [[3, 4, 5], [0, 1, 2]],
        5: [[0, 3], [1, 4], [2, 5]],
        6: [[3, 0], [4, 1], [5, 2]],
        7: [[5, 2], [4, 1], [3, 0]],
        8: [[2, 5], [1, 4], [0, 3]],
    };
    for (const [orientation, rows] of Object.entries(pillow)) {
        const buf = makeTiff({
            width: 3, height: 2, bits: 8, samples: [0, 1, 2, 3, 4, 5],
            extraTags: [[274, 3, Number(orientation)]],
        });
        const img = tiff.decodeGray8(buf);
        const base = tiff.decodeGray8(makeTiff({width: 3, height: 2, bits: 8, samples: [0,1,2,3,4,5]}));
        const got = [];
        for (let y = 0; y < img.height; y += 1) got.push(Array.from(img.gray.slice(y * img.width, (y + 1) * img.width)));
        assert.deepEqual(got, rows.map(row => row.map(value => base.gray[value])), `orientation ${orientation}`);
    }
});

test('preview fits in 800x600 and keeps the aspect ratio', () => {
    const width = 2362;
    const height = 2965;
    const buf = makeTiff({ width, height, samples: new Array(width * height).fill(65535) });
    const p = tiff.decodePreview(buf, 800, 600);
    assert.equal(p.height, 600);
    assert.equal(p.width, Math.round(width * (600 / height)));
    assert.ok(p.gray.every((g) => g === 255));
});

test('downsizing averages pixels', () => {
    const img = { width: 2, height: 2, gray: new Uint8ClampedArray([0, 100, 200, 100]) };
    const p = tiff.downsize(img, 1, 1);
    assert.deepEqual(Array.from(p.gray), [100]);
});

test('small images are not enlarged', () => {
    const p = tiff.decodePreview(makeTiff({ width: 3, height: 2, bits: 8, samples: [1, 2, 3, 4, 5, 6] }));
    assert.equal(p.width, 3);
    assert.equal(p.height, 2);
});

for (const [name, opts] of [
    ['compressed (LZW)', { compression: 5 }],
    ['RGB', { samplesPerPixel: 3, photometric: 2 }],
    ['floating-point samples', { bits: 16, extraTags: [[339, 3, 3]] }],
    ['12 bits per sample', { bits: 12 }],
    ['tiled', { extraTags: [[322, 3, 16]] }],
]) {
    test(`unsupported: ${name} falls back to the server`, () => {
        const buf = makeTiff({ width: 2, height: 1, samples: [0, 1], ...opts });
        assert.throws(() => tiff.decodeGray8(buf), tiff.UnsupportedTiffError);
    });
}

test('not a TIFF', () => {
    assert.throws(() => tiff.decodeGray8(new TextEncoder().encode('\x89PNG\r\n\x1a\n....').buffer), tiff.UnsupportedTiffError);
});

test('truncated pixel data', () => {
    const buf = makeTiff({ width: 4, height: 4, samples: new Array(16).fill(1) });
    assert.throws(() => tiff.decodeGray8(buf.slice(0, buf.byteLength - 4)), tiff.UnsupportedTiffError);
});

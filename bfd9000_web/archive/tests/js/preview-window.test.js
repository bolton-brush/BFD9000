'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { computeWindow } = require('../../static/archive/js/tiff-preview.js');

test('film percentiles exclude bright and dark border-connected surround', () => {
    for (const surround of [0, 65535]) {
        const samples = new Uint16Array(12 * 12).fill(surround);
        for (let y = 1; y < 11; y += 1) {
            for (let x = 1; x < 11; x += 1) samples[y * 12 + x] = 10000 + ((y - 1) * 10 + x - 1) * 100;
        }
        assert.deepEqual(computeWindow(samples, 12, 12), { low: 10099, high: 19801 });
    }
});

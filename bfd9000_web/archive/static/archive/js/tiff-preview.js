/*
 * Browser-side TIFF preview decoder for Create Record (#130).
 *
 * Decodes an uncompressed grayscale TIFF (8 or 16 bits per sample, one sample per
 * pixel, stored in strips) and downsizes it to a preview, so the original does not
 * have to be uploaded just to be shown. Anything else (compression, colour, tiles,
 * other bit depths) throws UnsupportedTiffError; the caller then falls back to the
 * server preview (/api/scan/tiff-preview/).
 *
 * Brightness matches the server preview as displayed by browsers: 16-bit samples are
 * mapped linearly from 0..65535 to 0..255, 8-bit samples are used as they are. The
 * Orientation tag (274) is applied the same way Pillow applies it when the server opens
 * the file, so the preview, the AI input and the stored image_transform_ops refer to the
 * same image as before.
 *
 * Works as a classic browser script (window.BFDTiffPreview) and as a CommonJS module
 * for the Node tests in archive/tests/js/.
 */
(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) {
        module.exports = api;
    } else {
        root.BFDTiffPreview = api;
    }
})(typeof self !== 'undefined' ? self : this, function () {
    'use strict';

    const TAG = {
        IMAGE_WIDTH: 256,
        IMAGE_LENGTH: 257,
        BITS_PER_SAMPLE: 258,
        COMPRESSION: 259,
        PHOTOMETRIC: 262,
        STRIP_OFFSETS: 273,
        SAMPLES_PER_PIXEL: 277,
        ORIENTATION: 274,
        ROWS_PER_STRIP: 278,
        STRIP_BYTE_COUNTS: 279,
        PLANAR_CONFIGURATION: 284,
        TILE_WIDTH: 322,
        SAMPLE_FORMAT: 339,
    };
    const TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8 };

    class UnsupportedTiffError extends Error {
        constructor(message) {
            super(message);
            this.name = 'UnsupportedTiffError';
        }
    }

    function readIfd(view, offset, little) {
        const count = view.getUint16(offset, little);
        const tags = new Map();
        for (let i = 0; i < count; i += 1) {
            const entry = offset + 2 + i * 12;
            const tag = view.getUint16(entry, little);
            const type = view.getUint16(entry + 2, little);
            const n = view.getUint32(entry + 4, little);
            const size = TYPE_SIZE[type] || 0;
            if (!size) continue;
            const valueOffset = size * n <= 4 ? entry + 8 : view.getUint32(entry + 8, little);
            if (valueOffset + size * n > view.byteLength) {
                throw new UnsupportedTiffError(`tag ${tag} points outside the file`);
            }
            const values = [];
            for (let k = 0; k < n; k += 1) {
                const at = valueOffset + k * size;
                if (type === 3) values.push(view.getUint16(at, little));
                else if (type === 4) values.push(view.getUint32(at, little));
                else if (type === 1 || type === 7) values.push(view.getUint8(at));
                else values.push(null);
            }
            tags.set(tag, values);
        }
        return tags;
    }

    function first(tags, tag, fallback) {
        const v = tags.get(tag);
        return v && v.length ? v[0] : fallback;
    }

    /**
     * Read the first image of a TIFF into 8-bit gray samples at full resolution.
     * @param {ArrayBuffer} buffer
     * @returns {{width: number, height: number, gray: Uint8ClampedArray}}
     */
    function decodeGray8(buffer) {
        const view = new DataView(buffer);
        if (view.byteLength < 8) throw new UnsupportedTiffError('file too short');
        const order = view.getUint16(0, false);
        let little;
        if (order === 0x4949) little = true;
        else if (order === 0x4d4d) little = false;
        else throw new UnsupportedTiffError('not a TIFF file');
        if (view.getUint16(2, little) !== 42) throw new UnsupportedTiffError('BigTIFF or not a TIFF');
        const tags = readIfd(view, view.getUint32(4, little), little);

        const width = first(tags, TAG.IMAGE_WIDTH, 0);
        const height = first(tags, TAG.IMAGE_LENGTH, 0);
        const bits = first(tags, TAG.BITS_PER_SAMPLE, 1);
        const compression = first(tags, TAG.COMPRESSION, 1);
        const photometric = first(tags, TAG.PHOTOMETRIC, 1);
        const samples = first(tags, TAG.SAMPLES_PER_PIXEL, 1);
        const sampleFormat = first(tags, TAG.SAMPLE_FORMAT, 1);
        if (!width || !height) throw new UnsupportedTiffError('missing image size');
        if (compression !== 1) throw new UnsupportedTiffError(`compression ${compression}`);
        if (samples !== 1 || (photometric !== 0 && photometric !== 1)) {
            throw new UnsupportedTiffError('not single-channel grayscale');
        }
        if (bits !== 8 && bits !== 16) throw new UnsupportedTiffError(`${bits} bits per sample`);
        if (sampleFormat !== 1) throw new UnsupportedTiffError('samples are not unsigned integers');
        if (tags.has(TAG.TILE_WIDTH)) throw new UnsupportedTiffError('tiled TIFF');
        const offsets = tags.get(TAG.STRIP_OFFSETS);
        if (!offsets || !offsets.length) throw new UnsupportedTiffError('no strips');
        const counts = tags.get(TAG.STRIP_BYTE_COUNTS);
        const rowsPerStrip = Math.min(first(tags, TAG.ROWS_PER_STRIP, height), height);

        const bytesPerSample = bits / 8;
        const rowBytes = width * bytesPerSample;
        const gray = new Uint8ClampedArray(width * height);
        const invert = photometric === 0;
        let row = 0;
        for (let s = 0; s < offsets.length && row < height; s += 1) {
            const rows = Math.min(rowsPerStrip, height - row);
            const need = rows * rowBytes;
            if (counts && counts[s] !== undefined && counts[s] < need) {
                throw new UnsupportedTiffError('strip shorter than its rows');
            }
            if (offsets[s] + need > view.byteLength) throw new UnsupportedTiffError('strip outside the file');
            const base = row * width;
            if (bits === 8) {
                const src = new Uint8Array(buffer, offsets[s], need);
                for (let i = 0; i < src.length; i += 1) {
                    gray[base + i] = invert ? 255 - src[i] : src[i];
                }
            } else {
                for (let i = 0, at = offsets[s]; i < rows * width; i += 1, at += 2) {
                    const v = view.getUint16(at, little);
                    // Same as a browser showing a 16-bit PNG: linear 0..65535 -> 0..255.
                    const g = Math.round(v / 257);
                    gray[base + i] = invert ? 255 - g : g;
                }
            }
            row += rows;
        }
        if (row < height) throw new UnsupportedTiffError('strips cover fewer rows than the image');
        return orient({ width, height, gray }, first(tags, TAG.ORIENTATION, 1));
    }

    /**
     * Apply a TIFF/EXIF Orientation value (1-8) like Pillow's ImageOps.exif_transpose.
     * Unknown values leave the image unchanged, as Pillow does.
     * @returns {{width: number, height: number, gray: Uint8ClampedArray}}
     */
    function orient(image, orientation) {
        const W = image.width;
        const H = image.height;
        // Source pixel (ix, iy) for output pixel (ox, oy); swap = output is H wide.
        const maps = {
            2: [false, (ox, oy) => [W - 1 - ox, oy]],
            3: [false, (ox, oy) => [W - 1 - ox, H - 1 - oy]],
            4: [false, (ox, oy) => [ox, H - 1 - oy]],
            5: [true, (ox, oy) => [oy, ox]],
            6: [true, (ox, oy) => [oy, H - 1 - ox]],
            7: [true, (ox, oy) => [W - 1 - oy, H - 1 - ox]],
            8: [true, (ox, oy) => [W - 1 - oy, ox]],
        };
        const entry = maps[orientation];
        if (!entry) return image;
        const [swap, source] = entry;
        const w = swap ? H : W;
        const h = swap ? W : H;
        const gray = new Uint8ClampedArray(w * h);
        for (let oy = 0; oy < h; oy += 1) {
            for (let ox = 0; ox < w; ox += 1) {
                const [ix, iy] = source(ox, oy);
                gray[oy * w + ox] = image.gray[iy * W + ix];
            }
        }
        return { width: w, height: h, gray };
    }

    /**
     * Box-filter downsizing so the result fits in maxWidth x maxHeight.
     * @returns {{width: number, height: number, gray: Uint8ClampedArray}}
     */
    function downsize(image, maxWidth, maxHeight) {
        const ratio = Math.min(1, maxWidth / image.width, maxHeight / image.height);
        const w = Math.max(1, Math.round(image.width * ratio));
        const h = Math.max(1, Math.round(image.height * ratio));
        if (w === image.width && h === image.height) return image;
        const out = new Uint8ClampedArray(w * h);
        for (let y = 0; y < h; y += 1) {
            const y0 = Math.floor((y * image.height) / h);
            const y1 = Math.max(y0 + 1, Math.floor(((y + 1) * image.height) / h));
            for (let x = 0; x < w; x += 1) {
                const x0 = Math.floor((x * image.width) / w);
                const x1 = Math.max(x0 + 1, Math.floor(((x + 1) * image.width) / w));
                let sum = 0;
                for (let yy = y0; yy < y1; yy += 1) {
                    const rowBase = yy * image.width;
                    for (let xx = x0; xx < x1; xx += 1) sum += image.gray[rowBase + xx];
                }
                out[y * w + x] = Math.round(sum / ((y1 - y0) * (x1 - x0)));
            }
        }
        return { width: w, height: h, gray: out };
    }

    /**
     * Decode a TIFF and return a preview of at most maxWidth x maxHeight pixels.
     * @param {ArrayBuffer} buffer
     */
    function decodePreview(buffer, maxWidth = 800, maxHeight = 600) {
        return downsize(decodeGray8(buffer), maxWidth, maxHeight);
    }

    /**
     * Browser only: decode a TIFF File into a PNG File of the preview.
     * @param {File} file
     * @returns {Promise<File>}
     */
    async function tiffFileToPreviewPng(file, maxWidth = 800, maxHeight = 600) {
        const preview = decodePreview(await file.arrayBuffer(), maxWidth, maxHeight);
        const canvas = document.createElement('canvas');
        canvas.width = preview.width;
        canvas.height = preview.height;
        const ctx = canvas.getContext('2d');
        const rgba = ctx.createImageData(preview.width, preview.height);
        for (let i = 0; i < preview.gray.length; i += 1) {
            const g = preview.gray[i];
            rgba.data[i * 4] = g;
            rgba.data[i * 4 + 1] = g;
            rgba.data[i * 4 + 2] = g;
            rgba.data[i * 4 + 3] = 255;
        }
        ctx.putImageData(rgba, 0, 0);
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
        if (!blob) throw new Error('could not encode the preview as PNG');
        const baseName = file.name.replace(/\.(tif|tiff)$/i, '');
        return new File([blob], `${baseName}.png`, { type: 'image/png' });
    }

    return { UnsupportedTiffError, decodeGray8, decodePreview, downsize, orient, tiffFileToPreviewPng };
});

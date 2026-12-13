# TIFF display windows

Create Record displays grayscale TIFFs with increased contrast. The browser and Django
server compute a display window from full-depth unsigned grayscale samples before
creating an 8-bit PNG. The preview remains the AI input and the source of the WebP
thumbnail. The original upload, including the pixels stored in Box, is not rewritten.

## Window computation

`archive/preview_window.py:compute_window` and the browser runtime function
`computeWindow` in `archive/static/archive/js/tiff-preview.js` accept samples, width and
height, independently of TIFF decoding. They support sample values from 0 to 65535,
including 8-bit and 12-bit data.

An integer histogram supplies an Otsu threshold (the split maximizing the separation of
two intensity groups). The mean border intensity selects a bright or dark surround. For
dark surround, the cutoff cannot exceed 10% of the observed minimum-to-maximum range;
for bright surround, it cannot fall below 90%. Four-neighbor flood fill excludes only
thresholded pixels connected to the image border. Enclosed regions remain film. This
adapts the capped threshold and border flood fill from
[scanner-comparison](https://github.com/bolton-brush/scanner-comparison/blob/main/src/scanner_comparison/imaging/normalize.py)
without adding that package as a dependency.

The window limits are the film histogram's 1st and 99th percentiles, with linear
interpolation at rank `(sample_count - 1) * percentile`. Images narrower or shorter than
three pixels, or with fewer than two retained pixels, use the whole histogram. A
collapsed percentile range uses the observed range; a constant image uses zero to its
value (at least one). Pixels are clipped to the window and linearly mapped to 0–255.
Surround exclusion affects statistics, not cropping or pixel replacement.

TIFF orientation handling is unchanged: both decoders honor the TIFF orientation as
Pillow does. Preview rotate/flip operations remain separate from the display window.
Packed 12-bit, compressed and color TIFFs use the server fallback; color images do not
receive a grayscale window.

## Storage and API

`DigitalRecord.window_low` and `window_high` are optional floating-point sample-domain
limits in the original stored sample domain, before any WhiteIsZero display inversion.
WhiteIsZero reverses brightness after window mapping, not the stored window limits.
Existing records remain null; this change does not regenerate their thumbnails. New
browser TIFF previews retain the limits on the AI input file. Submit sends both limits
alongside `thumbnail_preview`, even after preview rotation or reflection. The upload
serializer requires an ordered pair in the range 0–65535.

The server fallback returns a PNG with `X-Window-Low` and `X-Window-High` response
headers for grayscale TIFFs. The browser retains these limits when resizing the PNG.
When an upload has no thumbnail preview, the server computes and stores the window while
generating the thumbnail. Non-TIFF uploads retain their existing behavior.

DICOM writing is outside this change. A later film encoder can derive WindowCenter
(0028,1050) and WindowWidth (0028,1051) from these stored sample-domain limits; the
encoder must account for its photometric interpretation and DICOM window convention. The
display window is not a transformation of archived PixelData.

## Verification

Install Nix with flakes enabled and make `systemd-runner` available on the execution
host. `nix develop` supplies the Python dependencies; no separate pip installation is
needed. See the repository [quality checks](../../README.md#code-cleanliness) for the
other lint and type checks. From the repository root:

```sh
systemd-runner -- nix develop --command python bfd9000_web/manage.py test archive.tests.test_preview_window archive.tests.test_scan_browser_preview archive.tests.test_scan
```

Run the browser runtime's Node.js tests from `bfd9000_web`:

```sh
node --test archive/tests/js/*.test.js
```

Both commands must exit successfully with all tests passing. These synthetic tests
require no Box credentials or private scans. Compare browser and server window limits
separately from resized image bytes: their resampling algorithms differ, so identical
windows do not imply identical PNG files.

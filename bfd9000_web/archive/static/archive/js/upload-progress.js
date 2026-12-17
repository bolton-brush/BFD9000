/* Browser runtime: block Create Record during an upload and the server's processing.
 * Callers retain response parsing and display errors after the dialog closes.
 */
(function (root) {
    'use strict';

    async function uploadWithProgress(url, formData, csrfToken, message, ui, createRequest = () => new XMLHttpRequest()) {
        ui.dialog.oncancel = (event) => event.preventDefault();
        ui.title.textContent = message;
        ui.status.textContent = '0%';
        ui.progress.value = 0;
        ui.dialog.showModal();
        try {
            return await new Promise((resolve, reject) => {
                const xhr = createRequest();
                const processing = () => {
                    ui.status.textContent = 'Processing…';
                    ui.progress.removeAttribute('value');
                };
                xhr.upload.onprogress = (event) => {
                    if (!event.lengthComputable || event.total <= 0) {
                        ui.status.textContent = 'Uploading…';
                        ui.progress.removeAttribute('value');
                    } else if (event.loaded >= event.total) {
                        processing();
                    } else {
                        const percent = Math.floor(event.loaded / event.total * 100);
                        ui.progress.value = percent;
                        ui.status.textContent = `${percent}%`;
                    }
                };
                xhr.upload.onload = processing;
                xhr.onload = () => {
                    try {
                        const body = [204, 205, 304].includes(xhr.status) ? null : xhr.response;
                        const headers = new Headers();
                        for (const name of ['X-Window-Low', 'X-Window-High']) {
                            const value = xhr.getResponseHeader(name);
                            if (value !== null) headers.set(name, value);
                        }
                        resolve(new Response(body, { status: xhr.status, headers }));
                    } catch (error) {
                        reject(error);
                    }
                };
                xhr.onerror = () => reject(new Error('Upload failed: network error. Please retry.'));
                xhr.onabort = () => reject(new Error('Upload was interrupted. Please retry.'));
                xhr.ontimeout = () => reject(new Error('Upload timed out. Please retry.'));
                xhr.open('POST', url);
                xhr.responseType = 'blob';
                xhr.setRequestHeader('X-CSRFToken', csrfToken);
                xhr.send(formData);
            });
        } finally {
            ui.dialog.close();
        }
    }

    root.BFDUploadProgress = { uploadWithProgress };
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = root.BFDUploadProgress;
    }
})(typeof window !== 'undefined' ? window : globalThis);

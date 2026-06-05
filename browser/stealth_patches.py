"""Browser fingerprint patches injected via `addInitScript` before page load.

Most of what playwright-stealth would do, expressed inline so we can audit it.
Run after `await context.add_init_script(STEALTH_JS)` on every BrowserContext.
"""
STEALTH_JS = r"""
(() => {
  // 1. webdriver flag — biggest tell
  try { Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => undefined }); } catch (e) {}

  // 2. plugins + mimeTypes (length matters)
  try {
    Object.defineProperty(navigator, 'plugins', {
      get: () => [
        { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer' },
        { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai' },
        { name: 'Native Client', filename: 'internal-nacl-plugin' },
      ],
    });
  } catch (e) {}

  // 3. languages
  try { Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] }); } catch (e) {}

  // 4. Permissions.query — Notification should be 'default', not 'denied'
  try {
    const origQuery = navigator.permissions && navigator.permissions.query;
    if (origQuery) {
      navigator.permissions.query = (params) =>
        params && params.name === 'notifications'
          ? Promise.resolve({ state: Notification.permission })
          : origQuery.call(navigator.permissions, params);
    }
  } catch (e) {}

  // 5. chrome runtime stub
  if (!window.chrome) window.chrome = {};
  if (!window.chrome.runtime) window.chrome.runtime = { id: undefined };

  // 6. WebGL vendor / renderer
  try {
    const getParameter = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function (p) {
      if (p === 37445) return 'Intel Inc.';                 // UNMASKED_VENDOR_WEBGL
      if (p === 37446) return 'Intel Iris OpenGL Engine';   // UNMASKED_RENDERER_WEBGL
      return getParameter.call(this, p);
    };
  } catch (e) {}

  // 7. Canvas noise
  try {
    const toDataURL = HTMLCanvasElement.prototype.toDataURL;
    HTMLCanvasElement.prototype.toDataURL = function (...args) {
      const ctx = this.getContext('2d');
      if (ctx && this.width && this.height) {
        const img = ctx.getImageData(0, 0, this.width, this.height);
        for (let i = 0; i < img.data.length; i += 4) {
          img.data[i]     ^= 1;
          img.data[i + 1] ^= 1;
          img.data[i + 2] ^= 1;
        }
        ctx.putImageData(img, 0, 0);
      }
      return toDataURL.apply(this, args);
    };
  } catch (e) {}

  // 8. AudioContext noise
  try {
    const orig = AudioBuffer.prototype.getChannelData;
    AudioBuffer.prototype.getChannelData = function (...args) {
      const data = orig.apply(this, args);
      for (let i = 0; i < data.length; i += 4096) data[i] += 1e-7 * (Math.random() - 0.5);
      return data;
    };
  } catch (e) {}
})();
"""

// Loads the real index.html in jsdom, backed by a small fake Immich server, so the
// tests drive the app with the same key presses a person would use.
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const HTML = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");

const photo = (n, extra = {}) => ({
  id: `p${n}`, type: "IMAGE", checksum: `c${n}`, originalFileName: `IMG_${n}.jpg`,
  originalPath: `/photos/IMG_${n}.jpg`, fileCreatedAt: new Date(2026, 0, 1, 0, 0, n).toISOString(),
  exifInfo: { fileSizeInByte: 1000 + n, exifImageWidth: 4000, exifImageHeight: 3000 }, ...extra,
});
const photos = (n, make = photo) => Array.from({ length: n }, (_, i) => make(i + 1));

const json = (status, body) => ({
  ok: status >= 200 && status < 300, status,
  text: async () => (body === undefined ? "" : JSON.stringify(body)),
  json: async () => body ?? {},
  blob: async () => { throw new Error("no blobs in tests"); },
});

/**
 * opts.library   assets returned by the library search (paged by the size the app asks for)
 * opts.smart     assets returned by smart search (Screenshots / Artwork)
 * opts.duplicates  Immich duplicate groups [{ duplicateId, assets }]
 * opts.failTrash   make DELETE /assets fail
 * opts.settings    saved settings to start with
 */
async function loadApp(opts = {}) {
  const calls = [];
  const server = {
    library: opts.library ?? photos(10),
    smart: opts.smart ?? [],
    duplicates: opts.duplicates ?? [],
    failTrash: !!opts.failTrash,
  };

  function route(method, url, body) {
    if (url === "/local/config") return json(200, { hasKey: true, immich_url: "http://immich.test" });
    if (url === "/local/log") return json(200, {});
    if (!url.startsWith("/api/")) return json(404, { error: "not found" });
    const p = url.slice(4);
    if (method === "GET" && p === "/users/me") return json(200, { name: "tester" });
    if (method === "GET" && p === "/server/version") return json(200, { major: 1, minor: 140, patch: 0 });
    if (method === "GET" && p === "/albums") return json(200, []);
    if (method === "GET" && p.startsWith("/albums?")) return json(200, []);
    if (method === "GET" && p === "/duplicates") return json(200, server.duplicates);
    if (method === "POST" && p === "/search/metadata") {
      if (body.originalFileName) return json(200, { assets: { items: [], total: 0, nextPage: null } });
      const size = body.size || 1000, page = body.page || 1;
      const items = server.library.slice((page - 1) * size, page * size);
      const more = page * size < server.library.length;
      return json(200, { assets: { items, total: server.library.length, nextPage: more ? String(page + 1) : null } });
    }
    if (method === "POST" && p === "/search/smart") {
      const size = body.size || 100, page = body.page || 1;
      const items = server.smart.slice((page - 1) * size, page * size);
      return json(200, { assets: { items, nextPage: page * size < server.smart.length ? String(page + 1) : null } });
    }
    if (method === "DELETE" && p === "/assets") {
      if (server.failTrash) return json(500, { message: "trash failed" });
      return json(204);
    }
    if (method === "POST" && p === "/trash/restore/assets") return json(204);
    if (method === "PUT" && p === "/assets") return json(204);
    return json(404, { message: `no fake route for ${method} ${p}` });
  }

  const errors = [];
  const dom = new JSDOM(HTML, {
    url: "http://localhost/",
    runScripts: "dangerously",
    pretendToBeVisual: true,
    beforeParse(window) {
      if (opts.settings) window.localStorage.setItem("ic.settings", JSON.stringify(opts.settings));
      window.localStorage.setItem("ic.mode", JSON.stringify(opts.mode === "dupes" ? "library" : opts.mode || "library"));
      if (opts.autoAdvance !== undefined) window.localStorage.setItem("ic.autoAdvance", JSON.stringify(opts.autoAdvance));
      window.fetch = async (url, init = {}) => {
        const method = init.method || "GET";
        const body = init.body ? JSON.parse(init.body) : undefined;
        calls.push({ method, url, body });
        return route(method, url, body);
      };
      window.confirm = () => true;
      window.IntersectionObserver = class { observe() {} disconnect() {} };
      window.HTMLElement.prototype.scrollIntoView = function () {};
      window.HTMLCanvasElement.prototype.getContext = () => ({ drawImage() {}, getImageData: () => ({ data: [] }) });
      window.console.error = (...a) => errors.push(a.join(" "));
      window.console.warn = () => {};
    },
  });
  const { window } = dom;
  const doc = window.document;
  const g = expr => window.eval(expr);

  const tick = () => new Promise(r => setTimeout(r, 0));
  async function settle() {
    for (let i = 0; i < 30; i++) { await tick(); await g("netChain"); }
  }
  async function until(fn, what) {
    for (let i = 0; i < 500; i++) { if (fn()) return; await tick(); }
    throw new Error("timed out waiting for " + what);
  }

  if (opts.mode === "dupes") {
    // Fingerprints come from thumbnails, which jsdom can't decode: give every copy in a
    // group the same fingerprint so the app sees them as identical.
    await until(() => g("M.library.loaded"), "library to load");
    const set = new Set();
    for (const grp of server.duplicates) for (const a of grp.assets) set.add(a.id);
    window.__dupIds = [...set];
    g(`for (const id of __dupIds) hashMem.set(id, { h: new Uint32Array(8).fill(0x5a5a5a5a), r: 4/3 })`);
    await g('setMode("dupes")');
    await until(() => g("DUP.loaded"), "duplicates to load");
  } else {
    const m = opts.mode || "library";
    await until(() => g(`M.${m}.loaded`) && !g(`M.${m}.loading`), `${m} to load`);
  }
  await settle();

  function press(key, mods = {}) {
    doc.dispatchEvent(new window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...mods }));
  }
  const lightboxOpen = () => !doc.querySelector("#lightbox").hidden;
  return {
    window, doc, calls, server, errors, g, press, settle, until,
    // grid views
    gridIds: () => [...doc.querySelectorAll("#view .card")].map(c => c.dataset.id),
    focusedId: () => (doc.querySelector("#view .card.focus") || {}).dataset?.id,
    // duplicates view
    dupFocusId: () => g("dupFocusAsset()?.id") ?? null,
    dupGroupKeys: () => [...g("visibleGroups().map(x => x.key)")],
    focusedCount: () => doc.querySelectorAll("#view .card.focus").length,
    // large viewer
    lightboxOpen,
    lightboxId: () => {
      if (!lightboxOpen()) return null;
      const src = doc.querySelector("#lbimg").getAttribute("src") || "";
      return (src.match(/\/assets\/([^/]+)\//) || [])[1] || null;
    },
    trashCalls: () => calls.filter(c => c.method === "DELETE" && c.url === "/api/assets").map(c => c.body.ids),
    emptyText: () => (doc.querySelector("#view .empty") || {}).textContent || "",
    close: () => window.close(),
  };
}

module.exports = { loadApp, photo, photos };

// Delete must take the photo off the screen at once and move straight to the next one,
// in every view and in the large viewer. Immich is called in the background.
const test = require("node:test");
const assert = require("node:assert/strict");
const { loadApp, photo, photos } = require("./harness");

async function app(t, opts) {
  const a = await loadApp(opts);
  t.after(async () => { await a.settle(); a.close(); });
  return a;
}
const right = (a, n) => { for (let i = 0; i < n; i++) a.press("ArrowRight"); };

test("library: Delete removes the photo and focuses the next one", async t => {
  const a = await app(t, { library: photos(5) });
  right(a, 2);
  assert.equal(a.focusedId(), "p3");
  a.press("Delete");
  // the screen changes before Immich has answered
  assert.deepEqual(a.gridIds(), ["p1", "p2", "p4", "p5"]);
  assert.equal(a.focusedId(), "p4");
  assert.equal(a.focusedCount(), 1);
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p3"]]);
  assert.equal(a.focusedId(), "p4");
});

test("library: Backspace works like Delete", async t => {
  const a = await app(t, { library: photos(3) });
  a.press("Backspace");
  assert.equal(a.focusedId(), "p2");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p1"]]);
});

test("library: Delete still advances when 'jump to next photo after a hotkey' is off", async t => {
  const a = await app(t, { library: photos(3), autoAdvance: false });
  a.press("Delete");
  assert.equal(a.focusedId(), "p2");
});

test("library: deleting several in a row walks forward through the photos", async t => {
  const a = await app(t, { library: photos(6) });
  right(a, 1);
  a.press("Delete"); a.press("Delete"); a.press("Delete");
  assert.deepEqual(a.gridIds(), ["p1", "p5", "p6"]);
  assert.equal(a.focusedId(), "p5");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p2"], ["p3"], ["p4"]]);
});

test("library: deleting the last photo focuses the one before it", async t => {
  const a = await app(t, { library: photos(4) });
  a.press("End");
  assert.equal(a.focusedId(), "p4");
  a.press("Delete");
  assert.deepEqual(a.gridIds(), ["p1", "p2", "p3"]);
  assert.equal(a.focusedId(), "p3");
});

test("library: deleting the only photo shows the empty message", async t => {
  const a = await app(t, { library: photos(1) });
  a.press("Delete");
  assert.deepEqual(a.gridIds(), []);
  assert.match(a.emptyText(), /No photos match/);
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p1"]]);
});

test("large viewer: Delete shows the next photo", async t => {
  const a = await app(t, { library: photos(5) });
  right(a, 1);
  a.press("Enter");
  assert.equal(a.lightboxId(), "p2");
  a.press("Delete");
  assert.equal(a.lightboxId(), "p3");
  a.press("Delete");
  assert.equal(a.lightboxId(), "p4");
  assert.equal(a.focusedId(), "p4");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p2"], ["p3"]]);
  assert.equal(a.lightboxId(), "p4");
});

test("large viewer: deleting the last photo shows the one before it", async t => {
  const a = await app(t, { library: photos(3) });
  a.press("End"); a.press("Enter");
  assert.equal(a.lightboxId(), "p3");
  a.press("Delete");
  assert.equal(a.lightboxId(), "p2");
});

test("large viewer: deleting the only photo closes the viewer", async t => {
  const a = await app(t, { library: photos(1) });
  a.press("Enter");
  assert.equal(a.lightboxId(), "p1");
  a.press("Delete");
  assert.equal(a.lightboxOpen(), false);
  assert.match(a.emptyText(), /No photos match/);
});

test("library: deleting a selection keeps the focus on the photo you were on", async t => {
  const a = await app(t, { library: photos(8) });
  a.press(" "); a.press("ArrowRight"); a.press(" ");       // select p1, p2
  right(a, 3);                                              // focus p5
  assert.equal(a.focusedId(), "p5");
  a.press("Delete");
  assert.deepEqual(a.gridIds(), ["p3", "p4", "p5", "p6", "p7", "p8"]);
  assert.equal(a.focusedId(), "p5");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p1", "p2"]]);
});

test("library: deleting a selection that holds the focused photo focuses the next one left", async t => {
  const a = await app(t, { library: photos(8) });
  right(a, 2); a.press(" ");                                // select p3
  right(a, 1); a.press(" ");                                // select p4, focus stays on p4
  a.press("Delete");
  assert.deepEqual(a.gridIds(), ["p1", "p2", "p5", "p6", "p7", "p8"]);
  assert.equal(a.focusedId(), "p5");
});

test("library: deleting the last loaded photo moves on to the next page", async t => {
  // the library loads 500 at a time; the 501st photo is on page 2
  const a = await app(t, { library: photos(520) });
  a.press("End");
  assert.equal(a.focusedId(), "p500");
  a.press("Delete");
  await a.until(() => a.g("M.library.items.length") === 519, "page 2 to load");
  await a.settle();
  assert.equal(a.g("M.library.items[M.library.focus].a.id"), "p501");
  assert.equal(a.focusedId(), "p501");
  assert.deepEqual(a.trashCalls(), [["p500"]]);
});

test("library: Delete advances the same way with filters on (not in any album, favourites)", async t => {
  const a = await app(t, { library: photos(4), settings: { libType: "ALL", libNotInAlbum: true, libFav: true, cell: 170, threshold: 99 } });
  const q = a.calls.find(c => c.url === "/api/search/metadata").body;
  assert.equal(q.isNotInAlbum, true);
  assert.equal(q.isFavorite, true);
  assert.equal(q.type, undefined);
  right(a, 1);
  a.press("Delete");
  assert.equal(a.focusedId(), "p3");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p2"]]);
});

test("library: if Immich refuses, the photo comes back", async t => {
  const a = await app(t, { library: photos(3), failTrash: true });
  right(a, 1);
  a.press("Delete");
  assert.deepEqual(a.gridIds(), ["p1", "p3"]);
  await a.settle();
  assert.deepEqual(a.gridIds(), ["p1", "p2", "p3"]);
  assert.ok(a.errors.some(e => /Couldn't move to trash/.test(e)));
});

test("library: Z after Delete puts the photo back in its place", async t => {
  const a = await app(t, { library: photos(4) });
  right(a, 1);
  a.press("Delete");
  await a.settle();
  a.press("z");
  await a.settle();
  assert.deepEqual(a.gridIds(), ["p1", "p2", "p3", "p4"]);
  assert.ok(a.calls.some(c => c.url === "/api/trash/restore/assets" && c.body.ids[0] === "p2"));
});

/* ---------- Screenshots and Artwork review lists ---------- */
const shot = n => photo(n, { originalFileName: `Screenshot_${n}.png`, originalMimeType: "image/png", exifInfo: { exifImageWidth: 1080, exifImageHeight: 2340 } });

test("screenshots: Delete removes the screenshot and focuses the next one", async t => {
  const a = await app(t, { mode: "shots", smart: photos(4, shot), settings: { shotsAlbum: "Screenshots", shotsKind: "chats", shotsDepth: 50, cell: 170, threshold: 99 } });
  const ids = a.gridIds();
  assert.equal(ids.length, 4);
  a.press("ArrowRight");
  a.press("Delete");
  assert.deepEqual(a.gridIds(), [ids[0], ids[2], ids[3]]);
  assert.equal(a.focusedId(), ids[2]);
  a.press("Enter");
  a.press("Delete");
  assert.equal(a.lightboxId(), ids[3]);
  await a.settle();
  assert.deepEqual(a.trashCalls(), [[ids[1]], [ids[2]]]);
});

test("artwork: Delete removes the picture and focuses the next one, last one included", async t => {
  const a = await app(t, { mode: "art", smart: photos(3), settings: { artClassical: "Art – Classical", artDigital: "Art – Digital", artDepth: 50, artFilter: "all", cell: 170, threshold: 99 } });
  const ids = a.gridIds();
  assert.equal(ids.length, 3);
  a.press("Delete");
  assert.equal(a.focusedId(), ids[1]);
  a.press("End"); a.press("Delete");
  assert.deepEqual(a.gridIds(), [ids[1]]);
  assert.equal(a.focusedId(), ids[1]);
});

/* ---------- Duplicates ---------- */
const dupGroups = (...sizes) => {
  let n = 0;
  return sizes.map((k, gi) => ({ duplicateId: `d${gi}`, assets: Array.from({ length: k }, () => photo(++n, { exifInfo: { fileSizeInByte: 9000 - n, exifImageWidth: 4000, exifImageHeight: 3000 } })) }));
};

test("duplicates: Delete trashes the copy and moves to the next copy", async t => {
  const a = await app(t, { mode: "dupes", duplicates: dupGroups(3, 2) });
  assert.deepEqual(a.dupGroupKeys(), ["im:d0", "im:d1"]);
  a.press("ArrowRight");
  assert.equal(a.dupFocusId(), "p2");
  a.press("Delete");
  assert.equal(a.dupFocusId(), "p3");
  await a.settle();
  assert.deepEqual(a.trashCalls(), [["p2"]]);
});

test("duplicates: trashing the second-last copy moves on to the next group", async t => {
  const a = await app(t, { mode: "dupes", duplicates: dupGroups(2, 2) });
  a.press("ArrowRight");
  a.press("Delete");
  assert.deepEqual(a.dupGroupKeys(), ["im:d1"]);
  assert.equal(a.dupFocusId(), "p3");
});

test("duplicates: in the large viewer, Delete shows the next copy, then the next group", async t => {
  const a = await app(t, { mode: "dupes", duplicates: dupGroups(3, 2) });
  a.press("ArrowRight"); a.press("Enter");
  assert.equal(a.lightboxId(), "p2");
  a.press("Delete");
  assert.equal(a.lightboxId(), "p3");
  a.press("Delete");
  assert.equal(a.lightboxId(), "p4");
});

test("duplicates: trashing a copy of the last group closes the viewer when nothing is left", async t => {
  const a = await app(t, { mode: "dupes", duplicates: dupGroups(2) });
  a.press("ArrowRight"); a.press("Enter");
  a.press("Delete");
  assert.equal(a.lightboxOpen(), false);
  assert.deepEqual(a.dupGroupKeys(), []);
});

test("duplicates: the only kept copy can't be trashed", async t => {
  const a = await app(t, { mode: "dupes", duplicates: dupGroups(2) });
  a.press("Delete");                                        // copy 1 is the one kept
  assert.equal(a.dupFocusId(), "p1");
  await a.settle();
  assert.deepEqual(a.trashCalls(), []);
});

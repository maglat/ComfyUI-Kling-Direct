import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

function makeWidget(name, value, callback = null) {
  return { name, value, callback, options: {} };
}
function makeNode(type, id, fields) {
  return {
    type, id, size: [400, 290], widgets: fields.map(([k, v]) => makeWidget(k, v)),
    inputs: type === "KlingVoiceLibrary" ? [{ name: "auth", link: 7 }] : [],
    addWidget(kind, name, value, callback, opts = {}) {
      const row = { type: kind, name, value, callback, options: opts };
      this.widgets.push(row);
      return row;
    },
    setDirtyCanvas() {},
    setSize(size) { this.size = size; },
  };
}
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
test("open workflow fetches Kling voices immediately, without Queue", async () => {
  let ext;
  const calls = [];
  const auth = makeNode("Kling3Full_Auth", 1, [
    ["api_key", "test-access-key"], ["base_url", "https://api-singapore.klingai.com"]
  ]);
  const lib = makeNode("KlingVoiceLibrary", 2, [
    ["source", "Kling stock voices"], ["choose_voice", "1"],
    ["name_filter", ""], ["page_num", 1], ["page_size", 30]
  ]);
  const graph = {
    _nodes: [auth, lib],
    links: { 7: { origin_id: 1 } },
    getNodeById: id => id === 1 ? auth : lib,
  };
  auth.graph = graph;
  lib.graph = graph;
  lib.getInputNode = () => auth;
  const app = { graph, registerExtension(x) { ext = x; } };
  const api = {
    async fetchApi(path, options) {
      calls.push({ path, payload: JSON.parse(options.body) });
      return {
        ok: true,
        async json() {
          return { count: 2, voices: [
            { voice_id: "850087542757535834", voice_name: "Warm Female",
              source: "stock", trial_url: "https://cdn.kling.example/female.mp3" },
            { voice_id: "9999922", voice_name: "Soft Narrator",
              source: "stock", trial_url: "https://cdn.kling.example/soft.mp3" },
          ] };
        },
      };
    },
  };
  const src = readFileSync(new URL("../web/kling_voice_selector.js", import.meta.url), "utf8")
    .replace(/^import .*;$/gm, "");
  runInNewContext(src, { app, api, console, setTimeout, clearTimeout, window: {} });
  assert.ok(ext);
  ext.nodeCreated(lib);
  ext.afterLoadGraph();
  await pause(120);
  assert.equal(calls.length, 1, "Read-only catalog fetched once on graph load");
  assert.equal(calls[0].path, "/kling_direct/voices/catalog");
  assert.equal(calls[0].payload.api_key, "test-access-key");
  assert.equal(calls[0].payload.page_size, 1000);
  assert.equal(lib.widgets.find(w => w.name === "choose_voice").value,
    "id:850087542757535834");

  const picker = lib.widgets.find(w => w.name === "Select Kling voice");
  assert.equal(picker.options.values.length, 2);
  picker.callback(picker.options.values[1]);
  assert.equal(lib.widgets.find(w => w.name === "choose_voice").value, "id:9999922");

  const sourceWidget = lib.widgets.find(w => w.name === "source");
  sourceWidget.value = "My custom voices";
  sourceWidget.callback();
  await pause(310);
  assert.equal(calls.length, 2, "Changing source reloads without Queue");
  assert.equal(calls[1].payload.source, "My custom voices");
});

test("environment-key mode omits explicit key", async () => {
  let ext;
  const graph = { _nodes: [], links: {} };
  const lib = makeNode("KlingVoiceLibrary", 3, [
    ["source", "Kling stock voices"], ["choose_voice", "1"],
    ["name_filter", ""], ["page_num", 1], ["page_size", 30]
  ]);
  lib.graph = graph;
  graph._nodes.push(lib);
  const calls = [];
  const src = readFileSync(new URL("../web/kling_voice_selector.js", import.meta.url), "utf8")
    .replace(/^import .*;$/gm, "");
  runInNewContext(src, {
    app: { graph, registerExtension(x) { ext = x; } },
    api: { async fetchApi(_path, opts) {
      calls.push(JSON.parse(opts.body));
      return { ok: true, json: async () => ({ count: 0, voices: [] }) };
    } },
    console, window: {}, setTimeout, clearTimeout
  });
  ext.afterLoadGraph();
  await pause(100);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].api_key, "");
});

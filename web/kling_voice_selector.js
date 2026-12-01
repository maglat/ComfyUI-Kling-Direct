import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";

/*
 * Kling Voice Library: fetch live stock/custom voices on workflow OPEN.
 *
 * The UI does NOT call Queue. It makes a read-only request to a same-origin
 * ComfyUI endpoint, which calls Kling's voice-list GET API server-side.
 * A selected voice is stored as "id:<voice_id>" in the existing choose_voice
 * widget so it survives save/reload and is unambiguous for numeric voice IDs.
 */
const ROUTE = "/kling_direct/voices/catalog";
const VOICE_TYPE = "KlingVoiceLibrary";
const SOURCES = ["Kling stock voices", "My custom voices", "All voices"];
const timers = new WeakMap();
const requestTokens = new WeakMap();

function widget(node, name) {
  return node?.widgets?.find(w => w.name === name);
}
function getGraph(node) {
  return node?.graph || app.graph;
}
function getConnectedAuthNode(node) {
  const graph = getGraph(node);
  const slot = node?.inputs?.findIndex(input => input.name === "auth") ?? -1;
  if (slot < 0 || !graph) return null;
  try {
    const upstream = node.getInputNode?.(slot);
    if (upstream) return upstream;
  } catch { /* Older ComfyUI versions */ }
  const linkId = node.inputs?.[slot]?.link;
  const link = graph.links?.[linkId];
  return link ? graph.getNodeById?.(link.origin_id) : null;
}
function readLocalKey(node) {
  const auth = getConnectedAuthNode(node);
  // Never read arbitrary connected nodes; only the official Kling Auth nodes.
  if (!auth || !["Kling3Full_Auth", "Kling4REST_Auth"].includes(auth.type)) return "";
  return String(widget(auth, "api_key")?.value || "").trim();
}
function markDirty(node) {
  node?.setDirtyCanvas?.(true, true);
}
function upsertStatus(node, text) {
  let w = widget(node, "Voice Library status");
  if (!w) {
    w = node.addWidget("text", "Voice Library status", text, () => {}, {
      serialize: false,
    });
  } else {
    w.value = text;
  }
  markDirty(node);
}
function choiceFor(rows, stored) {
  if (!rows.length) return null;
  const choice = String(stored || "").trim();
  if (choice.startsWith("id:")) {
    return rows.find(r => "id:" + r.voice_id === choice) || null;
  }
  if (/^[1-9]\d*$/.test(choice)) {
    return rows[Number(choice) - 1] || rows[0];
  }
  return rows.find(r => r.voice_name.toLowerCase() === choice.toLowerCase())
    || rows[0];
}
function labelFor(row) {
  return row.voice_name + " [" + row.source + "] (" + row.voice_id + ")";
}
function showChoices(node, incoming) {
  const rows = Array.isArray(incoming) ? incoming.filter(
    r => r && typeof r.voice_id === "string" && r.voice_id.length
      && typeof r.voice_name === "string"
  ) : [];
  node.__klingVoiceCatalog = rows;
  const backend = widget(node, "choose_voice");
  const current = backend?.value ?? "1";
  const chosen = choiceFor(rows, current);

  const labels = rows.map(labelFor);
  let picker = widget(node, "Select Kling voice");
  if (!picker) {
    picker = node.addWidget("combo", "Select Kling voice", "", value => {
      const row = node.__klingVoiceCatalog?.find(r => labelFor(r) === value);
      if (!row) return;
      const hidden = widget(node, "choose_voice");
      if (hidden) hidden.value = "id:" + row.voice_id;
      upsertStatus(node, "Selected: " + row.voice_name + " — ready for video");
      markDirty(node);
    }, { values: ["Loading voices..."], serialize: false });
  }
  picker.options ??= {};
  picker.options.values = labels.length ? labels : ["No voices available"];
  if (chosen) {
    picker.value = labelFor(chosen);
    // Initial default can be upgraded to a stable persisted voice ID.
    if (backend && (!current || current === "1")) {
      backend.value = "id:" + chosen.voice_id;
    }
  } else if (rows.length) {
    picker.value = "Select a voice";
  } else {
    picker.value = "No voices available";
  }
  node.setSize?.([
    Math.max(node.size?.[0] || 420, 470),
    Math.max(node.size?.[1] || 330, 375),
  ]);
  markDirty(node);
}
function previewSelected(node) {
  const selected = choiceFor(node.__klingVoiceCatalog || [], widget(node, "choose_voice")?.value);
  const url = selected?.trial_url;
  if (typeof url === "string" && /^https?:\/\//i.test(url)) {
    window.open(url, "_blank", "noopener,noreferrer");
  } else {
    upsertStatus(node, "No preview URL for this voice. Try another one.");
  }
}

async function fetchVoices(node, refresh = false) {
  if (!node?.graph) return;
  const source = widget(node, "source")?.value || SOURCES[0];
  if (!SOURCES.includes(source)) return;
  const apiKey = readLocalKey(node);
  const filter = String(widget(node, "name_filter")?.value || "");
  const seq = (requestTokens.get(node) || 0) + 1;
  requestTokens.set(node, seq);
  upsertStatus(node, "Loading Kling voices…");
  try {
    const response = await api.fetchApi(ROUTE, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source,
        // Official API supports 1–1000; request a complete catalog,
        // independent of old manual page-number widgets.
        page_size: 1000,
        name_filter: filter,
        refresh,
        // Only submit a key already entered in a connected Kling Auth node.
        // Otherwise backend reads its own KLING_API_KEY environment variable.
        api_key: apiKey,
      }),
    });
    let payload;
    try {
      payload = await response.json();
    } catch {
      throw new Error("Invalid response from ComfyUI Voice Library endpoint.");
    }
    if (!response.ok) {
      const issues = Array.isArray(payload?.warnings) ? payload.warnings : [];
      const codes = issues.map(issue => {
        const label = issue.source === "stock" ? "Stock" : "Custom";
        const code = issue.service_code != null ? "/" + issue.service_code : "";
        return label + " HTTP " + (issue.http_status ?? "?") + code;
      });
      // Compact enough to see the actual reason in ComfyUI's narrow widget.
      throw new Error(codes.length ? codes.join("; ") : String(payload?.error || "Could not load Kling voices."));
    }
    if (seq !== requestTokens.get(node) || !node.graph) return;
    showChoices(node, payload.voices);
    const problems = Array.isArray(payload.warnings) ? payload.warnings : [];
    const detail = problems.map(issue => {
      const kind = issue.source === "stock" ? "Stock" : "Custom";
      const code = issue.service_code != null ? "/code " + issue.service_code : "";
      return kind + " HTTP " + (issue.http_status ?? "?") + code;
    }).join(", ");
    if (problems.length) {
      console.warn("Kling Voice Library: one or more endpoints are unavailable:", detail);
    }
    const status = payload.count
      ? payload.count + " voices loaded • "
          + (choiceFor(node.__klingVoiceCatalog, widget(node, "choose_voice")?.value)?.voice_name || "Choose a voice")
          + (payload.cached ? " (cached)" : "")
      : "No matching voices • change source or filter";
    upsertStatus(node, detail ? status + " • " + detail : status);
  } catch (error) {
    if (seq !== requestTokens.get(node)) return;
    upsertStatus(node, "Voice Library: " + String(error?.message || error).slice(0, 200));
  }
}
function scheduleLoad(node, refresh = false, delay = 200) {
  const old = timers.get(node);
  if (old) clearTimeout(old);
  const handle = setTimeout(() => {
    timers.delete(node);
    fetchVoices(node, refresh);
  }, delay);
  timers.set(node, handle);
}
function bindAuth(node) {
  const parent = getConnectedAuthNode(node);
  if (!parent || !["Kling3Full_Auth", "Kling4REST_Auth"].includes(parent.type)) return;
  const keyWidget = widget(parent, "api_key");
  if (!keyWidget || keyWidget.__klingVoiceWatched) return;
  keyWidget.__klingVoiceWatched = true;
  const before = keyWidget.callback;
  keyWidget.callback = function (...args) {
    const result = before?.apply(this, args);
    for (const candidate of parent.graph?._nodes || []) {
      if (candidate.type === VOICE_TYPE && getConnectedAuthNode(candidate) === parent) {
        scheduleLoad(candidate, true, 600);
      }
    }
    return result;
  };
}
function configureNode(node) {
  if (!node || node.type !== VOICE_TYPE) return;
  if (node.__klingVoiceConfigured) {
    bindAuth(node);
    return;
  }
  node.__klingVoiceConfigured = true;
  node.__klingVoiceCatalog = [];
  upsertStatus(node, "Loading automatically when workflow opens…");
  showChoices(node, []);
  node.addWidget("button", "Refresh available voices", null,
    () => scheduleLoad(node, true, 0), { serialize: false });
  node.addWidget("button", "Listen to selected voice", null,
    () => previewSelected(node), { serialize: false });
  // Source, filter and page changes no longer require a Queue.
  for (const name of ["source", "name_filter"]) {
    const w = widget(node, name);
    if (!w || w.__klingVoiceWatched) continue;
    w.__klingVoiceWatched = true;
    const before = w.callback;
    w.callback = function (...args) {
      const result = before?.apply(this, args);
      scheduleLoad(node, false, 250);
      return result;
    };
  }
  const original = node.onConnectionsChange;
  node.onConnectionsChange = function (...args) {
    const result = original?.apply(this, args);
    bindAuth(this);
    scheduleLoad(this, true, 200);
    return result;
  };
  bindAuth(node);
}
function refreshVisibleLibraries() {
  const graph = app.graph;
  for (const node of graph?._nodes || []) {
    if (node.type !== VOICE_TYPE) continue;
    configureNode(node);
    bindAuth(node);
    scheduleLoad(node, false, 40);
  }
}

// ComfyUI's afterLoadGraph runs on workflow OPEN and also on tab switches.
// The library is populated without calling node.generate / Queue.
app.registerExtension({
  name: "KlingDirect.VoiceStudio",
  nodeCreated(node) {
    if (node.type !== VOICE_TYPE) return;
    configureNode(node);
    // New node additions (not workflow opens) use this fallback.
    scheduleLoad(node, false, 350);
  },
  afterLoadGraph() {
    refreshVisibleLibraries();
  },
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!["KlingVoiceLibrary", "KlingVoiceCreate", "KlingVoiceTask"].includes(nodeData.name)) {
      return;
    }
    const before = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      before?.call(this, message);
      try {
        const raw = message?.voice_result?.[0];
        if (!raw) return;
        const result = JSON.parse(raw);
        let display = widget(this, "Current voice / task");
        const text = result.voice_id
          ? (result.voice_name || "") + ": " + result.voice_id
          : "Voice task " + (result.task_id || "") + " (" + (result.status || "pending") + ")";
        if (!display) {
          display = this.addWidget("text", "Current voice / task", text, () => {}, {
            serialize: false,
          });
        } else display.value = text;
        markDirty(this);
      } catch (error) {
        console.warn("Kling Voice Studio output UI:", error);
      }
    };
  },
});

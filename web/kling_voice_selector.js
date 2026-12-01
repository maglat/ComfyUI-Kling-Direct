import { app } from "../../../scripts/app.js";

// All voice names come from Kling's authenticated API response (never hardcoded).
// This is UI-only: choose_voice remains the authoritative backend selection.
app.registerExtension({
  name: "KlingDirect.VoiceStudio",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "KlingVoiceLibrary"
      && nodeData.name !== "KlingVoiceCreate"
      && nodeData.name !== "KlingVoiceTask") return;

    const prev = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      prev?.call(this, message);
      try {
        const info = message?.voice_result?.[0];
        if (info) {
          const selected = JSON.parse(info);
          this.__klingVoiceDetails = selected;
          let widget = this.widgets?.find(w => w.name === "Current voice / task");
          const text = selected.voice_id
            ? (selected.voice_name || "") + ": " + selected.voice_id
            : "Voice task " + (selected.task_id || "") + " (" + (selected.status || "pending") + ")";
          if (!widget) {
            widget = this.addWidget("text", "Current voice / task", text, () => {}, { serialize: false });
          } else widget.value = text;
        }

        if (nodeData.name === "KlingVoiceLibrary") {
          const raw = message?.voice_catalog?.[0];
          if (!raw) return;
          const rows = JSON.parse(raw);
          if (!Array.isArray(rows) || !rows.length) return;
          const labels = rows.map((r, i) => (i + 1) + ". " + r.voice_name + " [" + r.source + "]");
          const backend = this.widgets?.find(w => w.name === "choose_voice");
          const current = Math.max(0, Math.min(rows.length - 1, Number(backend?.value || "1") - 1));
          let picker = this.widgets?.find(w => w.name === "Select stock/custom voice");
          if (!picker) {
            picker = this.addWidget("combo", "Select stock/custom voice", labels[current],
              value => {
                const index = labels.indexOf(value);
                if (index >= 0 && backend) {
                  backend.value = String(index + 1);
                  this.setDirtyCanvas(true, true);
                }
              }, { values: labels, serialize: false });
          } else {
            picker.options.values = labels;
            picker.value = labels[current];
          }
          this.__klingVoiceCatalog = rows;
          if (!this.widgets?.some(w => w.name === "Preview selected voice")) {
            this.addWidget("button", "Preview selected voice", null, () => {
              const chosen = this.widgets?.find(w => w.name === "choose_voice");
              const at = Number(chosen?.value || "1") - 1;
              const url = this.__klingVoiceCatalog?.[at]?.trial_url;
              if (typeof url === "string" && /^https?:\/\//i.test(url)) {
                window.open(url, "_blank", "noopener,noreferrer");
              } else {
                window.alert("No preview URL for this voice. Choose a different voice or refresh the library.");
              }
            }, { serialize: false });
          }
          this.setSize([Math.max(this.size[0], 420), Math.max(this.size[1], 335)]);
        }
        this.setDirtyCanvas(true, true);
      } catch (error) {
        console.warn("Kling Voice Studio catalog UI:", error);
      }
    };
  },
});

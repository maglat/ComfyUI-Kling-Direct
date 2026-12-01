# ComfyUI-Kling-Direct

A direct Kling AI integration for ComfyUI with:

- **Kling Video 4.0 Early Access REST** through the direct single API key transport
- **schema-driven Kling video** through Kling's official OAuth CLI/MCP transport, including current Kling 4.x rollouts
- **Kling Image 3.0 / Image 3.0 Omni / Image O1**
- **dynamic image-model discovery** for future Kling image releases
- **Kling 3.0 Full REST** support using the current single API key
- the original Kling-Direct legacy nodes for existing workflows

Current fork version: **4.4.1**

Repository: https://github.com/maglat/ComfyUI-Kling-Direct

---

## Current model status

As of **2026-10-26** the public Kling product/API split is:

| Area | Model | This fork |
|---|---|---|
| Video | Kling 4.0 | Yes - direct Early Access REST + official CLI/MCP |
| Video | Kling 4.0 Flash | Yes - official CLI/MCP |
| Video | Kling 3.0 | Yes - direct REST |
| Video | Kling 3.0 Turbo | Yes - direct REST |
| Image | Kling Image 3.0 | Yes |
| Image | Kling Image 3.0 Omni | Yes |
| Image | Kling Image O1 | Yes |
| Image | Kling Image 4.0 | **Released 2026-11-18. Native REST contract NOT publicly verified**; experimental preview nodes on this branch |

Kling Image 4.0 has been publicly released. Kling's Nov 18 announcement says it is available via API for developers, but the native Image 4.0 REST endpoint/schema and entitlement for existing API keys are not yet independently verified. The REST preview nodes are deliberately opt-in and may need changes.

The new Image CLI nodes are deliberately **not hard-coded to Image 3.0**. They validate the model name against the live output of `kling who_am_i`. If Kling later exposes a model such as `kling-image-v4_0`, the same nodes can use it without waiting for another hard-coded dropdown update.

---

# Installation

## New install

```bash
cd /path/to/ComfyUI/custom_nodes

git clone https://github.com/maglat/ComfyUI-Kling-Direct.git

cd ComfyUI-Kling-Direct
pip install -r requirements.txt 2>/dev/null || true
```

Restart ComfyUI afterwards.

## Update an existing installation

```bash
cd /path/to/ComfyUI/custom_nodes/ComfyUI-Kling-Direct

git remote set-url origin https://github.com/maglat/ComfyUI-Kling-Direct.git
git checkout main
git pull --ff-only origin main
```

Then restart ComfyUI.

---

# Authentication

This fork currently supports **three Kling authentication generations** because Kling exposes different product generations through different transports.

| Nodes | Authentication |
|---|---|
| Kling 4.0 Early Access REST | single `KLING_API_KEY` |
| Modern Kling Video CLI | official Kling CLI OAuth |
| Modern Kling Image CLI | official Kling CLI OAuth |
| Kling 3.0 Full REST | single `KLING_API_KEY` |
| Original legacy nodes | Access Key + Secret Key |

## Official Kling CLI / MCP

Required for the modern dynamic Kling Video and Kling Image nodes.

Node.js 18+ is required.

```bash
node --version

npm i -g @klingai/cli-global@latest --registry=https://registry.npmjs.org

kling --version   # v4.2.1 expects Kling CLI >= 0.2.3
kling login
kling who_am_i
```

The CLI uses Kling's official OAuth flow. This custom-node project does **not** request, store or print the OAuth token.

The most important diagnostic command is:

```bash
kling who_am_i
```

It returns the models, arguments, allowed values, input slots and combined-item limits currently enabled for the signed-in Kling account.

**Kling CLI 0.2.3 or newer is recommended/expected for the modern dynamic nodes.** The official 0.2.3 behavior distinguishes an omitted prompt from an explicitly empty prompt, exposes generation-command help from `who_am_i`, and documents standalone Omni audio references.

## Kling 3.0 Full REST API

The modern REST nodes use the current single Kling API key.

Recommended:

```bash
export KLING_API_KEY='YOUR_KLING_API_KEY'
```

Then leave the key field blank in:

`Kling 3.0 Full - API Key`

The environment variable avoids storing the key inside workflow JSON.

---


## Kling 4.0 local reference videos

Version 4.4.1 supports local reference videos through Kling's **official `file_upload` flow**.

Use the existing **Kling Video Loader** node and connect its `video_path` output directly to one of the optional Kling 4.0 Omni inputs:

- `base_video_path`
- `feature_video_path_1` ... `feature_video_path_5`

Kling's current REST generation API accepts video references as URLs. For local files, ComfyUI-Kling-Direct therefore calls the official Kling CLI `file_upload` command, which performs Kling's documented two-step upload-ticket flow and returns a Kling-hosted public URL. That URL is inserted into the direct Kling 4.0 REST request automatically.

**Authentication split:**
- Kling 4.0 generation: your existing `KLING_API_KEY`
- local file upload: official Kling CLI OAuth login

On the ComfyUI server, install/login once as the same OS user that runs ComfyUI:

```bash
npm i -g @klingai/cli-global
kling login
```

Public URL inputs remain supported through `base_video_url` and `feature_video_urls` and do not require the CLI upload step.

A standalone **Kling 4.0 REST • Official Video Upload** node is included for workflows that need the uploaded URL explicitly.

Supported local formats for Kling 4.0 Omni are `.mp4` and `.mov`; the local preflight rejects files larger than 300 MB.

# Kling Video 4.0 - Early Access REST

This branch adds direct API-key support for the temporary Kling Video 4.0 Early Access API.

Base URL:

```text
https://api-singapore.klingai.com
```

Authentication:

```text
Authorization: Bearer <KLING_API_KEY>
```

Implemented endpoints:

```text
POST /text-to-video/kling-4.0
POST /image-to-video/kling-4.0
POST /omni-video/kling-4.0
GET  /tasks?task_ids=<id>
```

Nodes:

- **Kling 4.0 REST • API Key**
- **Kling 4.0 REST • Access Check**
- **Kling 4.0 REST • Task Status**
- **Kling 4.0 REST • Text to Video**
- **Kling 4.0 REST • Image to Video / Multi-Keyframes**
- **Kling 4.0 REST • Omni Reference / Video Edit**

Highlights:

- 3-30 second output duration
- 720p / 1080p
- T2V aspect ratios: 21:9, 16:9, 9:16, 1:1
- I2V with first / middle / last keyframes and up to 10 images
- Omni with reference images, feature videos, one base video, Elements and Voice references
- Omni adaptive aspect ratio
- local preflight checks for documented image/reference-count limits
- original result video is downloaded to ComfyUI output and its audio is exposed as an AUDIO output
- existing Kling 3.0 REST and Kling 4.x CLI/MCP nodes remain unchanged

The temporary Early Access REST specification does not define a separate request-side audio toggle for the three Kling 4.0 endpoints. The REST nodes therefore do not invent one.


# Kling Video - dynamic CLI/MCP layer

Version **4.2.0** added the schema-driven video layer; **v4.2.1** synchronizes it with official Kling CLI 0.2.3 behavior.

The official Kling CLI/MCP backend is treated as the source of truth. The new nodes do **not** assume a fixed Kling 4.0 model ID such as `kling-video-v4_0`. Instead, they read the model names, arguments, allowed values, input slots and combined-item limits returned by:

```bash
kling who_am_i
```

This matters because Kling can roll out model names and capabilities per account/region before the public REST documentation is updated.

## Recommended dynamic video nodes

- **Kling Video - Models & Capabilities (Official CLI)**
- **Kling Video - Task Status (Official CLI)**
- **Kling Video - Text to Video (Dynamic CLI)**
- **Kling Video - Image to Video / Keyframes (Dynamic CLI)**
- **Kling Video - Omni / Video Edit (Dynamic CLI)**
- **Kling Video - Motion Control (Dynamic CLI)**

These nodes are the recommended path for Kling 4.x and future server-advertised video generations.

## How model selection works

The capability node filters the live `who_am_i` response for:

```text
text_to_video
image_to_video
omni_ref_video
motion_control
```

It returns the model names that are actually enabled for each command.

Generation nodes use a free-form model field. A model is accepted only when the live schema advertises it for that exact command.

That means the client itself does not block future names such as a hypothetical:

```text
kling-video-v4_1
kling-video-v5
```

but typing an invented model name does **not** bypass Kling's account entitlements: the node stops before a paid request if `who_am_i` does not list it.

## Live argument validation

For the dynamic nodes, these controls are schema-gated:

- duration
- aspect ratio
- resolution
- audio
- dynamic range / HDR
- keep-original-sound
- Elements
- named input slots

When a live argument publishes `allowedValues`, the selected value is checked locally before generation.

Set **duration = 0** or another control to **auto** when you want Kling's live/default behavior instead of forcing a value.

### HDR / dynamic range

The UI exposes:

```text
auto
sdr
hdr
```

but HDR is only submitted when the selected live model exposes a compatible `dynamicRange`/HDR argument. If it does not, an explicit HDR request fails before spending credits.

This avoids claiming HDR support merely because it appeared in a marketing/release document.

## Dynamic Image-to-Video / keyframes

The dynamic I2V node no longer requires a hard-coded first-frame model layout.

It supports:

- optional first frame
- optional tail/end frame
- up to eight additional ComfyUI keyframe sockets
- exact named live input slots through `named_inputs_json`
- prompt-only operation when the selected live model declares no required image input
- correct CLI 0.2.3 distinction between an omitted prompt and explicit `--prompt ""`

If the live model declares `prompt` as required and the ComfyUI prompt field is empty, v4.2.1 sends an explicit empty prompt. If prompt is optional and empty, it is omitted so the server can apply its default behavior.

Example named input:

```json
{
  "some_new_server_slot": "https://example.com/reference.png"
}
```

The slot name must exist in the selected model's live `inputs[]` declaration.

This provides an escape hatch for new keyframe/input layouts without a custom-node release.

## Dynamic Omni / Video Editing

**Kling Video - Omni / Video Edit (Dynamic CLI)** supports:

- up to 10 local ComfyUI reference-image sockets
- additional video references
- standalone audio references through repeated official CLI `--audio`
- Elements JSON using the current persistent-Element binding shape `id + bindName + type`
- a `primary_video` field for base/source/primary-video workflows
- exact server-defined inputs through `named_inputs_json`
- duration / aspect / resolution / audio / dynamic-range controls when declared
- keep-original-sound when declared
- live `combinedItemCap` validation

If the selected model declares a named primary/base/source-video slot, `primary_video` is mapped to that slot. Otherwise it is passed as a normal official CLI video reference.

Standalone audio references are now officially documented by Kling CLI 0.2.3. The node exposes an `audio_refs` multiline field and sends one `--audio` per entry. Before submission it verifies that the selected live model actually declares enough `audio_*` slots. Unsupported audio references therefore fail before upload/generation.

## Combined reference limits

The official capability schema may return:

```text
combinedItemCap:
  maxItems
  inputPrefixes
  arguments
```

The dynamic Omni/I2V path uses this information rather than maintaining a separate hard-coded "15 items forever" rule.

This is especially useful when future Kling generations change reference-count limits.

## Motion Control

The dynamic Motion Control node accepts any model advertised for `motion_control` and supports either:

- a reference motion-video URL/local path, or
- a saved Kling motion ID.

Exactly one must be supplied.

## Result handling

The CLI output parser now understands both direct tool results and the official CLI envelope:

```text
{ ok, status, body }
```

It also unwraps polled:

```text
body.generations[].result
```

before extracting `generationId`, `status` and `works[]`.

This fix is shared by the modern Image CLI nodes as well.

## Kling 4.0 compatibility nodes

The older nodes remain registered so existing v4.0/v4.1 workflows keep loading:

- **Kling 4.0 - CLI Status & Capabilities**
- **Kling 4.0 - Task Status**
- **Kling 4.0 - Text to Video (Official CLI)**
- **Kling 4.0 - Image to Video + Keyframes (Official CLI)**
- **Kling 4.0 - Omni Reference (Official CLI)**

Those compatibility nodes contain the earlier Kling-4-specific assumptions. For new workflows, prefer the **Kling Video - ... Dynamic CLI** nodes above.

---

# Kling Image

The image side now has **two modern transports**.

## 1. Direct REST Image nodes

These are useful when you want to use the normal Kling API key directly.

### Existing Image 3.0 node

- **Kling Image 3.0 Full - Generation**
- model: `kling-v3`
- endpoint family: `/v1/images/generations`
- Text to Image
- 1K / 2K
- up to 9 outputs

### Omni REST node

- **Kling Image - Omni REST (3.0 / O1)**

Selectable models:

```text
kling-v3-omni
kling-image-o1
```

The node supports:

- prompt generation
- reference images
- Element IDs
- 1K / 2K / 4K
- automatic or explicit aspect ratio
- single-image generation
- image series
- fixed series amount or automatic series amount
- up to 10 combined reference images + Elements

The older **Kling Image 3.0 Full - Omni** node remains registered unchanged so existing workflows continue to load.

---

# Dynamic Kling Image CLI/MCP support

Version 4.1 adds an image layer based on Kling's official CLI/MCP capability discovery.

## Nodes

- **Kling Image - Models & Capabilities (Official CLI)**
- **Kling Image - Text to Image (Official CLI)**
- **Kling Image - Image to Image (Official CLI)**

## Why these nodes are dynamic

The official Kling CLI does not require the client to maintain a permanent static list of all image models.

Instead:

```text
kling who_am_i
        |
        v
availableModels.text_to_image
availableModels.image_to_image
        |
        +--> model names
        +--> arguments
        +--> allowed values
        +--> input slots
```

Before a paid request, the nodes verify:

1. that the entered model exists for the selected command;
2. that requested parameters are exposed by that model;
3. that a requested value is allowed when the live schema publishes an allowed-value list.

This means a future image model can be used as soon as Kling advertises it to the account.

For example, if Kling eventually exposes:

```text
kling-image-v4_0
```

you can enter that model name in the Image CLI node. If `who_am_i` does not advertise it, the node stops **before generation**.

There is intentionally no fake Image 4.0 dropdown today.

## Current default CLI image model

```text
kling-image-v3_0
```

The exact live model list for your account always takes precedence.

## Text to Image CLI node

Exposes:

- prompt
- free-form live model name
- image count 1-9
- resolution selector
- aspect-ratio selector
- polling timeout
- advanced CLI arguments

Resolution and aspect-ratio values are only submitted when the selected live model declares those parameters.

## Image to Image CLI node

Supports:

- up to 10 ComfyUI reference-image inputs
- prompt
- dynamic model name
- image count
- resolution
- aspect ratio
- optional Elements JSON
- exact live input-slot mapping through `named_inputs_json`
- correct omitted-vs-explicit-empty prompt handling from CLI 0.2.3
- advanced CLI arguments

For Image-to-Image, `refer_image_*` uses the CLI convenience `--image` mapping. `named_inputs_json` uses exact `--input slot=value` mapping. CLI 0.2.3 does not allow mixing those two input modes in one request, so the node rejects that combination before submission.

Persistent Element bindings should use the official 0.2.3 structure:

```json
[
  {
    "id": "ELEMENT_ID",
    "bindName": "hero",
    "type": "character"
  }
]
```

If an Element object contains an `id`, the modern nodes now require `id`, `bindName` and `type` together.

Reference images are written to a temporary directory and passed to the official CLI as local files. The CLI performs its supported upload flow. The temporary files are deleted automatically after the operation.

---

# Preparing for Kling Image 4.0

There is currently **no officially released Image 4.0 API model** in this repository.

The preparation in v4.1.0 consists of:

- no fixed image-model whitelist in the CLI generation nodes;
- live model discovery through `who_am_i`;
- live argument discovery;
- allowed-value validation;
- generic result handling based on `works[]`;
- dynamic support for future model names;
- a regression test using a hypothetical `kling-image-v4_0` model to ensure the client itself does not block a future server-advertised model.

The server remains the source of truth. A model name entered manually is **not** accepted unless Kling actually advertises it for the logged-in account.

---

# Kling 3.0 Full REST

The Kling 3.0 Full nodes continue to use the direct API-key transport.

## Video nodes

- **Kling 3.0 Full - Text to Video**
- **Kling 3.0 Full - Image to Video**
- **Kling 3.0 Full - Omni Video**
- **Kling 3.0 Full - Motion Control**
- **Kling 3.0 Full - Storyboard Builder**
- **Kling 3.0 Full - Task Status**
- **Kling 3.0 Full - Health Check**

Main supported models:

```text
kling-3.0
kling-3.0-turbo
kling-3.0-omni
```

Full Kling 3.0 T2V/I2V supports the implemented 3-15 second flow, 720p/1080p/4K options, native audio controls, multi-shot and First/Last Frame where supported.

Turbo capability differences are validated before submission.

---

# Legacy Kling-Direct nodes

The original upstream nodes are intentionally retained for backwards compatibility.

This includes legacy functionality such as:

- Text/Image to Video
- Video Extend
- Lip Sync
- Advanced Lip Sync
- Avatar generation
- Effects
- Text to Speech / Audio
- Voice tools
- Virtual Try-On
- Image Extend
- Upscale
- loaders/savers
- utility nodes

Old saved workflows therefore do not need to be converted just because the fork gained new Kling generations.

---

# Architecture

```text
ComfyUI-Kling-Direct
|
+-- Original Kling-Direct
|   +-- legacy Access Key + Secret Key workflows
|
+-- Kling 3.0 Full REST
|   +-- single KLING_API_KEY
|   +-- Video 3.0 / Turbo / Omni
|   +-- Image 3.0 REST
|
+-- Kling Image REST
|   +-- kling-v3-omni
|   +-- kling-image-o1
|
+-- Official Kling CLI / MCP
    +-- OAuth login
    +-- live who_am_i capability discovery
    |
    +-- Kling Video dynamic layer (recommended)
    |   +-- live model discovery
    |   +-- Text to Video
    |   +-- Image to Video / dynamic keyframes
    |   +-- Omni / Video Edit
    |   +-- Motion Control
    |   +-- live arguments + combinedItemCap
    |
    +-- Kling 4.0 compatibility nodes
    |   +-- retained for existing workflows
    |
    +-- Kling Image
        +-- dynamic Text to Image
        +-- dynamic Image to Image
        +-- future server-advertised image models
```

---

# Safety around paid requests

The newer CLI nodes are intentionally conservative.

Before submission they validate as much as possible from the live model declaration. Invalid model names and unsupported explicitly requested parameters fail before generation.

The code also:

- invokes the CLI without a shell;
- tokenizes advanced arguments rather than shell-evaluating them;
- does not expose OAuth credentials;
- does not log the REST Authorization header;
- reuses the upstream URL/download security checks.

A successful model/schema check does not guarantee a generation will succeed; content moderation, account balance, transient service errors and other server-side conditions can still reject a task.

---

# Testing

Run:

```bash
cd /path/to/ComfyUI/custom_nodes/ComfyUI-Kling-Direct
python -m pytest tests/
```

Important test files added by this fork include:

```text
tests/test_kling3_full.py
tests/test_kling4_cli.py
tests/test_kling_video_dynamic.py
tests/test_kling_image_modern.py
```

The modern integration tests mock task submission and do not intentionally spend Kling credits.

---

# Troubleshooting

## Dynamic Video/Image CLI nodes say the CLI is missing or too old

```bash
npm i -g @klingai/cli-global@latest --registry=https://registry.npmjs.org
kling --version
```

Use **Kling CLI 0.2.3 or newer** for the v4.2.1 dynamic nodes.

## CLI exists but the node says authentication failed

```bash
kling login
kling who_am_i
```

Run these as the same Linux user that runs ComfyUI.

## A model is not available

Check:

```bash
kling who_am_i
```

Kling may roll out models per account/region/product. The ComfyUI nodes do not bypass those entitlements.

## Kling 3.0 REST authentication fails

Verify the single API key is available to the ComfyUI process:

```bash
export KLING_API_KEY='YOUR_KLING_API_KEY'
```

---

# Credits

Original project:

https://github.com/IxMxAMAR/ComfyUI-Kling-Direct

This fork and the Kling 3.0 / 4.0 / modern Image integration:

https://github.com/maglat/ComfyUI-Kling-Direct

---

# License

MIT - see `LICENSE`.


## Experimental Kling Image 4.0 REST nodes (feature branch only, November 18, 2026)

Four opt-in nodes have been added: **Text to Image**, **Image Edit** (up to 10 references),
**Image Series** (2–10 / auto), and **Long Image** (e-commerce/webpage).
They accept the existing `KLING_AUTH` output and use the provider-native field naming
reported by Picsart: `result_type`, `image_list`, `series_amount`, etc.
**IMPORTANT: the route `/v1/images/kling-v4-image` is an unverified inference from
Picsart's `kling/v1/images/kling-v4-image` provider-native workflow, not an
endpoint published by Kling.** The response task format and Base64 reference
handling are also unverified. The nodes refuse to submit until the
`enable_unverified_rest_preview` checkbox is enabled. Do not activate on
production/paid workflows before Kling publishes or confirms the contract.
This branch does not change any existing Kling 3.0/4.0 production nodes.

Sources: https://kling.ai/blog/kling-image-4-stunningly-realistic-sharp-precise ;
https://kling.ai/document-api/apiReference/model/imageGeneration ;
https://picsart.com/api-platform/models/kling-image-4.0 .


### Preview request switch visibility (2026-11-18)

The four experimental Image 4.0 REST nodes now expose an explicit **dropdown**
`enable_unverified_rest_preview` with `BLOCKED - do not send API request`
(default) and `ALLOW - send unverified REST test request`. This replaces the
BOOLEAN control that some ComfyUI frontends did not render. Restart ComfyUI,
hard-refresh the browser, **remove the old node and add it again** so its widget
schema is recreated, then consciously select the ALLOW mode only if you accept
an unverified potentially billable call. This is NOT confirmation that the
native Image 4.0 endpoint or request schema works.


## 2026-11-18: Kling Image 4.0 official API routes and request fix

Kling's **official 2026-11-17 API release notes** identify:

- `POST /image-generation/kling-4.0` for single images, edits and series.
- `POST /long-image-generation/kling-4.0` for e-commerce/webpage long image.
- `GET /tasks?task_ids=<id>` for status and output URLs.

The earlier preview assumption `/v1/images/kling-v4-image` was incorrect (HTTP 404).
The four existing node IDs are retained to preserve saved workflows. Request
payloads now have `contents` (prompt and optional `refer_image` inputs) and
`settings` (resolution, aspect, result type, number of images or long-image skill).
Normal API-key Bearer authentication is retained. The `ALLOW` opt-in dropdown
is retained for backwards compatibility, to prevent surprise paid requests.

Full native request execution and API-key entitlement have **not** yet been
verified with an authenticated Kling account; do a single 2k, n=1 test first.
Kling charges for reference inputs as well as output images. Older general
image resource packs may not cover Image 4.0; check your account balance.

Official release notes: https://kling.ai/document-api/updates/api
Provider-native schema example (third party, not Kling's developer reference):
https://api-cn.apimaster.ai/docs/en/api/images/kling-image-4.0


## 2026-11-18: Multi-image section output for Long Image

The **Kling Image 4.0 REST - Long Image** node now has a fifth output,
`sections` (ComfyUI IMAGE batch), while keeping its original four
outputs and their indexes unchanged. A new optional `section_count`
control selects 2–18 equal-height full-width slices (default 6).
Connect `sections` to ComfyUI's `Save Image` node to export separate
numbered image files. `image` still returns the full tall page.

Kling's Long Image API produces one tall composition. The sections
are **local crops of that image**, not multiple independently generated
pictures or semantically isolated layers. The last slice is edge-padded
by up to `section_count-1` rows so ComfyUI can batch equal-sized images.

The new **Kling Image 4.0 - Split Long Image (Local)** utility node
takes any previously generated IMAGE and outputs the same sections
batch without calling Kling. Changing the section count there
does **not** spend additional API credits. This is recommended for
experimenting with crop count and Save Image settings.

Older saved Long Image workflows should retain their original output
links (ports 0–3). Refresh ComfyUI/recreate the node to expose the new
`sections` port and optional control. The existing Image Edit, Series,
and Video nodes are unchanged.


## Kling CPU Layer Tools (optional, no GPU or extra API)

Five nodes are integrated directly into this extension in the
`Kling CPU Layer Tools` category:

- **Remove Background**: free CPU model via rembg, returns RGB cutout + MASK.
- **Extract Layer from Mask**: separate original IMAGE into an RGB layer + MASK.
- **Move Layer**: offset a masked layer by X/Y pixels.
- **Inpaint Background (OpenCV)**: approximate the hidden pixels underneath
  the original object; not photorealistic for large or complex regions.
- **Composite Layers**: overlay up to four image + mask pairs on a background.

The last four run using the repository's existing dependencies. For automatic
foreground masking, install the optional rembg CPU packages into the **same**
Python environment that runs ComfyUI:

```bash
cd /root/comfyui/custom_nodes/ComfyUI-Kling-Direct
/root/comfyui/venv/bin/python -m pip install -r requirements-cpu-layers.txt
```

Then restart ComfyUI. The first rembg run may download model weights; after
that, inference runs on CPU. This is not a Kling/Image 4 proprietary layer
API: it performs standard RGB/mask operations. Extracted objects have
separate masks (not Photoshop-compatible vector layers), automatic text
editing isn't provided, and missing background details must be approximated.

Example: `workflows/61_kling_cpu_layer_editor_example.json`.
Select a local Kling output in Load Image before queuing. There are no keys
or API calls in this example.


## Easy Layers: visual editing with two clicks (recommended)

Use the new **Kling - Easy Layers (Visual Editor)** node instead of wiring
Remove Background → Extract Layer → Move Layer → Inpaint → Composite by hand.
It integrates with ComfyUI's native **Create Layered Image** compositor.

Workflow: `workflows/62_kling_easy_layers_visual_editor.json`.

1. Choose an existing image using Load Image (or an Image 4.0 output).
2. Run **Kling - Easy Layers** in **Auto: product/person (CPU)** mode.
3. Open the native compositor's visual editor and drag/move/scale/hide the
   isolated object; save the composition.
4. Queue again, and the Save Image node writes the edited result.

The Easy Layers node returns `LAYERS` (native version-1 layer document),
a preview IMAGE, and a `MASK` (1=foreground selection).
The compositor receives two named layers: an approximated background and an
independently movable foreground. Its mask uses 1=transparent, the reverse of
this node's selection output. Use **Manual: painted mask** and connect a painted
Load Image MASK when the automatic CPU model selects the wrong object.

For Image Series IMAGE batches, optional `image_number` selects one frame
(1-based) to edit. It does not resend a generation request.

Automatic segmentation requires the **optional** rembg/onnxruntime CPU packages
(`requirements-cpu-layers.txt`); manual selection works without rembg.
The OpenCV background repair is approximate and can look artificial in large
or complex areas. Only foreground/background raster separation is provided;
it does not create true editable text, vector, or separate individual objects.

The native visual editor is provided by ComfyUI 0.31+ through the
`ImageCompositor` node, displayed as "Create Layered Image". If the node is
missing, update your local ComfyUI and frontend. No custom frontend JS is used.


## 2026-12-01: Image 4.0 references auto-prepared (Image Edit / Series / Long)

Kling's Image 4.0 API requires each reference to have **both dimensions
>=300px**, aspect ratio **2:5–5:2**, and file size **<=30 MB**.
Previously the Image Edit node failed locally if an image was too small.
Now every real reference connected to our Image 4.0 nodes is automatically
prepared **before** the paid request:
- Upscale under-sized images proportionally (e.g. 258x359 -> 300x418).
- Downscale very large references to a local 4096px maximum long edge.
- For extreme aspect ratios, pad the edges without cropping content.
- Log actual original and prepared dimensions.
- Ignore empty optional inputs returned as Python `None` by Image Conveyor.
- Reject 1-8px placeholder images with a clear error instead of sending
  blank references and potentially incurring API charges.

Input slot order is preserved for connected images, and IDs are compacted
(`@image_1`, `@image_2`, ...). **A valid reference is never silently
discarded**. Upscaling increases dimensions, not genuine image detail.
Use original high-resolution product photos whenever possible.

For easier diagnosis, a simple two-image edit workflow is provided in
`workflows/63_kling4_image_edit_two_references.json`.
This sample bypasses Image Conveyor to avoid its separate queue-state errors.

Official input specs: https://kling.ai/document-api/api/image/4-0


## 2026-12-01: Automatic input image preparation for Kling Video 4.0

Kling Video 4.0 REST, legacy CLI and dynamic CLI workflows now automatically
prepare connected ComfyUI IMAGE inputs to meet Kling's minimum 300x300px
reference dimensions and 2:5–5:2 aspect-ratio limits. This covers:

- Image-to-Video: first frame, up to 8 middle/keyframes, last/tail frame
- Omni Video: keyframes and all connected image references
- Dynamic Video CLI: image-based slots when the selected model is Kling 4.0

A shared local CPU preprocessor (`shared/image_preflight.py`) is also used by
Kling Image 4.0 Image Edit/Series/Long Image reference inputs.
Small images are **upscaled proportionally**, oversized images are resized to
a local max long edge of 4096px, and extreme ratios are **edge-padded instead
of cropped**, preserving the full garment, model and logos. Valid images
are otherwise unchanged; 1–8px placeholder inputs are rejected with a clear
error before a billable generation request.

This is image-size adjustment, not AI super-resolution: it cannot restore
missing details from low-resolution source photographs. No new ComfyUI nodes
or paid API calls are required, and older non-4.0 dynamic video model behavior
is unchanged. Already generated video files and external video URLs are not
resized.


## Kling 4.0 Voice Studio (Stock + Custom Voices)

Voice cloning, live official voice library, and audio-guided Kling Video 4.0 are now supported by the Kling Voice Studio integration. It includes a voice picker and six ComfyUI workflows for voice library browsing, custom voice creation, T2V, I2V, first/last frames and V2V. Read [Voice Studio setup and usage](docs/voice_studio.md).


### Voice Library: no Queue needed to browse

Open any Kling Voice Studio workflow and the **Kling stock/custom voices appear automatically** in a searchable dropdown. Change source or name filter, click **Listen to selected voice**, and select an ID; no generation request is sent until you explicitly Queue a video workflow. The read-only ComfyUI catalog API uses your connected Kling Auth node or server-side `KLING_API_KEY`. For troubleshooting, use the built-in **Refresh available voices** button. See [Voice Studio setup](docs/voice_studio.md).

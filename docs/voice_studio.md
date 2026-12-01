# Kling 4.0 Voice Studio — Custom Voices and Stock Voices

Added in ComfyUI-Kling-Direct, December 2026.

## Available Nodes

| Node | Purpose |
| --- | --- |
| Kling - Voice Library (Stock + Custom) | Fetch actual voice names/IDs from Kling API, browse presets or custom voices, select one for downstream video |
| Kling - Create Custom Voice | Create a voice profile from uploaded ComfyUI AUDIO, local MP3/WAV/MP4/MOV file, public media URL or eligible historical video ID |
| Kling - Query Custom Voice Task | Resume/check the task if creating a custom voice takes too long |
| Kling 4.0 - Voice Studio (T2V / I2V / F+L / V2V) | One video-generation node with four modes and the chosen voice |

The original Kling 4.0 REST Text to Video, Image to Video, and Omni Video nodes
also gain an optional selected_voice_id input. Connect the STRING voice_id output
of Voice Library or Create Custom Voice.

**Important API rule:** Voice profiles are only supported on the
/omni-video/kling-4.0 endpoint, not on the dedicated text-to-video or
image-to-video endpoints. The existing Text to Video / Image to Video nodes
route via Omni only when a selected_voice_id is connected. Without a voice,
they use their original endpoints.

## Starter Workflows

- 64_kling4_voice_library_browser.json — browse Kling stock and custom voices, no video generation
- 65_kling4_create_custom_voice.json — clone from a Load Audio node
- 66_kling4_voice_t2v.json — Text to Video with selected voice
- 67_kling4_voice_i2v.json — Image to Video with selected voice
- 68_kling4_voice_first_last.json — First and Last Frame with selected voice
- 69_kling4_voice_video_to_video.json — Video to Video with selected voice

Load files from the workflows/ folder in ComfyUI.

## Choosing Stock Voices

1. Open workflow 64; connect your existing Kling API Key to the Voice Library node.
2. Select "Kling stock voices". The list is queried LIVE using
   GET /v1/general/presets-voices?pageNum=1&pageSize=30.
3. The list loads **automatically as the workflow opens**, without Queue.
   Voice names and preview URLs are displayed in an interactive dropdown.
4. Select a voice and optionally click **Listen to selected voice**.
   The stable voice ID is saved in the node immediately. No Queue is needed to browse.
5. Connect its voice_id output to the selected_voice_id socket of any
   supported Kling 4.0 video node. Queue only when you want to generate video.

The exact stock voice names can change; there are no hardcoded IDs in our code.
Use "My custom voices" or "All voices" to query other available profiles.
If a returned list has no results, check your Kling API credentials/entitlements.

## Creating Custom Voices

1. Open workflow 65.
2. In Load Audio choose a clear 5–30s recording with one consenting speaker.
3. Leave the alternative input fields voice_url, local_file_path and video_id blank.
4. Enter a voice_name of at most 20 characters and confirm you have rights.
5. Press Queue: the audio is locally turned into WAV, uploaded via the official
   Kling CLI file_upload, and the Voice Management API creates a voice task.
6. On success, the created voice_id / preview URL appears in the node's
   "Current voice / task" widget and the server logs.
7. For slow processing, query the existing task ID with Kling - Query Custom Voice Task.
   Do not submit a second voice task when the first is still processing.

**Local files and AUDIO input require official Kling CLI** on the ComfyUI host,
logged in as the same OS user that runs ComfyUI:

    npm i -g @klingai/cli-global
    kling login

This is required only for uploading local voice samples or a local base video.
To avoid the CLI, supply a public HTTPS voice_url (MP3/WAV/MP4/MOV) instead and
disconnect Load Audio. The voice creation API requires exactly one source:
voice_url or eligible video_id. Our node converts local AUDIO/file input
to a voice_url using the CLI upload.

The voice sample should be clean, only one speaker, 5–30 seconds, <=50 MB.
You must have the speaker's permission to clone and use their voice.
Voice creation and video generation can consume Kling API balance.

## Using a Voice in Video

Open workflow 66–69, choose "Kling stock voices" or "My custom voices", and
select a voice in the dropdown immediately after opening the workflow.
The Voice Library output is already wired to Video Studio.
The first voice is referenced as @voice_1 in your prompt.
**Only press Queue when you want to generate video.**

Example:

    An elegant adult female narrator speaks using @voice_1.
    In a warm, calm tone, she says: "Confidence begins with comfort."
    Cinematic premium fashion advertising, soft studio lighting.

- Text to Video: prompt + voice.
- Image to Video: first_frame + prompt + voice.
- First + Last Frame: both images + prompt + voice.
- Video to Video: base_video_url or base_video_path + editing prompt + voice.

For Video to Video tell the model to **Edit @video_1** and explicitly specify
what should stay unchanged. Local video files need the Kling CLI to upload.
For multi-voice dialogs use the full Kling 4.0 REST Omni Video node's
voice_ids field (up to three voices) and @voice_1, @voice_2, @voice_3.

Voice cloning is NOT supported by Kling 4.0 Flash. The Voice Studio workflows
route to standard Kling 4.0 Omni, not Flash.

## Known Boundaries

- The voice picker is populated automatically when you open or switch to a
  workflow; you **do not** need to press Queue to browse or select voices.
  Changing source/filter also refreshes the list. A Refresh button bypasses
  the two-minute server-side catalog cache.
- Stock and custom voice lists are read directly from the official Kling API
  via a read-only ComfyUI server endpoint. The API key is read from the
  connected Kling Auth node or from KLING_API_KEY on the ComfyUI server.
  It is never included in the catalog response.
- The selected ID is persisted in the existing choose_voice widget as
  id:<voice_id>, which works for Kling's long numeric voice IDs. The actual
  voice_id output becomes available on Queue alongside downstream video nodes.
  Video generation, unlike catalog browsing, can incur Kling API costs.
- Voice library data comes from the authenticated Kling API; names, quotas and
  available profiles depend on the account.
- This repository cannot verify live API acceptance without the user's
  credentials. The automated tests mock Kling responses, with no paid requests.
- A preset or cloned voice is a timbre reference, not an uploaded narration
  soundtrack. Exact speech timing and delivery can vary by generation.
- Never store API keys in saved workflow JSON. Prefer KLING_API_KEY environment.
- The standalone image-to-video API cannot accept voice profiles; when a
  voice is supplied, the plugin routes to Omni instead.

## Official API Sources

- https://kling.ai/document-api/api/video/3-0-omni/voice-customization
- https://kling.ai/document-api/api/usage-guide/kling-4-0


### Technical notes: automatic Voice Library loading

The frontend extension requests `POST /kling_direct/voices/catalog` on opening a workflow or changing its voice source. The ComfyUI server uses the authenticated read-only Kling `GET /v1/general/presets-voices` and/or `GET /v1/general/custom-voices` endpoints. There is no generation task and no workflow Queue required to populate the dropdown. The official API allows up to 1000 voices per source in one page; the UI fetches that maximum. Results are cached for 120 seconds per credential and source to limit repeated API queries, but the **Refresh available voices** button bypasses the cache.

The ComfyUI server must have internet access to Kling. If the Auth node is empty, configure `KLING_API_KEY` in the ComfyUI server environment. If the Auth node contains the key, the browser sends it only to ComfyUI's same-origin server endpoint; the backend never uses user-provided destination URLs. The voice catalog response contains names, public preview URLs and voice IDs, never the API key. Existing saved workflow `choose_voice` indexes or names continue to work.


### Diagnosing Voice Library failures

When **All voices** is selected, Stock Voices and Custom Voices are queried independently. An inaccessible endpoint no longer hides the voices returned by the other. The UI shows the failing source and its safe HTTP/Kling service code (for example `Custom HTTP 403/code 1103`). A 403/1103 usually means Kling has not authorized that specific API capability for your key, even if video generation works. A 401/1000 indicates authentication failure; a 404/1202 usually means the endpoint/method is unavailable; a 400/1200 may mean invalid query parameters. The catalog now uses `pageSize=30` with pagination instead of a single large request.

When a voice has already been selected in the browser, the queued Video Studio node passes its stored voice ID directly to Kling Omni **without another Voice Library API lookup**. This also protects video generation from a separate unavailable library endpoint. All catalog lookups remain read-only and do not charge for video generation.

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
3. Press Queue. The available voice names, preview URLs and IDs are shown
   in the ComfyUI log and an interactive picker appears inside the node.
4. Choose the desired voice. Press Queue again to update the selected voice_id.
5. The voice_id STRING can be connected to the selected_voice_id socket
   of any supported Kling 4.0 video node.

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
select a voice. The Voice Library output is already wired to Video Studio.
The first voice is referenced as @voice_1 in your prompt.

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

- The voice picker is populated after the first Voice Library execution.
  You must Queue again after selecting a different voice to update downstream
  voice_id. The backend still accepts a voice name or a 1-based selection index.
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

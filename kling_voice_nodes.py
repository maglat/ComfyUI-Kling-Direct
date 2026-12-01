"""Kling Voice Studio: custom cloning, preset/custom library, voice-driven Video 4.0."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import torch

try:
    from .kling3_full import _client_from_auth, _sleep_interruptible, _interrupt_check
    from .kling4_rest import (
        Kling4REST_OmniVideo, Kling4CLIError, _run_cli,
        _extract_material_url, _validate_public_url,
    )
except ImportError:
    from kling3_full import _client_from_auth, _sleep_interruptible, _interrupt_check
    from kling4_rest import (
        Kling4REST_OmniVideo, Kling4CLIError, _run_cli,
        _extract_material_url, _validate_public_url,
    )

VOICE_ENDPOINT = "/v1/general/custom-voices"
STOCK_ENDPOINT = "/v1/general/presets-voices"
CATEGORY = "Kling 4.0 REST/Voice Studio"
SOURCES = ["Kling stock voices", "My custom voices", "All voices"]
MODES = ["Text to Video", "Image to Video", "First + Last Frame", "Video to Video"]


def _safe_id(value, label="voice_id"):
    val = str(value or "").strip()
    if val and (len(val) > 160 or any(ord(c) < 33 for c in val)):
        raise ValueError(f"{label} must have no whitespace/control characters (max 160).")
    return val


def _voice_rows(response):
    data = response.get("data") or []
    if isinstance(data, dict):
        data = data.get("list") or data.get("records") or data.get("items") or [data]
    if not isinstance(data, list):
        return []
    rows = []
    for task in data:
        if not isinstance(task, dict) or task.get("task_status") in ("failed", "processing", "submitted"):
            continue
        result = task.get("task_result") or {}
        voices = result.get("voices") or [] if isinstance(result, dict) else []
        if not voices and "voice_id" in task:
            voices = [task]
        for voice in voices:
            if not isinstance(voice, dict):
                continue
            voice_id = _safe_id(voice.get("voice_id"))
            if voice_id:
                rows.append(dict(
                    voice_id=voice_id,
                    voice_name=str(voice.get("voice_name") or voice_id),
                    trial_url=str(voice.get("trial_url") or ""),
                    owned_by=str(voice.get("owned_by") or ""),
                ))
    return rows


def _fetch_voices(auth, source, page_num=1, page_size=30):
    endpoints = []
    if source in (SOURCES[0], SOURCES[2]):
        endpoints.append(("stock", STOCK_ENDPOINT))
    if source in (SOURCES[1], SOURCES[2]):
        endpoints.append(("custom", VOICE_ENDPOINT))
    if not endpoints:
        raise ValueError("Invalid voice source.")
    client = _client_from_auth(auth)
    rows = []
    try:
        for kind, path in endpoints:
            data = client._request("GET", path, params={"pageNum": page_num, "pageSize": page_size}, timeout=60)
            for row in _voice_rows(data):
                row["source"] = kind
                rows.append(row)
        return rows
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            close()


def _query_task(client, task_id):
    task_id = _safe_id(task_id, "task_id")
    if not task_id:
        raise ValueError("Voice task_id is missing.")
    data = client._request("GET", f"{VOICE_ENDPOINT}/{task_id}", timeout=60).get("data") or {}
    if not isinstance(data, dict):
        raise RuntimeError("Invalid Kling voice task response.")
    return data


def _get_voice(task):
    result = task.get("task_result") or {}
    voices = result.get("voices") or [] if isinstance(result, dict) else []
    if not voices:
        return "", "", ""
    row = voices[0]
    return (str(row.get("voice_id") or ""),
            str(row.get("voice_name") or ""),
            str(row.get("trial_url") or ""))


def _poll_voice(client, task_id, timeout_seconds):
    start = time.monotonic()
    while True:
        _interrupt_check()
        task = _query_task(client, task_id)
        status = str(task.get("task_status") or "").lower()
        if status == "succeed":
            return task
        if status == "failed":
            raise RuntimeError(f"Kling voice task {task_id} failed: {str(task.get('task_status_msg') or '')[:500]}")
        if status not in ("submitted", "processing", ""):
            raise RuntimeError(f"Unknown status '{status}' on voice task {task_id}.")
        if time.monotonic() - start > timeout_seconds:
            raise TimeoutError(
                f"Voice task {task_id} is still running. Do not submit a second voice task; "
                "use Kling - Query Custom Voice Task instead."
            )
        _sleep_interruptible(5)


def _upload_file(file_path):
    try:
        path = Path(str(file_path or "").strip()).expanduser().resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise ValueError("Local voice sample path is invalid or does not exist.") from exc
    if not path.is_file() or path.suffix.lower() not in (".mp3", ".wav", ".mp4", ".mov"):
        raise ValueError("Local voice sample must be an MP3, WAV, MP4 or MOV file.")
    if path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError("Voice sample must be smaller than 50 MB.")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if probe.returncode == 0:
            length = float(probe.stdout.strip())
            if not 5 <= length <= 30:
                raise ValueError(f"Voice sample must be 5–30s; got {length:.1f}s.")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    try:
        payload = _run_cli(["file_upload", str(path), "--quiet"], timeout=600)
    except (Kling4CLIError, TimeoutError, FileNotFoundError) as exc:
        raise RuntimeError(
            "Local voice upload requires Kling CLI logged in under the ComfyUI user. "
            "Install the official Kling CLI and run kling login, or supply a public voice_url. "
            + str(exc)[:400]
        ) from exc
    url = _extract_material_url(payload)
    if not url:
        raise RuntimeError("Kling CLI file_upload did not return a usable media URL.")
    return _validate_public_url(url, "uploaded voice_url")


def _save_audio(audio, path):
    if not isinstance(audio, dict) or "waveform" not in audio or "sample_rate" not in audio:
        raise ValueError("Connect a ComfyUI AUDIO input with waveform and sample_rate.")
    audio_tensor = audio["waveform"]
    if not isinstance(audio_tensor, torch.Tensor):
        raise ValueError("Voice AUDIO waveform must be a torch tensor.")
    if audio_tensor.ndim == 3:
        audio_tensor = audio_tensor[0]
    if audio_tensor.ndim == 1:
        audio_tensor = audio_tensor.unsqueeze(0)
    if audio_tensor.ndim != 2 or not audio_tensor.shape[-1]:
        raise ValueError("AUDIO must have [channels, samples] shape.")
    rate = int(audio["sample_rate"])
    if rate < 8000 or rate > 192000:
        raise ValueError("Unsupported audio sample rate.")
    seconds = audio_tensor.shape[-1] / rate
    if not 5 <= seconds <= 30:
        raise ValueError(f"Voice sample must be 5–30 seconds; got {seconds:.1f}s.")
    mono = audio_tensor.detach().to(device="cpu", dtype=torch.float32).mean(dim=0)
    if not torch.isfinite(mono).all():
        raise ValueError("Audio contains non-finite samples.")
    pcm = (mono.clamp(-1, 1) * 32767).to(torch.int16).numpy().tobytes()
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)


class KlingVoiceCreate:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "auth": ("KLING_AUTH",),
                "voice_name": ("STRING", {"default": "Campaign Voice"}),
                "voice_url": ("STRING", {"default": "", "tooltip": "Public URL to 5-30s audio; exclusive with AUDIO, local path, video_id."}),
                "local_file_path": ("STRING", {"default": "", "tooltip": "Optional existing file path on the ComfyUI server; needs Kling CLI login."}),
                "video_id": ("STRING", {"default": "", "tooltip": "Optional eligible historic Kling video ID."}),
                "confirm_voice_rights": ("BOOLEAN", {"default": False, "tooltip": "I have permission from the voice's speaker."}),
                "wait_for_result": ("BOOLEAN", {"default": True}),
                "timeout_seconds": ("INT", {"default": 300, "min": 30, "max": 1200}),
            },
            "optional": {"audio": ("AUDIO",)},
        }
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("voice_id", "voice_name", "task_id", "trial_url", "metadata_json")
    FUNCTION = "create"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def create(self, auth, voice_name, voice_url="", local_file_path="", video_id="",
               confirm_voice_rights=False, wait_for_result=True, timeout_seconds=300, audio=None):
        if not confirm_voice_rights:
            raise ValueError("Confirm that you have permission to clone and use this voice.")
        name = str(voice_name or "").strip()
        if not 1 <= len(name) <= 20:
            raise ValueError("Kling voice name must have 1–20 characters.")
        sources = sum(bool(x) for x in (str(voice_url).strip(), str(local_file_path).strip(),
                                      str(video_id).strip(), audio is not None))
        if sources != 1:
            raise ValueError("Supply exactly one voice source: AUDIO, local_file_path, voice_url, or video_id.")
        if audio is not None:
            with tempfile.TemporaryDirectory(prefix="kling-voice-") as directory:
                filename = Path(directory) / "sample.wav"
                _save_audio(audio, filename)
                media_url = _upload_file(str(filename))
        elif str(local_file_path).strip():
            media_url = _upload_file(local_file_path)
        elif str(voice_url).strip():
            media_url = _validate_public_url(voice_url, "voice_url")
        else:
            media_url = ""
        body = {"voice_name": name}
        if media_url:
            body["voice_url"] = media_url
        else:
            body["video_id"] = str(video_id).strip()
        client = _client_from_auth(auth)
        payload = client._request("POST", VOICE_ENDPOINT, body=body, timeout=180)
        data = payload.get("data") or {}
        task_id = _safe_id(data.get("task_id"), "task_id")
        if not task_id:
            raise RuntimeError("Kling did not return a task_id: " + json.dumps(payload)[:1000])
        print(f"[KLING VOICE] Created custom voice task: {task_id}")
        task = _poll_voice(client, task_id, int(timeout_seconds)) if wait_for_result else data
        voice_id, voice_name_result, preview_url = _get_voice(task)
        if str(task.get("task_status") or "") == "succeed" and not voice_id:
            raise RuntimeError(f"Kling voice task {task_id} succeeded but returned no voice ID.")
        if voice_id:
            print(f"[KLING VOICE] Ready: {voice_name_result or name} -> {voice_id}")
        result = (voice_id, voice_name_result or name, task_id, preview_url,
                  json.dumps(task, ensure_ascii=False))
        return {"result": result, "ui": {
            "voice_result": [json.dumps({"voice_id": voice_id, "voice_name": result[1],
                                         "task_id": task_id, "trial_url": preview_url,
                                         "status": task.get("task_status")}, ensure_ascii=False)]
        }}


class KlingVoiceTask:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "auth": ("KLING_AUTH",),
            "task_id": ("STRING", {"default": ""}),
            "wait_for_result": ("BOOLEAN", {"default": False}),
            "timeout_seconds": ("INT", {"default": 300, "min": 30, "max": 1200}),
        }}
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("voice_id", "voice_name", "task_id", "trial_url", "metadata_json")
    FUNCTION = "query"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def query(self, auth, task_id, wait_for_result=False, timeout_seconds=300):
        client = _client_from_auth(auth)
        task = _poll_voice(client, task_id, int(timeout_seconds)) if wait_for_result else _query_task(client, task_id)
        voice_id, voice_name, preview = _get_voice(task)
        result = (voice_id, voice_name, str(task_id), preview,
                  json.dumps(task, ensure_ascii=False))
        return {"result": result, "ui": {
            "voice_result": [json.dumps({"voice_id": voice_id, "voice_name": voice_name,
                                         "task_id": task_id, "trial_url": preview,
                                         "status": task.get("task_status")}, ensure_ascii=False)]
        }}


class KlingVoiceLibrary:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "auth": ("KLING_AUTH",),
            "source": (SOURCES, {"default": SOURCES[0]}),
            "choose_voice": ("STRING", {
                "default": "1",
                "tooltip": "Voice ID (id:...), exact voice name, or legacy 1-based index. The frontend loads choices without Queue.",
            }),
            "name_filter": ("STRING", {"default": ""}),
            "page_num": ("INT", {"default": 1, "min": 1, "max": 1000}),
            "page_size": ("INT", {"default": 30, "min": 1, "max": 100}),
        }}
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "INT")
    RETURN_NAMES = ("voice_id", "voice_name", "trial_url", "catalog_json", "result_count")
    FUNCTION = "list_and_select"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def list_and_select(self, auth, source, choose_voice="1", name_filter="", page_num=1, page_size=30):
        choice = str(choose_voice or "1").strip()
        # The frontend already queried the official voice API and saved a
        # stable ID. A video Queue must not list stock/custom voices again:
        # one of those GET endpoints may be unavailable for this account.
        # Only the Omni video generation API needs the selected voice ID.
        use_stable_id = choice.startswith("id:")
        if use_stable_id:
            voice_id = _safe_id(choice[3:])
            if not voice_id:
                raise ValueError("Selected voice_id is empty. Choose a voice from the dropdown.")
            result = (voice_id, voice_id, "", "[]", 1)
            return {"result": result, "ui": {
                "voice_result": [json.dumps({"voice_id": voice_id, "voice_name": voice_id,
                                             "trial_url": ""}, ensure_ascii=False)]
            }}
        rows = _fetch_voices(auth, source, int(page_num), int(page_size))
        needle = str(name_filter or "").strip().casefold()
        if needle:
            rows = [r for r in rows if needle in r["voice_name"].casefold()]
        if not rows:
            raise ValueError("No matching voices. Try another page or source, or clear the name filter.")
        # No need to spam server logs with hundreds of official voices.
        print(f"[KLING VOICE LIBRARY] Loaded {len(rows)} voices ({source}).")
        if choice.isdigit() and int(choice) > 0:
            index = int(choice) - 1
            if index >= len(rows):
                raise ValueError(f"Voice index {choice} is outside 1–{len(rows)}.")
            chosen = rows[index]
        else:
            matches = [r for r in rows if r["voice_name"].casefold() == choice.casefold()]
            if len(matches) != 1:
                raise ValueError(f"Name '{choice}' matched {len(matches)} voices. Use the printed numeric index.")
            chosen = matches[0]
        print(f"[KLING VOICE LIBRARY] Selected {chosen['voice_name']} ({chosen['voice_id']}).")
        result = (chosen["voice_id"], chosen["voice_name"], chosen["trial_url"],
                  json.dumps(rows, indent=2, ensure_ascii=False), len(rows))
        return {"result": result, "ui": {
            "voice_catalog": [json.dumps(rows, ensure_ascii=False)],
            "voice_result": [json.dumps({"voice_id": chosen["voice_id"],
                                         "voice_name": chosen["voice_name"],
                                         "trial_url": chosen["trial_url"]}, ensure_ascii=False)]
        }}


def _voice_prompt(prompt, voice_id):
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("A video prompt is required.")
    if voice_id and "@voice_1" not in prompt:
        return prompt + "\nUse voice profile @voice_1 for all spoken dialogue or narration."
    return prompt


class KlingVoiceVideoStudio:
    @classmethod
    def INPUT_TYPES(cls):
        optional = {
            "selected_voice_id": ("STRING", {"forceInput": True}),
            "first_frame": ("IMAGE",),
            "last_frame": ("IMAGE",),
            "base_video_path": ("STRING", {"forceInput": True}),
        }
        optional.update({f"middle_frame_{i}": ("IMAGE",) for i in range(1, 9)})
        return {"required": {
            "auth": ("KLING_AUTH",),
            "mode": (MODES, {"default": MODES[0]}),
            "prompt": ("STRING", {"default": "A premium fashion campaign. A warm female voice-over says: \"Confidence begins with comfort.\"", "multiline": True}),
            "resolution": (["720p", "1080p", "4k"], {"default": "1080p"}),
            "aspect_ratio": (["adaptive", "16:9", "9:16", "1:1", "21:9"], {"default": "adaptive"}),
            "duration": ("INT", {"default": 10, "min": 3, "max": 30}),
            "base_video_url": ("STRING", {"default": "", "tooltip": "Video-to-Video: public MP4/MOV URL."}),
            "require_selected_voice": ("BOOLEAN", {"default": True}),
            "watermark": ("BOOLEAN", {"default": False}),
        }, "optional": optional}
    RETURN_TYPES = ("IMAGE", "STRING", "AUDIO", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("video", "video_file", "audio", "url", "task_id", "metadata_json")
    FUNCTION = "generate"
    CATEGORY = CATEGORY

    def generate(self, auth, mode, prompt, resolution, aspect_ratio, duration, base_video_url="",
                 require_selected_voice=True, watermark=False, selected_voice_id=None,
                 first_frame=None, last_frame=None, base_video_path=None, **kwargs):
        voice = _safe_id(selected_voice_id)
        if require_selected_voice and not voice:
            raise ValueError("No voice selected. Connect Kling - Voice Library or Create Custom Voice, or disable require_selected_voice.")
        if mode not in MODES:
            raise ValueError("Unknown Video Studio mode.")
        middles = [kwargs.get(f"middle_frame_{i}") for i in range(1, 9)]
        has_frames = first_frame is not None or last_frame is not None or any(x is not None for x in middles)
        has_video = bool(str(base_video_url or "").strip() or str(base_video_path or "").strip())
        if mode == "Text to Video" and (has_frames or has_video):
            raise ValueError("Text to Video mode does not accept images or a base video.")
        if mode == "Image to Video" and (first_frame is None or has_video):
            raise ValueError("Image to Video needs a first_frame and no base video.")
        if mode == "First + Last Frame" and (first_frame is None or last_frame is None or has_video):
            raise ValueError("First + Last Frame needs both images and no base video.")
        if mode == "Video to Video" and (not has_video or has_frames):
            raise ValueError("Video to Video needs a base video URL/path and no keyframes.")
        return Kling4REST_OmniVideo().generate(
            auth=auth, prompt=_voice_prompt(prompt, voice), resolution=resolution,
            aspect_ratio=aspect_ratio, duration=duration,
            feature_video_urls="", base_video_url=base_video_url if mode == "Video to Video" else "",
            element_ids="", voice_ids=voice,
            watermark=watermark, callback_url="", external_task_id="",
            base_video_path=base_video_path if mode == "Video to Video" else None,
            first_frame=first_frame if mode != "Text to Video" else None,
            last_frame=last_frame if mode in ("Image to Video", "First + Last Frame") else None,
            **{f"middle_frame_{i}": middles[i-1] for i in range(1, 9)},
        )


NODE_CLASS_MAPPINGS = {
    "KlingVoiceCreate": KlingVoiceCreate,
    "KlingVoiceTask": KlingVoiceTask,
    "KlingVoiceLibrary": KlingVoiceLibrary,
    "KlingVoiceVideoStudio": KlingVoiceVideoStudio,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "KlingVoiceCreate": "Kling - Create Custom Voice",
    "KlingVoiceTask": "Kling - Query Custom Voice Task",
    "KlingVoiceLibrary": "Kling - Voice Library (Stock + Custom)",
    "KlingVoiceVideoStudio": "Kling 4.0 - Voice Studio (T2V / I2V / F+L / V2V)",
}

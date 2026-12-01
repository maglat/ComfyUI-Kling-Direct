"""Offline Kling voice integration tests. No real Kling API calls."""
import json

import pytest
import torch

import kling_voice_nodes as v
import kling4_rest as r


def _stock(name="Elegant Female", voice_id="stock-001"):
    return {"voice_id": voice_id, "voice_name": name,
            "trial_url": "https://cdn.example.com/preview.mp3", "owned_by": "kling"}


def test_voice_rows_extract_official_stock_and_custom():
    data = {"data": [
        {"task_status": "succeed", "task_result": {"voices": [_stock()]}},
        {"task_status": "processing", "task_result": {"voices": [_stock("Still processing", "bad")]}},
        {"task_status": "succeed", "task_result": {"voices": [_stock("Custom voice", "custom-001")]}}
    ]}
    rows = v._voice_rows(data)
    assert [row["voice_id"] for row in rows] == ["stock-001", "custom-001"]


def test_library_live_stock_and_custom_names_are_selectable(monkeypatch):
    queries = []
    class Fake:
        def _request(self, method, path, *, params, timeout):
            queries.append((method, path, params))
            name = "Elegant Female" if "presets" in path else "My Campaign Voice"
            voice = _stock(name, "stock-id" if "presets" in path else "custom-id")
            return {"code": 0, "data": [{"task_status": "succeed",
                                         "task_result": {"voices": [voice]}}]}
    monkeypatch.setattr(v, "_client_from_auth", lambda auth: Fake())
    node = v.KlingVoiceLibrary()
    output = node.list_and_select({}, v.SOURCES[2], "My Campaign Voice", "", 1, 30)["result"]
    assert output[0] == "custom-id"
    assert output[1] == "My Campaign Voice"
    assert output[4] == 2
    assert len(queries) == 2
    assert "presets-voices" in queries[0][1]
    assert "custom-voices" in queries[1][1]
    assert [x["source"] for x in json.loads(output[3])] == ["stock", "custom"]
    assert node.list_and_select({}, v.SOURCES[0], "1", "", 1, 30)["result"][0] == "stock-id"


def test_library_ambiguous_names_do_not_select_wrong_voice(monkeypatch):
    monkeypatch.setattr(v, "_fetch_voices", lambda *args: [
        dict(voice_id="one", voice_name="Female", trial_url="", source="stock"),
        dict(voice_id="two", voice_name="Female", trial_url="", source="custom"),
    ])
    with pytest.raises(ValueError, match="matched 2"):
        v.KlingVoiceLibrary().list_and_select({}, v.SOURCES[2], "Female", "", 1, 30)


def test_create_voice_public_url_and_poll(monkeypatch):
    calls = []
    class Fake:
        def _request(self, method, path, *, body=None, timeout=60):
            calls.append((method, path, body))
            if method == "POST":
                return {"code": 0, "data": {"task_id": "voice-task-12", "task_status": "submitted"}}
            return {"code": 0, "data": {"task_status": "succeed",
                "task_result": {"voices": [_stock("My Voice", "my-voice-id")]}}}
    monkeypatch.setattr(v, "_client_from_auth", lambda auth: Fake())
    voice_id, name, task, url, metadata = v.KlingVoiceCreate().create(
        {}, "My Voice", "https://cdn.example.com/sample.mp3", "", "", True, True, 60)["result"]
    assert (voice_id, name, task) == ("my-voice-id", "My Voice", "voice-task-12")
    assert url.endswith(".mp3")
    assert calls[0][1] == "/v1/general/custom-voices"
    assert calls[0][2]["voice_url"] == "https://cdn.example.com/sample.mp3"
    assert calls[1][1] == "/v1/general/custom-voices/voice-task-12"
    assert "my-voice-id" in metadata


def test_custom_voice_requires_rights_and_exactly_one_source(monkeypatch):
    monkeypatch.setattr(v, "_client_from_auth", lambda auth: pytest.fail("No network expected"))
    with pytest.raises(ValueError, match="permission"):
        v.KlingVoiceCreate().create({}, "Female", "https://example.com/a.mp3")
    with pytest.raises(ValueError, match="exactly one"):
        v.KlingVoiceCreate().create({}, "Female", "", "", "", True)
    with pytest.raises(ValueError, match="exactly one"):
        v.KlingVoiceCreate().create({}, "Female", "https://example.com/a.mp3",
                                    "", "video-1", True)


def test_custom_voice_name_limit_20():
    with pytest.raises(ValueError, match="20"):
        v.KlingVoiceCreate().create({}, "x" * 21, "https://example.com/a.wav",
                                    "", "", True, False)


def test_audio_sample_conversion_and_duration(tmp_path):
    p = tmp_path / "voice.wav"
    v._save_audio({"waveform": torch.zeros((1,1,16000*6)),
                   "sample_rate": 16000}, p)
    import wave
    with wave.open(str(p)) as inp:
        assert inp.getnframes() == 16000 * 6
        assert inp.getnchannels() == 1
        assert inp.getframerate() == 16000
    with pytest.raises(ValueError, match="5"):
        v._save_audio({"waveform": torch.zeros((1,1,16000)),
                       "sample_rate": 16000},p)


def test_voice_studio_four_modes_route_via_omni(monkeypatch):
    calls = []
    class FakeOmni:
        def generate(self, **kwargs):
            calls.append(kwargs)
            return ("video", "path", "audio", "url", "task", "{}")
    monkeypatch.setattr(v, "Kling4REST_OmniVideo", FakeOmni)
    studio = v.KlingVoiceVideoStudio()
    sample = torch.ones((1,320,320,3))
    common = dict(auth={}, prompt="She speaks: \"Hello.\"", resolution="1080p",
                  aspect_ratio="adaptive", duration=8, selected_voice_id="female-id")
    studio.generate(mode="Text to Video", **common)
    studio.generate(mode="Image to Video", first_frame=sample, **common)
    studio.generate(mode="First + Last Frame", first_frame=sample, last_frame=sample, **common)
    studio.generate(mode="Video to Video", base_video_url="https://cdn.example.com/video.mp4", **common)
    assert len(calls) == 4
    assert all(c["voice_ids"] == "female-id" for c in calls)
    assert all("@voice_1" in c["prompt"] for c in calls)
    assert calls[0]["first_frame"] is None
    assert calls[1]["first_frame"] is sample
    assert calls[2]["last_frame"] is sample
    assert calls[3]["base_video_url"].endswith("video.mp4")


def test_voice_studio_does_not_make_silent_voice_free_video(monkeypatch):
    monkeypatch.setattr(v,"Kling4REST_OmniVideo",
                        lambda: pytest.fail("No video API call expected"))
    with pytest.raises(ValueError, match="No voice selected"):
        v.KlingVoiceVideoStudio().generate(
            {}, "Text to Video", "Hello", "720p", "16:9", 5)


def test_voice_studio_checks_mode_inputs_before_api(monkeypatch):
    monkeypatch.setattr(v,"Kling4REST_OmniVideo",
                        lambda: pytest.fail("No video API call expected"))
    with pytest.raises(ValueError, match="requires|needs"):
        v.KlingVoiceVideoStudio().generate(
            {}, "Video to Video", "Hello", "720p", "16:9", 5, selected_voice_id="a")


def test_rest_t2v_voice_auto_routes_to_omni_without_changing_normal_path(monkeypatch):
    routes = []
    class Fake:
        def generate(self, **kwargs):
            routes.append(kwargs)
            return ("video", "path", "audio", "url", "task", "{}")
    monkeypatch.setattr(r, "Kling4REST_OmniVideo", Fake)
    r.Kling4REST_TextToVideo().generate(
        {}, "She says hello.", "720p", "16:9", 5, False, "", "", selected_voice_id="voice-7")
    assert routes[0]["voice_ids"] == "voice-7"
    assert routes[0]["aspect_ratio"] == "16:9"
    assert "@voice_1" in routes[0]["prompt"]


def test_rest_i2v_first_last_with_voice_routes_to_omni(monkeypatch):
    calls = []
    class Fake:
        def generate(self, **kwargs):
            calls.append(kwargs)
            return ("video", "path", "audio", "url", "task", "{}")
    monkeypatch.setattr(r, "Kling4REST_OmniVideo", Fake)
    img = torch.zeros((1,300,300,3))
    r.Kling4REST_ImageToVideo().generate(
        {}, "Animate", "720p", 8, False, "", "",
        first_frame=img, last_frame=img, selected_voice_id="voice-3")
    assert calls[0]["first_frame"] is img
    assert calls[0]["last_frame"] is img
    assert calls[0]["voice_ids"] == "voice-3"
    assert calls[0]["aspect_ratio"] == "adaptive"


def test_rest_omni_selected_voice_joins_existing_voice_ids(monkeypatch):
    captured = {}
    class FakeClient:
        def create_new_video(self, product, model, body):
            captured.update(product=product, model=model, body=body)
            return "voice-task-video"
        def poll_new_task(self, task_id):
            return {"id": task_id, "status": "succeeded", "outputs": []}
    monkeypatch.setattr(r, "_client_from_auth", lambda auth: FakeClient())
    monkeypatch.setattr(r, "_finish", lambda task, task_id:
                        ("video", "path", "audio", "url", task_id, "{}"))
    r.Kling4REST_OmniVideo().generate(
        {}, "A woman narrates.", "720p", "adaptive", 8, "", "", "",
        "voice-1", False, "", "", selected_voice_id="voice-2")
    voices = [row for row in captured["body"]["contents"] if row["type"] == "voice"]
    assert [x["voice_id"] for x in voices] == ["voice-1", "voice-2"]
    assert [x["id"] for x in voices] == ["voice_1", "voice_2"]

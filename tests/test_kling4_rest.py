import pytest
import torch

import kling4_rest as k4


class FakeClient:
    def __init__(self, captured):
        self.captured = captured

    def create_new_video(self, product, model, body):
        self.captured.update(product=product, model=model, body=body)
        return "task-v4"

    def poll_new_task(self, task_id):
        return {
            "id": task_id,
            "status": "succeeded",
            "outputs": [
                {
                    "type": "video",
                    "id": "video-1",
                    "url": "https://example.com/out.mp4",
                    "duration": "5",
                }
            ],
        }


def _patch_network(monkeypatch, captured):
    monkeypatch.setattr(k4, "_client_from_auth", lambda auth: FakeClient(captured))
    monkeypatch.setattr(
        k4,
        "_finish",
        lambda task, task_id: (
            None,
            "out.mp4",
            None,
            task["outputs"][0]["url"],
            task_id,
            "{}",
        ),
    )


def _image():
    return torch.zeros((1, 320, 320, 3), dtype=torch.float32)


def test_text_to_video_uses_exact_early_access_endpoint_and_body(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)

    node = k4.Kling4REST_TextToVideo()
    node.generate(
        {"api_key": "x"},
        "A cinematic water drop.",
        "720p",
        "21:9",
        4,
        False,
        "",
        "external-1",
    )

    assert captured["product"] == "text-to-video"
    assert captured["model"] == "kling-4.0"
    assert captured["body"]["settings"] == {
        "duration": 4,
        "resolution": "720p",
        "aspect_ratio": "21:9",
    }
    assert captured["body"]["options"]["external_task_id"] == "external-1"
    assert "audio" not in captured["body"]["settings"]


def test_image_to_video_builds_first_middle_last_keyframes(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)
    monkeypatch.setattr(k4, "_encode_image", lambda image, label: f"b64-{label}")

    node = k4.Kling4REST_ImageToVideo()
    node.generate(
        {"api_key": "x"},
        "Move from @image_1 through @image_2 to @image_3.",
        "1080p",
        8,
        False,
        "",
        "",
        first_frame=_image(),
        middle_frame_1=_image(),
        last_frame=_image(),
    )

    assert captured["product"] == "image-to-video"
    rows = captured["body"]["contents"]
    assert rows[0]["type"] == "prompt"
    assert [(r["type"], r["id"]) for r in rows[1:]] == [
        ("first_frame", "image_1"),
        ("middle_frame", "image_2"),
        ("last_frame", "image_3"),
    ]
    assert captured["body"]["settings"] == {
        "duration": 8,
        "resolution": "1080p",
    }


def test_omni_builds_mixed_reference_payload(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)
    monkeypatch.setattr(k4, "_encode_image", lambda image, label: f"b64-{label}")

    node = k4.Kling4REST_OmniVideo()
    node.generate(
        {"api_key": "x"},
        "Use @image_1, @video_1, @video_2, @element_1 and @voice_1.",
        "1080p",
        "adaptive",
        10,
        "https://example.com/feature.mp4",
        "https://example.com/base.mp4",
        "164,136",
        "voice-a",
        False,
        "",
        "omni-test",
        refer_image_1=_image(),
    )

    assert captured["product"] == "omni-video"
    rows = captured["body"]["contents"]
    assert rows[0] == {
        "type": "prompt",
        "text": "Use @image_1, @video_1, @video_2, @element_1 and @voice_1.",
    }
    assert any(r.get("type") == "refer_image" and r.get("id") == "image_1" for r in rows)
    assert any(r.get("type") == "base_video" and r.get("id") == "video_1" for r in rows)
    assert any(r.get("type") == "feature_video" and r.get("id") == "video_2" for r in rows)
    assert any(r.get("type") == "element" and r.get("id") == "element_1" for r in rows)
    assert any(r.get("type") == "voice" and r.get("id") == "voice_1" for r in rows)
    assert captured["body"]["settings"]["aspect_ratio"] == "adaptive"


def test_omni_rejects_more_than_15_combined_items():
    node = k4.Kling4REST_OmniVideo()
    with pytest.raises(ValueError, match="15 combined"):
        node.generate(
            {"api_key": "x"},
            "prompt",
            "1080p",
            "adaptive",
            10,
            "\n".join(
                [
                    "https://example.com/a.mp4",
                    "https://example.com/b.mp4",
                    "https://example.com/c.mp4",
                    "https://example.com/d.mp4",
                    "https://example.com/e.mp4",
                ]
            ),
            "",
            "1,2,3,4,5,6,7",
            "v1,v2,v3",
            False,
            "",
            "",
            refer_image_1=_image(),
        )


def test_prompt_limit_enforced():
    with pytest.raises(ValueError, match="mixed-language limit"):
        k4._validate_prompt("a" * 26001, required=True)


def test_image_minimum_dimension_enforced():
    with pytest.raises(ValueError, match=">= 300px"):
        k4._validate_image(
            torch.zeros((1, 299, 320, 3), dtype=torch.float32),
            "image",
        )


def test_extract_material_url_from_nested_response():
    assert k4._extract_material_url(
        {"material": {"fileUrl": "https://cdn.example.com/ref.mp4"}}
    ) == "https://cdn.example.com/ref.mp4"


def test_official_upload_node_returns_url(monkeypatch):
    monkeypatch.setattr(
        k4,
        "_official_upload_video",
        lambda auth, path: (
            "https://cdn.example.com/upload.mp4",
            "material-123",
            {"id": "material-123", "url": "https://cdn.example.com/upload.mp4"},
        ),
    )
    node = k4.Kling4REST_OfficialVideoUpload()
    url, material_id, metadata = node.upload({"api_key": "x"}, "/tmp/ref.mp4")
    assert url == "https://cdn.example.com/upload.mp4"
    assert material_id == "material-123"
    assert "material-123" in metadata


def test_omni_accepts_local_feature_video_path(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)
    monkeypatch.setattr(k4, "_validate_local_video_path", lambda p, label: p)
    monkeypatch.setattr(
        k4,
        "_official_upload_video",
        lambda auth, path: (
            "https://cdn.example.com/local-feature.mp4",
            "material-1",
            {"url": "https://cdn.example.com/local-feature.mp4"},
        ),
    )

    node = k4.Kling4REST_OmniVideo()
    node.generate(
        {"api_key": "x"},
        "Use motion from @video_1.",
        "1080p",
        "adaptive",
        8,
        "",
        "",
        "",
        "",
        False,
        "",
        "",
        feature_video_path_1="/tmp/reference.mp4",
    )

    rows = captured["body"]["contents"]
    assert any(
        r.get("type") == "feature_video"
        and r.get("id") == "video_1"
        and r.get("url") == "https://cdn.example.com/local-feature.mp4"
        for r in rows
    )


def test_omni_rejects_url_and_local_base_video_together(monkeypatch):
    node = k4.Kling4REST_OmniVideo()
    with pytest.raises(ValueError, match="either base_video_url or base_video_path"):
        node.generate(
            {"api_key": "x"},
            "Edit @video_1.",
            "1080p",
            "adaptive",
            8,
            "",
            "https://example.com/base.mp4",
            "",
            "",
            False,
            "",
            "",
            base_video_path="/tmp/base.mp4",
        )


def test_official_upload_video_uses_kling_cli_file_upload(monkeypatch):
    monkeypatch.setattr(k4, "_validate_local_video_path", lambda p, label: p)
    captured = {}

    def fake_run_cli(args, timeout=60):
        captured["args"] = args
        captured["timeout"] = timeout
        return {
            "ok": True,
            "body": {
                "url": "https://cdn.example.com/reference.mp4",
                "id": "material-cli-1",
            },
        }

    monkeypatch.setattr(k4, "_run_cli", fake_run_cli)
    url, material_id, metadata = k4._official_upload_video(
        {"api_key": "rest-key"},
        "/tmp/reference.mp4",
    )

    assert captured["args"] == [
        "file_upload",
        "/tmp/reference.mp4",
        "--quiet",
    ]
    assert captured["timeout"] == 600
    assert url == "https://cdn.example.com/reference.mp4"
    assert material_id == "material-cli-1"
    assert metadata["ok"] is True


def test_official_upload_video_explains_cli_login_requirement(monkeypatch):
    monkeypatch.setattr(k4, "_validate_local_video_path", lambda p, label: p)
    monkeypatch.setattr(
        k4,
        "_run_cli",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            k4.Kling4CLIError("Not logged in")
        ),
    )
    with pytest.raises(k4.Kling3APIError, match="kling login"):
        k4._official_upload_video({"api_key": "rest-key"}, "/tmp/reference.mp4")



def test_rest_video_autoprepares_258x359_input_and_keeps_good_image(monkeypatch):
    shapes = []
    monkeypatch.setattr(k4, "tensor_to_base64_string",
                        lambda image: shapes.append(tuple(image.shape)) or "YWJj")
    small = torch.ones((1,359,258,3), dtype=torch.float32)
    good = torch.ones((1,360,360,3), dtype=torch.float32)
    assert k4._encode_image(small, "first_frame") == "YWJj"
    assert k4._encode_image(good, "last_frame") == "YWJj"
    assert shapes == [(1,418,300,3), (1,360,360,3)]


def test_rest_i2v_prepares_all_keyframes_before_api(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)
    dimensions = []
    monkeypatch.setattr(k4,"tensor_to_base64_string",
                        lambda img: dimensions.append(tuple(img.shape)) or "YWJj")
    small = torch.ones((1,359,258,3), dtype=torch.float32)
    k4.Kling4REST_ImageToVideo().generate(
        {"api_key":"test"},"Use @image_1 @image_2 @image_3",
        "720p",5,False,"","", first_frame=small,
        middle_frame_1=small, last_frame=small)
    assert len(dimensions) == 3
    assert all(shape[1] >= 300 and shape[2] >= 300 for shape in dimensions)
    assert [row["type"] for row in captured["body"]["contents"][1:]] == [
        "first_frame","middle_frame","last_frame"
    ]


def test_rest_omni_prepares_reference_before_api(monkeypatch):
    captured = {}
    _patch_network(monkeypatch, captured)
    shapes = []
    monkeypatch.setattr(k4,"tensor_to_base64_string",
                        lambda img: shapes.append(tuple(img.shape)) or "YWJj")
    k4.Kling4REST_OmniVideo().generate(
        {"api_key":"test"}, "Use @image_1", "720p", "adaptive", 5,
        "", "", "", "", False, "", "",
        refer_image_1=torch.ones((1,359,258,3)))
    assert shapes == [(1,418,300,3)]


def test_rest_video_rejects_placeholder_before_paid_request(monkeypatch):
    monkeypatch.setattr(k4, "_client_from_auth",
                        lambda auth: pytest.fail("A paid API request was attempted"))
    with pytest.raises(ValueError,match="placeholder"):
        k4.Kling4REST_ImageToVideo().generate(
            {"api_key":"test"}, "test", "720p", 5, False, "", "",
            first_frame=torch.zeros((1,1,1,3)))

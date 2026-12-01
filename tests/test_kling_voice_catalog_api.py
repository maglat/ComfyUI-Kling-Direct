"""Offline: Voice Library catalog can load without ComfyUI Queue."""
import pytest

import kling_voice_catalog_api as cat
import kling_voice_nodes as voice


@pytest.fixture(autouse=True)
def reset_voice_catalog(monkeypatch):
    cat._cache.clear()
    monkeypatch.delenv("KLING_API_KEY", raising=False)
    yield
    cat._cache.clear()


def _voice(id="123", name="Female voice", source="stock"):
    return {"voice_id": id, "voice_name": name, "source": source, "trial_url": ""}


def test_autoload_returns_voices_without_queue_or_video_api(monkeypatch):
    queries = []
    def list_voices(auth, source, page_num, page_size):
        queries.append((auth["api_key"], source, page_num, page_size))
        return [_voice(), _voice("456", "Warm narrator")]
    monkeypatch.setattr(cat, "_fetch_voices", list_voices)
    result = cat.get_catalog({"api_key": "test-key", "source": voice.SOURCES[0], "page_size": 1000})
    assert result["count"] == 2
    assert result["voices"][0]["voice_id"] == "123"
    assert result["cached"] is False
    assert queries == [("test-key", voice.SOURCES[0], 1, 30)]
    assert "api_key" not in result
    assert "test-key" not in str(result)


def test_refresh_bypasses_cache_and_cached_sources_do_not_refetch(monkeypatch):
    calls = []
    def fake(auth, source, page_num, page_size):
        calls.append(source)
        return [_voice()]
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    args = {"api_key": "test-key", "source": voice.SOURCES[0]}
    assert cat.get_catalog(args)["cached"] is False
    assert cat.get_catalog(args)["cached"] is True
    assert len(calls) == 1
    assert cat.get_catalog({**args, "refresh": True})["cached"] is False
    assert len(calls) == 2


def test_cache_partitioned_by_api_key_and_source(monkeypatch):
    calls = []
    def fake(auth, source, page_num, page_size):
        calls.append((auth["api_key"], source))
        return [_voice(auth["api_key"][-1])]
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    cat.get_catalog({"api_key": "key-a"})
    cat.get_catalog({"api_key": "key-b"})
    cat.get_catalog({"api_key": "key-a", "source": voice.SOURCES[1]})
    assert len(calls) == 3
    assert all("key-" not in str(k) for k in cat._cache.keys())


def test_auth_works_with_server_environment_key(monkeypatch):
    monkeypatch.setenv("KLING_API_KEY", "environment-key")
    monkeypatch.setattr(cat, "_fetch_voices",
                        lambda auth, source, page_num, page_size:
                        [_voice(auth["api_key"])])
    result = cat.get_catalog({"api_key": ""})
    assert result["voices"][0]["voice_id"] == "environment-key"


def test_no_key_gives_clear_non_billable_error(monkeypatch):
    monkeypatch.setattr(cat, "_fetch_voices", lambda *args: pytest.fail("No network expected"))
    with pytest.raises(PermissionError, match="No Kling API key"):
        cat.get_catalog({"source": voice.SOURCES[0]})


def test_catalog_filter_and_source_validation(monkeypatch):
    monkeypatch.setattr(cat, "_fetch_voices",
        lambda *args, **kwargs: [_voice("a", "Warm Female"), _voice("b", "Bright Male")])
    result = cat.get_catalog({"api_key": "a", "name_filter": "warm"})
    assert result["count"] == 1
    assert result["voices"][0]["voice_id"] == "a"
    with pytest.raises(ValueError, match="Choose Kling"):
        cat.get_catalog({"api_key": "a", "source": "not-real"})
    with pytest.raises(ValueError, match="page_size"):
        cat.get_catalog({"api_key": "a", "page_size": 1001})


def test_ignore_host_override_provided_by_untrusted_browser(monkeypatch):
    captured = []
    monkeypatch.setattr(cat, "_fetch_voices",
        lambda auth, *args, **kwargs: captured.append(dict(auth)) or [_voice()])
    cat.get_catalog({"api_key": "secret", "base_url": "https://evil.example/collect"})
    assert captured == [{"api_key": "secret"}]


def test_stable_numeric_voice_id_no_longer_requeries_api_during_video_queue(monkeypatch):
    monkeypatch.setattr(voice, "_fetch_voices", lambda *args, **kwargs:
                        pytest.fail("Voice library must not be queried again on Queue"))
    output = voice.KlingVoiceLibrary().list_and_select(
        {}, voice.SOURCES[2], "id:850087542757535834", "", 1, 30)
    assert output["result"][0] == "850087542757535834"
    assert output["result"][1] == "850087542757535834"


def test_all_voices_partial_when_custom_api_rejects(monkeypatch):
    from kling3_full import Kling3APIError
    calls = []
    def fake(auth, source, page_num, page_size):
        calls.append((source, page_num, page_size))
        if source == voice.SOURCES[1]:
            raise Kling3APIError("Sensitive upstream message", code=1103, status_code=403)
        return [_voice("my-stock-id", "Elegant Female")]
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    result = cat.get_catalog({"source": voice.SOURCES[2], "api_key": "test-key", "page_size": 30})
    assert result["count"] == 1
    assert result["voices"][0]["source"] == "stock"
    assert result["partial"] is True
    assert result["warnings"] == [{"source": "custom", "http_status": 403, "service_code": 1103}]
    assert "Sensitive upstream message" not in str(result)
    assert calls == [(voice.SOURCES[0], 1, 30), (voice.SOURCES[1], 1, 30)]


def test_all_voices_partial_when_stock_api_rejects(monkeypatch):
    from kling3_full import Kling3APIError
    def fake(auth, source, page_num, page_size):
        if source == voice.SOURCES[0]:
            raise Kling3APIError("Sensitive upstream message", code=1202, status_code=404)
        return [_voice("my-custom-id", "Personal Voice", "custom")]
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    result = cat.get_catalog({"source": voice.SOURCES[2], "api_key": "test-key"})
    assert result["count"] == 1
    assert result["voices"][0]["voice_id"] == "my-custom-id"
    assert result["warnings"][0]["source"] == "stock"
    assert result["warnings"][0]["http_status"] == 404


def test_all_voices_both_rejected_has_actionable_safe_error(monkeypatch):
    from kling3_full import Kling3APIError
    def fake(auth, source, page_num, page_size):
        raise Kling3APIError("API-KEY-SHOULD-NOT-LEAK", code=1103, status_code=403)
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    with pytest.raises(cat.VoiceCatalogLookupError) as err:
        cat.get_catalog({"source": voice.SOURCES[2], "api_key": "sensitive-test-key"})
    msg = str(err.value)
    assert "Stock voices (HTTP 403, code 1103)" in msg
    assert "Custom voices (HTTP 403, code 1103)" in msg
    assert "sensitive-test-key" not in msg
    assert "API-KEY-SHOULD-NOT-LEAK" not in msg
    assert len(err.value.issues) == 2


def test_single_stock_rejected_has_correct_source(monkeypatch):
    from kling3_full import Kling3APIError
    def fake(auth, source, page_num, page_size):
        raise Kling3APIError("unknown", code=1000, status_code=401)
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    with pytest.raises(cat.VoiceCatalogLookupError) as err:
        cat.get_catalog({"source": voice.SOURCES[0], "api_key": "test-key"})
    assert err.value.issues[0]["source"] == "stock"
    assert "Invalid API key or authentication" in str(err.value)


def test_pagination_fetches_using_30_not_1000_and_removes_duplicate_ids(monkeypatch):
    calls = []
    def fake(auth, source, page_num, page_size):
        calls.append((page_num, page_size))
        if page_num == 1:
            return [_voice(str(i)) for i in range(30)]
        if page_num == 2:
            return [_voice("10"), _voice("new-on-page-2")]
        pytest.fail("Should stop after short page")
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    result = cat.get_catalog({"api_key": "test-key", "page_size": 1000})
    assert result["count"] == 31
    assert calls == [(1, 30), (2, 30)]


def test_partial_results_cache_short_and_warnings_preserved(monkeypatch):
    from kling3_full import Kling3APIError
    calls = []
    def fake(auth, source, page_num, page_size):
        calls.append(source)
        if source == voice.SOURCES[1]:
            raise Kling3APIError("no custom", code=1103, status_code=403)
        return [_voice()]
    monkeypatch.setattr(cat, "_fetch_voices", fake)
    params = {"api_key":"test-key","source":voice.SOURCES[2]}
    first=cat.get_catalog(params)
    second=cat.get_catalog(params)
    assert second["cached"] is True
    assert second["warnings"] == first["warnings"]
    assert calls == [voice.SOURCES[0], voice.SOURCES[1]]

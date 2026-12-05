"""Inline media in the non-vision fallback keeps its source across isolated workspaces."""
import json
from unittest.mock import AsyncMock

from agent.vision_message_prep import VisionMessagePrepMixin


def test_inline_photo_reaches_the_auxiliary_as_data(monkeypatch, tmp_path):
    import tempfile
    from tools import vision_tools

    temp = tmp_path / "host-temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aLuoAAAAASUVORK5CYII="
    analyze = AsyncMock(return_value=json.dumps({"analysis": "read from pixels"}))
    monkeypatch.setattr(vision_tools, "vision_analyze_tool", analyze)
    agent = VisionMessagePrepMixin()
    agent._anthropic_image_fallback_cache = {}
    note = agent._describe_image_for_anthropic_fallback(url, "user")
    assert analyze.await_args.kwargs["image_url"] == url
    assert "read from pixels" in note and url not in note
    assert list(temp.iterdir()) == []


def test_oversized_inline_photo_never_reaches_the_auxiliary(monkeypatch):
    from tools import vision_tools

    analyze = AsyncMock()
    monkeypatch.setattr(vision_tools, "vision_analyze_tool", analyze)
    agent = VisionMessagePrepMixin()
    agent._anthropic_image_fallback_cache = {}
    monkeypatch.setattr(agent, "_MAX_DATA_URL_BASE64_BYTES", 4)
    note = agent._describe_image_for_anthropic_fallback("data:image/png;base64,AAAAAAAA", "user")
    analyze.assert_not_awaited()
    assert "too large" in note.lower()


def test_inline_pixels_stay_out_of_analysis_diagnostics(monkeypatch):
    import asyncio
    from tools import vision_tools

    calls = []
    monkeypatch.setattr(vision_tools._debug, "log_call", lambda name, data: calls.append(data))
    monkeypatch.setattr(vision_tools._debug, "save", lambda: None)

    async def stage(prompt, debug_data, temp_paths):
        return "a picture", None

    source = "data:image/png;base64,private-pixels"
    response = asyncio.run(vision_tools._run_analysis("image", source, "describe", None, stage))
    assert json.loads(response)["success"]
    assert calls and source not in json.dumps(calls)

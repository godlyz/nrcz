import pytest

from src.agents.planner import run_planner
from src.agents.writer import run_writer
from src.agents.reviewer import run_reviewer


class DummyResp:
    def __init__(self, content: str):
        self.content = content


class DummyLLM:
    def __init__(self, content: str):
        self._content = content

    async def ainvoke(self, _messages):
        return DummyResp(self._content)


@pytest.mark.asyncio
async def test_run_planner(monkeypatch):
    async def _fake_trends(**_kwargs):
        return [{"title": "t1", "link": "u1"}]

    async def _fake_search(**_kwargs):
        return [{"title": "s1", "url": "u2"}]

    async def _fake_save(*_args, **_kwargs):
        return True

    monkeypatch.setattr("src.agents.planner.get_news_trends", _fake_trends)
    monkeypatch.setattr("src.agents.planner.search_web", _fake_search)
    monkeypatch.setattr("src.agents.planner.save_topic", _fake_save)

    llm = DummyLLM(
        "{\"candidates\": [{\"title\": \"A\", \"description\": \"B\", \"trend_score\": 80, \"outline\": [\"1\"]}]}"
    )
    candidates = await run_planner(llm, "测试需求", "更偏科普")
    assert len(candidates) == 1
    assert candidates[0]["title"] == "A"


@pytest.mark.asyncio
async def test_run_planner_fallback(monkeypatch):
    async def _fake_trends(**_kwargs):
        return []

    async def _fake_search(**_kwargs):
        return []

    async def _fake_save(*_args, **_kwargs):
        return True

    monkeypatch.setattr("src.agents.planner.get_news_trends", _fake_trends)
    monkeypatch.setattr("src.agents.planner.search_web", _fake_search)
    monkeypatch.setattr("src.agents.planner.save_topic", _fake_save)

    llm = DummyLLM("{\"candidates\": []}")
    candidates = await run_planner(llm, "测试需求", "")
    assert len(candidates) == 1
    assert candidates[0]["title"]
    assert candidates[0]["outline"]


@pytest.mark.asyncio
async def test_run_writer(monkeypatch):
    async def _fake_search(**_kwargs):
        return [{"title": "s1", "url": "u1"}]

    monkeypatch.setattr("src.agents.writer.search_web", _fake_search)

    llm = DummyLLM(
        "{\"wechat\": {\"title\": \"t\", \"summary\": \"s\", \"sections\": [], \"references\": []},"
        "\"xiaohongshu\": {\"cover_title\": \"c\", \"body\": [], \"tags\": [], \"cta\": \"x\","
        "\"image_prompt\": \"p\", \"references\": []}}"
    )
    topic = {"title": "测试", "outline": ["o1"]}
    wechat, xhs, sources = await run_writer(llm, topic, ["o1"], "更短")
    assert wechat["title"] == "t"
    assert xhs["cover_title"] == "c"
    assert sources == ["u1"]


@pytest.mark.asyncio
async def test_run_writer_fallback(monkeypatch):
    async def _fake_search(**_kwargs):
        return [{"title": "s1", "url": "u1"}]

    monkeypatch.setattr("src.agents.writer.search_web", _fake_search)

    llm = DummyLLM("null")
    topic = {"title": "测试", "outline": ["o1"]}
    wechat, xhs, sources = await run_writer(llm, topic, ["o1"], "更短")
    assert wechat["title"]
    assert xhs["cover_title"]
    assert sources == ["u1"]


@pytest.mark.asyncio
async def test_run_reviewer():
    llm = DummyLLM(
        "{\"passed\": true, \"structure_score\": 8, \"content_score\": 8, "
        "\"originality_score\": 7, \"suggestions\": []}"
    )
    result = await run_reviewer(llm, {"title": "t"}, {"cover_title": "c"})
    assert result["passed"] is True


@pytest.mark.asyncio
async def test_run_reviewer_fallback():
    llm = DummyLLM("null")
    result = await run_reviewer(llm, {"title": "t"}, {"cover_title": "c"})
    assert result["passed"] is True

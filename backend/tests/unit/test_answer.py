import pytest

import answer as ans

SOURCES = [
    {"title": "Coffee Quotas Suspended", "content":
        "ICO SUSPENDS QUOTAS\nThe International Coffee Organization suspended export quotas. "
        "Talks in London failed after producers disagreed."},
    {"title": "Oil Output", "content":
        "OPEC OUTPUT\nOPEC said output was below its ceiling. Prices rose."},
]
IDF = {"coffe": 2.0, "export": 1.0, "quota": 2.5, "opec": 3.0, "output": 1.5}


def test_split_sentences_keeps_abbreviations():
    text = "Talks with the U.S. Ended on Friday. Exxon Corp. Said it agreed. Prices rose!"
    assert ans.split_sentences(text) == [
        "Talks with the U.S. Ended on Friday.",
        "Exxon Corp. Said it agreed.",
        "Prices rose!",
    ]


def test_strip_headline_handles_multi_line_headlines():
    content = "FIRST LINE OF HEADLINE\nSECOND LINE - DELEGATES\n  The body starts here."
    assert ans.strip_headline(content).strip() == "The body starts here."


def test_extractive_answer_cites_the_right_source():
    text = ans.extractive_answer("why were coffee quotas suspended", SOURCES, IDF)
    assert "International Coffee Organization suspended export quotas. [1]" in text
    assert "ICO SUSPENDS" not in text  # headline never quoted


def test_extractive_answer_when_nothing_matches():
    assert "None of the retrieved" in ans.extractive_answer("zebra", SOURCES, IDF)


def test_check_citations_removes_missing_sources():
    text, invalid = ans.check_citations("Quotas were cut [1] and prices rose [7].", 2)
    assert text == "Quotas were cut [1] and prices rose."
    assert invalid == [7]


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self.content}}]}


def test_llm_answer_sends_numbered_sources():
    calls = {}

    def fake_post(url, headers, json, timeout):
        calls.update(url=url, headers=headers, json=json)
        return FakeResponse("Quotas were suspended [1].")

    out = ans.llm_answer("why quotas?", SOURCES, "key-123", post=fake_post)
    assert out == "Quotas were suspended [1]."
    assert calls["url"] == ans.GROQ_URL
    assert calls["headers"]["Authorization"] == "Bearer key-123"
    assert calls["json"]["model"] == ans.DEFAULT_MODEL
    assert calls["json"]["temperature"] == 0.0
    user_msg = calls["json"]["messages"][1]["content"]
    assert "[1] Coffee Quotas Suspended" in user_msg and "[2] Oil Output" in user_msg
    assert "ONLY" in calls["json"]["messages"][0]["content"]


def test_answer_uses_llm_and_checks_citations(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "key")
    result = ans.answer("q", SOURCES, IDF, post=lambda *a, **k: FakeResponse("Cut [1], see also [5]."))
    assert result["mode"] == "llm"
    assert result["answer"] == "Cut [1], see also."
    assert result["invalid_citations"] == [5]


def test_answer_falls_back_when_llm_fails(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "key")

    def broken_post(*args, **kwargs):
        raise ConnectionError("network down")

    result = ans.answer("coffee quotas", SOURCES, IDF, post=broken_post)
    assert result["mode"] == "extractive"
    assert result["fallback_reason"] == "ConnectionError"
    assert "[1]" in result["answer"]


def test_answer_without_key_is_extractive(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    result = ans.answer("opec output", SOURCES, IDF)
    assert result["mode"] == "extractive"
    assert result["fallback_reason"] == "no GROQ_API_KEY"
    assert "[2]" in result["answer"]

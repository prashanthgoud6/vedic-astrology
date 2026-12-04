"""Tests for the AI reading layer.

These use a stand-in client, so they never call the real API or cost money.
"""

from datetime import date, time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import main
from app.chart import compute_chart
from app.reading import (
    MODELS,
    ReadingUnavailable,
    answer_question,
    build_chat_prompt,
    build_prompt,
    generate_reading,
    stream_answer,
)

CHART = compute_chart(date(1995, 8, 15), time(14, 30), "Asia/Kolkata", 17.385, 78.4867)
BIRTH = {
    "birth_date": "1995-08-15",
    "birth_time": "14:30",
    "timezone": "Asia/Kolkata",
    "latitude": 17.385,
    "longitude": 78.4867,
}


def fake_client(text="A reading.", status="completed"):
    """Mimics the part of the Gemini client that generate_reading uses."""
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(output_text=text, status=status)

    client = SimpleNamespace(interactions=SimpleNamespace(create=create))
    return client, calls


def test_prompt_contains_the_calculated_chart_and_question():
    prompt = build_prompt(CHART, "What does my Moon sign mean?")
    assert '"nakshatra": "Revati"' in prompt
    assert "What does my Moon sign mean?" in prompt
    assert "general reading" in build_prompt(CHART)


def test_generate_reading_returns_text_and_sends_expected_request():
    client, calls = fake_client("Your ascendant is Scorpio.")
    assert generate_reading(CHART, client=client) == "Your ascendant is Scorpio."
    request = calls[0]
    assert request["model"] == MODELS[0]
    assert request["store"] is False
    assert "Scorpio" in request["input"]
    assert "already been calculated" in request["system_instruction"]


def test_failed_and_empty_output_raise():
    client, _ = fake_client(status="failed")
    with pytest.raises(ReadingUnavailable):
        generate_reading(CHART, client=client)
    client, _ = fake_client(text="   ")
    with pytest.raises(ReadingUnavailable):
        generate_reading(CHART, client=client)
    client, _ = fake_client(text=None)
    with pytest.raises(ReadingUnavailable):
        generate_reading(CHART, client=client)


def test_truncated_reading_is_flagged():
    client, _ = fake_client("Partial", status="incomplete")
    assert "cut short" in generate_reading(CHART, client=client)


@pytest.fixture
def no_delay(monkeypatch):
    """Skip the pause between passes so the tests stay fast."""
    monkeypatch.setattr("app.reading.RETRY_DELAY", 0)


class FakeApiError(Exception):
    def __init__(self, status_code):
        super().__init__(f"Error code: {status_code}")
        self.status_code = status_code


def failing_then_ok_client(failures):
    """Raises the given errors in turn, then succeeds."""
    calls = []

    def create(**kwargs):
        calls.append(kwargs["model"])
        if len(calls) <= len(failures):
            raise failures[len(calls) - 1]
        return SimpleNamespace(output_text="From the fallback.", status="completed")

    return SimpleNamespace(interactions=SimpleNamespace(create=create)), calls


def test_falls_back_to_second_model_when_first_is_overloaded():
    client, calls = failing_then_ok_client([FakeApiError(503)])
    assert generate_reading(CHART, client=client) == "From the fallback."
    assert calls == MODELS[:2]


def test_second_pass_succeeds_after_every_model_was_busy(no_delay):
    client, calls = failing_then_ok_client([FakeApiError(503)] * len(MODELS))
    assert generate_reading(CHART, client=client) == "From the fallback."
    assert calls == MODELS + MODELS[:1]


def test_all_models_busy_twice_gives_a_clear_message(no_delay):
    client, calls = failing_then_ok_client([FakeApiError(503), FakeApiError(429)] * len(MODELS))
    with pytest.raises(ReadingUnavailable, match="busy or out of quota"):
        generate_reading(CHART, client=client)
    assert calls == MODELS + MODELS


def test_rejected_key_does_not_try_other_models():
    client, calls = failing_then_ok_client([FakeApiError(401)])
    with pytest.raises(ReadingUnavailable, match="rejected the key"):
        generate_reading(CHART, client=client)
    assert len(calls) == 1


def test_programming_errors_are_not_hidden():
    client, _ = failing_then_ok_client([KeyError("bug")])
    with pytest.raises(KeyError):
        generate_reading(CHART, client=client)


def test_missing_key_is_reported(monkeypatch):
    # Ignore any real .env file so this test can never reach the real service.
    monkeypatch.setattr("app.reading.load_dotenv", lambda: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ReadingUnavailable, match="GEMINI_API_KEY"):
        generate_reading(CHART)


def test_reading_endpoint_returns_chart_and_reading(monkeypatch):
    monkeypatch.setattr(main, "generate_reading", lambda chart, question: f"Q: {question}")
    response = TestClient(main.app).post("/reading", json={**BIRTH, "question": "Career?"})
    assert response.status_code == 200
    body = response.json()
    assert body["reading"] == "Q: Career?"
    assert body["chart"]["ascendant"]["sign"] == "Scorpio"


def test_reading_endpoint_reports_unavailable_service(monkeypatch):
    def fail(chart, question):
        raise ReadingUnavailable("No AI key is set up on this machine yet.")

    monkeypatch.setattr(main, "generate_reading", fail)
    response = TestClient(main.app).post("/reading", json=BIRTH)
    assert response.status_code == 503
    assert "No AI key" in response.json()["detail"]


CONVERSATION = [
    {"role": "user", "text": "What does my Moon sign mean?"},
    {"role": "assistant", "text": "Your Moon is in Pisces."},
    {"role": "user", "text": "And which dasha am I in?"},
]


def test_chat_prompt_contains_chart_and_whole_conversation():
    prompt = build_chat_prompt(CHART, CONVERSATION)
    assert '"nakshatra": "Revati"' in prompt
    assert "Person: What does my Moon sign mean?" in prompt
    assert "You: Your Moon is in Pisces." in prompt
    assert prompt.index("Moon sign") < prompt.index("which dasha")


def test_answer_question_uses_the_chat_instructions():
    client, calls = fake_client("You are in the Sun period.")
    assert answer_question(CHART, CONVERSATION, client=client) == "You are in the Sun period."
    assert "in a chat" in calls[0]["system_instruction"]
    assert "which dasha" in calls[0]["input"]


def test_chat_endpoint(monkeypatch):
    seen = {}

    def fake_answer(chart, messages):
        seen["messages"] = messages
        return "An answer."

    monkeypatch.setattr(main, "answer_question", fake_answer)
    response = TestClient(main.app).post("/chat", json={**BIRTH, "messages": CONVERSATION})
    assert response.status_code == 200
    assert response.json() == {"reply": "An answer."}
    assert seen["messages"] == CONVERSATION


def test_chat_endpoint_rejects_bad_conversations(monkeypatch):
    monkeypatch.setattr(main, "answer_question", lambda chart, messages: "x")
    client = TestClient(main.app)
    assert client.post("/chat", json={**BIRTH, "messages": []}).status_code == 422
    ends_with_assistant = CONVERSATION[:2]
    assert client.post("/chat", json={**BIRTH, "messages": ends_with_assistant}).status_code == 422
    too_long = [{"role": "user", "text": "x" * 501}]
    assert client.post("/chat", json={**BIRTH, "messages": too_long}).status_code == 422


def test_chat_endpoint_reports_unavailable_service(monkeypatch):
    def fail(chart, messages):
        raise ReadingUnavailable("The free AI models are busy or out of quota right now.")

    monkeypatch.setattr(main, "answer_question", fail)
    response = TestClient(main.app).post("/chat", json={**BIRTH, "messages": CONVERSATION[:1]})
    assert response.status_code == 503


def text_event(text):
    return SimpleNamespace(event_type="step.delta", delta=SimpleNamespace(text=text))


def streaming_client(*attempts):
    """Each attempt is a list of events; an exception in the list is raised."""
    calls = []

    def create(**kwargs):
        attempt = attempts[len(calls)]
        calls.append(kwargs["model"])

        def events():
            for item in attempt:
                if isinstance(item, Exception):
                    raise item
                yield item

        return events()

    return SimpleNamespace(interactions=SimpleNamespace(create=create)), calls


THINKING = SimpleNamespace(event_type="step.delta", delta=SimpleNamespace(signature="abc"))


def test_stream_yields_text_and_skips_thinking():
    client, calls = streaming_client([THINKING, text_event("Your Moon "), text_event("is in Pisces.")])
    assert list(stream_answer(CHART, CONVERSATION, client=client)) == ["Your Moon ", "is in Pisces."]
    assert calls == MODELS[:1]


def test_stream_falls_back_when_first_model_is_busy():
    client, calls = streaming_client([FakeApiError(503)], [text_event("Hello.")])
    assert list(stream_answer(CHART, CONVERSATION, client=client)) == ["Hello."]
    assert calls == MODELS[:2]


def test_stream_does_not_restart_after_text_was_sent():
    client, calls = streaming_client([text_event("Half an "), FakeApiError(503)], [text_event("x")])
    pieces = list(stream_answer(CHART, CONVERSATION, client=client))
    assert pieces[0] == "Half an "
    assert "interrupted" in pieces[1]
    assert len(calls) == 1


def test_stream_reports_when_every_model_is_busy(no_delay):
    client, _ = streaming_client(*[[FakeApiError(429)]] * (2 * len(MODELS)))
    with pytest.raises(ReadingUnavailable, match="busy or out of quota"):
        list(stream_answer(CHART, CONVERSATION, client=client))


def test_chat_stream_endpoint(monkeypatch):
    monkeypatch.setattr(main, "stream_answer", lambda chart, messages: iter(["One ", "two."]))
    response = TestClient(main.app).post("/chat/stream", json={**BIRTH, "messages": CONVERSATION})
    assert response.status_code == 200
    assert response.text == "One two."


def test_chat_stream_endpoint_reports_unavailable_service(monkeypatch):
    def fail(chart, messages):
        raise ReadingUnavailable("busy")
        yield

    monkeypatch.setattr(main, "stream_answer", fail)
    response = TestClient(main.app).post("/chat/stream", json={**BIRTH, "messages": CONVERSATION})
    assert response.status_code == 503
    assert response.json() == {"detail": "busy"}


def test_prompt_leaves_out_sub_periods_of_other_dashas():
    chart = {
        **CHART,
        "dashas": [{"lord": "Sun", "start": "2026-05-17", "end": "2032-05-16", "antardashas": [{"lord": "SUBMARKER"}]}],
        "current_dasha": {"lord": "Sun", "antardashas": [{"lord": "KEPTMARKER"}]},
    }
    prompt = build_prompt(chart)
    assert "SUBMARKER" not in prompt
    assert "KEPTMARKER" in prompt

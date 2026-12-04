"""API for the Vedic astrology app."""

from datetime import date, time
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi.responses import StreamingResponse
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from .chart import compute_chart
from .places import PlaceLookupFailed, search_places
from .reading import ReadingUnavailable, answer_question, generate_reading, stream_answer

app = FastAPI(title="Vedic Astrology")


class BirthDetails(BaseModel):
    birth_date: date
    birth_time: time
    timezone: str = Field(examples=["Asia/Kolkata"])
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @field_validator("timezone")
    @classmethod
    def timezone_must_exist(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"Unknown timezone: {value}") from error
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


class ReadingRequest(BirthDetails):
    question: str | None = Field(default=None, max_length=500)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=4000)


class ChatRequest(BirthDetails):
    # The browser sends the whole conversation each time; the server keeps none.
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)

    @field_validator("messages")
    @classmethod
    def last_message_is_a_question(cls, value: list[ChatMessage]) -> list[ChatMessage]:
        if value[-1].role != "user":
            raise ValueError("The last message must be from the user.")
        if len(value[-1].text) > 500:
            raise ValueError("Questions can be at most 500 characters.")
        return value


def chart_from(details: BirthDetails) -> dict:
    return compute_chart(
        details.birth_date,
        details.birth_time,
        details.timezone,
        details.latitude,
        details.longitude,
    )


@app.get("/places")
def places(q: str = Query(min_length=2, max_length=80)):
    """Search for a birth place by name."""
    try:
        return search_places(q)
    except PlaceLookupFailed as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/chart")
def chart(details: BirthDetails):
    return chart_from(details)


@app.post("/reading")
def reading(request: ReadingRequest):
    """Calculate the chart, then ask the model to explain it."""
    calculated = chart_from(request)
    try:
        text = generate_reading(calculated, request.question)
    except ReadingUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"chart": calculated, "reading": text}


@app.post("/chat")
def chat(request: ChatRequest):
    """Answer a question about the chart, using the conversation so far."""
    calculated = chart_from(request)
    history = [message.model_dump() for message in request.messages]
    try:
        reply = answer_question(calculated, history)
    except ReadingUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"reply": reply}


@app.post("/chat/stream")
def chat_stream(request: ChatRequest):
    """Like /chat, but the answer is sent as plain text while it is written."""
    calculated = chart_from(request)
    history = [message.model_dump() for message in request.messages]
    pieces = stream_answer(calculated, history)
    try:
        # Wait for the first piece, so a busy service is still a proper 503.
        first = next(pieces)
    except ReadingUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    def body():
        yield first
        yield from pieces

    return StreamingResponse(body(), media_type="text/plain; charset=utf-8")

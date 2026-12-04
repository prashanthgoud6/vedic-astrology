"""Uses Gemini to explain a calculated chart and answer questions about it.

The chart engine does all the astronomy. The model's only job is to explain
the placements it is given, so it never has to guess where a planet is.
"""

import json
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Free-tier models, tried in order. If the first is overloaded or out of quota,
# the next one is used.
MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

# If every model is busy, wait this many seconds and go through the list once
# more. Overload on the free tier usually clears within a few seconds.
RETRY_DELAY = 4

# One attempt per model, with a time limit (in milliseconds). By default the
# library keeps retrying an overloaded model for minutes; here a busy model
# fails quickly and the next model in MODELS is tried instead.
HTTP_OPTIONS = types.HttpOptions(
    timeout=60_000,
    retry_options=types.HttpRetryOptions(attempts=1),
)

GROUND_RULES = """You will receive a chart that has already been calculated: \
the ascendant, the nine grahas with their sign, house, nakshatra and pada, \
their sign and house on the navamsa (D9) chart, the Vimshottari dasha periods, \
and the sub-periods (antardashas) of the period running now. Treat those values as fixed. Base everything \
you say on them and do not state any placement that is not in the data.

Describe what the tradition associates with each placement rather than \
promising outcomes. Astrology is a matter of tradition and belief, so do not \
present it as a basis for medical, legal or financial decisions, and do not \
predict death, illness or disasters."""

READING_PROMPT = f"""You explain Vedic (Jyotish) birth charts to people who \
are curious about astrology but are not experts.

{GROUND_RULES}

Write a reading a newcomer can follow: explain each term the first time you \
use it, say which placement each point comes from, and cover the ascendant, \
the Moon, the most notable placements, and the dasha period running now."""

CHAT_PROMPT = f"""You are answering one person's questions about their own \
Vedic (Jyotish) birth chart in a chat. They are curious about astrology but \
are not an expert.

{GROUND_RULES}

Answer the latest question directly and conversationally, in a few short \
paragraphs at most, naming the placements your answer rests on. Use the \
earlier messages for context. If a question has nothing to do with the chart \
or astrology, say briefly that you can only help with questions about the \
chart."""


class ReadingUnavailable(Exception):
    """The answer could not be produced; the message is safe to show a user."""


def for_prompt(chart: dict) -> dict:
    """The chart without the sub-periods of past and future major periods.

    All 81 sub-periods would make the prompt long for little benefit; the ones
    inside the current period are kept, under "current_dasha".
    """
    slim = dict(chart)
    slim["dashas"] = [
        {key: value for key, value in dasha.items() if key != "antardashas"}
        for dasha in chart.get("dashas", [])
    ]
    return slim


def chart_block(chart: dict) -> str:
    # default=str turns the dasha dates into plain text like "2026-05-17".
    chart_json = json.dumps(for_prompt(chart), indent=2, default=str)
    return f"Here is the calculated chart:\n\n<chart>\n{chart_json}\n</chart>\n\n"


def build_prompt(chart: dict, question: str | None = None) -> str:
    prompt = chart_block(chart)
    if question:
        prompt += f"The person asked: {question}\n\nAnswer that using the chart."
    else:
        prompt += "Give a general reading of this chart."
    return prompt


def build_chat_prompt(chart: dict, messages: list[dict]) -> str:
    """The whole conversation is sent each time, so nothing is stored remotely."""
    lines = []
    for message in messages:
        speaker = "Person" if message["role"] == "user" else "You"
        lines.append(f"{speaker}: {message['text']}")
    transcript = "\n\n".join(lines)
    return (
        chart_block(chart)
        + f"Here is the conversation so far:\n\n<conversation>\n{transcript}\n</conversation>\n\n"
        + "Reply to the person's latest message."
    )


def make_client():
    """Reads the key from GEMINI_API_KEY (or GOOGLE_API_KEY) in the environment."""
    # Loaded here, not at startup, so a key added to .env while the server is
    # running is picked up on the next request without a restart.
    load_dotenv()
    try:
        return genai.Client(http_options=HTTP_OPTIONS)
    except ValueError as error:
        raise ReadingUnavailable(
            "No AI key is set up on this machine yet. Set GEMINI_API_KEY; see the README."
        ) from error


def is_connection_problem(error: Exception) -> bool:
    name = type(error).__name__
    return "Connection" in name or "Timeout" in name


ALL_BUSY = "The free AI models are busy or out of quota right now. Try again in a few minutes."


def give_up_unless_busy(error: Exception) -> None:
    """Return if the next model should be tried; otherwise raise."""
    # The library's error classes for this API are not exported publicly, so
    # they are recognised by their HTTP status code.
    status = getattr(error, "status_code", None)
    if status in (401, 403):
        raise ReadingUnavailable(
            "The AI service rejected the key. Check GEMINI_API_KEY in the .env file."
        ) from error
    if status == 429 or (status is not None and status >= 500) or is_connection_problem(error):
        return  # Overloaded, out of free quota, or unreachable.
    if status is not None:
        raise ReadingUnavailable(f"The AI service rejected the request ({status}).") from error
    raise error  # Not an API error, so it is a bug in our code.


def ask(system_prompt: str, prompt: str, client=None) -> str:
    """Send one prompt, trying each model in MODELS until one answers."""
    client = client or make_client()
    interaction = None
    # Two passes through the model list, with a short pause between them.
    attempts = MODELS + [None] + MODELS
    for model in attempts:
        if model is None:
            time.sleep(RETRY_DELAY)
            continue
        try:
            interaction = client.interactions.create(
                model=model,
                system_instruction=system_prompt,
                input=prompt,
                # Birth details are personal: do not keep the exchange on the server.
                store=False,
            )
            break
        except Exception as error:
            give_up_unless_busy(error)

    if interaction is None:
        raise ReadingUnavailable(ALL_BUSY)

    if interaction.status not in ("completed", "incomplete"):
        raise ReadingUnavailable(
            f"The AI service did not finish the answer (status: {interaction.status})."
        )

    text = (interaction.output_text or "").strip()
    if not text:
        raise ReadingUnavailable("The AI service returned an empty answer.")
    if interaction.status == "incomplete":
        text += "\n\n(The answer was cut short because it reached the length limit.)"
    return text


def generate_reading(chart: dict, question: str | None = None, client=None) -> str:
    return ask(READING_PROMPT, build_prompt(chart, question), client)


def answer_question(chart: dict, messages: list[dict], client=None) -> str:
    return ask(CHAT_PROMPT, build_chat_prompt(chart, messages), client)


def stream_answer(chart: dict, messages: list[dict], client=None):
    """Yield the chat answer in pieces as the model writes it.

    Models are tried in order, as in ask(). Once a model has started writing,
    a failure ends the answer rather than starting again with another model.
    """
    client = client or make_client()
    prompt = build_chat_prompt(chart, messages)
    attempts = MODELS + [None] + MODELS
    for model in attempts:
        if model is None:
            time.sleep(RETRY_DELAY)
            continue
        started = False
        try:
            events = client.interactions.create(
                model=model,
                system_instruction=CHAT_PROMPT,
                input=prompt,
                store=False,
                stream=True,
            )
            for event in events:
                # Text arrives in "step.delta" events; the model's private
                # thinking arrives in the same kind of event without text.
                delta = getattr(event, "delta", None)
                text = getattr(delta, "text", None)
                if getattr(event, "event_type", "") == "step.delta" and text:
                    started = True
                    yield text
        except ReadingUnavailable:
            raise
        except Exception as error:
            if started:
                yield "\n\n(The answer was interrupted. Please ask again.)"
                return
            give_up_unless_busy(error)
            continue
        if started:
            return
    raise ReadingUnavailable(ALL_BUSY)

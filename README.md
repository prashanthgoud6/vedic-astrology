# Vedic Astrology

Calculates a Vedic (sidereal) birth chart from a date, time and place of
birth, shows it on a web page, and uses an AI model (Gemini) to write a
plain-language reading and answer questions about the chart.

## Status

| Part | State |
| --- | --- |
| Chart engine: ascendant, nine grahas, nakshatra and pada, houses | Working, tested |
| Vimshottari dasha periods and their sub-periods (antardashas) | Working, tested |
| Navamsa (D9) chart | Working, tested |
| API (`POST /chart`) | Working, tested |
| AI reading of the chart (`POST /reading`, Gemini) | Working with an API key |
| AI chat about the chart with follow-ups (`POST /chat`, streamed by `POST /chat/stream`) | Working with an API key |
| Place search (`GET /places`, Open-Meteo) | Working, tested |
| Web page (React + Vite, in `frontend/`) | Working |
| Hosted online | Planned |

## How the chart is calculated

- Planet positions come from the [Swiss Ephemeris](https://www.astro.com/swisseph/) through `pyswisseph`.
- Sidereal zodiac with the Lahiri ayanamsa.
- Whole-sign houses: the ascendant's sign is the first house.
- Rahu is the mean lunar node; Ketu is the point opposite it.
- Dashas use the Vimshottari system with a 365.25-day year.

The tests check the engine against a widely published reference chart
(15 August 1947, 00:00, New Delhi) and against the date the Sun enters
sidereal Aries.

## Run

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001/docs and try `POST /chart` with:

```json
{
  "birth_date": "1995-08-15",
  "birth_time": "14:30",
  "timezone": "Asia/Kolkata",
  "latitude": 17.385,
  "longitude": 78.4867
}
```

## AI reading

`POST /reading` takes the same birth details (plus an optional `question`),
calculates the chart, and asks Google's Gemini model to explain it in plain
language. The model only explains placements the engine calculated; it never
works out positions itself.

It needs a Gemini API key, which has a free tier. Create one at
https://aistudio.google.com/apikey, then in the terminal that runs the server:

```sh
export GEMINI_API_KEY=your-key-here
```

Never commit a key. `.env` files are ignored by Git in this project. Without
a key the endpoint returns a 503 with a message saying so. On the free tier,
Google may use the content sent to improve its products.

## Web page

With the backend running on port 8001, in a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Tests

```sh
uv run pytest
```

## Licence note

`pyswisseph` is licensed under the AGPL, so this project must stay open
source under a compatible licence if it is ever deployed publicly.

# Assignment 01 — Chatbot

## Requirements

- Python 3.15+ (`providers.py` uses `lazy from ... import`, PEP 810)
- Packages (see `requirements.txt`):

| Package | Minimum | Tested |
|---|---|---|
| streamlit | 1.67 | 1.67.0 |
| openai | 1.50 | 3.55.1 |
| anthropic | 2.0 | 2.10.0 |
| google-genai | 1.0 | 3.6.1 |
| python-dotenv | 1.0 | — |

## Setup

```bash
python3.15 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Environment variables

```bash
cp .env.example .env
```

Fill in a key for each provider you want to use:

```
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
OPENROUTER_API_KEY=
```

Never commit `.env`.

## Run

```bash
streamlit run chat.py
```

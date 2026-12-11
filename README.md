# ClipboardDigest (Developing...)

**ClipboardDigest** is a Python tool that runs in the background, monitors your clipboard, and creates a daily summary report. It tracks everything you copy, logs it to a local database, and summarizes your copy activity at the end of each day.

## Features

- **Smart Clipboard Monitoring**: Continuously tracks what you copy with efficient change detection
- **AI-Powered Summaries**: Automatically generates concise summaries of lengthy clipboard content
- **Intelligent Content Grouping**: Groups similar content to avoid duplicate summarization and save API costs
- **Daily Insights**: Creates comprehensive daily reports of your clipboard activity
- **Flexible Configuration**: Easily configurable through `.env` file with sensible defaults
- **Privacy Guard**: Skips anything a password manager marks as concealed, ignores clips from apps you list, skips lone password-like strings, and redacts API keys, tokens, private keys and card numbers *before* they are stored or sent to an LLM
- **Daily Reports**: Saves each day's insights and statistics (copies by hour, top apps, content types, longest focus streak) to the database and to a readable Markdown file in `reports/`, on a schedule if you want
- **Source App Tracking**: Records which app each clip was copied from (macOS)
- **Privacy-Focused**: All data remains local in a SQLite database. Supports local LLM (See [`.env.local_llm`](/.env.local_llm))

## Quick Start

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then set OPENAI_API_KEY (or use .env.local_llm for Ollama)
make run                    # clipboard monitor + summary worker
```

Generate a report any time, or schedule it daily (macOS launchd, at `REPORT_TIME`):

```bash
make insights                         # last 24 hours -> reports/<today>.md
make insights ARGS="--date 2025-06-08" # a specific local day
make insights ARGS="--no-llm"          # statistics only, nothing leaves your machine
make schedule                          # run every day; `make unschedule` to stop
```

## Privacy

Everything is checked in `src/privacy.py` before it is written to the database, so a skipped or redacted secret never reaches the summary or insights LLM either.

| Layer | Setting | Default |
|---|---|---|
| Skip clips that password managers (1Password, Bitwarden, KeePassXC, macOS Passwords...) mark as [concealed/transient](http://nspasteboard.org) | `PRIVACY_SKIP_CONCEALED` | on |
| Skip clips copied while an ignored app is in front | `PRIVACY_IGNORED_APPS` | password managers |
| Skip lone password-like strings | `PRIVACY_SKIP_LIKELY_PASSWORDS` | on |
| Redact API keys, tokens, JWTs, private keys, URL credentials, `password=...` values and card numbers | `PRIVACY_REDACT_SECRETS` | on |

Concealed-item detection and source-app tracking use PyObjC on macOS (installed from `requirements.txt`); on other platforms the monitor falls back to plain text checks.

## Example Daily Insights

> **Note:** The insights schema is fully customizable to track different metrics or activity patterns based on your needs. In future versions, this structured JSON output will be used to generate an interactive frontend dashboard for better visualization and analysis of your clipboard activity.

```json
{
  "tasks": [
    {
      "name": "Python Project Structure Setup",
      "description": "Setting up a new Python project with proper folder structure, configuration files, and dependency management using Poetry.",
      "ids": [124, 126, 127, 129, 130]
    },
    {
      "name": "API Documentation Research",
      "description": "Researching and collecting documentation examples for RESTful API design patterns and OpenAPI specifications.",
      "ids": [132, 134, 136, 138, 140]
    },
    {
      "name": "Japan Travel Planning",
      "description": "Researching accommodations in Tokyo and Kyoto, checking flight prices, and saving information about popular tourist destinations and transportation options.",
      "ids": [142, 143, 147, 149, 153, 159]
    },
    {
      "name": "Docker Compose Configuration",
      "description": "Creating and troubleshooting Docker Compose configuration for a multi-container development environment.",
      "ids": [144, 145, 146, 151, 162]
    }
  ],
  "timeline": [
    {
      "period": "09:15 - 09:47",
      "description": "Started the day with Python project setup, creating folder structure and configuring Poetry dependencies."
    },
    {
      "period": "09:47 - 10:12",
      "description": "Briefly switched to checking flight prices to Japan and saving accommodation links for Tokyo."
    },
    {
      "period": "10:23 - 10:58",
      "description": "Returned to development work, researching API documentation standards and OpenAPI examples."
    },
    {
      "period": "11:27 - 12:41",
      "description": "Docker Compose configuration work, focusing on networking and volume mounting issues."
    },
    {
      "period": "14:03 - 14:29",
      "description": "Final review of travel options and saving booking links for later reference."
    },
    {
      "period": "14:29 - 16:12",
      "description": "Continued Docker configuration and testing container interactions."
    }
  ],
  "keywords": [
    "🐍 Python Development",
    "✈️ Japan Travel Planning",
    "🐳 Docker Configuration"
  ],
  "pattern": "Today exhibited a dynamic workflow with multiple task switches. The day began with Python project setup, followed by intermittent travel research for an upcoming trip to Japan. API documentation research and Docker Compose configuration were the primary development activities, with a focus on resolving technical issues and enhancing project setup. The timeline indicates a well-distributed attention across different tasks, with productive blocks of development work interspersed with research activities.",
  "recommendation": "Maintain the current workflow flexibility, allowing for task switching as needed. Consider allocating specific time blocks for focused development and research to enhance productivity further. It may be beneficial to document the travel research process and findings in a separate note for easy reference and planning."
}
```

## Development

```bash
pip install -r dev-requirements.txt
make test   # pytest
make type   # mypy
```

## TODO

- [x] Summary worker (LLM)
- [x] Group entries with time proximity
- [x] Insights worker (LLM)
- [x] Include cool statistics for daily insights
- [x] Table for daily report
- [x] Privacy guard for passwords and secrets
- [ ] Build frontend

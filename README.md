# Pehla Kadam — Support Inbox Automation

A runnable Python project that classifies 200 customer messages into eight intents, drafts policy-compliant replies for ten selected messages, validates the final output, tracks Anthropic (Claude) token usage, and optionally uploads the result to Google Sheets.
**Output sheet:** https://docs.google.com/spreadsheets/d/10__mLr9iG2wGXGoObG49bjwTvCKryjUCjXFY0Vg93ao/edit?usp=sharing
## 1. Requirements

- Python 3.11+ recommended
- Anthropic API key from https://platform.claude.com/ (Console -> API keys)
- Internet connection for Anthropic API calls
- Google Cloud service account only if you want the optional Sheets upload

## 2. Install

### macOS / Linux
```bash
cd pehla_kadam_support_automation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Windows PowerShell
```powershell
cd pehla_kadam_support_automation
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `ANTHROPIC_API_KEY`. The default model is `claude-haiku-5-5` (cheapest and fastest; ideal for classification and short replies). Set `ANTHROPIC_MODEL=claude-sonnet-5-5` if you want a stronger model for reply drafting.

### How the Claude integration works

`src/anthropic_client.py` is the only file that talks to the API. It uses the official `anthropic` Python SDK and a **forced tool call** (`tool_choice={"type":"tool"}`) whose `input_schema` is generated from the pydantic models, so Claude must return schema-valid JSON (the 8-intent enum for classification, `draft_reply` for replies). Trusted instructions (prompt + policy) go in the `system` prompt; untrusted customer text goes only in the user message. Notes specific to Claude Haiku 5.5:

- `temperature`/`top_p`/`top_k` are not sent (they can return a 400 on Haiku 5.5).
- Adaptive thinking is explicitly disabled (`thinking={"type":"disabled"}`): these are simple extraction/drafting tasks, and it keeps the forced tool call valid and cheap.
- `stop_reason: "refusal"` and `"max_tokens"` are treated as failures, so the message is retried on the next run instead of being silently saved.

## 3. Run the full workflow

```bash
python run_all.py
```

This runs Phase 2 classification, Phase 3 reply drafting, final validation, and cost reporting. Google Sheets upload runs only if `GOOGLE_SPREADSHEET_ID` and the service-account JSON file are configured.

## 4. Run individual stages

```bash
python main.py                 # classify/resume Phase 2
python main_phase3.py          # draft/resume Phase 3
python final_validation.py     # validate final CSV
python cost_report.py          # report recorded token usage/cost
python -m unittest discover -s tests -t .   # run tests (no API key needed)
python upload_to_sheets.py     # optional Google Sheets upload
```

## 5. Resume and force rerun

SQLite checkpoint state is stored in `state/workflow.db`. Each completed result is committed immediately. Normal reruns skip completed records whose message, prompt, policy, and model fingerprint has not changed. Failed or changed records are retried.

```bash
python main.py --force          # clear and redo Phase 2 only
python main_phase3.py --force   # clear and redo Phase 3 only
```

Do not delete `state/workflow.db` if you want to retain progress. Back it up privately; it contains checkpoint data and should not be committed.

**Crash boundary:** if the process crashes after Claude has returned a response but before the local SQLite transaction commits, the next run may repeat that API call. This is resume-safe with duplicate-call minimization, not exactly-once billing.

## 6. Output files

- `outputs/classified_messages.csv`: successful message IDs and intents
- `outputs/classification_errors.csv`: messages not yet successfully classified
- `outputs/reply_drafts.csv`: final 200 rows and exactly three columns (`message_id`, `intent`, `draft_reply`); 10 non-empty drafts when complete
- `outputs/reply_errors.csv`: selected reply drafts not yet completed

The selected ten messages are M001, M002, M004, M005, M006, M010, M012, M017, M024, and M031. They cover all eight intent categories. The STOP reply is generated deterministically from a fixed approved one-line template and does not call Claude.

## 7. Google Sheets (optional)

1. Create a Google Cloud project and enable Google Sheets API.
2. Create a service account and download a JSON key.
3. Store it at `credentials/service_account.json` (this folder is git-ignored).
4. Share your spreadsheet with the service account's `client_email` as Editor.
5. Set `GOOGLE_SPREADSHEET_ID` and `GOOGLE_SHEET_NAME` in `.env`.
6. Run `python upload_to_sheets.py`.

The sheet will contain the three required columns and 200 message rows.

## 8. Measured cost per 1,000 messages

Model: `claude-haiku-5-5` at $0.10 per 1M input tokens and $0.50 per 1M output tokens (prompts under 100K tokens).

Measured on the 200-message dataset (usage taken from the API responses, via `python cost_report.py`):

| Step | Calls | Input tokens | Output tokens |
|---|---|---|---|
| Classification (all 200 messages) | 200 | 247,276 | 12,166 |
| Reply drafting (9 LLM calls; the STOP reply is a fixed template) | 9 | 15,885 | 1,084 |
| **Total** | 209 | 263,161 | 13,250 |

Formula: cost = (input tokens / 1,000,000 x $0.10) + (output tokens / 1,000,000 x $0.50)

- Actual cost of this run: $0.0263 input + $0.0066 output = **$0.0329**
- Classification only: $0.0308 / 200 messages x 1,000 = **$0.154 per 1,000 messages**
- Full workflow (classify every message and draft a reply for every non-STOP message): classification $0.154 + 835 drafts x $0.000237 = **about $0.35 per 1,000 messages**. The 835 comes from 1,000 messages minus the 16.5% that are STOP requests, which use a fixed template and cost nothing.

The reply cost per draft is averaged from only 9 real drafts, so the full-workflow figure is an estimate. The classification figure uses all 200 messages. Prices were checked in December 2026 and may change.

## 9. Safety and limitations

- The workflow generates drafts only. It does not send WhatsApp messages.
- STOP requests receive only an unsubscribe confirmation.
- Never commit `.env`, service-account keys, SQLite state, or customer outputs.
- The LLM's classification must be reviewed; structural validation is not the same as ground-truth accuracy.
- Refund eligibility depends on both purchase age and course watch percentage. The model must ask for missing information rather than promise eligibility.

from pathlib import Path
import os
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "400"))

DATA_FILE = ROOT / "data" / "support_messages_200.csv"
CLASSIFICATION_PROMPT_FILE = ROOT / "prompts" / "classification_prompt.txt"
REPLY_PROMPT_FILE = ROOT / "prompts" / "reply_generation_prompt.txt"
POLICY_FILE = ROOT / "reply_policy.txt"
OUTPUT_DIR = ROOT / "outputs"
STATE_DIR = ROOT / "state"
DB_FILE = STATE_DIR / "workflow.db"

ALLOWED_INTENTS = {
    "payment_failed", "refund_request", "certificate_not_received",
    "login_issue", "course_access", "price_question",
    "job_guarantee_question", "stop_messages"
}

SELECTED_EXPECTED_INTENTS = {
    "M010": "payment_failed",
    "M012": "refund_request",
    "M005": "certificate_not_received",
    "M006": "login_issue",
    "M031": "course_access",
    "M001": "price_question",
    "M002": "job_guarantee_question",
    "M004": "stop_messages",
    "M017": "payment_failed",
    "M024": "price_question"
}

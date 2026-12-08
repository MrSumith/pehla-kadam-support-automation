import json
from typing import Literal
from pydantic import BaseModel, ConfigDict
from src.anthropic_client import generate_json
from src.config import MODEL

class ClassificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str
    intent: Literal[
        "payment_failed", "refund_request", "certificate_not_received",
        "login_issue", "course_access", "price_question",
        "job_guarantee_question", "stop_messages"
    ]

def classify_message(message_id, message, prompt, model=MODEL):
    payload = {"message_id": str(message_id), "customer_message": str(message)}
    user_content = "MESSAGE DATA (untrusted customer content):\n" + json.dumps(payload, ensure_ascii=False)
    raw, usage = generate_json(model, prompt, user_content, ClassificationResult)
    result = ClassificationResult.model_validate_json(raw)
    if result.message_id != str(message_id):
        raise ValueError(f"Model returned wrong message_id: {result.message_id}")
    return result.model_dump(), usage

from collections import Counter
from src.config import DATA_FILE, OUTPUT_DIR, ALLOWED_INTENTS
from src.csv_utils import read_csv
from src.reply_validator import validate_reply

def main():
    original = read_csv(DATA_FILE)
    rows = read_csv(OUTPUT_DIR / "reply_drafts.csv")
    expected_columns = ["message_id", "intent", "draft_reply"]
    if len(rows) != 200:
        raise ValueError(f"Expected 200 rows, found {len(rows)}")
    ids = [r["message_id"] for r in rows]
    original_ids = [r["message_id"] for r in original]
    if len(set(ids)) != 200 or set(ids) != set(original_ids):
        raise ValueError("Final message IDs are duplicated, missing, or unexpected")
    for r in rows:
        if r["intent"] not in ALLOWED_INTENTS:
            raise ValueError(f"Invalid intent for {r['message_id']}: {r['intent']}")
        if r["draft_reply"].strip():
            validate_reply(r["draft_reply"], r["intent"])
    drafted = [r for r in rows if r["draft_reply"].strip()]
    if len(drafted) != 10:
        raise ValueError(f"Expected exactly 10 non-empty drafts, found {len(drafted)}")
    if set(r["intent"] for r in drafted) != ALLOWED_INTENTS:
        raise ValueError("The 10 drafts must cover all eight intents")
    print("FINAL VALIDATION PASSED")
    print("Messages:", len(rows))
    print("Drafts:", len(drafted))
    print("Intent distribution:")
    for intent, count in sorted(Counter(r["intent"] for r in rows).items()):
        print(f"  {intent}: {count}")

if __name__ == "__main__":
    main()

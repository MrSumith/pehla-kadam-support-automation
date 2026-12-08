import argparse
from pathlib import Path
from src.config import (DATA_FILE, CLASSIFICATION_PROMPT_FILE, MODEL, DB_FILE, OUTPUT_DIR, ALLOWED_INTENTS)
from src.checkpoint import CheckpointManager
from src.fingerprints import fingerprint
from src.classifier import classify_message
from src.csv_utils import read_csv, write_csv_atomic

PHASE = "classification"

def main():
    parser = argparse.ArgumentParser(description="Resume-safe Phase 2 intent classification")
    parser.add_argument("--force", action="store_true", help="Clear Phase 2 checkpoints and reclassify all messages")
    args = parser.parse_args()

    rows = read_csv(DATA_FILE)
    required = {"message_id", "received_at", "message"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError(f"Input CSV must contain columns: {sorted(required)}")
    ids = [str(r["message_id"]).strip() for r in rows]
    if any(not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("Input contains blank or duplicate message_id values")

    prompt = CLASSIFICATION_PROMPT_FILE.read_text(encoding="utf-8")
    checkpoint = CheckpointManager(DB_FILE)
    if args.force:
        checkpoint.clear_phase(PHASE)
        print("[FORCE] Cleared Phase 2 checkpoints and usage records")

    try:
        for i, row in enumerate(rows, start=1):
            mid, message = str(row["message_id"]), str(row["message"])
            fp = fingerprint(PHASE, mid, message, prompt, MODEL)
            if checkpoint.is_completed(PHASE, mid, fp):
                print(f"[SKIP] {mid} already completed ({i}/{len(rows)})")
                continue
            print(f"[CLASSIFY] {mid} ({i}/{len(rows)})")
            try:
                result, usage = classify_message(mid, message, prompt, MODEL)
                if result["intent"] not in ALLOWED_INTENTS:
                    raise ValueError(f"Invalid intent: {result['intent']}")
                checkpoint.save_success(PHASE, mid, fp, result, usage)
                print(f"[SAVED] {mid} -> {result['intent']}")
            except Exception as exc:
                checkpoint.save_failure(PHASE, mid, fp, repr(exc))
                print(f"[FAILED] {mid}: {exc}")

        output_rows, error_rows = [], []
        for row in rows:
            mid, message = str(row["message_id"]), str(row["message"])
            fp = fingerprint(PHASE, mid, message, prompt, MODEL)
            result = checkpoint.get_result(PHASE, mid, fp)
            if result:
                output_rows.append({"message_id": mid, "intent": result["intent"]})
            else:
                error_rows.append({"message_id": mid, "message": message, "status": "pending_or_failed"})
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        write_csv_atomic(OUTPUT_DIR / "classified_messages.csv", ["message_id", "intent"], output_rows)
        write_csv_atomic(OUTPUT_DIR / "classification_errors.csv", ["message_id", "message", "status"], error_rows)
        print(f"\nPHASE 2 SUMMARY: {len(output_rows)}/{len(rows)} classified; {len(error_rows)} pending/failed")
        if error_rows:
            raise SystemExit(1)
    finally:
        checkpoint.close()

if __name__ == "__main__":
    main()

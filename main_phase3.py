import argparse
from src.config import (DATA_FILE, CLASSIFICATION_PROMPT_FILE, REPLY_PROMPT_FILE, MODEL, DB_FILE, OUTPUT_DIR, SELECTED_EXPECTED_INTENTS)
from src.checkpoint import CheckpointManager
from src.fingerprints import fingerprint
from src.reply_generator import generate_reply
from src.csv_utils import read_csv, write_csv_atomic

PHASE = "reply_generation"

def main():
    parser = argparse.ArgumentParser(description="Resume-safe Phase 3 draft generation")
    parser.add_argument("--force", action="store_true", help="Clear Phase 3 checkpoints and regenerate all 10 drafts")
    args = parser.parse_args()

    source = read_csv(DATA_FILE)
    classifications = read_csv(OUTPUT_DIR / "classified_messages.csv")
    if len(classifications) != len(source):
        raise ValueError("Phase 2 must finish all source messages before Phase 3")
    class_map = {str(r["message_id"]): r["intent"] for r in classifications}
    source_map = {str(r["message_id"]): r for r in source}
    if set(class_map) != set(source_map):
        raise ValueError("Classification IDs do not match original dataset IDs")

    # Guard against selecting the wrong sample or an incorrect classification.
    for mid, expected in SELECTED_EXPECTED_INTENTS.items():
        if mid not in source_map:
            raise ValueError(f"Selected ID {mid} is absent from input CSV")
        actual = class_map[mid]
        if actual != expected:
            raise ValueError(f"Review classification for {mid}: expected {expected}, got {actual}")

    reply_prompt = REPLY_PROMPT_FILE.read_text(encoding="utf-8")
    policy = (DATA_FILE.parent.parent / "reply_policy.txt").read_text(encoding="utf-8")
    selected_ids = list(SELECTED_EXPECTED_INTENTS.keys())
    checkpoint = CheckpointManager(DB_FILE)
    if args.force:
        checkpoint.clear_phase(PHASE)
        print("[FORCE] Cleared Phase 3 checkpoints and usage records")

    try:
        for i, mid in enumerate(selected_ids, start=1):
            message = str(source_map[mid]["message"])
            intent = class_map[mid]
            fp = fingerprint(PHASE, mid, message, intent, reply_prompt, policy, MODEL)
            if checkpoint.is_completed(PHASE, mid, fp):
                print(f"[SKIP] {mid} draft already completed ({i}/{len(selected_ids)})")
                continue
            print(f"[DRAFT] {mid} ({i}/{len(selected_ids)})")
            try:
                reply, usage = generate_reply(mid, intent, message, reply_prompt, MODEL)
                checkpoint.save_success(PHASE, mid, fp, {
                    "message_id": mid, "intent": intent, "draft_reply": reply
                }, usage)
                print(f"[SAVED] {mid}: {reply}")
            except Exception as exc:
                checkpoint.save_failure(PHASE, mid, fp, repr(exc))
                print(f"[FAILED] {mid}: {exc}")

        draft_map, errors = {}, []
        for mid in selected_ids:
            message = str(source_map[mid]["message"])
            intent = class_map[mid]
            fp = fingerprint(PHASE, mid, message, intent, reply_prompt, policy, MODEL)
            result = checkpoint.get_result(PHASE, mid, fp)
            if result:
                draft_map[mid] = result["draft_reply"]
            else:
                errors.append({"message_id": mid, "intent": intent, "status": "pending_or_failed"})

        final_rows = []
        for row in source:
            mid = str(row["message_id"])
            final_rows.append({
                "message_id": mid,
                "intent": class_map[mid],
                "draft_reply": draft_map.get(mid, "")
            })
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        write_csv_atomic(OUTPUT_DIR / "reply_drafts.csv", ["message_id", "intent", "draft_reply"], final_rows)
        write_csv_atomic(OUTPUT_DIR / "reply_errors.csv", ["message_id", "intent", "status"], errors)
        print(f"\nPHASE 3 SUMMARY: {len(draft_map)}/{len(selected_ids)} drafts completed; {len(errors)} pending/failed")
        print(f"Final CSV currently contains {len(final_rows)} rows and exactly 3 columns.")
        if errors:
            raise SystemExit(1)
    finally:
        checkpoint.close()

if __name__ == "__main__":
    main()

import os
from collections import Counter
from src.config import DB_FILE, DATA_FILE, OUTPUT_DIR, MODEL
from src.checkpoint import CheckpointManager
from src.csv_utils import read_csv


def usd(tokens_in, tokens_out, in_rate, out_rate):
    return tokens_in / 1_000_000 * in_rate + tokens_out / 1_000_000 * out_rate


def main():
    rows = read_csv(DATA_FILE)
    n = len(rows)
    cp = CheckpointManager(DB_FILE)
    try:
        totals = cp.usage_totals()
        cls = cp.usage_by_phase("classification")
        rep = cp.usage_by_phase("reply_generation")
    finally:
        cp.close()
    print(f"Recorded Anthropic usage (model: {MODEL})")
    print(f"Classification : {cls['model_calls']} calls, {cls['input_tokens']} in / {cls['output_tokens']} out tokens")
    print(f"Reply drafting : {rep['model_calls']} calls, {rep['input_tokens']} in / {rep['output_tokens']} out tokens")
    print(f"TOTAL          : {totals['model_calls']} calls, {totals['input_tokens']} in / {totals['output_tokens']} out tokens")
    print("Dataset messages:", n)

    in_rate = os.getenv("ANTHROPIC_INPUT_PRICE_PER_MILLION_USD", "").strip()
    out_rate = os.getenv("ANTHROPIC_OUTPUT_PRICE_PER_MILLION_USD", "").strip()
    if not in_rate or not out_rate:
        print("\nNo token prices configured. Add current USD-per-million-token rates to .env to calculate cost.")
        return
    in_rate, out_rate = float(in_rate), float(out_rate)

    total = usd(totals["input_tokens"], totals["output_tokens"], in_rate, out_rate)
    print(f"\nActual cost of this run (200 classified + {rep['records']} drafted): ${total:.6f}")

    # Estimate A: classification only, per 1,000 messages (what the task's tagging step costs).
    cls_cost = usd(cls["input_tokens"], cls["output_tokens"], in_rate, out_rate)
    est_cls = cls_cost / max(cls["records"], 1) * 1000
    print(f"Classification only, per 1,000 messages: ${est_cls:.4f}")

    # Estimate B: production, every message classified AND drafted (STOP replies are templated = free).
    if rep["records"] and cls["records"]:
        rep_calls = max(rep["model_calls"], 1)
        rep_cost_per_call = usd(rep["input_tokens"], rep["output_tokens"], in_rate, out_rate) / rep_calls
        classified = read_csv(OUTPUT_DIR / "classified_messages.csv")
        stop_share = Counter(r["intent"] for r in classified)["stop_messages"] / max(len(classified), 1)
        est_prod = est_cls + rep_cost_per_call * 1000 * (1 - stop_share)
        print(f"Full workflow (classify + draft every non-STOP message), per 1,000 messages: ${est_prod:.4f}")
        print(f"  = classification ${est_cls:.4f} + {1000*(1-stop_share):.0f} drafts x ${rep_cost_per_call:.6f}  (STOP share {stop_share:.1%}, templated, no API call)")


if __name__ == "__main__":
    main()

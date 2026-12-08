import tempfile
import unittest
from pathlib import Path
from src.checkpoint import CheckpointManager

class CheckpointTests(unittest.TestCase):
    def test_resume_and_fingerprint_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            cp = CheckpointManager(Path(tmp) / "test.db")
            cp.save_success("phase2", "M001", "hash-a", {"intent": "price_question"}, {"input_tokens": 10, "output_tokens": 2, "model_calls": 1})
            self.assertTrue(cp.is_completed("phase2", "M001", "hash-a"))
            self.assertFalse(cp.is_completed("phase2", "M001", "hash-b"))
            self.assertEqual(cp.get_result("phase2", "M001", "hash-a")["intent"], "price_question")
            self.assertEqual(cp.usage_totals()["input_tokens"], 10)
            cp.save_failure("phase2", "M002", "hash-c", "test error")
            self.assertEqual(cp.phase_counts("phase2").get("failed"), 1)
            cp.close()

if __name__ == "__main__":
    unittest.main()

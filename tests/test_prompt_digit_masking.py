import unittest

from siraj_senses import context_carry_plan, next_context, prompt_digit_census
from siraj_senses.tools import dispatch


def item(start, end, text, **kw):
    return {"start": start, "end": end, "text": text, **kw}


class TestPromptDigitCensus(unittest.TestCase):
    def test_classes_and_values_never_echoed(self):
        c = prompt_digit_census(
            "Zephyrine paid 1,250.50 for 42 boxes, code 555-0134")
        self.assertEqual(c["masked_text"],
                         "Zephyrine paid for boxes, code")
        self.assertEqual(c["classes"],
                         ["amount", "identifier", "number"])
        self.assertEqual(c["masked_digits"], 6 + 2 + 7)
        for leaked in ("1250", "42", "555", "0134"):
            self.assertNotIn(leaked, str(c))

    def test_vocabulary_digits_and_single_digit_words_stay(self):
        c = prompt_digit_census("the Q3 v2 report, one more pass")
        self.assertEqual(c["masked_text"],
                         "the Q3 v2 report, one more pass")
        self.assertEqual(c["masked_digits"], 0)

    def test_spelled_readback_run_masked(self):
        c = prompt_digit_census(
            "the code is four seven two nine, say it back")
        self.assertEqual(c["masked_text"],
                         "the code is, say it back")
        self.assertEqual(c["classes"], ["spelled_identifier"])
        self.assertEqual(c["masked_digits"], 4)


class TestMaskingInCarryPlan(unittest.TestCase):
    def test_short_pause_carry_masks_values_keeps_names(self):
        plan = context_carry_plan([
            item(0, 2, "Zephyrine sent 9000 to account 12345678",
                 decision="accept"),
            item(2.4, 4, "and then what", decision="accept")])
        self.assertTrue(plan[1]["carry"])
        self.assertEqual(plan[1]["prompt"],
                         "Zephyrine sent to account")
        self.assertEqual(plan[1]["prompt_digits_masked"], 12)
        self.assertEqual(plan[1]["prompt_digit_classes"],
                         ["identifier", "number"])

    def test_continued_utterance_digits_are_part_of_sentence(self):
        plan = context_carry_plan([
            item(0, 30, "the total came to 1,250", continued=True,
                 decision="accept"),
            item(30, 32, "dollars exactly")])
        self.assertEqual(plan[1]["reason"], "continued_utterance")
        self.assertEqual(plan[1]["prompt"],
                         "the total came to 1,250")
        self.assertEqual(plan[1]["prompt_digits_masked"], 0)

    def test_speaker_return_restore_is_masked_too(self):
        plan = context_carry_plan([
            item(0, 2, "my number ends 0134 Zephyrine",
                 speaker="A", decision="accept"),
            item(2.3, 4, "noted", speaker="B", decision="accept"),
            item(4.3, 6, "as I said", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[2]["reason"], "speaker_return_restore")
        self.assertNotIn("0134", plan[2]["prompt"])
        self.assertIn("Zephyrine", plan[2]["prompt"])

    def test_opt_out_and_next_context_and_tool(self):
        hist = [item(0, 2, "room 42 is ready", decision="accept")]
        plan = context_carry_plan(
            [*hist, item(2.4, 4, "go")], mask_prompt_digits=False)
        self.assertEqual(plan[1]["prompt"], "room 42 is ready")
        ctx = next_context(hist, 2.4)
        self.assertEqual(ctx["prompt"], "room is ready")
        out = dispatch("senses_context_carry", {"history": [
            *hist, item(2.4, 4, "go")]})
        self.assertEqual(out["plan"][1]["prompt"], "room is ready")
        self.assertEqual(out["plan"][1]["prompt_digits_masked"], 2)


if __name__ == "__main__":
    unittest.main()

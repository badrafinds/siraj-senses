"""Trust-gated context carry: a loop/long pause never seeds next."""
import struct
import unittest

from siraj_senses import (context_carry_plan, next_context,
                          listen_stream, dispatch, tool_schemas)
from siraj_senses.events import SenseEvent, Modality

LOOP = "thanks for watching " * 8


def item(start, end, text, **kw):
    return {"start": start, "end": end, "text": text, **kw}


class ContextCarry(unittest.TestCase):
    def test_long_pause_resets_short_trusted_carries(self):
        plan = context_carry_plan([
            item(0, 2, "the meeting is on Tuesday", decision="accept"),
            item(2.4, 4, "bring the report", decision="accept"),
            item(9, 11, "new topic entirely", decision="accept")])
        self.assertEqual(plan[0]["reason"], "stream_start")
        self.assertTrue(plan[1]["carry"])
        self.assertEqual(plan[1]["prompt"],
                         "the meeting is on Tuesday")
        self.assertFalse(plan[2]["carry"])
        self.assertEqual(plan[2]["reason"], "long_pause")
        self.assertIsNone(plan[2]["prompt"])

    def test_loop_never_seeds_even_continued(self):
        plan = context_carry_plan([
            item(0, 5, LOOP, continued=True, decision="accept"),
            item(5, 7, "real words follow")])
        self.assertFalse(plan[1]["carry"])
        self.assertEqual(plan[1]["reason"], "loop_poison")

    def test_continued_carries_and_untrusted_resets(self):
        plan = context_carry_plan([
            item(0, 30, "a very long sentence that was cut",
                 continued=True, decision="verify"),
            item(30, 32, "in the middle", decision="verify"),
            item(32.2, 34, "next thought")])
        self.assertEqual(plan[1]["reason"], "continued_utterance")
        self.assertTrue(plan[1]["carry"])
        self.assertEqual(plan[2]["reason"], "untrusted_previous")
        self.assertFalse(plan[2]["carry"])

    def test_empty_previous_breaks_chain_and_prompt_capped(self):
        long_text = " ".join(f"word{i}" for i in range(80))
        plan = context_carry_plan([
            item(0, 3, long_text, decision="accept"),
            item(3.2, 4, "", decision="accept"),
            item(4.2, 5, "after silence")],
            max_prompt_chars=40)
        self.assertTrue(plan[1]["prompt_truncated"])
        self.assertLessEqual(len(plan[1]["prompt"]), 40)
        self.assertFalse(plan[1]["prompt"].startswith("word0 "))
        self.assertEqual(plan[2]["reason"], "empty_previous")

    def test_next_context_and_bad_input(self):
        ctx = next_context(
            [item(0, 2, "hello there", decision="accept")], 10.0)
        self.assertEqual(ctx["reason"], "long_pause")
        with self.assertRaises(ValueError):
            context_carry_plan([item(2, 1, "backwards")])
        with self.assertRaises(ValueError):
            context_carry_plan([], max_gap_s=-1)

    def test_tool_dispatch(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_context_carry", names)
        out = dispatch("senses_context_carry", {"history": [
            item(0, 2, LOOP), item(2.1, 3, "next")]})
        self.assertEqual(out["plan"][1]["reason"], "loop_poison")
        bad = dispatch("senses_context_carry",
                       {"history": [{"start": 0}]})
        self.assertEqual(bad["error"], "bad_history")

    def test_listen_stream_passes_prompt_and_resets_after_loop(self):
        rate = 16000
        loud = struct.pack("<h", 12000) * rate
        quiet = b"\x00\x00" * rate
        audio = loud + quiet + loud + quiet + loud + quiet
        prompts, texts = [], [LOOP, "clean second utterance here",
                              "third utterance follows on"]

        def transcriber(segment, initial_prompt=None):
            prompts.append(initial_prompt)
            return [SenseEvent(Modality.SPEECH, "speech", 0.95,
                               text=texts[len(prompts) - 1],
                               start=segment.start, end=segment.end,
                               source="fake")]

        items = [i for i in listen_stream(
            [audio], sample_rate=rate, transcriber=transcriber)
            if i["type"] == "transcript"]
        self.assertEqual(len(items), 3)
        self.assertIsNone(prompts[0])          # stream start
        self.assertIsNone(prompts[1])          # loop never seeds
        self.assertEqual(items[1]["context"]["reason"],
                         "loop_poison")
        self.assertEqual(prompts[2],
                         "clean second utterance here")


if __name__ == "__main__":
    unittest.main()

"""Speaker-scoped carry bank: A-B-A restores A's own tail only."""
import unittest

from siraj_senses import context_carry_plan, next_context, dispatch

LOOP = "thanks for watching " * 8


def item(start, end, text, **kw):
    return {"start": start, "end": end, "text": text, **kw}


class SpeakerCarry(unittest.TestCase):
    def test_speaker_change_resets_and_return_restores_own(self):
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the Q3 report",
                 speaker="A", decision="accept"),
            item(2.3, 4, "thanks, I will review it",
                 speaker="B", decision="accept"),
            item(4.3, 6, "as I was saying about Zephyrine",
                 speaker="A", decision="accept")])
        self.assertFalse(plan[1]["carry"])  # B not primed by A
        self.assertEqual(plan[1]["reason"], "speaker_change")
        self.assertTrue(plan[1]["speaker_change"])
        self.assertTrue(plan[2]["carry"])   # A restored, not B-seeded
        self.assertEqual(plan[2]["reason"], "speaker_return_restore")
        self.assertEqual(plan[2]["prompt"],
                         "Zephyrine owns the Q3 report")
        self.assertEqual(plan[2]["source_index"], 0)

    def test_stale_return_and_unknown_speaker_reset(self):
        plan = context_carry_plan([
            item(0, 2, "early words", speaker="A",
                 decision="accept"),
            item(3, 5, "other voice", speaker="B",
                 decision="accept"),
            item(100, 102, "much later", speaker="A",
                 decision="accept"),
            item(102.3, 104, "who is this", decision="accept")])
        self.assertEqual(plan[2]["reason"], "speaker_return_stale")
        self.assertFalse(plan[2]["carry"])
        self.assertEqual(plan[3]["reason"], "speaker_unknown")

    def test_looped_turn_evicts_bank_and_never_restores(self):
        plan = context_carry_plan([
            item(0, 2, "trusted start", speaker="A",
                 decision="accept"),
            item(2.3, 7, LOOP, speaker="A", decision="accept"),
            item(7.3, 9, "b speaks", speaker="B",
                 decision="accept"),
            item(9.3, 11, "a returns", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[1]["reason"], "short_pause_trusted")
        self.assertEqual(plan[3]["reason"], "speaker_change")
        self.assertFalse(plan[3]["carry"])

    def test_other_speakers_loop_does_not_block_restore(self):
        plan = context_carry_plan([
            item(0, 2, "alpha names here", speaker="A",
                 decision="accept"),
            item(2.3, 7, LOOP, speaker="B", decision="verify"),
            item(7.3, 9, "a again", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[2]["reason"], "speaker_return_restore")
        self.assertEqual(plan[2]["prompt"], "alpha names here")

    def test_same_speaker_rules_unchanged_and_next_context(self):
        plan = context_carry_plan([
            item(0, 2, "same voice", speaker="A",
                 decision="accept"),
            item(2.3, 4, "continues", speaker="A",
                 decision="accept"),
            item(9, 11, "after pause", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[1]["reason"], "short_pause_trusted")
        self.assertEqual(plan[2]["reason"], "long_pause")
        ctx = next_context(
            [item(0, 2, "alpha", speaker="A", decision="accept"),
             item(2.3, 4, "beta", speaker="B", decision="accept")],
            4.3, next_speaker="A")
        self.assertEqual(ctx["reason"], "speaker_return_restore")
        self.assertEqual(ctx["prompt"], "alpha")
        with self.assertRaises(ValueError):
            context_carry_plan([], speaker_return_max_gap_s=-1)

    def test_tool_dispatch_speaker_history(self):
        out = dispatch("senses_context_carry", {"history": [
            item(0, 2, "alpha", speaker="A", decision="accept"),
            item(2.3, 4, "beta", speaker="B", decision="accept"),
            item(4.3, 6, "alpha again", speaker="A",
                 decision="accept")]})
        self.assertEqual(out["plan"][2]["reason"],
                         "speaker_return_restore")


if __name__ == "__main__":
    unittest.main()

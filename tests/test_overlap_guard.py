"""Overlap guard: two voices in one turn never prime a decode."""
import unittest

from siraj_senses import context_carry_plan, next_context, dispatch


def item(start, end, text, **kw):
    return {"start": start, "end": end, "text": text, **kw}


class OverlapGuardTests(unittest.TestCase):
    def test_overlapped_previous_never_seeds(self):
        plan = context_carry_plan([
            item(0, 2, "we agreed on Zephyrine", overlap=True,
                 decision="accept"),
            item(2.4, 4, "say that again", decision="accept")])
        self.assertFalse(plan[1]["carry"])
        self.assertEqual(plan[1]["reason"], "overlap_previous")
        self.assertTrue(plan[1]["overlap_previous"])
        self.assertIsNone(plan[1]["prompt"])

    def test_speakers_list_and_ratio_evidence(self):
        plan = context_carry_plan([
            item(0, 2, "both talking at once",
                 speakers=["A", "B"], decision="accept"),
            item(2.4, 4, "next", decision="accept")])
        self.assertEqual(plan[1]["reason"], "overlap_previous")
        plan = context_carry_plan([
            item(0, 4, "mostly one voice, brief cross-talk",
                 overlap_ratio=0.4, decision="accept"),
            item(4.4, 6, "next", decision="accept")])
        self.assertEqual(plan[1]["reason"], "overlap_previous")

    def test_backchannel_ratio_tolerated(self):
        plan = context_carry_plan([
            item(0, 4, "Zephyrine explained the whole plan",
                 overlap_ratio=0.05, decision="accept"),
            item(4.4, 6, "and then", decision="accept")])
        self.assertTrue(plan[1]["carry"])
        self.assertEqual(plan[1]["reason"], "short_pause_trusted")
        # Tolerance is the caller's dial, not a constant.
        plan = context_carry_plan([
            item(0, 4, "Zephyrine explained the whole plan",
                 overlap_ratio=0.05, decision="accept"),
            item(4.4, 6, "and then", decision="accept")],
            overlap_tolerance=0.0)
        self.assertEqual(plan[1]["reason"], "overlap_previous")

    def test_overlapped_incoming_never_primed(self):
        # Not even a continued sentence or own banked tail.
        plan = context_carry_plan([
            item(0, 2, "Zephyrine was mid sentence",
                 continued=True, decision="accept"),
            item(2.1, 4, "two voices now", overlap=True,
                 decision="accept")])
        self.assertEqual(plan[1]["reason"], "overlap_incoming")
        self.assertTrue(plan[1]["overlap_incoming"])

    def test_overlap_never_banks_and_never_evicts(self):
        # A clean, A overlapped (labelled A), B, A returns:
        # restore must come from A's clean turn 0, never the
        # blended turn 1, and the blend must not evict it.
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended words from both", speaker="A",
                 overlap=True, decision="accept"),
            item(4.4, 6, "B speaks alone", speaker="B",
                 decision="accept"),
            item(6.4, 8, "A returns", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[1]["reason"], "overlap_incoming")
        self.assertEqual(plan[3]["reason"],
                         "speaker_return_restore")
        self.assertEqual(plan[3]["source_index"], 0)
        self.assertIn("Zephyrine", plan[3]["prompt"])

    def test_restore_not_blocked_by_overlapped_previous(self):
        # Seed is the incoming speaker's clean bank, so B's
        # overlapped turn cannot block A's restore.
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "B and someone blended", speaker="B",
                 overlap=True, decision="accept"),
            item(4.4, 6, "A returns", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")
        self.assertEqual(plan[2]["source_index"], 0)

    def test_next_context_and_tool_and_validation(self):
        ctx = next_context(
            [item(0, 2, "clean trusted words",
                  decision="accept")],
            next_start=2.4, next_overlap=True)
        self.assertEqual(ctx["reason"], "overlap_incoming")
        out = dispatch("senses_context_carry", {"history": [
            item(0, 2, "blended", overlap=True,
                 decision="accept"),
            item(2.4, 4, "next", decision="accept")]})
        self.assertEqual(out["plan"][1]["reason"],
                         "overlap_previous")
        with self.assertRaises(ValueError):
            context_carry_plan([], overlap_tolerance=1.5)


if __name__ == "__main__":
    unittest.main()

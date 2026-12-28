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



class BoundaryFragility(unittest.TestCase):
    def hist(self, flip):
        return [item(0, 2, "Zephyrine owns roadmap", speaker="A",
                     decision="accept"),
                item(2.3, 4, "ship Friday?", speaker="B",
                     decision="accept"),
                item(4.3, 4.52, "no", speaker="A",
                     decision="accept", boundary_flip_s=flip)]

    def test_fragile_turn_gets_no_restore(self):
        plan = context_carry_plan(self.hist(0.03))
        self.assertFalse(plan[2]["carry"])
        self.assertEqual(plan[2]["reason"], "boundary_fragile")
        self.assertTrue(plan[2]["boundary_fragile"])

    def test_solid_turn_restores_normally(self):
        plan = context_carry_plan(self.hist(0.61))
        self.assertEqual(plan[2]["reason"], "speaker_return_restore")
        self.assertFalse(plan[2]["boundary_fragile"])

    def test_fragile_never_banks_nor_evicts(self):
        plan = context_carry_plan(self.hist(0.03) + [
            item(5, 6.5, "B alone", speaker="B", decision="accept"),
            item(6.8, 8.5, "A returns clean", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        # Original A tail restored, not the fragile "no".
        self.assertEqual(plan[4]["prompt"], "Zephyrine owns roadmap")
        self.assertEqual(plan[4]["source_index"], 0)

    def test_fragile_previous_seeds_at_halved_cap(self):
        plan = context_carry_plan([
            item(0, 0.3, "no " + "x" * 300, speaker="A",
                 decision="accept", boundary_flip_s=0.02),
            item(0.6, 2, "same speaker continues", speaker="A",
                 decision="accept")], max_prompt_chars=200)
        self.assertTrue(plan[1]["fragile_previous"])
        self.assertEqual(plan[1]["prompt_cap_chars"], 100)
        self.assertLessEqual(len(plan[1]["prompt"]), 100)

    def test_same_speaker_fragile_incoming_not_primed(self):
        plan = context_carry_plan([
            item(0, 2, "alpha", speaker="A", decision="accept"),
            item(2.3, 2.5, "no", speaker="A", decision="accept",
                 boundary_flip_s=0.05)])
        self.assertEqual(plan[1]["reason"], "boundary_fragile")

    def test_unlabelled_and_missing_flip_unaffected(self):
        plan = context_carry_plan([
            item(0, 2, "alpha", decision="accept"),
            item(2.3, 4, "beta", decision="accept",
                 boundary_flip_s=0.01)])
        self.assertTrue(plan[1]["carry"])  # no identity asserted
        plan = context_carry_plan(self.hist(None)[:2] + [
            item(4.3, 6, "A again", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[2]["reason"], "speaker_return_restore")

    def test_next_context_and_tool_and_validation(self):
        ctx = next_context(self.hist(0.03)[:2], 4.3,
                           next_speaker="A",
                           next_boundary_flip_s=0.03)
        self.assertEqual(ctx["reason"], "boundary_fragile")
        out = dispatch("senses_context_carry",
                       {"history": self.hist(0.03)})
        self.assertEqual(out["plan"][2]["reason"],
                         "boundary_fragile")
        with self.assertRaises(ValueError):
            context_carry_plan([], boundary_fragility_s=-1)


class FragilityWeightedCap(unittest.TestCase):
    def hist(self, flip):
        return [item(0, 2, "Zephyrine owns roadmap",
                     speaker="A", decision="accept"),
                item(2.3, 4, "ship Friday?", speaker="B",
                     decision="accept"),
                item(4.3, 6, "yes and Zephyrine leads",
                     speaker="A", decision="accept",
                     boundary_flip_s=flip)]

    def test_soft_restore_at_scaled_cap(self):
        plan = context_carry_plan(self.hist(0.3))
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")
        self.assertTrue(plan[2]["boundary_soft"])
        self.assertEqual(plan[2]["fragility_ratio"], 0.75)
        self.assertEqual(plan[2]["prompt_cap_chars"], 150)

    def test_ratio_scales_linearly_and_solid_is_full(self):
        plan = context_carry_plan(self.hist(0.2))
        self.assertEqual(plan[2]["prompt_cap_chars"], 125)
        plan = context_carry_plan(self.hist(0.5))
        self.assertFalse(plan[2]["boundary_soft"])
        self.assertEqual(plan[2]["prompt_cap_chars"], 200)
        plan = context_carry_plan(self.hist(0.61))
        self.assertEqual(plan[2]["fragility_ratio"], 1.0)

    def test_soft_previous_seeds_at_scaled_cap(self):
        plan = context_carry_plan([
            item(0, 2, " ".join(f"w{i}" for i in range(80)),
                 speaker="A",
                 decision="accept", boundary_flip_s=0.3),
            item(2.3, 4, "continues", speaker="A",
                 decision="accept")], max_prompt_chars=200)
        self.assertTrue(plan[1]["soft_previous"])
        self.assertEqual(plan[1]["prompt_cap_chars"], 150)
        self.assertLessEqual(len(plan[1]["prompt"]), 150)

    def test_soft_never_banks_nor_evicts(self):
        plan = context_carry_plan(self.hist(0.3) + [
            item(6.3, 8, "B alone", speaker="B",
                 decision="accept"),
            item(8.3, 10, "A returns clean", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        # Original solid A tail restored, not the soft turn.
        self.assertEqual(plan[4]["prompt"],
                         "Zephyrine owns roadmap")
        self.assertEqual(plan[4]["source_index"], 0)
        self.assertEqual(plan[4]["prompt_cap_chars"], 200)

    def test_soft_band_can_be_disabled(self):
        plan = context_carry_plan(self.hist(0.3),
                                  boundary_solid_s=0.1)
        self.assertFalse(plan[2]["boundary_soft"])
        self.assertEqual(plan[2]["prompt_cap_chars"], 200)

    def test_unlabelled_soft_unaffected(self):
        plan = context_carry_plan([
            item(0, 2, "alpha", decision="accept"),
            item(2.3, 4, "beta", decision="accept",
                 boundary_flip_s=0.3)])
        self.assertTrue(plan[1]["carry"])
        self.assertEqual(plan[1]["prompt_cap_chars"], 200)
        self.assertEqual(plan[1]["fragility_ratio"], 1.0)

    def test_next_context_tool_and_validation(self):
        ctx = next_context(self.hist(0.3)[:2], 4.3,
                           next_speaker="A",
                           next_boundary_flip_s=0.3)
        self.assertTrue(ctx["boundary_soft"])
        self.assertEqual(ctx["prompt_cap_chars"], 150)
        out = dispatch("senses_context_carry",
                       {"history": self.hist(0.3),
                        "boundary_solid_s": 0.5})
        self.assertTrue(out["plan"][2]["boundary_soft"])
        with self.assertRaises(ValueError):
            context_carry_plan([], boundary_fragility_s=0.2,
                               boundary_solid_s=0.1)


if __name__ == "__main__":
    unittest.main()

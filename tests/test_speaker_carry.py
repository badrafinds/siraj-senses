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


class SoftBankRatioMemory(unittest.TestCase):
    def hist(self, flip=0.3):
        # A speaks only softly, B interjects, A returns solid.
        return [item(0, 2, "Zephyrine owns roadmap",
                     speaker="A", decision="accept",
                     boundary_flip_s=flip),
                item(2.3, 4, "ship Friday?", speaker="B",
                     decision="accept"),
                item(4.3, 6, "A returns", speaker="A",
                     decision="accept", boundary_flip_s=0.61)]

    def test_soft_only_tail_restores_at_stored_ratio(self):
        plan = context_carry_plan(self.hist())
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")
        self.assertEqual(plan[2]["prompt"],
                         "Zephyrine owns roadmap")
        self.assertTrue(plan[2]["bank_soft_restore"])
        # Stored 0.75, aged 2.3s of the 30s window toward
        # the 0.5 floor: 0.5 + 0.25 * (1 - 2.3/30) = 0.731.
        self.assertEqual(plan[2]["bank_stored_ratio"], 0.75)
        self.assertEqual(plan[2]["bank_age_s"], 2.3)
        self.assertEqual(plan[2]["bank_ratio"], 0.731)
        self.assertEqual(plan[2]["prompt_cap_chars"], 146)

    def test_solid_bank_outranks_soft_slot(self):
        plan = context_carry_plan([
            item(0, 2, "solid A tail", speaker="A",
                 decision="accept"),
            item(2.3, 4, "B", speaker="B", decision="accept"),
            item(4.3, 6, "soft A tail", speaker="A",
                 decision="accept", boundary_flip_s=0.3),
            item(6.3, 8, "B again", speaker="B",
                 decision="accept"),
            item(8.3, 10, "A returns", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        self.assertEqual(plan[4]["prompt"], "solid A tail")
        self.assertFalse(plan[4]["bank_soft_restore"])
        self.assertEqual(plan[4]["prompt_cap_chars"], 200)

    def test_soft_slot_proof_monotone(self):
        plan = context_carry_plan(self.hist(0.4)[:1] + [
            item(2.3, 4, "B", speaker="B", decision="accept"),
            item(4.3, 6, "softer A", speaker="A",
                 decision="accept", boundary_flip_s=0.2),
            item(6.3, 8, "B again", speaker="B",
                 decision="accept"),
            item(8.3, 10, "A returns", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        # 0.4s tail (ratio .875) kept, softer 0.2s ignored.
        self.assertEqual(plan[4]["source_index"], 0)
        self.assertEqual(plan[4]["bank_stored_ratio"], 0.875)
        # Aged 6.3s: 0.5 + 0.375 * (1 - 6.3/30) = 0.796.
        self.assertEqual(plan[4]["bank_ratio"], 0.796)

    def test_incoming_soft_weakest_link_not_product(self):
        h = self.hist()
        h[2]["boundary_flip_s"] = 0.2  # incoming ratio .625
        plan = context_carry_plan(h)
        self.assertEqual(plan[2]["prompt_cap_chars"], 125)

    def test_stale_soft_bank_resets(self):
        h = self.hist()
        h[2].update(start=40.0, end=42.0)
        plan = context_carry_plan(h)
        self.assertFalse(plan[2]["carry"])
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_stale")

    def test_poison_evicts_soft_slot(self):
        plan = context_carry_plan(self.hist()[:2] + [
            item(4.3, 6, "loop loop loop loop", speaker="A",
                 decision="accept", loop=True),
            item(6.3, 8, "B again", speaker="B",
                 decision="accept"),
            item(8.3, 10, "A returns", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        self.assertFalse(plan[4]["carry"])

    def test_next_context_sees_soft_bank(self):
        ctx = next_context(self.hist()[:2], 4.3,
                           next_speaker="A",
                           next_boundary_flip_s=0.61)
        self.assertTrue(ctx["bank_soft_restore"])
        self.assertEqual(ctx["prompt_cap_chars"], 146)


class SoftBankAgeing(unittest.TestCase):
    def hist(self, return_start):
        return [item(0, 2, "Zephyrine owns roadmap",
                     speaker="A", decision="accept",
                     boundary_flip_s=0.3),
                item(2.3, 4, "ship Friday?", speaker="B",
                     decision="accept"),
                item(return_start, return_start + 2,
                     "A returns", speaker="A",
                     decision="accept", boundary_flip_s=0.61)]

    def test_fresh_soft_restore_near_stored_ratio(self):
        plan = context_carry_plan(self.hist(4.3))
        self.assertEqual(plan[2]["bank_ratio"], 0.731)
        self.assertGreater(plan[2]["bank_ratio"], 0.5)

    def test_window_edge_decays_to_floor_not_cliff(self):
        # Age exactly the 30s window: still restores, at
        # the re-anchor floor cap, never below it.
        plan = context_carry_plan(self.hist(32.0))
        self.assertTrue(plan[2]["carry"])
        self.assertEqual(plan[2]["bank_age_s"], 30.0)
        self.assertEqual(plan[2]["bank_ratio"], 0.5)
        self.assertEqual(plan[2]["prompt_cap_chars"], 100)

    def test_ageing_is_monotone(self):
        ratios = [context_carry_plan(self.hist(t))[2]
                  ["bank_ratio"] for t in (4.3, 12.0, 22.0, 32.0)]
        self.assertEqual(ratios, sorted(ratios, reverse=True))
        self.assertEqual(len(set(ratios)), 4)

    def test_decay_can_be_disabled(self):
        plan = context_carry_plan(self.hist(22.0),
                                  soft_bank_decay=False)
        self.assertEqual(plan[2]["bank_ratio"], 0.75)
        self.assertEqual(plan[2]["prompt_cap_chars"], 150)

    def test_solid_bank_does_not_decay(self):
        plan = context_carry_plan([
            item(0, 2, "solid A tail", speaker="A",
                 decision="accept"),
            item(2.3, 4, "B", speaker="B", decision="accept"),
            item(31.0, 33, "A returns", speaker="A",
                 decision="accept", boundary_flip_s=0.61)])
        self.assertEqual(plan[2]["prompt_cap_chars"], 200)
        self.assertEqual(plan[2]["bank_age_s"], 29.0)
        self.assertEqual(plan[2]["bank_stored_ratio"], 1.0)
        self.assertFalse(plan[2]["bank_soft_restore"])

    def test_aged_bank_can_be_weakest_link(self):
        h = self.hist(29.0)  # age 27: ratio .525, cap 105
        h[2]["boundary_flip_s"] = 0.2  # incoming ratio .625
        plan = context_carry_plan(h)
        self.assertEqual(plan[2]["bank_ratio"], 0.525)
        self.assertEqual(plan[2]["prompt_cap_chars"], 105)

    def test_next_context_tool_and_validation(self):
        ctx = next_context(self.hist(22.0)[:2], 22.0,
                           next_speaker="A",
                           next_boundary_flip_s=0.61,
                           soft_bank_decay=False)
        self.assertEqual(ctx["prompt_cap_chars"], 150)
        out = dispatch("senses_context_carry",
                       {"history": self.hist(22.0),
                        "soft_bank_decay": False})
        self.assertEqual(out["plan"][2]["bank_ratio"], 0.75)
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_bank_decay="yes")


class AgedSoftSlotAdmission(unittest.TestCase):
    # Admission compares the newcomer against the incumbent's
    # AGED ratio, not its stored one: old proof fades, so a
    # fresher softer tail eventually wins the slot (TinyLFU
    # admission), while a fresh incumbent still holds it.
    def hist(self, new_start, new_flip=0.2, old_flip=0.4):
        # Old soft A (flip .4, ratio .875) ends at 2; a softer
        # A (flip .2, ratio .625) arrives at new_start; A then
        # returns solid 2.3s after the softer tail ends.
        return [item(0, 2, "old stronger tail", speaker="A",
                     decision="accept",
                     boundary_flip_s=old_flip),
                item(2.3, 4, "B", speaker="B", decision="accept"),
                item(new_start, new_start + 2, "fresher softer",
                     speaker="A", decision="accept",
                     boundary_flip_s=new_flip),
                item(new_start + 2.3, new_start + 4, "B again",
                     speaker="B", decision="accept"),
                item(new_start + 4.3, new_start + 6, "A returns",
                     speaker="A", decision="accept",
                     boundary_flip_s=0.61)]

    def test_fresher_softer_beats_aged_stronger(self):
        # Incumbent aged 22s: .5 + .375 * (1 - 22/30) = .6,
        # below the newcomer's .625 -- slot changes hands.
        plan = context_carry_plan(self.hist(24.0))
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertEqual(plan[4]["bank_stored_ratio"], 0.625)
        # Restored aged 2.3s: .5 + .125 * (1 - 2.3/30) = .615.
        self.assertEqual(plan[4]["bank_ratio"], 0.615)
        self.assertEqual(plan[4]["prompt_cap_chars"], 123)

    def test_fresh_incumbent_still_holds_slot(self):
        # Incumbent aged 17s: .5 + .375 * (13/30) = .663,
        # still above .625 -- softer newcomer is refused.
        plan = context_carry_plan(self.hist(19.0))
        self.assertEqual(plan[4]["source_index"], 0)
        self.assertEqual(plan[4]["bank_stored_ratio"], 0.875)

    def test_crossover_tie_admits_fresher(self):
        # Aged exactly 20s the incumbent's effective ratio is
        # .625, tying the newcomer: fresher tail wins ties.
        plan = context_carry_plan(self.hist(22.0))
        self.assertEqual(plan[4]["source_index"], 2)

    def test_decay_off_restores_stored_comparison(self):
        plan = context_carry_plan(self.hist(24.0),
                                  soft_bank_decay=False)
        self.assertEqual(plan[4]["source_index"], 0)
        self.assertEqual(plan[4]["bank_ratio"], 0.875)

    def test_stale_incumbent_admits_weakest_soft(self):
        # Past the window the incumbent is worth the floor, so
        # even a barely-soft tail (flip .11, ratio .513) takes
        # the slot instead of the slot dying with the old tail.
        plan = context_carry_plan(
            self.hist(40.0, new_flip=0.11))
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertEqual(plan[4]["bank_stored_ratio"], 0.512)

    def test_equal_ratio_fresher_wins(self):
        plan = context_carry_plan(
            self.hist(6.0, new_flip=0.3, old_flip=0.3))
        self.assertEqual(plan[4]["source_index"], 2)

    def test_admission_never_launders_ratio(self):
        # The winning softer tail restores at ITS ratio aged,
        # never at the displaced incumbent's stronger one.
        plan = context_carry_plan(self.hist(24.0))
        self.assertLess(plan[4]["bank_ratio"], 0.625)
        self.assertTrue(plan[4]["bank_soft_restore"])


class FadingSchmittAdmission(unittest.TestCase):
    # soft_admission_margin: a newcomer must beat the aged
    # incumbent by a hysteresis margin that itself fades with
    # incumbent age -- no thrash near the crossover, no stale
    # incumbent blocking freshness forever.
    def hist(self, new_start, new_flip=0.2, old_flip=0.4):
        return AgedSoftSlotAdmission().hist(
            new_start, new_flip=new_flip, old_flip=old_flip)

    def test_margin_blocks_near_tie_win(self):
        # Aged incumbent .6 at 24s; margin_eff .1*(8/30)=.027,
        # bar .627 > newcomer .625 -- old tail holds.
        plan = context_carry_plan(
            self.hist(24.0), soft_admission_margin=0.1)
        self.assertEqual(plan[4]["source_index"], 0)

    def test_clear_win_admits_despite_margin(self):
        plan = context_carry_plan(
            self.hist(24.0, new_flip=0.3),
            soft_admission_margin=0.1)
        self.assertEqual(plan[4]["source_index"], 2)

    def test_margin_fades_with_incumbent_age(self):
        # Same pair at 28s: aged .55, margin_eff .013,
        # bar .563 < .625 -- fresher tail admitted.
        plan = context_carry_plan(
            self.hist(28.0), soft_admission_margin=0.1)
        self.assertEqual(plan[4]["source_index"], 2)

    def test_margin_zero_is_aged_admission_exactly(self):
        plan = context_carry_plan(
            self.hist(22.0), soft_admission_margin=0.0)
        self.assertEqual(plan[4]["source_index"], 2)
        plan = context_carry_plan(self.hist(24.0))
        self.assertEqual(plan[4]["source_index"], 2)

    def test_stale_incumbent_admits_despite_max_margin(self):
        plan = context_carry_plan(
            self.hist(40.0, new_flip=0.11),
            soft_admission_margin=0.5)
        self.assertEqual(plan[4]["source_index"], 2)

    def test_invalid_margin_raises(self):
        for bad in (-0.1, 0.6, True, "0.1"):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], soft_admission_margin=bad)

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist(24.0)
        entry = next_context(
            hist[:4], 28.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            soft_admission_margin=0.1)
        self.assertEqual(entry["source_index"], 0)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_admission_margin": 0.1})
        self.assertEqual(out["plan"][4]["source_index"], 0)

class FlapPenaltyMargin(unittest.TestCase):
    # soft_flap_penalty: BGP route-flap damping for the soft
    # slot -- each displacement raises the next admission bar,
    # the score decays with half-life = return window / 2, and
    # a solid turn clears it with the slot.
    def hist(self, challenger_start=26.0, challenger_flip=0.24):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.4,
             "text": "old stronger tail"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "ship Friday?"},
            {"start": 24.0, "end": 26.0, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "fresher softer tail"},
            {"start": challenger_start,
             "end": challenger_start + 2, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": challenger_flip,
             "text": "challenger tail"},
            {"start": challenger_start + 2.3,
             "end": challenger_start + 4, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": challenger_start + 4.3,
             "end": challenger_start + 6, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def test_flip_raises_next_bar(self):
        # Challenger ratio .675 beats incumbent .625 plain, but
        # the flip at 24s left score .1 decayed 2s (half-life
        # 15s) = .091, bar .716 -- incumbent holds.
        plan = context_carry_plan(
            self.hist(), soft_flap_penalty=0.1)
        self.assertEqual(plan[5]["source_index"], 2)
        plan = context_carry_plan(self.hist())
        self.assertEqual(plan[5]["source_index"], 3)

    def test_clear_win_admits_despite_penalty(self):
        plan = context_carry_plan(
            self.hist(challenger_flip=0.4),
            soft_flap_penalty=0.1)
        self.assertEqual(plan[5]["source_index"], 3)

    def test_penalty_decays_with_quiet(self):
        # 32s after the flip the score is .023; incumbent aged
        # to the .5 floor, bar .523 < challenger .538.
        plan = context_carry_plan(
            self.hist(challenger_start=56.0,
                      challenger_flip=0.13),
            soft_flap_penalty=0.1)
        self.assertEqual(plan[5]["source_index"], 3)

    def test_repeated_flips_accumulate(self):
        # Penalty .05: challenger .675 clears bar .671 (flip 2,
        # score .096); next .725 would clear a single-flip bar
        # but not the accumulated .763 -- slot holds.
        hist = self.hist()
        hist.insert(4, {"start": 28.0, "end": 30.0,
                        "speaker": "A", "decision": "accept",
                        "boundary_flip_s": 0.28,
                        "text": "second challenger"})
        for i in (5, 6):
            hist[i]["start"] += 4.0
            hist[i]["end"] += 4.0
        plan = context_carry_plan(hist, soft_flap_penalty=0.05)
        self.assertEqual(plan[6]["source_index"], 3)

    def test_solid_turn_clears_score(self):
        hist = self.hist()
        hist.insert(3, {"start": 26.0, "end": 28.0,
                        "speaker": "A", "decision": "accept",
                        "boundary_flip_s": 0.61,
                        "text": "solid A turn"})
        hist.insert(4, {"start": 28.3, "end": 30.3,
                        "speaker": "A", "decision": "accept",
                        "boundary_flip_s": 0.2,
                        "text": "fresh soft tail"})
        for i in (5, 6, 7):
            hist[i]["start"] += 6.0
            hist[i]["end"] += 6.0
        hist[5]["start"] = 32.0
        hist[5]["end"] = 34.0
        # Return after the solid bank's window expires but
        # inside the challenger's, so the soft slot is what
        # restores and the cleared score is observable.
        hist[6].update(start=58.0, end=60.0)
        hist[7].update(start=60.3, end=62.3)
        plan = context_carry_plan(hist, soft_flap_penalty=0.1)
        self.assertEqual(plan[7]["source_index"], 5)

    def test_invalid_penalty_raises(self):
        for bad in (-0.1, 0.3, True, "0.1"):
            with self.assertRaises(ValueError):
                context_carry_plan([], soft_flap_penalty=bad)

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist()
        entry = next_context(
            hist[:5], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61, soft_flap_penalty=0.1)
        self.assertEqual(entry["source_index"], 2)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.1})
        self.assertEqual(out["plan"][5]["source_index"], 2)


class TenureHangover(unittest.TestCase):
    # soft_tenure_hangover_s: VAD min-speech-duration for the
    # soft slot -- a newborn incumbent demands a clear win
    # (aged + 2*margin_eff at age 0), the extra bar fading to
    # zero as the hangover is served.
    def hist(self, challenger_start=2.3, challenger_flip=0.28):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "newborn tail"},
            {"start": challenger_start,
             "end": challenger_start + 2, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": challenger_flip,
             "text": "challenger tail"},
            {"start": challenger_start + 2.3,
             "end": challenger_start + 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": challenger_start + 4.3,
             "end": challenger_start + 6, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def test_young_incumbent_holds(self):
        # Challenger .725 clears the plain margin bar .723,
        # but at age .3s the hangover adds .093 -- holds.
        plan = context_carry_plan(
            self.hist(), soft_admission_margin=0.1,
            soft_tenure_hangover_s=5)
        self.assertEqual(plan[3]["source_index"], 0)
        plan = context_carry_plan(
            self.hist(), soft_admission_margin=0.1)
        self.assertEqual(plan[3]["source_index"], 1)

    def test_clear_win_displaces_newborn(self):
        plan = context_carry_plan(
            self.hist(challenger_flip=0.4),
            soft_admission_margin=0.1,
            soft_tenure_hangover_s=5)
        self.assertEqual(plan[3]["source_index"], 1)

    def test_hangover_fades_with_tenure(self):
        # Same pair: holds mid-hangover (age 2.5s), admits
        # once tenure is served (age 5s) -- never a lock.
        plan = context_carry_plan(
            self.hist(challenger_start=4.5),
            soft_admission_margin=0.1,
            soft_tenure_hangover_s=5)
        self.assertEqual(plan[3]["source_index"], 0)
        plan = context_carry_plan(
            self.hist(challenger_start=7.0),
            soft_admission_margin=0.1,
            soft_tenure_hangover_s=5)
        self.assertEqual(plan[3]["source_index"], 1)

    def test_default_off_is_margin_exactly(self):
        plan = context_carry_plan(
            self.hist(), soft_admission_margin=0.1,
            soft_tenure_hangover_s=0)
        self.assertEqual(plan[3]["source_index"], 1)

    def test_tenure_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_tenure_hangover_s=5)

    def test_invalid_hangover_raises(self):
        for bad in (-1, 61, True, "5"):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], soft_admission_margin=0.1,
                    soft_tenure_hangover_s=bad)

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist()
        entry = next_context(
            hist[:3], 6.6, next_speaker="A",
            next_boundary_flip_s=0.61,
            soft_admission_margin=0.1,
            soft_tenure_hangover_s=5)
        self.assertEqual(entry["source_index"], 0)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_admission_margin": 0.1,
            "soft_tenure_hangover_s": 5})
        self.assertEqual(out["plan"][3]["source_index"], 0)


class ReuseThresholdSplit(unittest.TestCase):
    # soft_reuse_split: BGP suppress/reuse are different
    # thresholds -- admission stops new churn, the reuse bar
    # stops an already-churned slot seeding a return at full
    # soft proof. Aged ratio must clear floor + score/2
    # (score decayed to the return) or prime at floor only.
    def hist(self, challenger_flip=0.14):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.4,
             "text": "old stronger tail"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 28, "end": 30, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": challenger_flip,
             "text": "weak challenger tail"},
            {"start": 30.3, "end": 32, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": 32.3, "end": 34, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def test_churned_slot_demoted_to_floor(self):
        # Weak tail (.55 stored, .546 aged) displaced the old
        # incumbent at penalty .25; reuse bar .603 -- restore
        # still happens, priming at the .5 floor cap only.
        plan = context_carry_plan(
            self.hist(), soft_flap_penalty=0.25,
            soft_reuse_split=True)
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertTrue(plan[4]["bank_reuse_demoted"])
        self.assertEqual(plan[4]["bank_ratio"], 0.5)
        self.assertEqual(plan[4]["prompt_cap_chars"], 100)

    def test_default_off_is_flap_exactly(self):
        plan = context_carry_plan(
            self.hist(), soft_flap_penalty=0.25)
        self.assertFalse(plan[4]["bank_reuse_demoted"])
        self.assertEqual(plan[4]["bank_ratio"], 0.546)
        self.assertEqual(plan[4]["prompt_cap_chars"], 109)

    def test_strong_tail_clears_reuse_bar(self):
        plan = context_carry_plan(
            self.hist(challenger_flip=0.4),
            soft_flap_penalty=0.25, soft_reuse_split=True)
        self.assertFalse(plan[4]["bank_reuse_demoted"])
        self.assertEqual(plan[4]["bank_ratio"], 0.846)

    def test_small_score_clears_reuse_bar(self):
        # Penalty .1: score decayed to .082, bar .541 < .546.
        plan = context_carry_plan(
            self.hist(), soft_flap_penalty=0.1,
            soft_reuse_split=True)
        self.assertFalse(plan[4]["bank_reuse_demoted"])
        self.assertEqual(plan[4]["bank_ratio"], 0.546)

    def test_split_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_reuse_split=True)

    def test_invalid_split_raises(self):
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], soft_flap_penalty=0.1,
                    soft_reuse_split=bad)

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist()
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            soft_flap_penalty=0.25, soft_reuse_split=True)
        self.assertTrue(entry["bank_reuse_demoted"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True})
        self.assertTrue(out["plan"][4]["bank_reuse_demoted"])


class ChallengerProbation(unittest.TestCase):
    # soft_challenger_probation: cache-on-second-hit for the
    # tenure bar -- a challenger turned away ONLY by the
    # tenure extra earns a ticket; the same speaker's next
    # soft turn clearing the plain bar promotes past it.
    def hist(self):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "newborn tail"},
            {"start": 2.3, "end": 4.3, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.28,
             "text": "first challenger"},
            {"start": 4.6, "end": 6.6, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.28,
             "text": "second challenger"},
            {"start": 6.9, "end": 8.9, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 9.2, "end": 11, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def kw(self, **extra):
        return {"soft_admission_margin": 0.1,
                "soft_tenure_hangover_s": 5, **extra}

    def test_second_reference_promotes(self):
        plan = context_carry_plan(
            self.hist(),
            **self.kw(soft_challenger_probation=True))
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertEqual(plan[4]["prompt"],
                         "second challenger")

    def test_default_off_is_tenure_exactly(self):
        plan = context_carry_plan(self.hist(), **self.kw())
        self.assertEqual(plan[4]["source_index"], 0)

    def test_one_hit_only_still_holds(self):
        hist = self.hist()
        del hist[2]
        plan = context_carry_plan(
            hist, **self.kw(soft_challenger_probation=True))
        self.assertEqual(plan[3]["source_index"], 0)

    def test_failing_plain_bar_clears_ticket(self):
        hist = [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "newborn tail"},
            {"start": 2.3, "end": 3.3, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.28,
             "text": "first challenger"},
            {"start": 3.6, "end": 4.6, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.14,
             "text": "weak turn"},
            {"start": 4.9, "end": 5.9, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.28,
             "text": "third challenger"},
            {"start": 6.2, "end": 8, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 8.3, "end": 10, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]
        plan = context_carry_plan(
            hist, **self.kw(soft_challenger_probation=True))
        self.assertEqual(plan[5]["source_index"], 0)

    def test_probation_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_challenger_probation=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_admission_margin=0.1,
                soft_challenger_probation=True)

    def test_invalid_probation_raises(self):
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_challenger_probation=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist()
        entry = next_context(
            hist[:4], 9.2, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_challenger_probation=True))
        self.assertEqual(entry["source_index"], 2)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_admission_margin": 0.1,
            "soft_tenure_hangover_s": 5,
            "soft_challenger_probation": True})
        self.assertEqual(out["plan"][4]["source_index"], 2)

class TicketDecay(unittest.TestCase):
    # soft_ticket_decay: the probation ticket is not
    # binary -- waiver strength decays half-life
    # hangover/2 from the earning turn, promotion bar =
    # plain + tenure_extra*(1-strength).
    def hist(self, second_start=4.6, flip=0.28):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "newborn tail"},
            {"start": 2.3, "end": 4.3, "speaker": "A",
             "decision": "accept", "boundary_flip_s": flip,
             "text": "first challenger"},
            {"start": second_start,
             "end": second_start + 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": flip,
             "text": "second challenger"},
            {"start": second_start + 2.3,
             "end": second_start + 4.3, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": second_start + 4.6,
             "end": second_start + 6.4, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def kw(self, **extra):
        return {"soft_admission_margin": 0.1,
                "soft_tenure_hangover_s": 5,
                "soft_challenger_probation": True, **extra}

    def test_late_second_turn_waives_too_little(self):
        # Same history promotes with a binary ticket;
        # decayed (dt 2.3s, half-life 2.5s) it must not.
        plan = context_carry_plan(
            self.hist(), **self.kw(soft_ticket_decay=True))
        self.assertEqual(plan[4]["source_index"], 0)
        plan = context_carry_plan(self.hist(), **self.kw())
        self.assertEqual(plan[4]["source_index"], 2)

    def test_prompt_strong_second_turn_promotes(self):
        plan = context_carry_plan(
            self.hist(second_start=2.6, flip=0.30),
            **self.kw(soft_ticket_decay=True))
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertEqual(plan[4]["prompt"],
                         "second challenger")

    def test_default_off_is_probation_exactly(self):
        plan = context_carry_plan(
            self.hist(), **self.kw(soft_ticket_decay=False))
        self.assertEqual(plan[4]["source_index"], 2)

    def test_ticket_timestamp_does_not_refresh(self):
        # A third turn clearing plain but not the decayed
        # bar keeps the ORIGINAL timestamp, so decay only
        # deepens -- it cannot re-earn a fresh waiver.
        # Second/third turns at flip 0.264 (ratio 0.715):
        # both clear the plain bar, neither clears the
        # decayed bar from the ORIGINAL 2.3s timestamp --
        # but the third would clear it if the second had
        # refreshed the ticket to 4.6s.
        hist = self.hist()
        hist[2]["boundary_flip_s"] = 0.264
        hist.insert(3, {"start": 5.0, "end": 7.0,
                        "speaker": "A", "decision": "accept",
                        "boundary_flip_s": 0.264,
                        "text": "third challenger"})
        hist[4] = {**hist[4], "start": 7.3, "end": 9.3}
        hist[5] = {**hist[5], "start": 9.6, "end": 11.4}
        plan = context_carry_plan(
            hist, **self.kw(soft_ticket_decay=True))
        self.assertEqual(plan[5]["source_index"], 0)

    def test_decay_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_ticket_decay=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_admission_margin=0.1,
                soft_tenure_hangover_s=5,
                soft_ticket_decay=True)

    def test_invalid_decay_raises(self):
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(soft_ticket_decay=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist(second_start=2.6, flip=0.30)
        entry = next_context(
            hist[:4], hist[4]["start"], next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_ticket_decay=True))
        self.assertEqual(entry["source_index"], 2)
        out = dispatch("senses_context_carry", {
            "history": self.hist(),
            "soft_admission_margin": 0.1,
            "soft_tenure_hangover_s": 5,
            "soft_challenger_probation": True,
            "soft_ticket_decay": True})
        self.assertEqual(out["plan"][4]["source_index"], 0)


class SingleClockWaiver(unittest.TestCase):
    # soft_single_clock_waiver: tenure fade + ticket
    # decay must not both buy relief for the same elapsed
    # second. Bar = plain + min(extra_now,
    # extra_at_issue*(1-strength)).
    def hist(self, second_start=3.6, flip=0.29):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "newborn tail"},
            {"start": 2.3, "end": 4.3, "speaker": "A",
             "decision": "accept", "boundary_flip_s": flip,
             "text": "first challenger"},
            {"start": second_start,
             "end": second_start + 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": flip,
             "text": "second challenger"},
            {"start": second_start + 2.3,
             "end": second_start + 4.3, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": second_start + 4.6,
             "end": second_start + 6.4, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]

    def kw(self, **extra):
        return {"soft_admission_margin": 0.1,
                "soft_tenure_hangover_s": 5,
                "soft_challenger_probation": True,
                "soft_ticket_decay": True, **extra}

    def test_double_relief_no_longer_promotes(self):
        # Ratio 0.7375 clears the decayed bar (~0.7325:
        # fade relief + ticket relief stacked) but not
        # the single-clock bar (~0.7412).
        plan = context_carry_plan(self.hist(), **self.kw())
        self.assertEqual(plan[4]["source_index"], 2)
        plan = context_carry_plan(
            self.hist(),
            **self.kw(soft_single_clock_waiver=True))
        self.assertEqual(plan[4]["source_index"], 0)

    def test_prompt_second_turn_still_promotes(self):
        # Ticket clock alone waives nearly all when the
        # second turn is prompt and strong.
        plan = context_carry_plan(
            self.hist(second_start=2.6, flip=0.30),
            **self.kw(soft_single_clock_waiver=True))
        self.assertEqual(plan[4]["source_index"], 2)
        self.assertEqual(plan[4]["prompt"],
                         "second challenger")

    def test_late_turn_gets_only_the_fade(self):
        # Late: tenure fade is the larger relief, so the
        # bar is the full current bar -- the decayed
        # ticket adds nothing on top of waiting.
        plan = context_carry_plan(
            self.hist(second_start=4.6, flip=0.29),
            **self.kw(soft_single_clock_waiver=True))
        self.assertEqual(plan[4]["source_index"], 0)
        plan = context_carry_plan(
            self.hist(second_start=4.6, flip=0.29),
            **self.kw())
        self.assertEqual(plan[4]["source_index"], 2)

    def test_default_off_is_ticket_decay_exactly(self):
        plan = context_carry_plan(
            self.hist(),
            **self.kw(soft_single_clock_waiver=False))
        self.assertEqual(plan[4]["source_index"], 2)

    def test_waiver_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_single_clock_waiver=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_admission_margin=0.1,
                soft_tenure_hangover_s=5,
                soft_challenger_probation=True,
                soft_single_clock_waiver=True)

    def test_invalid_waiver_raises(self):
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_single_clock_waiver=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist(second_start=2.6, flip=0.30)
        entry = next_context(
            hist[:4], hist[4]["start"], next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_single_clock_waiver=True))
        self.assertEqual(entry["source_index"], 2)
        out = dispatch("senses_context_carry", {
            "history": self.hist(),
            "soft_admission_margin": 0.1,
            "soft_tenure_hangover_s": 5,
            "soft_challenger_probation": True,
            "soft_ticket_decay": True,
            "soft_single_clock_waiver": True})
        self.assertEqual(out["plan"][4]["source_index"], 0)


class HalfOpenProbeCredit(unittest.TestCase):
    # soft_probe_credit: a reuse-demoted restore is a
    # circuit-breaker half-open probe. Solid turn earns
    # recovery (flap score halved and kept); a soft flip
    # re-opens (score to cap, next restore demotes
    # regardless of aged ratio).
    def hist(self, return_flip=0.61):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.4,
             "text": "old stronger tail"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 28, "end": 30, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.14,
             "text": "weak challenger tail"},
            {"start": 30.3, "end": 32, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": 32.3, "end": 34, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": return_flip,
             "text": "A returns"},
        ]

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.25,
                "soft_reuse_split": True, **extra}

    def test_demoted_restore_starts_probe(self):
        plan = context_carry_plan(
            self.hist(), **self.kw(soft_probe_credit=True))
        self.assertTrue(plan[4]["bank_reuse_demoted"])
        self.assertTrue(plan[4]["bank_probe_started"])

    def test_default_off_no_probe(self):
        plan = context_carry_plan(self.hist(), **self.kw())
        self.assertTrue(plan[4]["bank_reuse_demoted"])
        self.assertFalse(plan[4]["bank_probe_started"])

    def test_probe_flip_reopens_next_restore(self):
        # A returns soft (.775) and flips the slot during
        # the probe; next return's strong tail (.775 aged
        # ~.77) clears the plain reuse bar but the
        # re-opened breaker demotes it anyway.
        hist = self.hist(return_flip=0.32) + [
            {"start": 34.3, "end": 36, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 36.3, "end": 38, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns again"},
        ]
        plan = context_carry_plan(
            hist, **self.kw(soft_probe_credit=True))
        self.assertTrue(plan[4]["bank_probe_started"])
        self.assertTrue(plan[6]["bank_reuse_demoted"])
        self.assertEqual(plan[6]["bank_ratio"], 0.5)
        off = context_carry_plan(hist, **self.kw())
        self.assertFalse(off[6]["bank_reuse_demoted"])

    def test_probe_credit_admission_bar(self):
        # Direct bar check: after solid probe credit the
        # kept half-score holds a near-tie soft challenger
        # that would admit if the score had been cleared.
        hist = self.hist() + [
            {"start": 34.3, "end": 36, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.3,
             "text": "soft incumbent"},
            {"start": 36.3, "end": 38, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.32,
             "text": "near tie challenger"},
            {"start": 38.3, "end": 40, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 40.3, "end": 42, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"},
        ]
        # A 10s return window makes the solid bank
        # (end 34) stale at 45.3 while the soft slot
        # (end 36/38) still restores, exposing which
        # soft tail won admission.
        hist[-2] = {"start": 44.3, "end": 45,
                    "speaker": "B", "decision": "accept",
                    "text": "B third"}
        hist[-1] = {"start": 45.3, "end": 47,
                    "speaker": "A", "decision": "accept",
                    "boundary_flip_s": 0.61,
                    "text": "A returns"}
        kw = self.kw(speaker_return_max_gap_s=10)
        on = context_carry_plan(
            hist, soft_probe_credit=True, **kw)
        off = context_carry_plan(hist, **kw)
        self.assertEqual(on[-1]["source_index"], 5)
        self.assertEqual(off[-1]["source_index"], 6)

    def test_probe_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_probe_credit=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_penalty=0.25,
                soft_probe_credit=True)

    def test_invalid_probe_raises(self):
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(soft_probe_credit=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist()
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_credit=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True})
        self.assertTrue(out["plan"][4]["bank_probe_started"])


class OneCutPerRoundFlap(unittest.TestCase):
    # TCP/Netflix one cut per round + RFC 2439 suppression
    # freeze: burst flips in one breath charge once.
    def burst(self):
        hist=[]
        for i,flip in enumerate((0.12,0.20,0.28,0.36,0.40)):
            hist.append({"start":i*2.3,"end":i*2.3+2,
                         "speaker":"A","decision":"accept",
                         "boundary_flip_s":flip,
                         "text":f"A soft {i}"})
        hist.append({"start":11.5,"end":13,"speaker":"B",
                     "decision":"accept","text":"B"})
        hist.append({"start":13.3,"end":15,"speaker":"A",
                     "decision":"accept",
                     "boundary_flip_s":0.61,
                     "text":"A returns"})
        return hist

    def kw(self,**extra):
        return {"soft_flap_penalty":0.05,**extra}

    def test_burst_flips_charge_once(self):
        plan=context_carry_plan(
            self.burst(),**self.kw(soft_flap_one_cut=True))
        self.assertEqual(plan[-1]["source_index"],4)

    def test_default_off_burst_stacks_and_rejects(self):
        plan=context_carry_plan(self.burst(),**self.kw())
        self.assertEqual(plan[-1]["source_index"],3)

    def test_other_speaker_bank_ends_round(self):
        hist=self.burst()
        hist.insert(3,{"start":6.9,"end":8,"speaker":"B",
                       "decision":"accept","text":"B banks"})
        for it in hist[4:]:
            it["start"]+=2.3; it["end"]+=2.3
        plan=context_carry_plan(
            hist,**self.kw(soft_flap_one_cut=True))
        # A .36 flip after B banked charges again, so the
        # .40 challenger (index 5) is held; incumbent 4.
        self.assertEqual(plan[-1]["source_index"],4)

    def test_return_window_lapse_recharges(self):
        hist=[]
        for start,flip in ((0,0.12),(2.3,0.20),(4.6,0.28),
                           (20,0.36),(22.3,0.38)):
            hist.append({"start":start,"end":start+2,
                         "speaker":"A","decision":"accept",
                         "boundary_flip_s":flip,
                         "text":f"A soft {start}"})
        hist.append({"start":24.6,"end":26,"speaker":"B",
                     "decision":"accept","text":"B"})
        hist.append({"start":26.3,"end":28,"speaker":"A",
                     "decision":"accept",
                     "boundary_flip_s":0.61,
                     "text":"A returns"})
        plan=context_carry_plan(
            hist,speaker_return_max_gap_s=10,
            soft_bank_decay=False,
            **self.kw(soft_flap_one_cut=True))
        self.assertEqual(plan[-1]["source_index"],3)

    def test_alone_raises_not_silent_noop(self):
        with self.assertRaises(ValueError):
            context_carry_plan([],soft_flap_one_cut=True)

    def test_invalid_one_cut_raises(self):
        for bad in (1,"yes",None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [],**self.kw(soft_flap_one_cut=bad))

    def test_next_context_and_dispatch_dial(self):
        hist=self.burst()
        entry=next_context(
            hist[:-1],13.3,next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_flap_one_cut=True))
        self.assertEqual(entry["source_index"],4)
        out=dispatch("senses_context_carry",{
            "history":hist,"soft_flap_penalty":0.05,
            "soft_flap_one_cut":True})
        self.assertEqual(out["plan"][-1]["source_index"],4)


class TwoFlapArming(unittest.TestCase):
    # soft_flap_two_arming: first flip in a round is free
    # (pending), second inside the window charges.
    def hist(self, flips):
        hist = []
        for i, flip in enumerate(flips):
            hist.append({"start": i * 2.3, "end": i * 2.3 + 2,
                         "speaker": "A",
                         "decision": "accept",
                         "boundary_flip_s": flip,
                         "text": f"A soft {i}"})
        t = len(flips) * 2.3
        hist.append({"start": t, "end": t + 1.5,
                     "speaker": "B", "decision": "accept",
                     "text": "B"})
        hist.append({"start": t + 1.8, "end": t + 3.5,
                     "speaker": "A", "decision": "accept",
                     "boundary_flip_s": 0.61,
                     "text": "A returns"})
        return hist

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.05, **extra}

    def test_lone_flip_is_free(self):
        # .22 challenger (ratio .65) beats aged .625 only
        # if the lone .20 flip charged nothing.
        plan = context_carry_plan(
            self.hist((0.12, 0.20, 0.22)),
            **self.kw(soft_flap_two_arming=True))
        self.assertEqual(plan[-1]["source_index"], 2)

    def test_default_off_lone_flip_charges(self):
        plan = context_carry_plan(
            self.hist((0.12, 0.20, 0.22)), **self.kw())
        self.assertEqual(plan[-1]["source_index"], 1)

    def test_second_flip_arms_and_charges(self):
        # .28 is the second flip: it charges, so the .30
        # challenger (.75) cannot clear aged .725 + .05.
        plan = context_carry_plan(
            self.hist((0.12, 0.20, 0.28, 0.30)),
            **self.kw(soft_flap_two_arming=True))
        self.assertEqual(plan[-1]["source_index"], 2)

    def test_pending_expires_after_return_window(self):
        hist = []
        for start, flip in ((0, 0.12), (2.3, 0.20),
                            (20, 0.28), (22.3, 0.30)):
            hist.append({"start": start, "end": start + 2,
                         "speaker": "A",
                         "decision": "accept",
                         "boundary_flip_s": flip,
                         "text": f"A soft {start}"})
        hist.append({"start": 24.6, "end": 26,
                     "speaker": "B", "decision": "accept",
                     "text": "B"})
        hist.append({"start": 26.3, "end": 28,
                     "speaker": "A", "decision": "accept",
                     "boundary_flip_s": 0.61,
                     "text": "A returns"})
        # Window 10s: the 20s flip is a new free first
        # flip, so .30 (.75) clears stored .725 unpriced.
        plan = context_carry_plan(
            hist, speaker_return_max_gap_s=10,
            soft_bank_decay=False,
            **self.kw(soft_flap_two_arming=True))
        self.assertEqual(plan[-1]["source_index"], 3)

    def test_other_speaker_bank_clears_pending(self):
        hist = self.hist((0.12, 0.20, 0.28, 0.30))
        hist.insert(2, {"start": 4.6, "end": 6,
                        "speaker": "B",
                        "decision": "accept",
                        "text": "B banks"})
        for it in hist[3:]:
            it["start"] += 2.3
            it["end"] += 2.3
        # B banking cleared the pending mark, so .28 is a
        # free first flip and .30 is admitted.
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_two_arming=True))
        self.assertEqual(plan[-1]["source_index"], 4)

    def test_arming_plus_one_cut_caps_burst(self):
        burst = (0.12, 0.20, 0.24, 0.28, 0.32, 0.36)
        # Arming alone (penalty .04): charges on flips 2
        # and 4 stack, so the .36 challenger is held.
        plan = context_carry_plan(
            self.hist(burst), soft_flap_penalty=0.04,
            soft_flap_two_arming=True)
        self.assertEqual(plan[-1]["source_index"], 4)
        # + one-cut: charged round caps the rest, .36 in.
        plan = context_carry_plan(
            self.hist(burst), soft_flap_penalty=0.04,
            soft_flap_two_arming=True,
            soft_flap_one_cut=True)
        self.assertEqual(plan[-1]["source_index"], 5)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_flap_two_arming=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(soft_flap_two_arming=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist((0.12, 0.20, 0.22))
        entry = next_context(
            hist[:-1], hist[-1]["start"], next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_flap_two_arming=True))
        self.assertEqual(entry["source_index"], 2)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.05,
            "soft_flap_two_arming": True})
        self.assertEqual(out["plan"][-1]["source_index"], 2)


class KeepPricedFor(unittest.TestCase):
    # soft_flap_keep_priced: charged score held at full
    # price for return_window/4 (7.5s at default 30s)
    # before the half-life (15s) decay clock starts.
    def hist(self, turns):
        hist = []
        for start, flip in turns:
            hist.append({"start": start, "end": start + 2,
                         "speaker": "A",
                         "decision": "accept",
                         "boundary_flip_s": flip,
                         "text": f"A soft {start}"})
        t = turns[-1][0] + 2.3
        hist.append({"start": t, "end": t + 1.5,
                     "speaker": "B", "decision": "accept",
                     "text": "B"})
        hist.append({"start": t + 1.8, "end": t + 3.5,
                     "speaker": "A", "decision": "accept",
                     "boundary_flip_s": 0.61,
                     "text": "A returns"})
        return hist

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.05,
                "soft_bank_decay": False, **extra}

    def test_brief_quiet_cannot_launder(self):
        # Charge at 2.3 (score .05, incumbent ratio .625).
        # Challenger .235 (ratio .669) at 9.8: decayed
        # score .035 admits it, held full .05 holds it.
        turns = ((0, 0.12), (2.3, 0.20), (9.8, 0.235))
        plan = context_carry_plan(self.hist(turns),
                                  **self.kw())
        self.assertEqual(plan[-1]["source_index"], 2)
        plan = context_carry_plan(
            self.hist(turns),
            **self.kw(soft_flap_keep_priced=True))
        self.assertEqual(plan[-1]["source_index"], 1)

    def test_decay_resumes_after_dwell(self):
        # Same challenger at 24.8 = charge + dwell 7.5 +
        # half-life 15: score .025, bar .65, admitted --
        # dwell is bounded, never a permanent floor.
        turns = ((0, 0.12), (2.3, 0.20), (24.8, 0.235))
        plan = context_carry_plan(
            self.hist(turns),
            **self.kw(soft_flap_keep_priced=True))
        self.assertEqual(plan[-1]["source_index"], 2)

    def test_second_charge_stacks_on_held_score(self):
        # .30 (ratio .75) at 9.8 admits and charges again:
        # held stack .10 vs decayed .085. Challenger .36
        # (ratio .825) at 17.3 clears decayed bar .81
        # only; held bar .85 holds it.
        turns = ((0, 0.12), (2.3, 0.20), (9.8, 0.30),
                  (17.3, 0.36))
        plan = context_carry_plan(self.hist(turns),
                                  **self.kw())
        self.assertEqual(plan[-1]["source_index"], 3)
        plan = context_carry_plan(
            self.hist(turns),
            **self.kw(soft_flap_keep_priced=True))
        self.assertEqual(plan[-1]["source_index"], 2)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_keep_priced=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_flap_keep_priced=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist(((0, 0.12), (2.3, 0.20),
                          (9.8, 0.235)))
        entry = next_context(
            hist[:-1], hist[-1]["start"], next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_flap_keep_priced=True))
        self.assertEqual(entry["source_index"], 1)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.05,
            "soft_bank_decay": False,
            "soft_flap_keep_priced": True})
        self.assertEqual(out["plan"][-1]["source_index"], 1)


class TwoHalfLifeDecay(unittest.TestCase):
    # soft_flap_two_half_life: window/4 after a seeding
    # soft restore decays at half-life window/2 (15s);
    # idle stretches at half-life window (30s).
    def a(self, start, flip):
        return {"start": start, "end": start + 2,
                "speaker": "A", "decision": "accept",
                "boundary_flip_s": flip,
                "text": f"A soft {start}"}

    def b(self, start):
        return {"start": start, "end": start + 1.5,
                "speaker": "B", "decision": "accept",
                "text": "B"}

    def finish(self, hist):
        hist = hist + [self.b(hist[-1]["end"] + 0.3)]
        hist.append({"start": hist[-1]["end"] + 0.3,
                     "end": hist[-1]["end"] + 2,
                     "speaker": "A",
                     "decision": "accept",
                     "boundary_flip_s": 0.61,
                     "text": "A returns"})
        return hist

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.05,
                "soft_bank_decay": False, **extra}

    def test_idle_time_forgives_slower(self):
        # Charge .05 at 2.3, incumbent ratio .625.
        # Challenger .225 (ratio .656) at 17.3: default
        # decayed score .025 admits; idle half-life 30
        # leaves .035, bar .660 holds it.
        hist = self.finish([self.a(0, 0.12),
                            self.a(2.3, 0.20),
                            self.a(17.3, 0.225)])
        plan = context_carry_plan(hist, **self.kw())
        self.assertEqual(plan[-1]["source_index"], 2)
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_two_half_life=True))
        self.assertEqual(plan[-1]["source_index"], 1)

    def test_seeding_return_earns_fast_decay(self):
        # Same challenger, but the slot seeded a return
        # at 6.4 (soft turn itself turned away): active
        # 7.5s + idle 7.5s leaves score .030, bar .655,
        # challenger admitted -- use earns forgiveness.
        hist = self.finish([self.a(0, 0.12),
                            self.a(2.3, 0.20),
                            self.b(4.6), self.a(6.4, 0.12),
                            self.b(8.7),
                            self.a(17.3, 0.225)])
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_two_half_life=True))
        self.assertEqual(plan[-1]["source_index"], 5)

    def test_long_idle_still_decays(self):
        # Bounded, never a floor: 60s idle is two idle
        # half-lives, score .0125, challenger admitted.
        hist = self.finish([self.a(0, 0.12),
                            self.a(2.3, 0.20),
                            self.a(62.3, 0.225)])
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_two_half_life=True))
        self.assertEqual(plan[-1]["source_index"], 2)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_two_half_life=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_flap_two_half_life=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.finish([self.a(0, 0.12),
                            self.a(2.3, 0.20),
                            self.a(17.3, 0.225)])
        entry = next_context(
            hist[:-1], hist[-1]["start"], next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_flap_two_half_life=True))
        self.assertEqual(entry["source_index"], 1)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.05,
            "soft_bank_decay": False,
            "soft_flap_two_half_life": True})
        self.assertEqual(out["plan"][-1]["source_index"], 1)

class CauseTaggedFlap(unittest.TestCase):
    # soft_flap_cause_tagged: ordinary flips decay at
    # half-life window/2, the probe-reopen component at
    # window; probe-success halving cuts ordinary first.
    def hist(self):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.4,
             "text": "old stronger tail"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 28, "end": 30, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.14,
             "text": "weak challenger tail"},
            {"start": 30.3, "end": 32, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": 32.3, "end": 34, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.32,
             "text": "A returns"}]

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.12,
                "soft_reuse_split": True,
                "soft_probe_credit": True, **extra}

    def test_probe_component_decays_slower(self):
        # Probe flip at 32.3 re-opens to cap: ordinary
        # .218 + probe .032. Challenger ratio .781 at
        # 47.3 clears the untagged bar (.653 aged + .125)
        # but not the tagged bar (.653 + .132): the
        # proved offence is still priced.
        hist = self.hist() + [
            {"start": 47.3, "end": 49.3, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.3248,
             "text": "challenger"},
            {"start": 49.6, "end": 51.1, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 51.4, "end": 53.4, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.61, "text": "return"}]
        plan = context_carry_plan(hist, **self.kw())
        self.assertTrue(plan[4]["bank_probe_started"])
        self.assertEqual(plan[-1]["source_index"], 5)
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_cause_tagged=True))
        self.assertEqual(plan[-1]["source_index"], 4)

    def test_halving_cuts_ordinary_first(self):
        # Re-open, demoted restore, solid probe success
        # at 36.3 halves the score cutting ordinary
        # first, leaving the probe component intact.
        # Challenger ratio .563 at 66.3 clears the
        # untagged bar (.533 aged + .026) but not the
        # tagged bar (.533 + .034).
        hist = self.hist() + [
            {"start": 34.3, "end": 36, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 36.3, "end": 38, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.61, "text": "A solid"},
            {"start": 38.3, "end": 40.3, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.30,
             "text": "soft incumbent"},
            {"start": 66.3, "end": 68.3, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.1504,
             "text": "challenger"},
            {"start": 68.6, "end": 69.6, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 69.9, "end": 71.9, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.61, "text": "return"}]
        plan = context_carry_plan(hist, **self.kw())
        self.assertEqual(plan[-1]["source_index"], 8)
        plan = context_carry_plan(
            hist, **self.kw(soft_flap_cause_tagged=True))
        self.assertEqual(plan[-1]["source_index"], 7)

    def test_ordinary_only_matches_default(self):
        # No probe ever re-opens: tagged ordinary decay
        # is the old decay exactly.
        def a(start, flip):
            return {"start": start, "end": start + 2,
                    "speaker": "A", "decision": "accept",
                    "boundary_flip_s": flip,
                    "text": f"A soft {start}"}
        hist = [a(0, 0.12), a(2.3, 0.20), a(17.3, 0.225),
                {"start": 19.6, "end": 21.1,
                 "speaker": "B", "decision": "accept",
                 "text": "B"},
                {"start": 21.4, "end": 23.4,
                 "speaker": "A", "decision": "accept",
                 "boundary_flip_s": 0.61,
                 "text": "A returns"}]
        kw = {"soft_flap_penalty": 0.05,
              "soft_bank_decay": False}
        off = context_carry_plan(hist, **kw)
        on = context_carry_plan(
            hist, soft_flap_cause_tagged=True, **kw)
        self.assertEqual(
            [e["source_index"] for e in off],
            [e["source_index"] for e in on])

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_cause_tagged=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_flap_cause_tagged=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist() + [
            {"start": 47.3, "end": 49.3, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.3248,
             "text": "challenger"},
            {"start": 49.6, "end": 51.1, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 51.4, "end": 53.4, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.61, "text": "return"}]
        entry = next_context(
            hist[:-1], hist[-1]["start"],
            next_speaker="A", next_boundary_flip_s=0.61,
            **self.kw(soft_flap_cause_tagged=True))
        self.assertEqual(entry["source_index"], 4)
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.12,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_flap_cause_tagged": True})
        self.assertEqual(out["plan"][-1]["source_index"], 4)


class WorkloadValidatedProbeCredit(unittest.TestCase):
    # soft_probe_workload: halving credit scales with
    # exercised probe-turn duration; below quarter
    # workload no credit and the probe stays open.
    def hist(self, dur, chal_flip):
        return [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.4,
             "text": "old stronger tail"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 28, "end": 30, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.14,
             "text": "weak challenger tail"},
            {"start": 30.3, "end": 32, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": 32.3, "end": 32.3 + dur,
             "speaker": "A", "decision": "accept",
             "boundary_flip_s": 0.61, "text": "A returns"},
            {"start": 34.3, "end": 36, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.3,
             "text": "soft incumbent"},
            {"start": 36.3, "end": 38, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": chal_flip,
             "text": "challenger"},
            {"start": 62.3, "end": 64, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 64.3, "end": 66, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"}]

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.25,
                "soft_reuse_split": True,
                "soft_probe_credit": True, **extra}

    def test_full_workload_is_old_halving(self):
        # Duration 1.7 >= reanchor_max_duration_s (1.0):
        # full credit, challenger .85 clears the halved
        # bar with the dial on exactly as with it off.
        for dial in (False, True):
            plan = context_carry_plan(
                self.hist(1.7, 0.38),
                **self.kw(soft_probe_workload=dial))
            self.assertEqual(plan[-1]["source_index"], 6)
        plan = context_carry_plan(
            self.hist(1.7, 0.38),
            **self.kw(soft_probe_workload=True))
        self.assertEqual(plan[4]["bank_probe_workload"],
                         1.0)
        self.assertEqual(plan[4]["bank_probe_credit"], 1.0)

    def test_partial_workload_scales_credit(self):
        # Half-workload probe turn (0.5 s) earns half
        # the halving: challenger .85 clears the old
        # full-halving bar but not the scaled bar.
        off = context_carry_plan(self.hist(0.5, 0.38),
                                 **self.kw())
        self.assertEqual(off[-1]["source_index"], 6)
        on = context_carry_plan(
            self.hist(0.5, 0.38),
            **self.kw(soft_probe_workload=True))
        self.assertEqual(on[-1]["source_index"], 5)
        self.assertEqual(on[4]["bank_probe_credit"], 0.5)

    def test_partial_earns_trivial_does_not(self):
        # Stronger challenger .90: half credit admits
        # it, a trivial 0.1 s probe turn (below the
        # quarter floor, credit 0) does not. Exactly
        # quarter workload earns its quarter.
        on = context_carry_plan(
            self.hist(0.5, 0.42),
            **self.kw(soft_probe_workload=True))
        self.assertEqual(on[-1]["source_index"], 6)
        trivial = context_carry_plan(
            self.hist(0.1, 0.42),
            **self.kw(soft_probe_workload=True))
        self.assertEqual(trivial[-1]["source_index"], 5)
        self.assertEqual(
            trivial[4]["bank_probe_workload"], 0.1)
        self.assertEqual(
            trivial[4]["bank_probe_credit"], 0.0)
        quarter = context_carry_plan(
            self.hist(0.25, 0.42),
            **self.kw(soft_probe_workload=True))
        self.assertEqual(
            quarter[4]["bank_probe_credit"], 0.25)

    def test_below_floor_stays_on_probe(self):
        # Trivial probe turn earns nothing and does not
        # clear the probe: the next full solid return
        # still earns the halving (credit 1.0 there),
        # and the kept half-score blocks challenger
        # .775 that a cleared score would admit.
        hist = self.hist(0.1, 0.32)[:5] + [
            {"start": 32.7, "end": 34, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 34.3, "end": 36, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A full return"},
            {"start": 36.3, "end": 38, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.3,
             "text": "soft incumbent"},
            {"start": 38.3, "end": 40, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.32,
             "text": "challenger"},
            {"start": 64.3, "end": 66, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 66.3, "end": 68, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"}]
        plan = context_carry_plan(
            hist, **self.kw(soft_probe_workload=True))
        self.assertEqual(plan[4]["bank_probe_credit"], 0.0)
        self.assertEqual(plan[6]["bank_probe_credit"], 1.0)
        self.assertEqual(plan[-1]["source_index"], 7)

    def test_partial_cuts_ordinary_only_tagged(self):
        # Re-open fills mostly probe component; after a
        # long decay ordinary is the smaller part, so a
        # half-workload cut capped at ordinary leaves
        # the proved offence priced: challenger .815
        # admits untagged, blocks cause-tagged.
        hist = [
            {"start": 0, "end": 2, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.2,
             "text": "soft incumbent old"},
            {"start": 2.3, "end": 4, "speaker": "B",
             "decision": "accept", "text": "B"},
            {"start": 29, "end": 31, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.11,
             "text": "weak challenger"},
            {"start": 31.3, "end": 33, "speaker": "B",
             "decision": "accept", "text": "B again"},
            {"start": 33.3, "end": 35, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.3,
             "text": "A flips on probe"},
            {"start": 61.3, "end": 63, "speaker": "B",
             "decision": "accept", "text": "B later"},
            {"start": 63.3, "end": 63.8, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A half workload"},
            {"start": 65.3, "end": 67, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.3,
             "text": "soft incumbent"},
            {"start": 67.3, "end": 69, "speaker": "A",
             "decision": "accept",
             "boundary_flip_s": 0.352,
             "text": "challenger"},
            {"start": 93.3, "end": 95, "speaker": "B",
             "decision": "accept", "text": "B third"},
            {"start": 95.3, "end": 97, "speaker": "A",
             "decision": "accept", "boundary_flip_s": 0.61,
             "text": "A returns"}]
        kw = {"soft_flap_penalty": 0.05,
              "soft_reuse_split": True,
              "soft_probe_credit": True,
              "soft_probe_workload": True}
        untagged = context_carry_plan(hist, **kw)
        self.assertEqual(untagged[-1]["source_index"], 8)
        tagged = context_carry_plan(
            hist, soft_flap_cause_tagged=True, **kw)
        self.assertEqual(tagged[6]["bank_probe_credit"],
                         0.5)
        self.assertEqual(tagged[-1]["source_index"], 7)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_workload=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_penalty=0.25,
                soft_reuse_split=True,
                soft_probe_workload=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_workload=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist(0.5, 0.38)
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_workload=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True})
        self.assertEqual(
            out["plan"][4]["bank_probe_credit"], 0.5)
        self.assertEqual(out["plan"][-1]["source_index"],
                         5)


class CumulativeProbeReceipts(unittest.TestCase):
    # soft_probe_cumulative: below-floor workload
    # fractions sum in a decayed ledger; credit paid
    # once the sum crosses the quarter floor.
    def hist(self, durs, gap=2.0):
        h = [{"start": 0, "end": 2, "speaker": "A",
              "decision": "accept",
              "boundary_flip_s": 0.4, "text": "old"},
             {"start": 2.3, "end": 4, "speaker": "B",
              "decision": "accept", "text": "B"},
             {"start": 28, "end": 30, "speaker": "A",
              "decision": "accept",
              "boundary_flip_s": 0.14, "text": "weak"},
             {"start": 30.3, "end": 32, "speaker": "B",
              "decision": "accept", "text": "B again"}]
        t = 32.3
        for dur in durs:
            h.append({"start": t, "end": t + dur,
                      "speaker": "A",
                      "decision": "accept",
                      "boundary_flip_s": 0.61,
                      "text": "A returns"})
            t += dur + gap
            h.append({"start": t, "end": t + 1.7,
                      "speaker": "B",
                      "decision": "accept",
                      "text": "B"})
            t += 2.0
        return h

    def kw(self, **extra):
        return {"soft_flap_penalty": 0.25,
                "soft_reuse_split": True,
                "soft_probe_credit": True,
                "soft_probe_workload": True, **extra}

    def judged(self, plan):
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_small_turns_add_up(self):
        # Two 0.15 turns: cliff earns nothing twice;
        # cumulative pays the decayed sum on the second.
        off = context_carry_plan(
            self.hist([0.15, 0.15]), **self.kw())
        self.assertEqual(self.judged(off),
                         [(0.0, None), (0.0, None)])
        on = context_carry_plan(
            self.hist([0.15, 0.15]),
            **self.kw(soft_probe_cumulative=True))
        got = self.judged(on)
        self.assertEqual(got[0], (0.0, 0.15))
        self.assertGreater(got[1][0], 0.25)
        self.assertEqual(got[1][0], got[1][1])

    def test_stale_receipts_decay_away(self):
        # Same turns 60 s apart: half-life is window/2
        # (15 s), so the first receipt is nearly gone
        # and the sum stays below the floor.
        on = context_carry_plan(
            self.hist([0.15, 0.15], gap=60.0),
            **self.kw(soft_probe_cumulative=True))
        got = self.judged(on)
        self.assertEqual(got[1][0], 0.0)
        self.assertLess(got[1][1], 0.25)

    def test_sum_caps_at_full_receipt(self):
        # 0.15 banked, then a 0.9 turn: sum over 1.0,
        # credit capped at the full halving.
        on = context_carry_plan(
            self.hist([0.15, 0.9]),
            **self.kw(soft_probe_cumulative=True))
        got = self.judged(on)
        self.assertGreater(got[1][1], 1.0)
        self.assertEqual(got[1][0], 1.0)

    def test_single_turn_unchanged(self):
        # One above-floor turn earns its workload
        # exactly, receipts reporting the same sum.
        on = context_carry_plan(
            self.hist([0.5]),
            **self.kw(soft_probe_cumulative=True))
        self.assertEqual(self.judged(on), [(0.5, 0.5)])

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_cumulative=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_flap_penalty=0.25,
                soft_reuse_split=True,
                soft_probe_credit=True,
                soft_probe_cumulative=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist([0.15, 0.15])
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertGreater(
            judged[1]["bank_probe_credit"], 0.25)


class AllowanceDiscountedReceipts(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_allowance: CUSUM reference value k
    # on cumulative receipts -- turns at or below k
    # add exactly zero, so slicing cannot farm the
    # quarter floor; normalisation keeps a full
    # turn worth exactly 1.0.
    def judged3(self, plan):
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"],
                 e["bank_probe_receipt_added"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_slicing_cannot_farm_floor(self):
        # Twelve 0.05 turns cross the floor by plain
        # sum (credit on the 11th); at k=0.05 each
        # adds exactly zero and nothing ever pays.
        plain = context_carry_plan(
            self.hist([0.05] * 12),
            **self.kw(soft_probe_cumulative=True))
        self.assertGreater(
            max(c for c, _, _ in self.judged3(plain)),
            0.25)
        taxed = context_carry_plan(
            self.hist([0.05] * 12),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05))
        got = self.judged3(taxed)
        self.assertEqual(len(got), 12)
        self.assertTrue(all(
            row == (0.0, 0.0, 0.0) for row in got))

    def test_genuine_turns_still_accumulate(self):
        # 0.15 turns add (0.15-0.05)/0.95 = 0.105
        # each: two no longer cross, three do.
        on = context_carry_plan(
            self.hist([0.15, 0.15, 0.15]),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05))
        got = self.judged3(on)
        self.assertEqual(got[0], (0.0, 0.105, 0.105))
        self.assertEqual(got[1][0], 0.0)
        self.assertGreater(got[2][0], 0.25)
        self.assertEqual(got[2][0], got[2][1])

    def test_full_turn_worth_exactly_one(self):
        # Normalisation: the anti-slicing tax never
        # prices a real receipt, and no jump at the
        # quarter floor (0.5 -> 0.45/0.95).
        full = context_carry_plan(
            self.hist([1.0]),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05))
        self.assertEqual(self.judged3(full),
                         [(1.0, 1.0, 1.0)])
        half = context_carry_plan(
            self.hist([0.5]),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05))
        self.assertEqual(self.judged3(half),
                         [(0.474, 0.474, 0.474)])

    def test_default_zero_is_cumulative_exactly(self):
        on = context_carry_plan(
            self.hist([0.15, 0.15]),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.0))
        self.assertEqual(self.judged3(on),
                         [(0.0, 0.15, 0.15),
                          (0.274, 0.274, 0.15)])

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_allowance=0.05)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], **self.kw(
                    soft_probe_allowance=0.05))
        for bad in (True, "0.05", None, -0.01,
                    0.25, 1):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist([0.05] * 12)
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertTrue(all(
            e["bank_probe_credit"] == 0.0
            for e in judged))


class DrainingAllowance(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_drain: true CUSUM recursion --
    # sub-k turns drain banked receipts instead of
    # adding zero, so padding costs receipts.
    def judged4(self, plan):
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"],
                 e["bank_probe_receipt_added"],
                 e["bank_probe_receipt_drained"])
                for e in plan
                if e["bank_probe_workload"] is not None]
    def run_durs(self, durs, drain):
        return self.judged4(context_carry_plan(
            self.hist(durs),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=drain)))

    def test_padding_costs_the_crossing(self):
        # Genuine, trivial, genuine, genuine crosses
        # without drain (0.252) and does not with it
        # (0.216): the trivial turn drained 0.053.
        durs = [0.15, 0.0, 0.15, 0.15]
        self.assertGreater(
            self.run_durs(durs, False)[-1][0], 0.25)
        got = self.run_durs(durs, True)
        self.assertEqual(got[1], (0.0, 0.034, -0.053, 0.053))
        self.assertEqual(got[-1][0], 0.0)
        self.assertEqual(got[-1][1], 0.216)

    def test_one_trivial_turn_never_voids(self):
        # Max drain per turn is k/(1-k) = 0.053, so a
        # near-full ledger survives one trivial turn.
        got = self.run_durs([0.15, 0.15, 0.0], True)
        self.assertEqual(got[1][1], 0.192)
        self.assertEqual(got[2][1], 0.106)
        self.assertGreater(got[2][1], 0.0)

    def test_sustained_padding_drains_to_floor(self):
        got = self.run_durs(
            [0.15, 0.15, 0.0, 0.0, 0.0, 0.0], True)
        self.assertTrue(all(r[1] >= 0.0 for r in got))
        self.assertEqual(got[-1][1], 0.0)
        # At the floor nothing more is removed.
        self.assertEqual(got[-1][3], 0.0)

    def test_floor_is_not_debt(self):
        # A trivial turn first creates no negative
        # balance: genuine turns then cross exactly
        # as they do with no padding before them.
        got = self.run_durs([0.0, 0.15, 0.15, 0.15], True)
        self.assertEqual(got[0], (0.0, 0.0, -0.053, 0.0))
        self.assertEqual(got[-1][0], 0.264)

    def test_default_off_is_allowance_exactly(self):
        got = self.run_durs([0.15, 0.0, 0.15, 0.15], False)
        self.assertTrue(all(
            r[2] >= 0.0 and r[3] == 0.0 for r in got))
        self.assertEqual(got[1][1], 0.087)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan([], soft_probe_drain=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], **self.kw(soft_probe_cumulative=True,
                              soft_probe_drain=True))
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist([0.15, 0.0, 0.15, 0.15])
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            judged[1]["bank_probe_receipt_drained"], 0.053)
        self.assertEqual(judged[-1]["bank_probe_credit"], 0.0)


class EscrowedDrain(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_escrow: a drained amount is held
    # for exactly one evaluated turn -- a genuine
    # next turn (backchannel forgiven) gets it back
    # decayed, a trivial next turn forfeits it.
    def judged5(self, plan):
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"],
                 e["bank_probe_escrow"],
                 e["bank_probe_escrow_returned"],
                 e["bank_probe_escrow_forfeited"])
                for e in plan
                if e["bank_probe_workload"] is not None]
    def run_durs(self, durs, escrow):
        return self.judged5(context_carry_plan(
            self.hist(durs),
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=True,
                      soft_probe_escrow=escrow)))

    def test_backchannel_forgiven_crosses(self):
        # Draining alone stalls this at 0.216;
        # escrow returns 0.044 (0.053 decayed by
        # the gap) on the genuine turn and the
        # ledger crosses exactly as with no drain.
        durs = [0.15, 0.0, 0.15, 0.15]
        self.assertEqual(
            self.run_durs(durs, False)[-1][1], 0.216)
        got = self.run_durs(durs, True)
        self.assertEqual(got[1][2], 0.053)
        self.assertEqual(got[2], (0.0, 0.177, 0.0,
                                  0.044, 0.0))
        self.assertEqual(got[-1][0], 0.252)
        # Returned once only: the next genuine
        # turn returns nothing more.
        self.assertEqual(got[-1][3], 0.0)

    def test_sustained_padding_forfeits(self):
        got = self.run_durs(
            [0.15, 0.15, 0.0, 0.0, 0.0, 0.0], True)
        self.assertEqual(got[3][4], 0.044)
        self.assertEqual(got[4][4], 0.044)
        self.assertEqual(got[-1][1], 0.0)
        self.assertEqual(got[-1][2], 0.0)

    def test_at_allowance_forfeits(self):
        # Workload exactly at k is not genuine:
        # escrow forfeits, nothing new is held.
        got = self.run_durs(
            [0.15, 0.0, 0.05, 0.15, 0.15], True)
        self.assertEqual(got[2], (0.0, 0.028, 0.0,
                                  0.0, 0.044))
        self.assertEqual(got[-1][0], 0.0)

    def test_return_never_above_drained(self):
        got = self.run_durs([0.15, 0.0, 0.15], True)
        self.assertLessEqual(got[2][3], got[1][2])
        self.assertGreater(got[2][3], 0.0)

    def test_default_off_is_draining_exactly(self):
        got = self.run_durs([0.15, 0.0, 0.15, 0.15],
                            False)
        self.assertTrue(all(
            r[2] == 0.0 and r[3] == 0.0 and r[4] == 0.0
            for r in got))
        self.assertEqual(got[-1][1], 0.216)

    def test_alone_and_invalid_raise(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_escrow=True)
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], **self.kw(
                    soft_probe_cumulative=True,
                    soft_probe_allowance=0.05,
                    soft_probe_escrow=True))
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=bad))

    def test_next_context_and_dispatch_dial(self):
        hist = self.hist([0.15, 0.0, 0.15, 0.15])
        entry = next_context(
            hist[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=True,
                      soft_probe_escrow=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": hist, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            judged[1]["bank_probe_escrow"], 0.053)
        self.assertEqual(
            judged[2]["bank_probe_escrow_returned"],
            0.044)
        self.assertEqual(judged[-1]["bank_probe_credit"],
                         0.252)


class EscrowContentGate(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_escrow_content_gate: the trivial
    # turn's text prices its escrow -- continuer
    # full, correction none, filler half, unknown
    # full (never punish the unclassifiable).
    def run_text(self, trivial, gate=True):
        h = self.hist([0.15, 0.0, 0.15, 0.15])
        # A turns are indices 4, 6, 8, 10; the
        # trivial second A turn is index 6.
        h[6]["text"] = trivial
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=gate))
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"],
                 e["bank_probe_escrow"],
                 e["bank_probe_escrow_returned"],
                 e["bank_probe_escrow_gate"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_continuer_escrows_full_and_crosses(self):
        got = self.run_text("Mm-hmm.")
        self.assertEqual(got[1][2:], (0.053, 0.0,
                                      "continuer"))
        self.assertEqual(got[2][3], 0.044)
        self.assertEqual(got[-1][0], 0.252)

    def test_correction_drains_permanently(self):
        for token in ("uh-uh", "nuh-uh", "mm-mm",
                      "No!"):
            got = self.run_text(token)
            self.assertEqual(got[1][2:], (0.0, 0.0,
                                          "correction"))
            self.assertEqual(got[2][3], 0.0)
            # Exactly the draining outcome.
            self.assertEqual(got[-1][1], 0.216)
            self.assertEqual(got[-1][0], 0.0)

    def test_filler_escrows_half(self):
        got = self.run_text("um")
        self.assertEqual(got[1][2:], (0.026, 0.0,
                                      "filler"))
        self.assertEqual(got[2][3], 0.022)
        self.assertEqual(got[-1][1], 0.234)

    def test_unknown_and_ambiguous_escrow_full(self):
        for token in ("yeah", "okay", "right",
                      "something else"):
            got = self.run_text(token)
            self.assertEqual(got[1][2:], (0.053, 0.0,
                                          "unknown"))
            self.assertEqual(got[-1][0], 0.252)

    def test_gate_only_on_draining_turn(self):
        got = self.run_text("uh-huh")
        self.assertEqual(
            [r[4] for r in got],
            [None, "continuer", None, None])

    def test_default_off_is_escrow_exactly(self):
        got = self.run_text("uh-uh", gate=False)
        self.assertEqual(got[1][2:], (0.053, 0.0,
                                      None))
        self.assertEqual(got[-1][0], 0.252)

    def test_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_escrow_content_gate=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=bad))
        h = self.hist([0.15, 0.0, 0.15, 0.15])
        h[6]["text"] = "uh-uh"
        entry = next_context(
            h[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=True,
                      soft_probe_escrow=True,
                      soft_probe_escrow_content_gate=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            judged[1]["bank_probe_escrow_gate"],
            "correction")
        self.assertEqual(
            judged[1]["bank_probe_escrow"], 0.0)
        self.assertEqual(judged[-1]["bank_probe_credit"],
                         0.0)


class CorrectionCharge(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_correction_charge: a correction
    # during an open probe is positive evidence the
    # probed tail is wrong (other-initiated repair),
    # not silence -- it adds 0.0625 to the probe
    # component of the flap score, capped at 0.25.
    def run_texts(self, durs, texts, charge=True,
                  **extra):
        h = self.hist(durs)
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(a_idx, texts):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=charge,
                **extra))
        return [(e["bank_probe_credit"],
                 e["bank_probe_receipts"],
                 e["bank_probe_escrow_gate"],
                 e["bank_probe_correction_charge"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_correction_charges_quarter_cap(self):
        got = self.run_texts(
            [0.15, 0.0, 0.15, 0.15],
            ["A returns", "uh-uh", "A returns",
             "A returns"])
        self.assertEqual(got[1][2:], ("correction",
                                      0.062))
        # Receipts exactly as the gate alone: the
        # charge prices the flap score, not receipts.
        self.assertEqual(got[-1][1], 0.216)

    def test_default_off_is_gate_exactly(self):
        got = self.run_texts(
            [0.15, 0.0, 0.15, 0.15],
            ["A returns", "uh-uh", "A returns",
             "A returns"], charge=False)
        self.assertEqual([r[3] for r in got],
                         [None] * 4)
        self.assertEqual(got[-1][1], 0.216)

    def test_continuer_filler_unknown_charge_nothing(
            self):
        for token in ("mm-hmm", "um", "yeah",
                      "something else"):
            got = self.run_texts(
                [0.15, 0.0, 0.15, 0.15],
                ["A returns", token, "A returns",
                 "A returns"])
            self.assertEqual([r[3] for r in got],
                             [None] * 4, token)

    def test_repeated_corrections_stack_to_cap(self):
        got = self.run_texts(
            [0.15] + [0.0] * 6,
            ["A returns"] + ["uh-uh"] * 6)
        charges = [r[3] for r in got[1:]]
        self.assertEqual(
            charges,
            [0.062, 0.052, 0.033, 0.03, 0.028, 0.026])
        # Actual added shrinks at the 0.25 cap: the
        # score can never exceed it.
        self.assertTrue(all(c <= 0.0625
                            for c in charges))

    def test_genuine_after_correction_still_earns(
            self):
        got = self.run_texts(
            [0.15, 0.0, 0.15, 0.15, 0.15],
            ["A returns", "uh-uh", "A returns",
             "A returns", "A returns"])
        self.assertEqual(got[1][3], 0.062)
        self.assertEqual(got[-1][0], 0.283)

    def test_correction_outside_probe_charges_nothing(
            self):
        h = [{"start": 0, "end": 0, "speaker": "A",
              "decision": "accept", "text": "uh-uh"},
             {"start": 2, "end": 3, "speaker": "B",
              "decision": "accept", "text": "B"}]
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True))
        self.assertEqual(
            [e["bank_probe_correction_charge"]
             for e in plan], [None, None])

    def test_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_correction_charge=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=bad))
        h = self.hist([0.15, 0.0, 0.15, 0.15])
        h[6]["text"] = "uh-uh"
        entry = next_context(
            h[:4], 32.3, next_speaker="A",
            next_boundary_flip_s=0.61,
            **self.kw(soft_probe_cumulative=True,
                      soft_probe_allowance=0.05,
                      soft_probe_drain=True,
                      soft_probe_escrow=True,
                      soft_probe_escrow_content_gate=True,
                      soft_probe_correction_charge=True))
        self.assertTrue(entry["bank_probe_started"])
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            judged[1]["bank_probe_correction_charge"],
            0.062)


class RepairGrading(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_repair_grading: repair initiators
    # graded by specificity (Dingemanse et al. open
    # huh? / restricted who? / correction uh-uh):
    # open charges 1/3, category 2/3, correction
    # full; open/category escrow at half.
    def run_token(self, token, grading=True):
        h = self.hist([0.15, 0.0, 0.15, 0.15])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(a_idx, ["A returns", token,
                                   "A returns",
                                   "A returns"]):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=grading))
        return [(e["bank_probe_receipts"],
                 e["bank_probe_escrow"],
                 e["bank_probe_correction_charge"],
                 e["bank_probe_repair_grade"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_open_charges_third_escrows_half(self):
        got = self.run_token("huh?")
        self.assertEqual(got[1], (0.034, 0.026, 0.021,
                                  "open"))
        self.assertEqual(got[-1][0], 0.234)

    def test_category_charges_two_thirds(self):
        for token in ("who?", "where?", "when?",
                      "which one?"):
            got = self.run_token(token)
            self.assertEqual(got[1][2:], (0.042,
                                          "category"),
                             token)
            self.assertEqual(got[-1][0], 0.234, token)

    def test_correction_still_full(self):
        got = self.run_token("uh-uh")
        self.assertEqual(got[1], (0.034, 0.0, 0.062,
                                  "correction"))
        self.assertEqual(got[-1][0], 0.216)

    def test_default_off_is_charge_exactly(self):
        got = self.run_token("huh?", grading=False)
        self.assertEqual(got[1], (0.034, 0.053, None,
                                  None))
        self.assertEqual(got[-1][0], 0.252)

    def test_continuer_ambiguous_charge_nothing(self):
        for token in ("mm-hmm", "yeah", "okay", "um",
                      "something else"):
            got = self.run_token(token)
            self.assertEqual([r[2] for r in got],
                             [None] * 4, token)
            # Filler already escrows half (0.234);
            # the rest cross in full (0.252).
            self.assertEqual(got[-1][0],
                             0.234 if token == "um"
                             else 0.252, token)

    def test_open_outside_probe_charges_nothing(self):
        h = [{"start": 0, "end": 0, "speaker": "A",
              "decision": "accept", "text": "huh?"},
             {"start": 2, "end": 3, "speaker": "B",
              "decision": "accept", "text": "B"}]
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True))
        self.assertEqual(
            [e["bank_probe_repair_grade"]
             for e in plan], [None, None])

    def test_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_repair_grading=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=bad))
        h = self.hist([0.15, 0.0, 0.15, 0.15])
        h[6]["text"] = "who?"
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[1]["bank_probe_correction_charge"],
             judged[1]["bank_probe_repair_grade"]),
            (0.042, "category"))

class RepairEscalation(unittest.TestCase):
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw
    # soft_probe_repair_escalation: consecutive graded
    # initiators in one open probe charge grade x
    # min(2, 1 + 0.5*(n-1)) -- unanswered trouble is
    # stronger evidence than any single grade.
    def run_seq(self, texts, escalation=True):
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=escalation))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_grade"],
                 e["bank_probe_repair_streak"],
                 e["bank_probe_repair_multiplier"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_open_escalates_to_category_rate(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "huh?"), (0.0, "huh?"),
             (0.0, "huh?")])
        self.assertEqual(
            [r[0] for r in got],
            [None, 0.021, 0.031, 0.042, 0.042])
        self.assertEqual(
            [r[2] for r in got], [None, 1, 2, 3, 4])
        self.assertEqual(
            [r[3] for r in got],
            [None, 1.0, 1.5, 2.0, 2.0])

    def test_category_reaches_full_rate(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "who?"),
             (0.0, "who?")])
        self.assertEqual([r[0] for r in got],
                         [None, 0.042, 0.062])

    def test_default_off_is_grading_exactly(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "huh?"), (0.0, "huh?")],
            escalation=False)
        self.assertEqual([r[0] for r in got],
                         [None, 0.021, 0.021, 0.021])
        self.assertEqual([r[2] for r in got],
                         [None] * 4)

    def test_continuer_neither_resets_nor_escalates(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "mm-hmm"), (0.0, "huh?")])
        self.assertEqual(
            [(r[0], r[2]) for r in got],
            [(None, None), (0.021, 1),
             (None, None), (0.031, 2)])

    def test_workload_turn_resets_streak(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.15, "A returns at length here"),
             (0.0, "huh?")])
        self.assertEqual(
            [(r[0], r[2]) for r in got],
            [(None, None), (0.021, 1),
             (None, None), (0.021, 1)])

    def test_correction_stacks_to_cap_actual_reported(self):
        got = self.run_seq(
            [(0.15, "A returns"), (0.0, "uh-uh"),
             (0.0, "uh-uh"), (0.0, "uh-uh")])
        # Nominal x1/x1.5/x2 of 0.0625, actual added
        # shrinks as the 0.25 flap cap fills.
        self.assertEqual([r[0] for r in got],
                         [None, 0.062, 0.052, 0.032])
        self.assertEqual([r[3] for r in got],
                         [None, 1.0, 1.5, 2.0])

    def test_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_repair_escalation=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=bad))
        h = self.hist([0.15, 0.0, 0.0])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(a_idx, ["A returns", "huh?",
                                   "huh?"]):
            h[i]["text"] = text
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2]["bank_probe_repair_streak"],
             judged[2]["bank_probe_repair_multiplier"]),
            (0.031, 2, 1.5))


    # soft_probe_repair_trajectory: a streak has a
    # direction -- huh? -> who? narrowing keeps the
    # escalation price, who? -> huh? widening jumps
    # one step, correction pins the maximum.
    def run_traj(self, texts, trajectory=True):
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=trajectory))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_multiplier"],
                 e["bank_probe_repair_slope"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_rising_keeps_escalation_price(self):
        got = self.run_traj(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "who?")])
        self.assertEqual(
            got, [(None, None, None),
                  (0.021, 1.0, None),
                  (0.062, 1.5, "rising")])

    def test_falling_jumps_one_step(self):
        got = self.run_traj(
            [(0.15, "A returns"), (0.0, "who?"),
             (0.0, "huh?")])
        self.assertEqual(
            got, [(None, None, None),
                  (0.042, 1.0, None),
                  (0.042, 2.0, "falling")])

    def test_flat_unchanged_and_default_off_exact(self):
        flat = self.run_traj(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "huh?")])
        self.assertEqual(flat[2], (0.031, 1.5, "flat"))
        off = self.run_traj(
            [(0.15, "A returns"), (0.0, "who?"),
             (0.0, "huh?")], trajectory=False)
        self.assertEqual(off[2], (0.031, 1.5, None))

    def test_correction_pins_maximum_either_side(self):
        into = self.run_traj(
            [(0.15, "A returns"), (0.0, "huh?"),
             (0.0, "uh-uh")])
        self.assertEqual(into[2], (0.09, 2.0,
                                   "correction"))
        out_of = self.run_traj(
            [(0.15, "A returns"), (0.0, "uh-uh"),
             (0.0, "huh?")])
        self.assertEqual(out_of[2], (0.042, 2.0,
                                     "correction"))

    def test_continuer_preserves_last_grade(self):
        got = self.run_traj(
            [(0.15, "A returns"), (0.0, "who?"),
             (0.0, "mm-hmm"), (0.0, "huh?")])
        self.assertEqual(got[3], (0.042, 2.0,
                                  "falling"))

    def test_workload_turn_clears_slope(self):
        got = self.run_traj(
            [(0.15, "A returns"), (0.0, "who?"),
             (0.15, "A returns at length here"),
             (0.0, "huh?")])
        self.assertEqual(got[3], (0.021, 1.0, None))

    def test_trajectory_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_repair_trajectory=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=True,
                        soft_probe_repair_trajectory=bad))
        h = self.hist([0.15, 0.0, 0.0])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(a_idx, ["A returns", "who?",
                                   "huh?"]):
            h[i]["text"] = text
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2]["bank_probe_repair_multiplier"],
             judged[2]["bank_probe_repair_slope"]),
            (0.042, 2.0, "falling"))


    # soft_probe_repair_offer: a candidate understanding
    # charges the open rate, holds the category
    # difference in escrow, and uptake settles it.
    def run_offer(self, texts, offer=True):
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=offer))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_grade"],
                 e["bank_probe_repair_offer_escrow"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_settled"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_offer_charges_open_holds_difference(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?")])
        self.assertEqual(
            got[1], (0.021, "offer", 0.021, None, None))

    def test_confirmed_offer_forfeits_escrow(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "yes the red car is here now")])
        self.assertEqual(
            got[2], (None, None, None, "confirmed", 0.021))

    def test_no_uptake_expires_uncharged(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "completely different words entirely")])
        self.assertEqual(
            got[2], (None, None, None, "expired", 0.021))

    def test_next_initiator_collects_at_multiplier(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "huh?")])
        # falling slope x2: own open 0.042 + collected
        # escrow 0.042 on top.
        self.assertEqual(
            got[2], (0.083, "open", None, "collected",
                     0.042))

    def test_continuer_is_no_evidence_either_way(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "mm-hmm"),
             (0.15, "the red car yes indeed")])
        self.assertEqual(got[2][3], None)
        self.assertEqual(got[3][3], "confirmed")

    def test_second_offer_collects_first_and_holds(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "you mean the blue car?")])
        self.assertEqual(
            got[2], (0.062, "offer", 0.031, "collected",
                     0.031))

    def test_offer_off_exact_and_bare_prefix_no_offer(self):
        off = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "huh?")], offer=False)
        self.assertEqual(
            off[1], (None, None, None, None, None))
        self.assertEqual(off[2][0], 0.021)
        bare = self.run_offer(
            [(0.15, "A returns"), (0.0, "you mean")])
        self.assertEqual(
            bare[1], (None, None, None, None, None))

    def test_function_words_never_confirm_a_guess(self):
        got = self.run_offer(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "the thing is over there now")])
        self.assertEqual(got[2][3], "expired")
        bare = self.run_offer(
            [(0.15, "A returns"), (0.0, "you mean the?")])
        self.assertEqual(
            bare[1], (None, None, None, None, None))

    def test_offer_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_repair_offer=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=True,
                        soft_probe_repair_trajectory=True,
                        soft_probe_repair_offer=bad))
        h = self.hist([0.15, 0.0, 0.0])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(
                a_idx, ["A returns",
                        "you mean the red car?", "huh?"]):
            h[i]["text"] = text
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_settlement"]),
            (0.083, "collected"))

    # soft_probe_repair_offer_overlap: acceptance is
    # graded -- partial repeat forfeits its share of
    # escrow and collects the unconfirmed remainder.
    def run_overlap(self, texts, overlap=True):
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=True,
                soft_probe_repair_offer_overlap=overlap))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_settled"],
                 e["bank_probe_repair_offer_overlap"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_partial_overlap_collects_remainder(self):
        got = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "yes the car is here now please")])
        # 1 of 2 candidate tokens: half the 0.021 escrow
        # forfeited, half collected on the uptake turn.
        self.assertEqual(
            got[2], (0.01, "partial", 0.01, 0.5))

    def test_overlap_fraction_scales_collection(self):
        third = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the car is here now please")])
        two_thirds = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the red car is here now")])
        self.assertEqual(
            third[2], (0.014, "partial", 0.014, 0.333))
        self.assertEqual(
            two_thirds[2], (0.007, "partial", 0.007,
                            0.667))

    def test_full_and_zero_overlap_unchanged(self):
        full = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "yes the red car is here now")])
        self.assertEqual(
            full[2], (None, "confirmed", 0.021, 1.0))
        none = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "completely different words "
                    "entirely")])
        # No evidence is not failed evidence: expires
        # uncharged, never billed.
        self.assertEqual(
            none[2], (None, "expired", 0.021, 0.0))

    def test_overlap_off_is_binary_ledger_exactly(self):
        got = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "yes the car is here now please")],
            overlap=False)
        self.assertEqual(
            got[2], (None, "confirmed", 0.021, None))

    def test_continuer_then_partial_still_settles(self):
        got = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "mm-hmm"),
             (0.15, "yes the car is here now please")])
        self.assertEqual(got[2], (None, None, None, None))
        self.assertEqual(
            got[3], (0.01, "partial", 0.01, 0.5))

    def test_next_initiator_collection_unchanged(self):
        got = self.run_overlap(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.0, "huh?")])
        self.assertEqual(
            got[2], (0.083, "collected", 0.042, None))

    def test_overlap_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [], soft_probe_repair_offer_overlap=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=True,
                        soft_probe_repair_trajectory=True,
                        soft_probe_repair_offer=True,
                        soft_probe_repair_offer_overlap=bad))
        h = self.hist([0.15, 0.0, 0.15])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(
                a_idx, ["A returns",
                        "you mean the red car?",
                        "yes the car is here now please"]):
            h[i]["text"] = text
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True,
            "soft_probe_repair_offer_overlap": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_settlement"],
             judged[2][
                 "bank_probe_repair_offer_overlap"]),
            (0.01, "partial", 0.5))


class OfferOverlapRarity(unittest.TestCase):
    # soft_probe_repair_offer_overlap_rarity: repeating
    # a rare candidate token is stronger acceptance
    # evidence than repeating a common one (IDF insight).
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw

    def run_rarity(self, texts, seed=None, rarity=True):
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        if seed:
            h[0]["text"] = seed
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=True,
                soft_probe_repair_offer_overlap=True,
                soft_probe_repair_offer_overlap_rarity=rarity))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_overlap"],
                 e["bank_probe_repair_offer_overlap_weighted"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    CAR_SEED = " ".join(f"car number{i} parked"
                        for i in range(8))

    def test_common_repeat_collects_more(self):
        got = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the car is here now please")],
            seed=self.CAR_SEED)
        # car is common in prior turns: f 1/3 but f_w
        # 0.091, so most of the escrow is collected.
        self.assertEqual(
            got[2], (0.019, "partial", 0.333, 0.091))

    def test_rare_repeat_collects_less(self):
        got = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the red is here now please")],
            seed=self.CAR_SEED)
        self.assertEqual(
            got[2], (0.011, "partial", 0.333, 0.455))

    def test_young_history_is_uniform(self):
        got = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the car is here now please")])
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333))

    def test_rare_token_capped_at_half(self):
        seed = " ".join(f"big red item{i}"
                        for i in range(8))
        got = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean zephyrine big red?"),
             (0.15, "yes zephyrine is here now please")],
            seed=seed)
        # One rare repeat never confirms more than half.
        self.assertEqual(
            got[2], (0.01, "partial", 0.333, 0.5))

    def test_full_zero_and_off_unchanged(self):
        full = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the big red car is here")],
            seed=self.CAR_SEED)
        self.assertEqual(
            full[2], (None, "confirmed", 1.0, 1.0))
        none = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "completely different words "
                    "entirely")],
            seed=self.CAR_SEED)
        self.assertEqual(
            none[2], (None, "expired", 0.0, 0.0))
        off = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, "yes the car is here now please")],
            seed=self.CAR_SEED, rarity=False)
        self.assertEqual(
            off[2], (0.014, "partial", 0.333, None))

    def test_two_token_candidate_stays_half(self):
        got = self.run_rarity(
            [(0.15, "A returns"),
             (0.0, "you mean the red car?"),
             (0.15, "yes the red is here now please")],
            seed=self.CAR_SEED)
        # Cap at half the candidate weight equalises a
        # two-token candidate: f_w = f = 0.5.
        self.assertEqual(
            got[2], (0.01, "partial", 0.5, 0.5))

    def test_rarity_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [],
                soft_probe_repair_offer_overlap_rarity=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=True,
                        soft_probe_repair_trajectory=True,
                        soft_probe_repair_offer=True,
                        soft_probe_repair_offer_overlap=True,
                        soft_probe_repair_offer_overlap_rarity=bad))
        h = self.hist([0.15, 0.0, 0.15])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, text in zip(
                a_idx, ["A returns",
                        "you mean the big red car?",
                        "yes the car is here now please"]):
            h[i]["text"] = text
        h[0]["text"] = self.CAR_SEED
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True,
            "soft_probe_repair_offer_overlap": True,
            "soft_probe_repair_offer_overlap_rarity": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_overlap_weighted"]),
            (0.019, 0.091))


class OfferOverlapPriming(unittest.TestCase):
    # soft_probe_repair_offer_overlap_priming: a token
    # primed in the turn before the offer echoes, it
    # does not accept (Pickering & Garrod alignment).
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw

    def run_priming(self, uptake, prime=None,
                    priming=True):
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, uptake)]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        if prime is not None:
            h[a_idx[1] - 1]["text"] = prime
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=True,
                soft_probe_repair_offer_overlap=True,
                soft_probe_repair_offer_overlap_rarity=True,
                soft_probe_repair_offer_overlap_priming=priming))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_overlap"],
                 e["bank_probe_repair_offer_overlap_weighted"],
                 e["bank_probe_repair_offer_primed"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_primed_repeat_is_echo(self):
        got = self.run_priming(
            "yes the car is here now please",
            prime="the car outside")
        # car primed: weight halved, f_w 0.143 not the
        # rarity-only 0.25, so more escrow collects.
        self.assertEqual(
            got[2], (0.018, "partial", 0.333, 0.143,
                     ["car"]))

    def test_unprimed_repeat_credits_more(self):
        got = self.run_priming(
            "yes the red is here now please",
            prime="the car outside")
        self.assertEqual(
            got[2], (0.012, "partial", 0.333, 0.429,
                     ["car"]))

    def test_off_is_rarity_exactly(self):
        got = self.run_priming(
            "yes the car is here now please",
            prime="the car outside", priming=False)
        self.assertEqual(
            got[2], (0.016, "partial", 0.333, 0.25, None))

    def test_no_prime_is_rarity_exactly(self):
        got = self.run_priming(
            "yes the car is here now please")
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333, []))

    def test_uniform_prime_cancels(self):
        got = self.run_priming(
            "yes the car is here now please",
            prime="the big red car outside")
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333,
                     ["big", "car", "red"]))

    def test_full_zero_unchanged(self):
        full = self.run_priming(
            "yes the big red car is here",
            prime="the car outside")
        self.assertEqual(
            full[2], (None, "confirmed", 1.0, 1.0,
                      ["car"]))
        none = self.run_priming(
            "completely different words entirely",
            prime="the car outside")
        self.assertEqual(
            none[2], (None, "expired", 0.0, 0.0, ["car"]))

    def test_priming_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [],
                soft_probe_repair_offer_overlap_priming=True)
        for bad in (1, "yes", None):
            with self.assertRaises(ValueError):
                context_carry_plan(
                    [], **self.kw(
                        soft_probe_cumulative=True,
                        soft_probe_allowance=0.05,
                        soft_probe_drain=True,
                        soft_probe_escrow=True,
                        soft_probe_escrow_content_gate=True,
                        soft_probe_correction_charge=True,
                        soft_probe_repair_grading=True,
                        soft_probe_repair_escalation=True,
                        soft_probe_repair_trajectory=True,
                        soft_probe_repair_offer=True,
                        soft_probe_repair_offer_overlap=True,
                        soft_probe_repair_offer_overlap_rarity=True,
                        soft_probe_repair_offer_overlap_priming=bad))
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, "yes the car is here now please")]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        h[a_idx[1] - 1]["text"] = "the car outside"
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True,
            "soft_probe_repair_offer_overlap": True,
            "soft_probe_repair_offer_overlap_rarity": True,
            "soft_probe_repair_offer_overlap_priming": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_overlap_weighted"],
             judged[2]["bank_probe_repair_offer_primed"]),
            (0.018, 0.143, ["car"]))


class OfferOverlapPrimeRecency(unittest.TestCase):
    # soft_probe_repair_offer_overlap_prime_recency: the
    # lexical boost decays with lag (Branigan et al. 2008;
    # Rodd et al. 2016), so priming is a gradient
    # 1 - 0.5**d over a 4-turn lookback, not a cliff.
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw

    def run_recency(self, uptake, prime=None, dist=1,
                    recency=True):
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, uptake)]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        if prime is not None:
            h[a_idx[1] - dist]["text"] = prime
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=True,
                soft_probe_repair_offer_overlap=True,
                soft_probe_repair_offer_overlap_rarity=True,
                soft_probe_repair_offer_overlap_priming=True,
                soft_probe_repair_offer_overlap_prime_recency=recency))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_overlap"],
                 e["bank_probe_repair_offer_overlap_weighted"],
                 e["bank_probe_repair_offer_primed"],
                 e["bank_probe_repair_offer_prime_distances"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_distance_one_is_priming_exactly(self):
        got = self.run_recency(
            "yes the car is here now please",
            prime="the car outside", dist=1)
        self.assertEqual(
            got[2], (0.018, "partial", 0.333, 0.143,
                     ["car"], {"car": 1}))

    def test_gradient_decays_with_distance(self):
        # d=2 x0.75 -> f_w 0.2; d=3 x0.875 -> 0.226;
        # d=4 x0.9375 -> 0.238: weaker echo discount the
        # further back the prime sits, no cliff at d=2.
        for dist, want in ((2, (0.017, 0.2)),
                           (3, (0.016, 0.226)),
                           (4, (0.016, 0.238))):
            got = self.run_recency(
                "yes the car is here now please",
                prime="the car outside", dist=dist)
            self.assertEqual(
                (got[2][0], got[2][3], got[2][5]),
                (want[0], want[1], {"car": dist}))

    def test_beyond_lookback_undiscounted(self):
        got = self.run_recency(
            "yes the car is here now please",
            prime="the car outside", dist=5)
        # Rarity still counts the old mention (f_w 0.25),
        # but no priming discount past the 4-turn window.
        self.assertEqual(
            got[2], (0.016, "partial", 0.333, 0.25,
                     [], {}))

    def test_off_is_priming_exactly(self):
        got = self.run_recency(
            "yes the car is here now please",
            prime="the car outside", dist=2,
            recency=False)
        self.assertEqual(
            got[2], (0.016, "partial", 0.333, 0.25,
                     [], None))

    def test_no_prime_and_uniform_cancel(self):
        got = self.run_recency(
            "yes the car is here now please")
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333,
                     [], {}))
        got = self.run_recency(
            "yes the car is here now please",
            prime="the big red car outside", dist=2)
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333,
                     ["big", "car", "red"],
                     {"big": 2, "car": 2, "red": 2}))

    def test_full_zero_unchanged(self):
        full = self.run_recency(
            "yes the big red car is here",
            prime="the car outside", dist=2)
        self.assertEqual(
            full[2], (None, "confirmed", 1.0, 1.0,
                      ["car"], {"car": 2}))
        none = self.run_recency(
            "completely different words entirely",
            prime="the car outside", dist=2)
        self.assertEqual(
            none[2], (None, "expired", 0.0, 0.0,
                      ["car"], {"car": 2}))

    def test_recency_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [],
                soft_probe_repair_offer_overlap_prime_recency=True)
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, "yes the car is here now please")]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        h[a_idx[1] - 2]["text"] = "the car outside"
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True,
            "soft_probe_repair_offer_overlap": True,
            "soft_probe_repair_offer_overlap_rarity": True,
            "soft_probe_repair_offer_overlap_priming": True,
            "soft_probe_repair_offer_overlap_prime_recency": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_overlap_weighted"],
             judged[2][
                 "bank_probe_repair_offer_prime_distances"]),
            (0.017, 0.2, {"car": 2}))


class OfferOverlapPrimeInterference(unittest.TestCase):
    # soft_probe_repair_offer_overlap_prime_interference:
    # lag is intervening material, not turn count (Deacon
    # et al. 2004 intervening-item paradigm), so effective
    # distance d_eff = d + intervening_words/20 capped at
    # d+1, multiplier 1 - 0.5**d_eff.
    def setUp(self):
        base = CumulativeProbeReceipts()
        self.hist = base.hist
        self.kw = base.kw

    def run_interference(self, uptake, prime=None, dist=1,
                         filler_words=None,
                         interference=True):
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, uptake)]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        if prime is not None:
            h[a_idx[1] - dist]["text"] = prime
            if filler_words is not None:
                h[a_idx[1] - 1]["text"] = " ".join(
                    f"filler{i}"
                    for i in range(filler_words))
        plan = context_carry_plan(
            h, **self.kw(
                soft_probe_cumulative=True,
                soft_probe_allowance=0.05,
                soft_probe_drain=True,
                soft_probe_escrow=True,
                soft_probe_escrow_content_gate=True,
                soft_probe_correction_charge=True,
                soft_probe_repair_grading=True,
                soft_probe_repair_escalation=True,
                soft_probe_repair_trajectory=True,
                soft_probe_repair_offer=True,
                soft_probe_repair_offer_overlap=True,
                soft_probe_repair_offer_overlap_rarity=True,
                soft_probe_repair_offer_overlap_priming=True,
                soft_probe_repair_offer_overlap_prime_recency=True,
                soft_probe_repair_offer_overlap_prime_interference=interference))
        return [(e["bank_probe_correction_charge"],
                 e["bank_probe_repair_offer_settlement"],
                 e["bank_probe_repair_offer_overlap"],
                 e["bank_probe_repair_offer_overlap_weighted"],
                 e["bank_probe_repair_offer_primed"],
                 e["bank_probe_repair_offer_prime_distances"],
                 e["bank_probe_repair_offer_prime_interference"])
                for e in plan
                if e["bank_probe_workload"] is not None]

    def test_distance_one_is_recency_exactly(self):
        # No intervening turn at d=1: interference 0,
        # f_w 0.143 exactly as priming/recency.
        got = self.run_interference(
            "yes the car is here now please",
            prime="the car outside", dist=1)
        self.assertEqual(
            got[2], (0.018, "partial", 0.333, 0.143,
                     ["car"], {"car": 1}, {"car": 0}))

    def test_short_filler_prices_near_recency(self):
        # d=2, one intervening word: d_eff 2.05,
        # f_w 0.202, just above recency's 0.2.
        got = self.run_interference(
            "yes the car is here now please",
            prime="the car outside", dist=2)
        self.assertEqual(
            got[2], (0.017, "partial", 0.333, 0.202,
                     ["car"], {"car": 2}, {"car": 1}))

    def test_long_filler_one_step_weaker(self):
        # d=2, 20 intervening words: d_eff capped at 3,
        # f_w 0.226 -- the d=3 price, distance still 2.
        got = self.run_interference(
            "yes the car is here now please",
            prime="the car outside", dist=2,
            filler_words=20)
        self.assertEqual(
            got[2], (0.016, "partial", 0.333, 0.226,
                     ["car"], {"car": 2}, {"car": 20}))

    def test_cap_never_crosses_next_integer(self):
        # 100 intervening words price exactly as 20:
        # interference weakens the echo discount by at
        # most one step, never past it.
        got = self.run_interference(
            "yes the car is here now please",
            prime="the car outside", dist=2,
            filler_words=100)
        self.assertEqual(
            (got[2][0], got[2][3], got[2][6]),
            (0.016, 0.226, {"car": 100}))

    def test_off_is_recency_exactly(self):
        # Same long filler, interference off: recency
        # f_w 0.2 and no interference report.
        got = self.run_interference(
            "yes the car is here now please",
            prime="the car outside", dist=2,
            filler_words=20, interference=False)
        self.assertEqual(
            got[2], (0.017, "partial", 0.333, 0.2,
                     ["car"], {"car": 2}, None))

    def test_no_prime_and_uniform_cancel(self):
        got = self.run_interference(
            "yes the car is here now please")
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333,
                     [], {}, {}))
        got = self.run_interference(
            "yes the car is here now please",
            prime="the big red car outside", dist=2)
        self.assertEqual(
            got[2], (0.014, "partial", 0.333, 0.333,
                     ["big", "car", "red"],
                     {"big": 2, "car": 2, "red": 2},
                     {"big": 1, "car": 1, "red": 1}))

    def test_interference_alone_invalid_and_dispatch(self):
        with self.assertRaises(ValueError):
            context_carry_plan(
                [],
                soft_probe_repair_offer_overlap_prime_interference=True)
        texts = [(0.15, "A returns"),
                 (0.0, "you mean the big red car?"),
                 (0.15, "yes the car is here now please")]
        h = self.hist([d for d, _ in texts])
        a_idx = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][2:]
        for i, (_, text) in zip(a_idx, texts):
            h[i]["text"] = text
        h[a_idx[1] - 2]["text"] = "the car outside"
        h[a_idx[1] - 1]["text"] = " ".join(
            f"filler{i}" for i in range(20))
        out = dispatch("senses_context_carry", {
            "history": h, "soft_flap_penalty": 0.25,
            "soft_reuse_split": True,
            "soft_probe_credit": True,
            "soft_probe_workload": True,
            "soft_probe_cumulative": True,
            "soft_probe_allowance": 0.05,
            "soft_probe_drain": True,
            "soft_probe_escrow": True,
            "soft_probe_escrow_content_gate": True,
            "soft_probe_correction_charge": True,
            "soft_probe_repair_grading": True,
            "soft_probe_repair_escalation": True,
            "soft_probe_repair_trajectory": True,
            "soft_probe_repair_offer": True,
            "soft_probe_repair_offer_overlap": True,
            "soft_probe_repair_offer_overlap_rarity": True,
            "soft_probe_repair_offer_overlap_priming": True,
            "soft_probe_repair_offer_overlap_prime_recency": True,
            "soft_probe_repair_offer_overlap_prime_interference": True})
        judged = [e for e in out["plan"]
                  if e["bank_probe_workload"] is not None]
        self.assertEqual(
            (judged[2]["bank_probe_correction_charge"],
             judged[2][
                 "bank_probe_repair_offer_overlap_weighted"],
             judged[2][
                 "bank_probe_repair_offer_prime_interference"]),
            (0.016, 0.226, {"car": 20}))



if __name__ == "__main__":
    unittest.main()

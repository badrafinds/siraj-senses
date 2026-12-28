"""Post-overlap re-anchor: a short clean turn right after
overlap has a fragile speaker label -- no restore, no bank,
reduced seed cap. A long clean turn re-anchors itself."""
import unittest

from siraj_senses import context_carry_plan, next_context, dispatch


def item(start, end, text, **kw):
    return {"start": start, "end": end, "text": text, **kw}


class ReanchorGuardTests(unittest.TestCase):
    def test_short_post_overlap_no_restore(self):
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "B and someone blended", speaker="B",
                 overlap=True, decision="accept"),
            item(4.3, 4.7, "no", speaker="A",
                 decision="accept")])
        self.assertTrue(plan[2]["post_overlap_reanchor"])
        self.assertFalse(plan[2]["carry"])
        self.assertEqual(plan[2]["reason"],
                         "post_overlap_reanchor")

    def test_long_post_overlap_restores(self):
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "B and someone blended", speaker="B",
                 overlap=True, decision="accept"),
            item(4.3, 6.3, "A returns at length, clean",
                 speaker="A", decision="accept")])
        self.assertFalse(plan[2]["post_overlap_reanchor"])
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")

    def test_late_short_turn_not_reanchoring(self):
        # Gap beyond the window: label had time to settle.
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended", speaker="B", overlap=True,
                 decision="accept"),
            item(5.0, 5.4, "no", speaker="A",
                 decision="accept")])
        self.assertFalse(plan[2]["post_overlap_reanchor"])
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")

    def test_reanchoring_turn_never_banks_nor_evicts(self):
        # Short "no" labelled A must not replace A's clean
        # banked tail; later A restore still comes from turn 0.
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended", speaker="B", overlap=True,
                 decision="accept"),
            item(4.3, 4.7, "no", speaker="A",
                 decision="accept"),
            item(5.0, 6.5, "B speaks alone", speaker="B",
                 decision="accept"),
            item(6.8, 8.5, "A returns at length", speaker="A",
                 decision="accept")])
        self.assertEqual(plan[4]["reason"],
                         "speaker_return_restore")
        self.assertEqual(plan[4]["source_index"], 0)

    def test_reanchoring_seed_cap_reduced(self):
        long_text = " ".join(f"word{i} Zephyrine" for i in range(30))
        plan = context_carry_plan([
            item(0, 2, "blended", overlap=True,
                 decision="accept"),
            item(2.3, 2.9, long_text, decision="accept"),
            item(3.2, 5, "next segment", decision="accept")],
            max_prompt_chars=100)
        self.assertTrue(plan[2]["reanchor_previous"])
        self.assertEqual(plan[2]["prompt_cap_chars"], 50)
        self.assertTrue(plan[2]["carry"])
        self.assertLessEqual(len(plan[2]["prompt"]), 50)
        self.assertTrue(plan[2]["prompt_truncated"])

    def test_window_is_callers_dial(self):
        plan = context_carry_plan([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended", speaker="B", overlap=True,
                 decision="accept"),
            item(4.3, 4.7, "no", speaker="A",
                 decision="accept")],
            reanchor_window_s=0.0)
        self.assertEqual(plan[2]["reason"],
                         "speaker_return_restore")

    def test_next_context_tool_and_validation(self):
        ctx = next_context([
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended", speaker="B", overlap=True,
                 decision="accept")],
            next_start=4.3, next_speaker="A",
            next_duration_s=0.4)
        self.assertEqual(ctx["reason"], "post_overlap_reanchor")
        out = dispatch("senses_context_carry", {"history": [
            item(0, 2, "Zephyrine owns the roadmap", speaker="A",
                 decision="accept"),
            item(2.4, 4, "blended", speaker="B", overlap=True,
                 decision="accept"),
            item(4.3, 4.7, "no", speaker="A",
                 decision="accept")]})
        self.assertEqual(out["plan"][2]["reason"],
                         "post_overlap_reanchor")
        with self.assertRaises(ValueError):
            context_carry_plan([], reanchor_prompt_ratio=0)
        with self.assertRaises(ValueError):
            context_carry_plan([], reanchor_window_s=-1)


if __name__ == "__main__":
    unittest.main()

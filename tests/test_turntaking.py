"""Semantic turn-taking: completeness cues -> adaptive silence."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import assess_turn, completeness, dispatch


class CompletenessTests(unittest.TestCase):
    def test_terminal_punctuation_completes(self):
        for text in ("Read the total please.", "What time is it?",
                     "Stop!"):
            self.assertEqual(completeness(text)["state"], "complete")

    def test_dangling_word_is_incomplete(self):
        v = completeness("I understand your point, but")
        self.assertEqual(v["state"], "incomplete")
        self.assertEqual(v["reasons"], ["dangling_word:but"])
        self.assertEqual(completeness("the total is")["state"],
                         "incomplete")

    def test_filler_and_pause_punctuation_wait(self):
        self.assertEqual(completeness("my number is um")["state"],
                         "incomplete")
        self.assertEqual(completeness("first, the invoice,")["state"],
                         "incomplete")
        self.assertEqual(completeness("and then...")["state"],
                         "incomplete")

    def test_unbalanced_quote_waits(self):
        self.assertEqual(
            completeness('she said "read the total')["state"],
            "incomplete")

    def test_closing_word_and_phrase_complete_without_punctuation(self):
        self.assertEqual(completeness("read the total please")
                         ["state"], "complete")
        self.assertEqual(completeness("thank you")["state"],
                         "complete")

    def test_object_pronoun_ending_is_not_dangling(self):
        # "send it" / "I love you": object pronouns end clauses.
        self.assertNotEqual(completeness("send it")["state"],
                            "incomplete")
        self.assertNotEqual(completeness("I love you")["state"],
                            "incomplete")

    def test_abbreviation_period_is_uncertain_not_complete(self):
        self.assertEqual(completeness("Dr.")["state"], "uncertain")

    def test_backchannel_does_not_steal_turn(self):
        v = completeness("uh-huh")
        self.assertEqual(v["kind"], "backchannel")
        self.assertEqual(v["state"], "incomplete")

    def test_non_latin_is_uncertain_never_guessed(self):
        v = completeness("مرحبا بالعالم")
        self.assertEqual(v["state"], "uncertain")
        self.assertEqual(v["reasons"], ["language_not_covered"])

    def test_empty_is_uncertain(self):
        self.assertEqual(completeness("")["kind"], "empty")
        self.assertEqual(completeness(None)["state"], "uncertain")


class AssessTurnTests(unittest.TestCase):
    def test_complete_commits_fast_incomplete_waits_long(self):
        done = assess_turn("Read the total please.", silence_ms=300)
        self.assertEqual(done["decision"], "commit")
        self.assertEqual(done["required_silence_ms"], 250)
        thinking = assess_turn("I understand your point, but",
                               silence_ms=900)
        self.assertEqual(thinking["decision"], "wait")
        self.assertEqual(thinking["required_silence_ms"], 1600)
        self.assertEqual(thinking["wait_more_ms"], 700)

    def test_incomplete_eventually_commits(self):
        # A speaker who never finishes still yields the turn.
        self.assertEqual(assess_turn("the total is", 1700)
                         ["decision"], "commit")

    def test_uncertain_takes_classic_middle(self):
        v = assess_turn("send the invoice today", silence_ms=500)
        self.assertEqual(v["required_silence_ms"], 800)
        self.assertEqual(v["decision"], "wait")

    def test_eagerness_scales_ladder(self):
        high = assess_turn("Done.", 200, eagerness="high")
        self.assertEqual(high["required_silence_ms"], 150)
        self.assertEqual(high["decision"], "commit")
        low = assess_turn("Done.", 300, eagerness="low")
        self.assertEqual(low["required_silence_ms"], 400)
        self.assertEqual(low["decision"], "wait")

    def test_bad_inputs_raise(self):
        with self.assertRaises(ValueError):
            assess_turn("hi", 0, eagerness="eager")
        with self.assertRaises(ValueError):
            assess_turn("hi", -5)

    def test_tool_dispatch_and_bad_eagerness_is_error_data(self):
        out = dispatch("senses_turn_check",
                       {"text": "Read the total please.",
                        "silence_ms": 300})
        self.assertEqual(out["decision"], "commit")
        bad = dispatch("senses_turn_check",
                       {"text": "hi", "eagerness": "eager"})
        self.assertEqual(bad["error"], "bad_eagerness")


if __name__ == "__main__":
    unittest.main()

"""Prompt digit-masking: names carry, values do not.

A carried ASR prompt is transcript-shaped conditioning -- the
decoder writes the spelling it was given even when the speaker
said something else, so a wrong digit in the prompt primes the
same wrong digit in the next window. context_carry_plan now
masks standalone numbers/amounts/identifiers and spelled
digit-word readback runs out of carried prompts (Q3-style
vocabulary stays, continued utterances are exempt: same
sentence). The next decode must hear values for itself.
Zero dependencies:  python3 examples/55_prompt_digit_masking.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan, prompt_digit_census

print(prompt_digit_census(
    "Zephyrine paid 1,250.50, code four seven two nine"))
history = [
    {"start": 0, "end": 2, "decision": "accept",
     "text": "Zephyrine sent 9000 to account 12345678"},
    {"start": 2.4, "end": 4, "decision": "accept",
     "text": "and then what happened"},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r} "
          f"masked={entry['prompt_digits_masked']} "
          f"{entry['prompt_digit_classes']}")

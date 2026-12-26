"""Arithmetic reconciliation: the invoice checks itself.

A misread digit makes fluent, plausible JSON that confidence scores
cannot catch. But an invoice carries a checksum of itself -- lines
sum to subtotal, subtotal - discount + tax = total -- and the size
of a failing residual names the likely fault. Passing is printed
redundancy, not a second witness. Zero dependencies:
    python3 examples/08_reconcile.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import reconcile_invoice

invoice = dict(
    lines=[{"quantity": 2, "unit_price": "10.00", "amount": "20.00"},
           {"quantity": 1, "unit_price": "5.50", "amount": "5.50"}],
    subtotal="25.50", tax="2.55", tax_rate_percent=10, total="28.05")

for label, inv in [("as printed", invoice),
                   ("total misread 28.05 -> 25.50 (subtotal taken)",
                    dict(invoice, total="25.50")),
                   ("a line dropped in extraction",
                    dict(invoice, lines=invoice["lines"][:1]))]:
    out = reconcile_invoice(**inv)
    print(f"{label}: {out['verdict']} "
          f"({out['checks_run'] - out['checks_failed']}/"
          f"{out['checks_run']} checks pass) -> {out['action']}")
    for check in out["checks"]:
        if not check["ok"]:
            print(f"  {check['check']}: residual "
                  f"{check['residual_cents']} cents, likely cause: "
                  f"{check.get('likely_cause', 'unknown')}; "
                  f"verify {out['fields_to_verify']}")
print("\n" + reconcile_invoice(**invoice)["evidence"])

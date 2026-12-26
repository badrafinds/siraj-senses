"""Arithmetic reconciliation: the document checks itself.

An invoice is almost unique among extraction targets: it carries a
checksum of itself. Line items sum to a subtotal, tax is a stated
percentage of a stated base, subtotal - discount + tax + shipping is
the total, total - payments is the amount due. If the numbers a sense
read do not reconcile, something was misread (or a line dropped, or a
convention differs) -- known deterministically, before any human
looks, with no confidence score and no labelled test set. A misread
digit produces fluent, plausible JSON; arithmetic catches what
confidence cannot.

Siraj's combination, on top of the standard four equations:

- **Residual diagnosis, not just pass/fail.** The size of the gap
  names the likely fault: a residual equal to a line amount suggests
  a dropped/duplicated line; residual == tax suggests the subtotal
  was taken as the total; residual == discount suggests the discount
  was never (or twice) applied; a residual near
  ``rate/(1+rate)`` of the subtotal is the signature of tax-inclusive
  lines read against a tax-exclusive total. A hint for verification,
  never a silent correction.
- **Every touched field is penalised.** When an equation fails, the
  wrong field is unknown, so all fields in that equation are listed
  in ``fields_to_verify`` -- trusting the total because it "looks
  confident" is exactly the failure this exists to prevent.
- **Passing is capped evidence.** Printed redundancy is not an
  independent sense: a document whose numbers reconcile has checked
  itself, not been corroborated. ``evidence`` says so explicitly, so
  routing never treats arithmetic as a second witness.
- **Ambiguity is refused, not guessed.** Money is integer cents via
  Decimal; ``1,234.56`` and ``1.234,56`` both parse, bare ``1,234``
  (1234 or 1.234?) raises instead of guessing a separator, and more
  than two decimal places raises instead of silently rounding.
  Parenthesised amounts are negatives (credit notes).
"""
from decimal import Decimal, InvalidOperation

_MONEY_FIELDS = ("subtotal", "discount", "tax", "shipping",
                 "other_charges", "total", "payments", "amount_due")


def to_cents(value):
    """Parse a money value to integer cents, refusing ambiguity."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"not a money value: {value!r}")
    if isinstance(value, int):
        return value * 100
    s = str(value).strip().replace(" ", "").replace("\u00a0", "")
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative, s = True, s[1:-1]
    if s.startswith(("+", "-")):
        negative = negative or s[0] == "-"
        s = s[1:]
    if not s or any(c not in "0123456789.," for c in s):
        raise ValueError(f"not a money value: {value!r}")
    if "." in s and "," in s:
        decimal_sep = "." if s.rfind(".") > s.rfind(",") else ","
        s = s.replace("," if decimal_sep == "." else ".", "")
        s = s.replace(decimal_sep, ".")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        if len(tail) == 3 and "," not in head:
            raise ValueError(
                f"ambiguous separator in {value!r}: thousands or "
                "decimal? refusing to guess")
        s = s.replace(",", ".") if len(tail) <= 2 else s.replace(",", "")
    try:
        amount = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"not a money value: {value!r}") from None
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(
            f"{value!r} has more than two decimal places; "
            "refusing to round silently")
    return -int(cents) if negative else int(cents)


def _qty(value):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"not a quantity: {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"not a quantity: {value!r}") from None


def _check(name, expected, printed, tolerance, fields, diagnosis=None):
    residual = printed - expected
    ok = abs(residual) <= tolerance
    out = {"check": name, "expected_cents": expected,
           "printed_cents": printed, "residual_cents": residual,
           "tolerance_cents": tolerance, "ok": ok, "fields": fields}
    if not ok and diagnosis:
        out["likely_cause"] = diagnosis
    return out


def reconcile_invoice(lines=None, tax_rate_percent=None, **money):
    """Reconcile extracted invoice numbers against each other.

    ``lines``: [{quantity, unit_price, amount}] as printed (any field
    may be missing). Money fields (subtotal, discount, tax, shipping,
    other_charges, total, payments, amount_due) as strings/ints as
    printed. Missing fields skip their equations and are listed --
    never filled in. Returns checks, verdict
    (reconciled/failed/incomplete), fields_to_verify and action.
    """
    unknown = set(money) - set(_MONEY_FIELDS)
    if unknown:
        raise ValueError(f"unknown money field(s): {sorted(unknown)}")
    cents = {k: (to_cents(v) if v is not None else None)
             for k, v in money.items()}
    for k in _MONEY_FIELDS:
        cents.setdefault(k, None)
    lines = list(lines or [])
    parsed = []
    for i, line in enumerate(lines):
        if not isinstance(line, dict):
            raise ValueError(f"line {i} is not an object: {line!r}")
        parsed.append({
            "quantity": (_qty(line["quantity"])
                         if line.get("quantity") is not None else None),
            "unit_price": (to_cents(line["unit_price"])
                           if line.get("unit_price") is not None else None),
            "amount": (to_cents(line["amount"])
                       if line.get("amount") is not None else None)})
    rate = None
    if tax_rate_percent is not None:
        rate = _qty(tax_rate_percent)
        if rate < 0 or rate > 100:
            raise ValueError(f"implausible tax rate: {tax_rate_percent!r}")

    checks = []
    # 1. quantity x unit_price == amount, per line (1 cent rounding).
    for i, line in enumerate(parsed):
        if None in line.values():
            continue
        expected = int((line["quantity"] * line["unit_price"])
                       .to_integral_value(rounding="ROUND_HALF_UP"))
        checks.append(_check(f"line_{i}_qty_x_price", expected,
                             line["amount"], 1,
                             [f"lines[{i}].quantity",
                              f"lines[{i}].unit_price",
                              f"lines[{i}].amount"]))
    amounts = [l["amount"] for l in parsed if l["amount"] is not None]
    # 2. lines sum to subtotal (rounding bounded by line count).
    if amounts and len(amounts) == len(parsed) \
            and cents["subtotal"] is not None:
        residual = cents["subtotal"] - sum(amounts)
        cause = None
        if residual and abs(residual) in amounts:
            cause = ("possible_missing_line" if residual > 0
                     else "possible_duplicated_line")
        elif cents["tax"] and residual == cents["tax"]:
            cause = "tax_included_in_subtotal_suspect"
        elif rate and residual < 0 and sum(amounts) and abs(
                Decimal(-residual) / sum(amounts)
                - rate / (100 + rate)) < Decimal("0.005"):
            cause = "tax_inclusive_lines_suspect"
        checks.append(_check("lines_sum_to_subtotal", sum(amounts),
                             cents["subtotal"], max(1, len(amounts)),
                             ["lines", "subtotal"], cause))
    # 3. subtotal - discount + tax + shipping + other == total.
    if cents["subtotal"] is not None and cents["total"] is not None:
        expected = (cents["subtotal"] - (cents["discount"] or 0)
                    + (cents["tax"] or 0) + (cents["shipping"] or 0)
                    + (cents["other_charges"] or 0))
        residual = cents["total"] - expected
        cause = None
        if cents["tax"] and residual == -cents["tax"]:
            cause = "subtotal_taken_as_total_suspect"
        elif cents["discount"] and residual == cents["discount"]:
            cause = "discount_not_applied_suspect"
        elif cents["discount"] and residual == -cents["discount"]:
            cause = "discount_applied_twice_suspect"
        elif cents["shipping"] and residual == -cents["shipping"]:
            cause = "shipping_missing_from_total_suspect"
        fields = [k for k in ("subtotal", "discount", "tax", "shipping",
                              "other_charges", "total")
                  if cents[k] is not None]
        checks.append(_check("subtotal_to_total", expected,
                             cents["total"], 1, fields, cause))
    # 4. tax == rate% of (subtotal - discount).
    if rate is not None and cents["tax"] is not None \
            and cents["subtotal"] is not None:
        base = cents["subtotal"] - (cents["discount"] or 0)
        expected = int((Decimal(base) * rate / 100)
                       .to_integral_value(rounding="ROUND_HALF_UP"))
        cause = None
        if cents["discount"]:
            prediscount = int((Decimal(cents["subtotal"]) * rate / 100)
                              .to_integral_value(rounding="ROUND_HALF_UP"))
            if cents["tax"] == prediscount and prediscount != expected:
                cause = "tax_on_prediscount_base_suspect"
        checks.append(_check("tax_rate", expected, cents["tax"],
                             max(1, len(amounts)),
                             ["subtotal", "discount", "tax"], cause))
    # 5. total - payments == amount due.
    if cents["total"] is not None and cents["amount_due"] is not None:
        checks.append(_check(
            "total_to_amount_due",
            cents["total"] - (cents["payments"] or 0),
            cents["amount_due"], 1,
            [k for k in ("total", "payments", "amount_due")
             if cents[k] is not None]))

    failed = [c for c in checks if not c["ok"]]
    missing = [k for k in _MONEY_FIELDS if cents[k] is None]
    verdict = ("failed" if failed else
               "reconciled" if checks else "incomplete")
    return {
        "verdict": verdict,
        "checks": checks,
        "checks_run": len(checks),
        "checks_failed": len(failed),
        "fields_to_verify": sorted({f for c in failed
                                    for f in c["fields"]}),
        "missing_fields": missing,
        "action": ("verify_before_acting" if failed else
                   "arithmetic_consistent_only"),
        "evidence": ("printed redundancy, not independent corroboration: "
                     "reconciling numbers checked themselves, they were "
                     "not confirmed by a second sense"),
    }

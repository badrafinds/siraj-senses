"""Journal-driven source credibility: senses earn (or lose) trust.

Fusion so far judges every session cold: an OCR engine that has
misread the last forty invoice totals gets the same vote as one that
has never disagreed with anyone. The journal already remembers every
session, so credibility can be *learned from replay*: corroboration
claims are agreement evidence for their sources, conflict claims are
disagreement evidence, and explicit verified/refuted outcomes (a human
or agent checked) are ground truth.

Invented combination, discount-only Beta credibility:

- Beta prior (2, 2): one success is a mean of 0.6, not 1.0; one
  failure barely moves anything. Cold start is shrinkage, not trust
  and not suspicion -- a new source's discount is exactly 1.0.
- **Discount-only.** History can take trust away, never manufacture
  it: a source with a perfect record keeps discount 1.0 (its raw
  confidence stands), it never gets boosted above what it claimed.
  Agreement history is not calibration, so boosting would be faking.
  A repeat offender's effective confidence is scaled toward a 0.4
  floor -- muted, never silenced, so it can recover.
- **Independence guard.** Agreement only counts when at least two
  distinct sources *and* two modalities support the claim. The same
  source agreeing with itself (or a correlated bloc sharing one
  source label) earns nothing -- the truth-discovery trap where an
  agreeing-but-wrong bloc ranks itself most reliable.
- **Per-session cap.** One session can credit or debit a source at
  most 1.0, however many claims it contains, so one busy (or farmed)
  session cannot manufacture a reputation.
- **Decay.** Evidence weighs 0.5 ** (age_days / half_life_days), so
  last quarter's behaviour fades and a fixed/swapped model re-earns
  standing instead of carrying a life sentence.
- **Asymmetric outcomes.** A refuted outcome debits twice a verified
  one credits: being caught wrong costs more than being right pays,
  the same cost asymmetry trust routing already uses for stakes.

A conflict debits every source in it, because fusion does not know
which side was wrong; the innocent side's agreement history offsets
the debit over time, the guilty side's does not. Scores are a
routing heuristic, not calibrated probabilities.

``unique_proof=True`` (no reputation without unique proof): the
default pays every agreeing source the full claim score, so two
strong senses each bank ~1.0 for a claim either alone nearly proves
-- reputation farmed from the shared pool, the echo-corroboration
form of a Sybil/collusion ring (EigenTrust-style propagation has
the same hole: mutual endorsement manufactures standing). With the
dial on, agreement credit is only the source's leave-one-sense-out
unique_credit (shared pool earns nothing; sources sharing one
modality split that modality's unique credit, total conserved),
while a conflict debits by Shapley share of severity -- blame is
split fairly, praise is paid only for unique proof, so riding
along cannot farm trust but being contradicted still costs in
proportion to how much of the claim was yours. Explicit verified
outcomes are ground truth and pay in full either way.

``whitewash_guard=True`` (identity-reset guard): a discounted
source can shed its record by reappearing under a new label --
cold start is neutral 1.0, so relabelling launders a bad record
(the whitewashing attack; ENISA reputation-systems analysis).
With the dial on, each source is fingerprinted from the journal
(modalities, mean confidence, claim labels, conflict partners).
A candidate label that starts after a discounted predecessor
(>=3 sessions) was last seen, within 30 days, with >=2 sessions
of its own, no verified outcome, and a fingerprint matching on
modality plus at least one more axis (mean confidence within
0.05, label-set Jaccard >= 0.5, or a shared conflict partner)
inherits half the predecessor's penalty:
``1 - 0.5 * (1 - predecessor_discount)``, capped by its own
discount. The inheritance is reported
(``inherited_discount_from`` + ``fingerprint_axes``), never
silent. A genuinely swapped-in better model (different
confidence/label pattern), a label that ran concurrently with
the predecessor, or one with verified ground truth starts clean.

``inheritance_forgiveness=True`` (probation paid in proof, needs
``whitewash_guard``): a static inherited penalty punishes a
genuinely fixed relabel until a verified outcome exempts it
outright -- probation systems instead let the newcomer earn its
way out under extra scrutiny (slow to gain, fast to lose). With
the dial on, the candidate's own leave-one-sense-out unique
credit is banked per session (capped, decayed, tracked whether
or not ``unique_proof`` pays agreements that way) and forgives
the inherited penalty linearly: 1.0 banked unique credit clears
it, half clears half. Echo agreement forgives almost nothing --
beside a near-certain partner the candidate uniquely proves
~0, however often they agree -- so the fee is paid in proof,
not time or volume. Forgiveness is reported
(``unique_proof_banked`` + ``inheritance_forgiven``), a fully
forgiven candidate keeps its own discount with standing
``inheritance_forgiven``, and forgiveness never raises a
discount above the candidate's own record.

``partner_diversity=True`` (needs ``inheritance_forgiveness``):
banked unique credit can be farmed by one friendly weak partner --
a 0.5-confidence accomplice makes the candidate's unique credit
large every session, so a relabel + sockpuppet pair manufactures
forgiveness (agreement among correlated reviewers is the silent
false-positive of multi-judge ratification; counterparty-diversity
weighting is the standard mitigation). With the dial on, each
session's banked credit is split across its corroborating partner
sources and weighted by partner history in chronological order:
first session with a partner pays full, repeats with the same
partner decay geometrically (x0.5 each), a new partner restores
the full rate, and no single partner can contribute more than
half the forgiveness (0.5 banked). Genuine probation across varied
partners is unaffected; single-accomplice farming stalls at half,
however many sessions it runs. Partner identity is the
corroborating source label, not the modality. Reported as
``partner_diversity_banked`` + ``forgiveness_partners`` beside the
raw ``unique_proof_banked``, so the discount is auditable.

``partner_standing=True`` (needs ``partner_diversity``): novelty
is not independence -- rotating fresh sockpuppet partners defeats
the diversity cap, because each new label pays the full
first-session rate (cheap identities are the Sybil hole: Douceur
2002; graph reputation answers it by weighting endorsements by
the endorser's own standing, EigenTrust-style). With the dial
on, each partner slice is also multiplied by the partner's
standing weight ``(independent + 1) / (independent + 3)``, where
``independent`` is the partner's journal sessions *before* that
session that did not include the candidate -- standing earned
beside the candidate, or after the fact, launders nothing. A
brand-new partner corroborates at 1/3 rate (floored, never
zero: a genuinely new partner in a young journal still makes
progress), an established one approaches full rate, and repeat
decay plus the per-partner cap stay. Reported as
``partner_standing_banked`` + ``partner_standing_weights``
(last weight per partner) beside the diversity bank.

``seeded_standing=True`` (needs ``partner_standing``): presence
is not substance -- a sockpuppet can be pre-seeded with solo
appearances and arrive "established" at zero risk (cheap talk;
costly signalling, Zahavi 1975 / Spence 1973, says a signal
only separates types when faking it costs more than earning
it). With the dial on, each independent prior session is
weighted by what it cost the partner: corroboration beside a
distinct modality 1.0, a contradicted session 0.5 (survived
scrutiny is evidence), solo or otherwise untested presence
0.25. The standing formula is unchanged on the weighted count,
so seeding the same weight costs 4x the sessions, while the
1/3 floor keeps a genuinely new partner in a young journal
progressing. A session both corroborated and contradicted
counts 0.5: scrutiny discounts that session, it does not
erase it. Reported as ``seeded_standing_banked`` +
``seeded_standing_weights`` beside the standing bank.

``witness_diversity=True`` (needs ``seeded_standing``): one
witness repeated is not many witnesses -- a sockpuppet pair
corroborating each other 20 times manufactures full substance
for both, because corroborated substance paid 1.0 whoever the
witness was. Dependent witnesses inflate confidence above its
warranted value (Bovens & Hartmann 2003; Kish's design effect
in cluster sampling: correlated observations carry less
information than their count). With the dial on, a corroborated
session's substance is split across its distinct-modality
witnesses and each witness slice decays by that witness's
repeat count (first corroboration beside a witness x1, second
x0.5, then floored at the solo rate x0.25, so a genuine
two-sense rig with the same witness every session still
progresses, never below presence). Contradicted (0.5) and
solo/untested (0.25) substance are unchanged, and substance
earned beside the candidate is excluded as-of the session,
exactly as seeded standing. Reported as
``witness_diversity_banked`` + ``witness_diversity_weights``
beside the seeded bank.

``correlation_ceiling=True`` (needs ``witness_diversity``):
distinct labels can still be one witness wearing many hats --
a bloc of witnesses that always shows up together, agreeing,
is correlated however many labels it splits into, and Kish's
design effect caps its effective size at ``1/rho`` no matter
how many labels are recruited. With the dial on, each
source's witness-pair correlation is estimated from the
journal itself: for every pair of its corroborating
witnesses, the Jaccard overlap of the corroborated sessions
they witnessed (always together = 1, never together = 0),
shrunk toward 0 by ``union / (union + 2)`` so a young
journal prices as today. Corroborated substance is then
scaled by ``n_eff / n`` with ``n_eff = n / (1 + (n-1)rho)``
over the distinct-witness count ``n``, floored at the solo
rate per corroborated session so a genuine rig still
progresses; contradicted and solo substance pass through.
Rho comes only from witnessed co-presence, never from
labels or modality alone (two OCR engines can be genuinely
independent). Reported as ``correlation_ceiling_banked`` +
``correlation_ceiling_weights`` + ``correlation_ceiling_rho``
+ ``correlation_ceiling_n_eff`` beside the witness bank, so
the ceiling is auditable, never silent.

``dissent_proven_independence=True`` (needs
``correlation_ceiling``): rho above reads only agreement
co-presence, but a witness pair that has publicly disagreed
has proven it can err differently -- in Kuncheva &
Whitaker's (2003) diversity taxonomy the disagreement and
double-fault measures, not mere separate attendance, are the
evidence members complement each other (Yule's Q is near
zero for independent errors, +1 for a bloc). With the dial
on, each witness pair's rho is discounted by
``agree / (agree + dissent)``, where agree is their shared
corroborated-witness sessions and dissent their journaled
conflict co-occurrences (both sources in one conflict).
A bloc that sometimes splits earns back effective
witnesses; a bloc that never splits keeps the ceiling
exactly. Discount-only (rho_adj never exceeds rho), and
staged dissent is not free: both sides take real conflict
debit and contradicted substance for every staged split.
Reported as ``dissent_proven_banked`` +
``dissent_proven_weights`` + ``dissent_proven_rho`` +
``dissent_proven_n_eff`` + ``dissent_proven_dissent``
(total journaled dissent across the partner's witness
pairs) beside the ceiling bank, so the relief is auditable.

``double_fault_clawback=True`` (needs
``dissent_proven_independence``): dissent relief counts
splits, but Kuncheva & Whitaker's double-fault measure is
the dark twin -- a pair that splits theatrically yet fails
together when it matters has proven shared failure, not
independence. Knight & Leveson (1986) showed 27
independently developed versions failing together far
more often than independence predicts: coincident failure
is the evidence that counts. With the dial on, relief is
held in escrow against shared failure: each journaled
double fault -- both witnesses refuted by verified
outcomes at the same timestamp, one verified event --
claws back one dissent credit before the discount
(``dissent_eff = max(0, dissent - double_faults)``), so
relief survives only for pairs whose splits predict
separate errors. Faults count as-of the pricing session,
never retroactively; unverified disagreement is never a
fault (that IS the dissent), and refutations at different
timestamps prove nothing about each other. Clawback can
only restore rho toward the ceiling, never above it.
Reported as ``double_fault_banked`` +
``double_fault_weights`` + ``double_fault_rho`` +
``double_fault_n_eff`` + ``double_fault_faults`` beside
the dissent bank, so the escrow stays auditable.

``expected_coincidence_baseline=True`` (needs
``double_fault_clawback``): clawback charges every double
fault, but coincidence is expected under independence at
the pair's own refutation base rates -- Eckhardt & Lee
(1985) modelled coincident errors arising from variation
in input difficulty, so some shared failure is arithmetic,
not correlation. Only excess coincidence proves the pair
fails together more than its base rates predict. Over
verified outcome events both witnesses were exposed to
(same timestamp, either verdict), expected =
refuted_a * refuted_b / exposed, shrunk toward 0 on thin
exposure by exposed/(exposed+2); the clawback charges
max(0, faults - expected) credits (fractional dissent
allowed). A flaky-but-independent pair is not taxed for
arithmetic; a reliable pair failing together is taxed
nearly in full. Never more relief than dissent-proven,
never less than clawback. Reported as
``expected_coincidence_banked`` + ``_weights`` + ``_rho``
+ ``_n_eff`` + ``_expected`` beside the clawback bank.

``difficulty_stratified_baseline=True`` (needs
``expected_coincidence_baseline``): the pooled baseline mixes
easy and hard shared events, and pooled rates are weighted
averages over case mix (Simpson's paradox: an association
inside subgroups can weaken or reverse once pooled). A pair
refuted often on hard events carries an inflated pooled base
rate that then forgives double faults on easy events, where
nobody else failed. Stratify shared events by difficulty --
the fraction of OTHER exposed sources refuted at that
timestamp (leave-pair-out, so a pair cannot label its own
fault hard; easy < 1/3, hard >= 1/3) -- and sum per-band
expected coincidence, each band shrunk exposed/(exposed+2).
A band with < 2 exposed events, and events with no other
exposed source (difficulty unknown), contribute the pooled
per-event rate instead of a band estimate. Only faults above
the stratified expected claw back. Never more relief than
dissent-proven, never less than clawback. Reported as
``difficulty_stratified_banked`` + ``_weights`` + ``_rho`` +
``_n_eff`` + ``_expected`` + ``_bands`` (easy/hard/unknown
expected, summing to the total) beside the baseline bank.

``soft_band_membership=True`` (needs
``difficulty_stratified_baseline``): the 1/3 difficulty edge
is a cliff -- one bystander verdict flips an event easy/hard
and reprices the pair discontinuously, though d=0.32 is far
more like d=0.34 than like d=0. Crisp bins are discontinuous
estimators; fuzzy membership (Zadeh 1965) replaces the binary
partition with degrees summing to 1. Easy membership falls
linearly from 1 at d <= 1/6 to 0 at d >= 1/2 (50/50 at the
old 1/3 edge); band exposed/refuted counts accumulate
fractionally and per-band expected/shrink use effective
(fractional) exposed, thin fractional bands (< 2) at the
pooled per-event rate, unknown difficulty unchanged. Far
from the edge this is the stratified baseline exactly; near
it, repricing is continuous in bystander verdicts. Reported
as ``soft_band_banked`` + ``_weights`` + ``_rho`` + ``_n_eff``
+ ``_expected`` + ``_bands`` + ``_entropy`` (mean normalized
membership entropy over known-difficulty events, 0 crisp to
1 maximally borderline) beside the stratified bank.

``split_dilution_correction=True`` (needs
``soft_band_membership``): splitting one event across both
bands dilutes each band's product term, so soft expected can
dip below BOTH crisp endpoints at the borderline (0.375 <
easy 0.4 < hard 0.6667) -- an interpolation that leaves the
interval it interpolates. The same evidence in two bands is
perfectly correlated, not independent (partial-membership
models make the same point: fractional membership is not
two fractional observations). Add a co-membership covariance
term: correction = sum over known-difficulty events of
w(1-w) x pooled per-event rate (max at w=0.5, zero far from
the edge and for unknown difficulty), capped so corrected
expected never exceeds the stratified expected -- never more
relief than stratified, never less than soft. Borderline:
+4 x 0.25 x 0.05 = +0.05, expected 0.425, between the
endpoints again, and repricing across the edge is monotone.
Reported as ``split_dilution_banked`` + ``_weights`` +
``_rho`` + ``_n_eff`` + ``_expected`` + ``_correction`` +
``_entropy`` beside the soft bank.

``kish_deflated_band_shrink=True`` (needs
``split_dilution_correction``): soft bands shrink on
fractional exposed (sum of shares), but a band built from
eight half-events is weaker evidence than one built from
four whole events at the same exposed 4. Kish's effective
sample size prices unequal weights, yet here the halves are
perfectly co-members of the other band, so deflate by the
co-membership mass instead: per band n_eff = exposed -
sum share(1-share) (eight halves -> 2, four wholes -> 4,
crisp bands untouched). n_eff drives both the thin-band
(< 2) pooled fallback and the shrink n_eff/(n_eff+2), so a
borderline-built band shrinks harder or falls back to
pooled pricing entirely. The dilution correction still
applies on top, capped at stratified, and the result is
floored at the split-dilution expected -- never less relief
than split-dilution, never more than stratified. Reported
as ``kish_banked`` + ``_weights`` + ``_rho`` + ``_n_eff`` +
``_expected`` + ``_bands`` + ``_band_n_eff`` + ``_entropy``
beside the split bank.

``band_overlap_blend=True`` (needs
``kish_deflated_band_shrink``): when most known-difficulty
events sit near the edge, the easy/hard bands are near-copies
of each other and the stratification itself carries little
information, yet kish still prices per-band rates as if the
bands were distinct. The overlap between two distributions
is sum of pointwise minima (0 disjoint, 1 identical; the
Bhattacharyya coefficient is its geometric-mean cousin).
Here o = 2 x mean(min(w, 1-w)) over known-difficulty events
(0 crisp, 1 all-borderline, unknown excluded), and expected
blends toward the pooled expectation:
raw = (1-o) x kish + o x pooled, floored at split expected
and capped at stratified (cap never below the floor, so the
split guarantee survives when soft already sits above
stratified). At o=1 the bands earn nothing over pooled;
crisp bands are untouched. Reported as ``overlap_banked`` +
``_weights`` + ``_rho`` + ``_n_eff`` + ``_expected`` +
``_coefficient`` + ``_raw_expected`` + ``_pooled_expected``
+ ``_entropy`` beside the kish bank.

``separation_weighted_overlap=True`` (needs
``band_overlap_blend``): overlap prices how much the bands
share membership, not whether their rates differ -- crisp
bands with identical fault rates earn full stratification
(theatre), overlapping bands with wildly different rates
get blended to pooled anyway. Separation
sep = |r_easy - r_hard| / (r_easy + r_hard) on kish
per-event band rates (0 identical or one band absent, 1
one band clean; Cohen's h warns raw rate gaps mislead
near 0/1, so sep is a relative, scale-free gap, not an
absolute one). Blend weight w = 1 - (1-o) x sep replaces
o: crisp+separated w=0 untouched, all-borderline w=1
pooled regardless, crisp+identical w=1 pooled (guards
still floor at split, cap at stratified). No
known-difficulty events: w=0, untouched. Reported as
``overlap_separation`` + ``overlap_blend_weight`` beside
the coefficient; off is overlap exactly.

``evidence_weighted_separation=True`` (needs
``separation_weighted_overlap``): sep from thin bands is
noisy -- two events can fake sep=1 (one band clean by
luck) and fully protect kish from the pooled blend.
Empirical-Bayes shrinkage says small samples shrink
more toward the pooled mean; here the separation itself
shrinks: sep_eff = sep x n_h/(n_h+2), n_h the harmonic
mean of the kish band n_eff values (harmonic, so the
thinner band dominates -- separation evidence is only
as strong as its weaker band; same +2 shrink shape as
everywhere else). Thick separated bands keep sep ~1;
thin separated bands blend partway to pooled instead of
earning full protection on luck. Identical bands sep 0
unchanged; no known events untouched. Reported as
``overlap_separation_effective`` +
``overlap_separation_n_h`` beside sep; off is
separation exactly.

``rate_variance_priced_separation=True`` (needs
``evidence_weighted_separation``): sep_eff prices how
many events back the bands, not how much fault mass
they carry -- sep=1 from rates 0.01 vs 0 (almost no
faults anywhere) shrinks exactly like 0.5 vs 0 today.
Fisher information for a Bernoulli rate is 1/(p(1-p)):
absolute precision is high near 0, but relative error
sqrt((1-p)/(np)) explodes there, so a relative gap
built on near-zero rates is weak evidence however many
events saw almost nothing. Price it: rate mass
m = r_easy + r_hard, n_info = n_h x m/(m+0.1), and
sep_eff = sep x n_info/(n_info+2) when on. Current
fixtures (mass ~0.1-0.4) move partway; near-zero-mass
sep=1 collapses toward pooled. Identical bands sep 0
unchanged; no known events untouched. Reported as
``overlap_separation_n_info`` beside n_h (effective sep
already reflects it); off is evidence exactly.

``pooled_relative_mass_threshold=True`` (needs
``rate_variance_priced_separation``): the 0.1 mass
threshold is absolute, so a genuinely low-fault journal
(pooled rate ~0.01 everywhere) prices every separation
weak forever, even when band mass is normal for that
journal. Adaptive empirical-Bayes thresholding says a
threshold should adapt to the sparsity it judges, so
price mass against the pair's own pooled rate:
t = min(0.1, max(0.02, pooled_rate)), n_info = n_h x
m/(m+t). The cap keeps normal/high-fault journals at
the calibrated 0.1 exactly (never stricter than
absolute); the 0.02 floor stops a near-zero pooled
rate from making any speck of mass look full. Mass
far below the journal's own pooled rate still
collapses. Identical bands sep 0 unchanged; no known
events untouched. Reported as
``overlap_separation_mass_threshold`` beside n_info;
off is rate-variance exactly.

``shrunk_pooled_threshold=True`` (needs
``pooled_relative_mass_threshold``): pooled_rate from
few exposed events is itself noisy -- a lucky-quiet thin
journal earns full low-fault relief on an estimate one
more fault could double. Beta-binomial shrinkage treats
prior strength as pseudo-trials: shrink pooled toward
the 0.1 calibration prior by exposure,
pooled_shrunk = (exposed x pooled_rate + 2 x 0.1) /
(exposed + 2), then t = min(0.1, max(0.02,
pooled_shrunk)). Thick low-fault journals keep relief;
thin ones earn it gradually as exposure accumulates.
Identical bands sep 0 unchanged; no known events
untouched. Reported as
``overlap_separation_pooled_shrunk`` beside the
threshold; off is pooled-relative exactly.

``known_exposure_shrink_weight=True`` (needs
``shrunk_pooled_threshold``): exposed counts
unknown-difficulty events too, which say nothing
about band separation, so a pair thick in unknown
but thin in known earns shrink relief it never
earned. Weight the shrink by known-difficulty
exposure only (ov_n, the count behind the bands):
pooled_shrunk = (ov_n x pooled_rate + 2 x 0.1) /
(ov_n + 2). Unknown padding cannot buy relief;
all-known journals are shrunk-pooled exactly;
no known events -> shrunk is the 0.1 prior exactly.
Reported as ``overlap_separation_known_exposure``
(ov_n) beside the shrunk value; off is
shrunk-pooled exactly.

``known_only_pooled_rate=True`` (needs
``known_exposure_shrink_weight``): padding still
moves pooled_rate itself -- unknown clean events
dilute it, so known-weighted shrunk still falls on
padding alone. Price the shrink from a pooled rate
computed over known-difficulty events only:
expected_known = k_a x k_b / k_exp shrunk by
k_exp/(k_exp+2) (same expected-coincidence shrink),
pooled_known = expected_known / k_exp, unknown
events in neither numerator nor denominator.
All-known journals are known-exposure exactly;
no known events -> pooled_known is the 0.1 prior.
Reported as ``overlap_separation_pooled_known``
beside the shrunk value; off is known-exposure
exactly. Complete-case exclusion is not neutral
when missingness is informative, so the known
share stays visible beside it (known_exposure).

``missingness_share_priced_prior=True`` (needs
``known_only_pooled_rate``): pooled_known is a
complete-case estimate -- if the unknown events are
exactly where the pair faults unobserved (no
bystanders to label difficulty), exclusion biases
it low and padding is free. Pattern-mixture pricing
gives the missing pattern its own assumed value
instead of excluding it: unknown share
s = unknown / exposed, priced_pooled =
(1 - s) x pooled_known + s x 0.1 prior, so a mostly
unknown journal earns relief only toward the prior
and padding now costs instead of merely not paying.
All-known s = 0 is known-only exactly; no known
events s = 1 -> priced is the prior. Reported as
``overlap_separation_unknown_share`` and
``overlap_separation_priced_pooled`` beside
pooled_known; off is known-only exactly.

``unknown_pattern_fault_delta=True`` (needs
``missingness_share_priced_prior``): the priced
prior assumes the unknown pattern faults at the
flat 0.1, but unknown events' verdicts ARE
observed -- only the difficulty label is missing
(a shadow variable: fully observed, associated
with the fault outcome). Joint faults with no
bystanders are real evidence the unknown pattern
is worse than prior. unknown_rate = u_a x u_b /
u_exp / (u_exp + 2) over the unknown band (same
expected-coincidence shrink), priced_unknown =
max(0.1, unknown_rate), priced = (1 - s) x
pooled_known + s x priced_unknown. Clean unknown
padding keeps the floor, so padding still cannot
buy relief; all-known is missingness-share
exactly. Reported as
``overlap_separation_unknown_rate`` beside priced;
off is missingness-share exactly.

``one_sided_unknown_shadow=True`` (needs
``unknown_pattern_fault_delta``): u_a x u_b prices only
joint unknown faults -- a sense faulting ALONE repeatedly
in the unknown band while its partner stays clean is
discordant-pair evidence (McNemar: only discordant pairs
carry differential information) the shadow already holds,
yet priced_unknown stays at the prior. solo_shadow =
max(u_a, u_b) / (u_exp + 2) x partner-clean share
(1 - min(u_a, u_b) / u_exp), priced_unknown = max(0.1,
unknown_rate, 0.5 x solo_shadow): one-sided faulting
costs half-weight, never as much as joint, and joint
faults zero the clean share so they are priced by
unknown_rate alone. Clean padding and all-known journals
are unknown-pattern exactly. Reported as
``overlap_separation_solo_shadow`` beside unknown_rate;
off is unknown-pattern exactly.

``discordant_asymmetry_shadow=True`` (needs
``one_sided_unknown_shadow``): the marginal solo_shadow
cannot tell one-sided faulting from alternating solo
faults (b = c, symmetric mutual flakiness), and
marginals cannot separate joint/solo/clean exactly.
Track the exact unknown 2x2 (joint, solo_a = b,
solo_b = c, clean) and scale by McNemar asymmetry
|b - c| / (b + c) -- conditionally on discordant pairs
the split is a fair coin under symmetry, so only the
imbalance is one-sided evidence. solo_shadow becomes
max(b, c) / (u_exp + 2) x asymmetry, priced_unknown =
max(0.1, unknown_rate, 0.5 x solo_shadow): pure
one-sided (c = 0) is one-sided-shadow exactly,
alternating (b = c) solo term zero so priced is
unknown-pattern exactly, joint/clean/all-known exact.
Reported as ``overlap_separation_discordant_asymmetry``
beside solo_shadow; off is one-sided exactly.

``exact_sign_evidence_shadow=True`` (needs
``discordant_asymmetry_shadow``): asymmetry |b - c|/(b + c)
is scale-blind -- b=1,c=0 and b=20,c=0 both score 1, yet
exact McNemar evidence lives in the discordant count
m = b + c too. Scale the solo term further by
w = 1 - p, p = min(1, 2 x P(X <= min(b, c))) for
X ~ Binomial(m, 1/2) (exact two-sided sign test, log-sum
stable): one discordant pair proves nothing (w = 0),
b=7,c=0 keeps w = 0.9844, alternating b = c gives w = 0.
Reported as ``overlap_separation_sign_evidence`` beside
asymmetry; off is discordant-asymmetry exactly.

``mid_p_sign_evidence_shadow=True`` (needs
``exact_sign_evidence_shadow``): the exact sign p charges
the full probability mass at the observed split, so w
jumps in discrete steps and is conservative at small m
(Lancaster mid-p). Charge half the observed mass:
p_mid = min(1, 2 x (P(X < k) + 0.5 P(X = k))),
k = min(b, c), w_mid = 1 - p_mid, but only for m >= 3;
below that exact w stands, so one discordant pair still
proves nothing (unguarded mid-p would give w = 0.5) and
the super-uniformity loss is explicit, never silent.
b=3,c=0 w 0.875 (exact 0.75), b=7,c=0 w 0.9922,
b=c w 0 exact. Reported as
``overlap_separation_mid_p_sign_evidence`` beside sign
evidence; off is exact-sign-evidence exactly.

``prior_sensitivity_sign_shadow=True`` (needs
``mid_p_sign_evidence_shadow``): mid-p w is secretly a
prior choice -- uniform Beta(1,1) posterior evidence
2P(theta > 1/2) - 1, theta ~ Beta(1 + hi, 1 + lo),
equals mid-p w exactly. Robust Bayes prices over a
prior class instead of one nominal prior: symmetric
Beta(a, a) for a in {0.5 Jeffreys, 1 uniform, 2
sceptical}, w_robust = min over the class (the
sceptical end), m >= 3 floor stays so one pair still
proves nothing. Small-m evidence that only exists
under a friendly prior is discounted: b=3,c=0 w
0.9337/0.875/0.7812 priced by 0.7812, b=7,c=0
0.9785, b=c w 0 exact. The class spread is reported
as ``overlap_separation_prior_gap`` beside
``overlap_separation_prior_sensitivity_sign_evidence``;
off is mid-p exactly.

``epsilon_contamination_sign_shadow=True`` (needs
``prior_sensitivity_sign_shadow``): the Beta(a, a) class
is polite; Berger-Berliner epsilon-contamination is not.
pi = (1 - eps) Beta(1, 1) + eps q with eps = 0.1 and q
any distribution. The worst q for P(theta > 1/2) is a
point mass at theta = 1/2 (max likelihood on the wrong
side), giving posterior P = (1 - eps) B(hi + 1, lo + 1)
P_U / ((1 - eps) B(hi + 1, lo + 1) + eps / 2^m), priced
by min(robust w, contamination w), m >= 3 floor stays.
The point prior out-likelihoods a diffuse one at large
m with a moderate split (b=20,c=10 w 0.7596 vs robust
0.9199), so that discount is reported as
``overlap_separation_contamination_gap`` beside
``overlap_separation_epsilon_contamination_sign_evidence``,
never silent; off is prior-sensitivity exactly.

``contamination_breakdown_certificate=True`` (needs
``epsilon_contamination_sign_shadow``): eps = 0.1 is a
choice; report the breakdown point instead -- the
smallest contamination eps* that pushes the
contamination w to 0.5, in closed form. With r =
P_U / 0.75 - 1 (P_U the uniform-prior posterior),
odds = r B(hi + 1, lo + 1) 2^m and eps* = odds /
(1 + odds); eps* = 0 when w is already at or below
0.5 uncontaminated or below the m >= 3 floor. Like
the Donoho-Huber breakdown point it prices how much
distrust the evidence survives, but prior
contamination has no 1/2 ceiling (b=7,c=0 eps* 0.84).
Reported as ``overlap_separation_contamination_
breakdown`` beside the contamination w; pricing is
unchanged, off is epsilon-contamination exactly.
b=3,c=0 eps* 0.3333, b=6,c=1 0.3957, b=20,c=10
0.2481 (same posterior as b=6,c=1, far more fragile
at large m -- the certificate says so), b=2,c=1 0.

``maximum_bias_area_shadow=True`` (needs
``contamination_breakdown_certificate``): eps* is one
point on the maximum-bias curve w(eps) (Huber 1964:
the whole curve, not breakdown alone, is the complete
robustness picture); price by its mean over eps in
[0, 1/2] instead of the single eps = 0.1 slice --
local influence and global breakdown in one number.
Closed form: w(eps) = max(0, (p - q eps)/(1 + r eps))
with p = 2 P_U - 1, K = 1/(2^m B(hi+1, lo+1)),
q = p + K, r = K - 1, clipped where the numerator
hits 0; priced w = min(epsilon-contamination w, mean
w), gap reported beside it, m >= 3 floor. b=3,c=0
mean w 0.5924 vs eps=0.1 w 0.7763; b=7,c=0 0.9458;
b=6,c=1 0.6682; b=20,c=10 0.4914 -- the large-m
discount is stronger than either the fixed-eps price
or eps* alone suggests. Off is breakdown exactly.

``gross_error_sensitivity_certificate=True`` (needs
``maximum_bias_area_shadow``): complete the Huber
trio -- local slope, whole curve, breakdown. Report
gamma = -w'(0) = 2 P_U K (Hampel's gross-error
sensitivity, sup |IF|): how fast the first drop of
prior distrust eats the evidence, before eps* or the
area say anything. gamma > 1 means a 1% contaminated
prior costs more than 1% of w at the margin. Report-
only beside area + eps*, pricing unchanged, m >= 3
floor, gamma = 0 when w is already 0. b=3,c=0 gamma
0.9375; b=7,c=0 0.1245; b=6,c=1 0.8442; b=20,c=10
1.6735 -- large-m evidence is locally fragile even
where its area looks middling; b=2,c=1 2.0625, the
peak is at small m, not monotone. Off is area exactly.

``evidence_half_life_certificate=True`` (needs
``gross_error_sensitivity_certificate``): the plain-
language member of the family -- report eps_half, the
prior contamination at which w(eps) falls to half its
uncontaminated value, closed form eps_half =
p/(2q + p r) from (p - q e)/(1 + r e) = p/2. "You
would have to distrust 38% of the prior before this
evidence halves" needs no robustness theory, where
gamma/area/eps* do. eps_half > 1/2 means even a half-
distrusted prior does not halve it. Report-only beside
the trio, pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 0.3784; b=7,c=0 0.8414; b=6,c=1
0.4204; b=20,c=10 0.2678; b=2,c=1 0.0952 -- under the
eps=0.1 slice itself, small-m evidence halves inside
the polite class. Off is gross-error exactly.

``distrust_elasticity_certificate=True`` (needs
``evidence_half_life_certificate``): gamma is the
absolute slope at eps=0; report the relative slope at
the operating slice eps=0.1 instead -- elasticity
eta = -eps w'(eps)/w(eps) = eps*gamma /
((1 + r eps)^2 w(eps)), since q + p r = gamma. eta > 1
is elastic: 1% more distrust at the slice costs more
than 1% of the remaining evidence, the qualitative-
robustness question asked relatively, at the point we
actually price. Dimensionless, so comparable across
evidence strengths where gamma is not. Report-only
beside half-life, pricing unchanged, m >= 3 floor, 0
when w(0.1) = 0. b=3,c=0 0.1338; b=7,c=0 0.0155;
b=6,c=1 0.1128; b=20,c=10 0.2263; b=2,c=1 1.0476 --
small-m evidence is elastic at the slice even though
its half-life (0.0952) sits just under it. Off is
half-life exactly.

``unit_elastic_point_certificate=True`` (needs
``distrust_elasticity_certificate``): eta at one slice
says whether evidence is elastic there; report where
it turns elastic -- eps_1, the smallest contamination
with eta(eps_1) = 1, the unit-elastic dividing line
between inelastic (<1) and elastic (>1). Solving
eps*gamma = (1 + r eps)(p - q eps) collapses, since
gamma = q + p r, to r q eps^2 + 2 q eps - p = 0, whose
positive root in stable form is eps_1 = p / (q +
sqrt(q*gamma)) -- no quadratic cancellation, valid at
r = 0 too, and always below the w = 0 point p/q.
Plain language: past eps_1 prior distrust, every extra
1% costs more than 1% of what is left. Report-only
beside elasticity, pricing unchanged, m >= 3 floor, 0
when w0 = 0. b=3,c=0 0.3486; b=7,c=0 0.7002;
b=6,c=1 0.3808; b=20,c=10 0.2632; b=2,c=1 0.0976 --
just under the eps=0.1 slice, consistent with eta
there above 1. Off is elasticity exactly.

``elasticity_curvature_certificate=True`` (needs
``unit_elastic_point_certificate``): eta is not
constant along the curve (unlike a log-log model,
where elasticity is fixed by construction) -- report
how fast fragility itself accelerates, kappa =
d ln eta / d ln eps at eps=0.1 = 1 - eps*r/(1 + r eps)
+ eps*q/(p - q eps), from eta(eps) = eps*gamma /
((1 + r eps)(p - q eps)). kappa > 1 means eta is
convex in log-log: doubling distrust more than
doubles elasticity, so slice eta understates nearby
fragility growth. Report-only beside eps_1, pricing
unchanged, m >= 3 floor, 0 when w(0.1) = 0.
b=3,c=0 1.2391; b=7,c=0 1.2224; b=6,c=1 1.232;
b=20,c=10 1.2531; b=2,c=1 1.9524 -- near eps_1, eta
almost doubles per doubling of eps. Off is
unit-elastic point exactly.

``turning_point_curvature_certificate=True`` (needs
``elasticity_curvature_certificate``): slice kappa
says how fragility accelerates where we price; report
kappa at the turning point itself, kappa(eps_1) =
1 - eps_1*r/(1 + r eps_1) + eps_1*q/(p - q eps_1) --
how violently evidence turns elastic once it turns.
A threshold's location (eps_1) and its sharpness are
different facts: strong evidence can look calm at the
slice yet turn sharply. Report-only beside slice
kappa, pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 2.4221; b=7,c=0 5.8209 (slice kappa
only 1.2224); b=6,c=1 2.5451; b=20,c=10 2.0723;
b=2,c=1 1.9069 -- already near its turn, so turning
kappa is close to slice kappa. Off is elasticity
curvature exactly.

``transition_width_certificate=True`` (needs
``turning_point_curvature_certificate``): kappa(eps_1)
is local sharpness; report the finite window over
which eta crosses from half-elastic to double-elastic,
W = ln(eps_{eta=2} / eps_{eta=0.5}), solving
t(1 + r eps)(p - q eps) = gamma eps for t in
{0.5, 2} (smallest positive root below p/q) -- the
10-90 rise-time idea in log-eps. Small W = sharp
cliff, large W = coarse fade, dimensionless like
kappa. Report-only beside turning kappa, pricing
unchanged, m >= 3 floor, 0 when w0 = 0. b=3,c=0
0.5759; b=7,c=0 0.2424 (sharp); b=6,c=1 0.5487;
b=20,c=10 0.6698; b=2,c=1 0.7256 (coarsest probed);
b=15,c=1 0.0643 (razor). Off is turning-point
curvature exactly.

``transition_skew_certificate=True`` (needs
``transition_width_certificate``): W says how wide
the window is, not whether it is lopsided around
eps_1 -- report S = ln(eps_{eta=2} / eps_1) /
ln(eps_1 / eps_{eta=0.5}), upper vs lower half-width
in log-eps, the Bowley quantile-skew idea (three
points, no moments) on the elasticity crossing.
S = 1 is log-symmetric; S < 1 means the upper half
is narrower: past eps_1, eta runs away faster than
it approached. Report-only beside W, pricing
unchanged, m >= 3 floor, 0 when w0 = 0. b=3,c=0
0.7088 priced 0.0644; b=7,c=0 0.7074; b=6,c=1
0.7086; b=20,c=10 0.7094; b=2,c=1 0.7097;
b=15,c=1 0.7071 -- near 1/sqrt(2) everywhere probed.
Off is transition width exactly.

``wide_window_skew_certificate=True`` (needs
``transition_skew_certificate``): Bowley skew at one
level can hide level dependence -- Hinkley/Kelly
widen the quantile window; report S4 =
ln(eps_{eta=4} / eps_1) / ln(eps_1 / eps_{eta=0.25}),
skew over the quarter-to-quadruple window, beside S.
S4 < S means asymmetry grows into the tails: the far
upper tail compresses faster in log-eps than the near
one. Report-only, pricing unchanged, m >= 3 floor,
0 when w0 = 0. b=3,c=0 0.5093 priced 0.0644 (S
0.7088); b=7,c=0 0.5018; b=6,c=1 0.5085; b=20,c=10
0.5122; b=2,c=1 0.5140; b=15,c=1 0.5001 -- strong
evidence sits almost exactly at 1/2. Off is
transition skew exactly.

``transition_kurtosis_certificate=True`` (needs
``wide_window_skew_certificate``): S/S4 read asymmetry;
Moors (1988) octile kurtosis reads tail weight --
report K = [ln(eps_{eta=4} / eps_{eta=2}) +
ln(eps_{eta=0.5} / eps_{eta=0.25})] /
ln(eps_{eta=2} / eps_{eta=0.5}), outer-layer spreads
over the middle spread W in log-eps, all four crossings
already computed. K > 1: outer layers carry more
spread than the middle window. Report-only beside S4,
pricing unchanged, m >= 3 floor, 0 when w0 = 0.
b=3,c=0 1.0327 priced 0.0644; b=7,c=0 1.1037;
b=6,c=1 1.0399; b=20,c=10 1.0067; b=2,c=1 0.9906;
b=15,c=1 1.1200 -- K separates strong/sharp evidence
from weak/coarse where S/S4 stay near-constant.
Off is wide-window skew exactly.

``transition_l_kurtosis_certificate=True`` (needs
``transition_kurtosis_certificate``): K is a ratio of
spreads; Hosking (1990) L-moments read shape from
linear combinations of order statistics, bounded and
robust where moment ratios are hostage to extremes.
Treat the four log-eps crossings x_i (eta .25/.5/2/4)
as order statistics, PWM b_r (n=4), report
tau4 = lambda4/lambda2 beside K. Report-only,
pricing unchanged, m >= 3 floor, 0 when w0 = 0.
b=3,c=0 -0.4088 priced 0.0644; b=7,c=0 -0.3678;
b=6,c=1 -0.4046; b=20,c=10 -0.4245; b=2,c=1 -0.4344;
b=15,c=1 -0.3587 -- tau4 rises (less negative) with
sharpness, mirroring K from the linear side.
Off is transition kurtosis exactly.

``transition_l_skewness_certificate=True`` (needs
``transition_l_kurtosis_certificate``): S/S4 read
asymmetry as ratios of half-widths; Hosking L-skewness
reads it from the same linear combinations as tau4.
Report tau3 = lambda3/lambda2 (lambda3 = 6b2 - 6b1
+ b0) beside tau4. tau3 < 0: the log-eps crossings
lean left, the linear-side echo of S < 1 (upper
half-width narrower). Report-only, pricing unchanged,
m >= 3 floor, 0 when w0 = 0. b=3,c=0 -0.2073 priced
0.0644; b=7,c=0 -0.2160; b=6,c=1 -0.2082; b=20,c=10
-0.2040; b=2,c=1 -0.2019; b=15,c=1 -0.2180 -- tau3
falls (more negative) with sharpness as tau4 rises.
Off is transition L-kurtosis exactly.

``transition_trimmed_l_skewness_certificate=True``
(needs ``transition_l_skewness_certificate``):
Elamir & Seheult (2003) trimmed L-moments zero-weight
the extremes; take the five crossings (eta
.25/.5/1/2/4), trim both ends, and report the inner
three's (eta .5/1/2, n=3 PWM) L-skewness tau3_trim
beside tau3. Report-only, pricing unchanged, m >= 3
floor, 0 when w0 = 0. b=3,c=0 -0.1704 priced 0.0644
(tau3 -0.2073); b=7,c=0 -0.1714; b=6,c=1 -0.1705;
b=20,c=10 -0.1700; b=2,c=1 -0.1698; b=15,c=1
-0.1716 -- trimming moves skew -0.21 -> -0.17 and
near-constant: the asymmetry lives in the outer
layers, the inner window barely leans.
Off is transition L-skewness exactly.

``transition_l_ratio_diagram_gap_certificate=True``
(needs ``transition_trimmed_l_skewness_certificate``):
Hosking & Wallis L-moment ratio diagram -- plot the
(tau3, tau4) point against the feasible-region floor
tau4 >= (5*tau3^2 - 1)/4 every real distribution
obeys, and report the signed gap
G = tau4 - (5*tau3^2 - 1)/4 beside trimmed tau3.
Report-only, pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 -0.2125 priced 0.0644; b=7,c=0
-0.1761; b=6,c=1 -0.2087; b=20,c=10 -0.2265; b=2,c=1
-0.2353; b=15,c=1 -0.1681 -- always negative (four
crossings are a bounded window, not a sample from
any distribution) and G rises toward 0 with
sharpness: sharp evidence sits closest to a real
distribution's shape.
Off is transition trimmed L-skewness exactly.

``transition_asymmetric_trim_split_certificate=True``
(needs ``transition_l_ratio_diagram_gap_certificate``):
asymmetric trimmed L-moments TL(t1,t2) -- Elamir &
Seheult trimming can be one-sided. On the five
crossings (eta .25/.5/1/2/4) report
D = tau3_TL(1,0) - tau3_TL(0,1): L-skew of the upper
four (drop smallest) minus L-skew of the lower four
(drop largest), n=4 PWM each, beside G. Report-only,
pricing unchanged, m >= 3 floor, 0 when w0 = 0.
b=3,c=0 -0.0456 priced 0.0644; b=7,c=0 -0.0089;
b=6,c=1 -0.0418; b=20,c=10 -0.0595; b=2,c=1 -0.0682;
b=15,c=1 -0.0006 -- D collapses to 0 with sharpness:
weak evidence leans differently in its two tails,
sharp evidence is tail-symmetric.
Off is transition L-ratio-diagram gap exactly.

``transition_l_cv_certificate=True``
(needs ``transition_asymmetric_trim_split_certificate``):
Hosking L-CV tau = lambda2/lambda1 on the five eps
crossings themselves (eta .25/.5/1/2/4, n=5 PWM;
eps positive, so tau in (0,1), unlike log-eps).
Report-only beside D, pricing unchanged, m >= 3
floor, 0 when w0 = 0. b=3,c=0 0.2642 priced
0.0644; b=7,c=0 0.1217; b=6,c=1 0.2538;
b=20,c=10 0.2985; b=2,c=1 0.3178; b=15,c=1
0.0334 -- tau collapses toward 0 with sharpness:
sharp evidence's crossings huddle near eps=1, weak
evidence's spread wide relative to their mean.
Off is transition asymmetric-trim split exactly.

``transition_tau5_certificate=True``
(needs ``transition_l_cv_certificate``): fifth
L-moment ratio tau5 = lambda5/lambda2 (Hosking
1990; unnamed, needs >= 5 points) on the five
log-eps crossings (eta .25/.5/1/2/4, n=5 PWM,
exactly the minimum sample). Report-only beside
tau, pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 0.0082 priced 0.0644; b=7,c=0
-0.0048; b=6,c=1 0.0069; b=20,c=10 0.0131;
b=2,c=1 0.0161; b=15,c=1 -0.0077 -- tau5 flips
sign with sharpness: weak evidence positive,
sharp evidence negative, a sign certificate no
earlier ratio gives. Off is transition L-CV
exactly.

``transition_filliben_ppcc_certificate=True``
(needs ``transition_tau5_certificate``): Filliben
(1975) probability plot correlation coefficient
r between the five log-eps crossings (eta
.25/.5/1/2/4) and the normal order-statistic
medians for n=5, M = (-1.129, -0.4857, 0,
0.4857, 1.129). Location/scale invariant, r near
1 = probability plot linear. Report-only beside
tau5, pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 0.9808 priced 0.0644; b=7,c=0
0.9801; b=6,c=1 0.9807; b=20,c=10 0.9810;
b=2,c=1 0.9810; b=15,c=1 0.9800 -- crossings
are always near-normal in shape (r ~ 0.98,
never 1), and 1-r rises slightly with
sharpness (0.0190 weak -> 0.0200 sharp): sharp
evidence bends a touch further from a normal
probability plot. Off is transition tau5
exactly.

``transition_shapiro_wilk_certificate=True``
(needs ``transition_filliben_ppcc_certificate``):
Shapiro-Wilk (1965) W = (sum a_i x_i)^2 /
sum (x_i - mean)^2 on the five log-eps crossings
(eta .25/.5/1/2/4) with n=5 coefficients
a = (-0.6646, -0.2413, 0, 0.2413, 0.6646), the
GLS-weighted twin of PPCC r (middle crossing
drops out, tails weighted harder). Report-only
beside r, pricing unchanged, m >= 3 floor, 0
when w0 = 0. b=3,c=0 0.9529 priced 0.0644;
b=7,c=0 0.9531; b=6,c=1 0.9529; b=20,c=10
0.9526; b=2,c=1 0.9525; b=15,c=1 0.9531 -- W ~
0.953 near-constant and 1-W falls slightly with
sharpness (0.0475 weak -> 0.0469 sharp),
opposite sign to PPCC's 1-r: the two normality
lenses disagree on direction. Off is transition
Filliben PPCC exactly.

``transition_shapiro_francia_certificate=True``
(needs ``transition_shapiro_wilk_certificate``):
Shapiro-Francia (1972) W' = (sum m_i x_i)^2 /
(sum m_i^2 * sum (x_i - mean)^2) on the five
log-eps crossings (eta .25/.5/1/2/4) with Blom
scores m = (-1.1798, -0.4972, 0, 0.4972, 1.1798),
the expected-normal-order-statistic-means twin
between PPCC medians and Wilk GLS weights (no
covariance inversion). Report-only beside W,
pricing unchanged, m >= 3 floor, 0 when w0 = 0.
b=3,c=0 0.9611 priced 0.0644; b=7,c=0 0.9601;
b=6,c=1 0.9610; b=20,c=10 0.9614; b=2,c=1
0.9616; b=15,c=1 0.9598 -- W' between r^2
(~0.962) and W (~0.953), and 1-W' rises with
sharpness like PPCC's 1-r, not falls like Wilk's
1-W: the correlation lenses agree, the GLS lens
is the outlier. Off is transition Shapiro-Wilk
exactly.

``transition_anderson_darling_certificate=True``
(needs ``transition_shapiro_francia_certificate``):
Anderson-Darling (1952/54) A^2 = -5 - (1/5)
sum (2i-1)[ln Phi(z_i) + ln(1-Phi(z_{6-i}))]
on the five log-eps crossings (eta .25/.5/1/2/4)
standardized by mean and sample sd (n-1), the
first tail-weighted EDF normality lens beside
three correlation/GLS lenses. Report-only beside
W', pricing unchanged, m >= 3 floor, 0 when
w0 = 0. b=3,c=0 0.2059 priced 0.0644; b=7,c=0
0.2066; b=6,c=1 0.2060; b=20,c=10 0.2059;
b=2,c=1 0.2060; b=15,c=1 0.2069 -- A^2 ~ 0.206
near-constant and rises with sharpness (razor
highest), agreeing with the correlation lenses
against Wilk. Off is transition Shapiro-Francia
exactly.
"""
import math
import time

PRIOR = 2.0          # Beta(2, 2): shrinkage for cold starts
DISCOUNT_FLOOR = 0.4  # worst offender is muted, never silenced
REFUTED_WEIGHT = 2.0  # caught wrong costs 2x being right
SESSION_CAP = 1.0     # max credit/debit per source per session
WHITEWASH_WINDOW_DAYS = 30.0  # relabel must follow within this
WHITEWASH_INHERIT = 0.5       # fraction of penalty inherited
FORGIVENESS_FULL = 1.0        # banked unique credit clearing it
PARTNER_REPEAT_DECAY = 0.5    # repeat-partner session weight
SUBSTANCE_CORROBORATED = 1.0  # distinct-modality corroboration
SUBSTANCE_CONTRADICTED = 0.5  # survived scrutiny
SUBSTANCE_UNTESTED = 0.25     # solo / untested presence
WITNESS_REPEAT_DECAY = 0.5    # repeat-witness substance weight
WITNESS_FLOOR = 0.25          # decayed witness slice floor (solo rate)
CORRELATION_SHRINK = 2.0      # rho shrink: union/(union+this)
PARTNER_CAP = 0.5             # max forgiveness from one partner
# standing weight (n+1)/(n+3): fresh partner 1/3, established -> 1


def _beta_cdf_half(a, b):
    """Regularized incomplete beta I_0.5(a, b) via the
    continued fraction (Numerical Recipes betacf); stable
    for the large a/b a long journal produces."""
    x = 0.5
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a)
                  - math.lgamma(b) + a * math.log(x)
                  + b * math.log(1.0 - x))
    def betacf(aa, bb):
        qab, qap, qam = aa + bb, aa + 1.0, aa - 1.0
        c = 1.0
        d = 1.0 - qab * x / qap
        if abs(d) < 1e-300:
            d = 1e-300
        d = 1.0 / d
        h = d
        for m in range(1, 201):
            m2 = 2 * m
            for coef in (m * (bb - m) * x
                         / ((qam + m2) * (aa + m2)),
                         -(aa + m) * (qab + m) * x
                         / ((aa + m2) * (qap + m2))):
                d = 1.0 + coef * d
                if abs(d) < 1e-300:
                    d = 1e-300
                c = 1.0 + coef / c
                if abs(c) < 1e-300:
                    c = 1e-300
                d = 1.0 / d
                step = d * c
                h *= step
            if abs(step - 1.0) < 3e-14:
                break
        return h
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b) / a
    return 1.0 - bt * betacf(b, a) / b


def credibility_discount(agreements, conflicts, prior=PRIOR):
    """Discount in [DISCOUNT_FLOOR, 1.0] from weighted evidence.

    ``agreements``/``conflicts`` are decay-weighted evidence totals.
    No evidence -> 1.0 (cold start is neutral). Mean at or above the
    prior -> 1.0 (discount-only: history never boosts). Below it,
    the penalty grows with both how bad the mean is and how much
    evidence backs it (shrinkage), toward the floor.
    """
    if agreements < 0 or conflicts < 0:
        raise ValueError("credibility evidence must be >= 0")
    if prior <= 0:
        raise ValueError("credibility prior must be positive")
    evidence = agreements + conflicts
    if evidence == 0:
        return 1.0
    mean = (prior + agreements) / (2 * prior + evidence)
    if mean >= 0.5:
        return 1.0
    shrinkage = evidence / (evidence + 2 * prior)
    penalty = (1.0 - DISCOUNT_FLOOR) * shrinkage * (0.5 - mean) * 2
    return round(max(DISCOUNT_FLOOR, 1.0 - penalty), 4)


def _decay(ts, now, half_life_days):
    if half_life_days is None:
        return 1.0
    age_days = max(0.0, (now - ts) / 86400.0)
    return 0.5 ** (age_days / half_life_days)


def _validate_half_life(half_life_days):
    if half_life_days is not None and half_life_days <= 0:
        raise ValueError("half_life_days must be positive or None")


def _report(totals):
    sources = []
    for source, t in totals.items():
        agreements, conflicts = t["agreements"], t["conflicts"]
        evidence = agreements + conflicts
        discount = credibility_discount(agreements, conflicts)
        sources.append({
            "source": source,
            "agreements": round(agreements, 4),
            "conflicts": round(conflicts, 4),
            "evidence": round(evidence, 4),
            "mean": round((PRIOR + agreements)
                          / (2 * PRIOR + evidence), 4),
            "discount": discount,
            "standing": ("no_history" if evidence < 0.5 else
                         "discounted" if discount < 1.0 else
                         "undiscounted"),
            "sessions": t["sessions"],
            "outcomes": t["outcomes"],
            "last_seen": t["last_seen"],
        })
    sources.sort(key=lambda s: (s["discount"], s["source"]))
    return sources


def _whitewash_axes(candidate, predecessor):
    """Matching fingerprint axes; modality must be among them."""
    axes = []
    if candidate["modalities"] and \
            candidate["modalities"] == predecessor["modalities"]:
        axes.append("modality")
    if candidate["conf_count"] and predecessor["conf_count"]:
        diff = abs(candidate["conf_sum"] / candidate["conf_count"]
                   - predecessor["conf_sum"]
                   / predecessor["conf_count"])
        if diff <= 0.05:
            axes.append("confidence")
    union = candidate["labels"] | predecessor["labels"]
    if union and len(candidate["labels"]
                     & predecessor["labels"]) / len(union) >= 0.5:
        axes.append("labels")
    if candidate["partners"] & predecessor["partners"]:
        axes.append("conflict_partners")
    return axes


def _correlation_stats(t, dissent_pairs=None,
                       fault_counts=None):
    """(rho_bar, n_eff, total) for one source's witness bloc.

    Rho is the mean shrunk Jaccard overlap of witness pairs'
    corroborated-session sets; total is other substance plus
    corroborated substance scaled by n_eff/n, floored at the
    solo rate per corroborated session. With ``dissent_pairs``
    ({frozenset({a, b}): conflict-session set}), each pair's
    rho is discounted by agree/(agree+dissent) -- public
    disagreement is proven independence, discount-only. With
    ``fault_counts`` ({frozenset({a, b}): int}), each journaled
    double fault claws back one dissent credit first:
    dissent_eff = max(0, dissent - faults).
    """
    witnesses = t["corr_witness_sessions"]
    n = len(witnesses)
    other = t["corr_other_sum"]
    corr = t["corr_corr_sum"]
    if n < 2:
        return 0.0, float(n), other + corr
    names = list(witnesses)
    sets = list(witnesses.values())
    rhos = []
    for i in range(n):
        for j in range(i + 1, n):
            union = len(sets[i] | sets[j])
            if union:
                agree = len(sets[i] & sets[j])
                rho = (agree / union
                       * union / (union + CORRELATION_SHRINK))
                if dissent_pairs is not None:
                    pair = frozenset((names[i], names[j]))
                    dissent = len(dissent_pairs.get(pair, ()))
                    if fault_counts is not None:
                        dissent = max(
                            0, dissent
                            - fault_counts.get(pair, 0))
                    if dissent:
                        rho *= agree / (agree + dissent)
                rhos.append(rho)
    rho = sum(rhos) / len(rhos) if rhos else 0.0
    n_eff = n / (1.0 + (n - 1) * rho)
    total = max(other + SUBSTANCE_UNTESTED * t["corr_sessions"],
                other + corr * n_eff / n)
    return rho, n_eff, min(other + corr, total)


def credibility_from_sessions(sessions, outcomes=(),
                              half_life_days=30.0, now=None,
                              unique_proof=False,
                              whitewash_guard=False,
                              inheritance_forgiveness=False,
                              partner_diversity=False,
                              partner_standing=False,
                              seeded_standing=False,
                              witness_diversity=False,
                              correlation_ceiling=False,
                              dissent_proven_independence=False,
                              double_fault_clawback=False,
                              expected_coincidence_baseline=False,
                              difficulty_stratified_baseline=False,
                              soft_band_membership=False,
                              split_dilution_correction=False,
                              kish_deflated_band_shrink=False,
                              band_overlap_blend=False,
                              separation_weighted_overlap=False,
                              evidence_weighted_separation=False,
                              rate_variance_priced_separation=False,
                              pooled_relative_mass_threshold=False,
                              shrunk_pooled_threshold=False,
                              known_exposure_shrink_weight=False,
                              known_only_pooled_rate=False,
                              missingness_share_priced_prior=False,
                              unknown_pattern_fault_delta=False,
                              one_sided_unknown_shadow=False,
                              discordant_asymmetry_shadow=False,
                              exact_sign_evidence_shadow=False,
                              mid_p_sign_evidence_shadow=False,
                              prior_sensitivity_sign_shadow=False,
                              epsilon_contamination_sign_shadow=False,
                              contamination_breakdown_certificate=False,
                              maximum_bias_area_shadow=False,
                              gross_error_sensitivity_certificate=False,
                              evidence_half_life_certificate=False,
                              distrust_elasticity_certificate=False,
                              unit_elastic_point_certificate=False,
                              elasticity_curvature_certificate=False,
                              turning_point_curvature_certificate=False,
                              transition_width_certificate=False,
                              transition_skew_certificate=False,
                              wide_window_skew_certificate=False,
                              transition_kurtosis_certificate=False,
                              transition_l_kurtosis_certificate=False,
                              transition_l_skewness_certificate=False,
                              transition_trimmed_l_skewness_certificate=False,
                              transition_l_ratio_diagram_gap_certificate=False,
                              transition_asymmetric_trim_split_certificate=False,
                              transition_l_cv_certificate=False,
                              transition_tau5_certificate=False,
                              transition_filliben_ppcc_certificate=False,
                              transition_shapiro_wilk_certificate=False,
                              transition_shapiro_francia_certificate=False,
                              transition_anderson_darling_certificate=False):
    """Learn per-source credibility by replaying journaled sessions.

    ``sessions`` is an iterable of event lists (one per journal
    session, any order). ``outcomes`` is an iterable of dicts
    {source, verified, weight, ts} from explicit verification.
    Returns {"sources": [...], "discounts": {source: discount},
    "half_life_days": ...} ready to pass to ``fuse(credibility=)``.
    """
    if not isinstance(unique_proof, bool):
        raise ValueError("unique_proof must be a bool")
    if not isinstance(whitewash_guard, bool):
        raise ValueError("whitewash_guard must be a bool")
    if not isinstance(inheritance_forgiveness, bool):
        raise ValueError("inheritance_forgiveness must be a bool")
    if inheritance_forgiveness and not whitewash_guard:
        raise ValueError("inheritance_forgiveness needs "
                         "whitewash_guard")
    if not isinstance(partner_diversity, bool):
        raise ValueError("partner_diversity must be a bool")
    if partner_diversity and not inheritance_forgiveness:
        raise ValueError("partner_diversity needs "
                         "inheritance_forgiveness")
    if not isinstance(partner_standing, bool):
        raise ValueError("partner_standing must be a bool")
    if partner_standing and not partner_diversity:
        raise ValueError("partner_standing needs "
                         "partner_diversity")
    if not isinstance(seeded_standing, bool):
        raise ValueError("seeded_standing must be a bool")
    if seeded_standing and not partner_standing:
        raise ValueError("seeded_standing needs "
                         "partner_standing")
    if not isinstance(witness_diversity, bool):
        raise ValueError("witness_diversity must be a bool")
    if witness_diversity and not seeded_standing:
        raise ValueError("witness_diversity needs "
                         "seeded_standing")
    if not isinstance(correlation_ceiling, bool):
        raise ValueError("correlation_ceiling must be a bool")
    if correlation_ceiling and not witness_diversity:
        raise ValueError("correlation_ceiling needs "
                         "witness_diversity")
    if not isinstance(dissent_proven_independence, bool):
        raise ValueError("dissent_proven_independence must "
                         "be a bool")
    if dissent_proven_independence and not correlation_ceiling:
        raise ValueError("dissent_proven_independence needs "
                         "correlation_ceiling")
    if not isinstance(double_fault_clawback, bool):
        raise ValueError("double_fault_clawback must be a bool")
    if double_fault_clawback and not dissent_proven_independence:
        raise ValueError("double_fault_clawback needs "
                         "dissent_proven_independence")
    if not isinstance(expected_coincidence_baseline, bool):
        raise ValueError("expected_coincidence_baseline "
                         "must be a bool")
    if expected_coincidence_baseline and \
            not double_fault_clawback:
        raise ValueError("expected_coincidence_baseline "
                         "needs double_fault_clawback")
    if not isinstance(difficulty_stratified_baseline, bool):
        raise ValueError("difficulty_stratified_baseline "
                         "must be a bool")
    if difficulty_stratified_baseline and \
            not expected_coincidence_baseline:
        raise ValueError("difficulty_stratified_baseline "
                         "needs expected_coincidence_baseline")
    if not isinstance(soft_band_membership, bool):
        raise ValueError("soft_band_membership must be a bool")
    if soft_band_membership and \
            not difficulty_stratified_baseline:
        raise ValueError("soft_band_membership needs "
                         "difficulty_stratified_baseline")
    if not isinstance(split_dilution_correction, bool):
        raise ValueError("split_dilution_correction "
                         "must be a bool")
    if split_dilution_correction and \
            not soft_band_membership:
        raise ValueError("split_dilution_correction needs "
                         "soft_band_membership")
    if not isinstance(kish_deflated_band_shrink, bool):
        raise ValueError("kish_deflated_band_shrink "
                         "must be a bool")
    if kish_deflated_band_shrink and \
            not split_dilution_correction:
        raise ValueError("kish_deflated_band_shrink needs "
                         "split_dilution_correction")
    if not isinstance(band_overlap_blend, bool):
        raise ValueError("band_overlap_blend must be a bool")
    if band_overlap_blend and \
            not kish_deflated_band_shrink:
        raise ValueError("band_overlap_blend needs "
                         "kish_deflated_band_shrink")
    if not isinstance(separation_weighted_overlap, bool):
        raise ValueError("separation_weighted_overlap "
                         "must be a bool")
    if separation_weighted_overlap and \
            not band_overlap_blend:
        raise ValueError("separation_weighted_overlap needs "
                         "band_overlap_blend")
    if not isinstance(evidence_weighted_separation, bool):
        raise ValueError("evidence_weighted_separation "
                         "must be a bool")
    if evidence_weighted_separation and \
            not separation_weighted_overlap:
        raise ValueError("evidence_weighted_separation needs "
                         "separation_weighted_overlap")
    if not isinstance(rate_variance_priced_separation, bool):
        raise ValueError("rate_variance_priced_separation "
                         "must be a bool")
    if rate_variance_priced_separation and \
            not evidence_weighted_separation:
        raise ValueError("rate_variance_priced_separation "
                         "needs evidence_weighted_separation")
    if not isinstance(pooled_relative_mass_threshold, bool):
        raise ValueError("pooled_relative_mass_threshold "
                         "must be a bool")
    if pooled_relative_mass_threshold and \
            not rate_variance_priced_separation:
        raise ValueError("pooled_relative_mass_threshold "
                         "needs rate_variance_priced_"
                         "separation")
    if not isinstance(shrunk_pooled_threshold, bool):
        raise ValueError("shrunk_pooled_threshold "
                         "must be a bool")
    if shrunk_pooled_threshold and \
            not pooled_relative_mass_threshold:
        raise ValueError("shrunk_pooled_threshold needs "
                         "pooled_relative_mass_threshold")
    if not isinstance(known_exposure_shrink_weight, bool):
        raise ValueError("known_exposure_shrink_weight "
                         "must be a bool")
    if known_exposure_shrink_weight and \
            not shrunk_pooled_threshold:
        raise ValueError("known_exposure_shrink_weight "
                         "needs shrunk_pooled_threshold")
    if not isinstance(known_only_pooled_rate, bool):
        raise ValueError("known_only_pooled_rate "
                         "must be a bool")
    if known_only_pooled_rate and \
            not known_exposure_shrink_weight:
        raise ValueError("known_only_pooled_rate needs "
                         "known_exposure_shrink_weight")
    if not isinstance(missingness_share_priced_prior,
                      bool):
        raise ValueError("missingness_share_priced_prior "
                         "must be a bool")
    if missingness_share_priced_prior and \
            not known_only_pooled_rate:
        raise ValueError("missingness_share_priced_"
                         "prior needs "
                         "known_only_pooled_rate")
    if not isinstance(unknown_pattern_fault_delta,
                      bool):
        raise ValueError("unknown_pattern_fault_delta "
                         "must be a bool")
    if unknown_pattern_fault_delta and \
            not missingness_share_priced_prior:
        raise ValueError("unknown_pattern_fault_"
                         "delta needs "
                         "missingness_share_priced_prior")
    if not isinstance(one_sided_unknown_shadow, bool):
        raise ValueError("one_sided_unknown_shadow "
                         "must be a bool")
    if one_sided_unknown_shadow and \
            not unknown_pattern_fault_delta:
        raise ValueError("one_sided_unknown_shadow "
                         "needs "
                         "unknown_pattern_fault_delta")
    if not isinstance(discordant_asymmetry_shadow, bool):
        raise ValueError("discordant_asymmetry_shadow "
                         "must be a bool")
    if discordant_asymmetry_shadow and \
            not one_sided_unknown_shadow:
        raise ValueError("discordant_asymmetry_shadow "
                         "needs "
                         "one_sided_unknown_shadow")
    if not isinstance(exact_sign_evidence_shadow, bool):
        raise ValueError("exact_sign_evidence_shadow "
                         "must be a bool")
    if exact_sign_evidence_shadow and \
            not discordant_asymmetry_shadow:
        raise ValueError("exact_sign_evidence_shadow "
                         "needs "
                         "discordant_asymmetry_shadow")
    if not isinstance(mid_p_sign_evidence_shadow, bool):
        raise ValueError("mid_p_sign_evidence_shadow "
                         "must be a bool")
    if mid_p_sign_evidence_shadow and \
            not exact_sign_evidence_shadow:
        raise ValueError("mid_p_sign_evidence_shadow "
                         "needs "
                         "exact_sign_evidence_shadow")
    if not isinstance(prior_sensitivity_sign_shadow,
                      bool):
        raise ValueError("prior_sensitivity_sign_shadow "
                         "must be a bool")
    if prior_sensitivity_sign_shadow and \
            not mid_p_sign_evidence_shadow:
        raise ValueError("prior_sensitivity_sign_shadow "
                         "needs "
                         "mid_p_sign_evidence_shadow")
    if not isinstance(epsilon_contamination_sign_shadow,
                      bool):
        raise ValueError(
            "epsilon_contamination_sign_shadow "
            "must be a bool")
    if epsilon_contamination_sign_shadow and \
            not prior_sensitivity_sign_shadow:
        raise ValueError(
            "epsilon_contamination_sign_shadow "
            "needs "
            "prior_sensitivity_sign_shadow")
    if not isinstance(contamination_breakdown_certificate,
                      bool):
        raise ValueError(
            "contamination_breakdown_certificate "
            "must be a bool")
    if contamination_breakdown_certificate and \
            not epsilon_contamination_sign_shadow:
        raise ValueError(
            "contamination_breakdown_certificate "
            "needs "
            "epsilon_contamination_sign_shadow")
    if not isinstance(maximum_bias_area_shadow, bool):
        raise ValueError(
            "maximum_bias_area_shadow must be a bool")
    if maximum_bias_area_shadow and \
            not contamination_breakdown_certificate:
        raise ValueError(
            "maximum_bias_area_shadow needs "
            "contamination_breakdown_certificate")
    if not isinstance(gross_error_sensitivity_certificate,
                      bool):
        raise ValueError(
            "gross_error_sensitivity_certificate "
            "must be a bool")
    if gross_error_sensitivity_certificate and \
            not maximum_bias_area_shadow:
        raise ValueError(
            "gross_error_sensitivity_certificate needs "
            "maximum_bias_area_shadow")
    if not isinstance(evidence_half_life_certificate,
                      bool):
        raise ValueError(
            "evidence_half_life_certificate "
            "must be a bool")
    if evidence_half_life_certificate and \
            not gross_error_sensitivity_certificate:
        raise ValueError(
            "evidence_half_life_certificate needs "
            "gross_error_sensitivity_certificate")
    if not isinstance(distrust_elasticity_certificate,
                      bool):
        raise ValueError(
            "distrust_elasticity_certificate "
            "must be a bool")
    if distrust_elasticity_certificate and \
            not evidence_half_life_certificate:
        raise ValueError(
            "distrust_elasticity_certificate needs "
            "evidence_half_life_certificate")
    if not isinstance(unit_elastic_point_certificate,
                      bool):
        raise ValueError(
            "unit_elastic_point_certificate "
            "must be a bool")
    if unit_elastic_point_certificate and \
            not distrust_elasticity_certificate:
        raise ValueError(
            "unit_elastic_point_certificate needs "
            "distrust_elasticity_certificate")
    if not isinstance(elasticity_curvature_certificate,
                      bool):
        raise ValueError(
            "elasticity_curvature_certificate "
            "must be a bool")
    if elasticity_curvature_certificate and \
            not unit_elastic_point_certificate:
        raise ValueError(
            "elasticity_curvature_certificate needs "
            "unit_elastic_point_certificate")
    if not isinstance(turning_point_curvature_certificate,
                      bool):
        raise ValueError(
            "turning_point_curvature_certificate "
            "must be a bool")
    if turning_point_curvature_certificate and \
            not elasticity_curvature_certificate:
        raise ValueError(
            "turning_point_curvature_certificate needs "
            "elasticity_curvature_certificate")
    if not isinstance(transition_width_certificate,
                      bool):
        raise ValueError(
            "transition_width_certificate "
            "must be a bool")
    if transition_width_certificate and \
            not turning_point_curvature_certificate:
        raise ValueError(
            "transition_width_certificate needs "
            "turning_point_curvature_certificate")
    if not isinstance(transition_skew_certificate,
                      bool):
        raise ValueError(
            "transition_skew_certificate "
            "must be a bool")
    if transition_skew_certificate and \
            not transition_width_certificate:
        raise ValueError(
            "transition_skew_certificate needs "
            "transition_width_certificate")
    if not isinstance(wide_window_skew_certificate,
                      bool):
        raise ValueError(
            "wide_window_skew_certificate "
            "must be a bool")
    if wide_window_skew_certificate and \
            not transition_skew_certificate:
        raise ValueError(
            "wide_window_skew_certificate needs "
            "transition_skew_certificate")
    if not isinstance(transition_kurtosis_certificate,
                      bool):
        raise ValueError(
            "transition_kurtosis_certificate "
            "must be a bool")
    if transition_kurtosis_certificate and \
            not wide_window_skew_certificate:
        raise ValueError(
            "transition_kurtosis_certificate needs "
            "wide_window_skew_certificate")
    if not isinstance(transition_l_kurtosis_certificate,
                      bool):
        raise ValueError(
            "transition_l_kurtosis_certificate "
            "must be a bool")
    if transition_l_kurtosis_certificate and \
            not transition_kurtosis_certificate:
        raise ValueError(
            "transition_l_kurtosis_certificate needs "
            "transition_kurtosis_certificate")
    if not isinstance(transition_l_skewness_certificate,
                      bool):
        raise ValueError(
            "transition_l_skewness_certificate "
            "must be a bool")
    if transition_l_skewness_certificate and \
            not transition_l_kurtosis_certificate:
        raise ValueError(
            "transition_l_skewness_certificate needs "
            "transition_l_kurtosis_certificate")
    if not isinstance(
            transition_trimmed_l_skewness_certificate,
            bool):
        raise ValueError(
            "transition_trimmed_l_skewness_certificate "
            "must be a bool")
    if transition_trimmed_l_skewness_certificate and \
            not transition_l_skewness_certificate:
        raise ValueError(
            "transition_trimmed_l_skewness_certificate "
            "needs transition_l_skewness_certificate")
    if not isinstance(
            transition_l_ratio_diagram_gap_certificate,
            bool):
        raise ValueError(
            "transition_l_ratio_diagram_gap_certificate "
            "must be a bool")
    if transition_l_ratio_diagram_gap_certificate and \
            not transition_trimmed_l_skewness_certificate:
        raise ValueError(
            "transition_l_ratio_diagram_gap_certificate "
            "needs transition_trimmed_l_skewness_certificate")
    if not isinstance(
            transition_asymmetric_trim_split_certificate,
            bool):
        raise ValueError(
            "transition_asymmetric_trim_split_certificate "
            "must be a bool")
    if transition_asymmetric_trim_split_certificate and \
            not transition_l_ratio_diagram_gap_certificate:
        raise ValueError(
            "transition_asymmetric_trim_split_certificate "
            "needs transition_l_ratio_diagram_gap_certificate")
    if not isinstance(transition_l_cv_certificate, bool):
        raise ValueError(
            "transition_l_cv_certificate must be a bool")
    if transition_l_cv_certificate and \
            not transition_asymmetric_trim_split_certificate:
        raise ValueError(
            "transition_l_cv_certificate needs "
            "transition_asymmetric_trim_split_certificate")
    if not isinstance(transition_tau5_certificate, bool):
        raise ValueError(
            "transition_tau5_certificate must be a bool")
    if transition_tau5_certificate and \
            not transition_l_cv_certificate:
        raise ValueError(
            "transition_tau5_certificate needs "
            "transition_l_cv_certificate")
    if not isinstance(transition_filliben_ppcc_certificate, bool):
        raise ValueError(
            "transition_filliben_ppcc_certificate must be a bool")
    if transition_filliben_ppcc_certificate and \
            not transition_tau5_certificate:
        raise ValueError(
            "transition_filliben_ppcc_certificate needs "
            "transition_tau5_certificate")
    if not isinstance(transition_shapiro_wilk_certificate, bool):
        raise ValueError(
            "transition_shapiro_wilk_certificate must be a bool")
    if transition_shapiro_wilk_certificate and \
            not transition_filliben_ppcc_certificate:
        raise ValueError(
            "transition_shapiro_wilk_certificate needs "
            "transition_filliben_ppcc_certificate")
    if not isinstance(transition_shapiro_francia_certificate, bool):
        raise ValueError(
            "transition_shapiro_francia_certificate must be a bool")
    if transition_shapiro_francia_certificate and \
            not transition_shapiro_wilk_certificate:
        raise ValueError(
            "transition_shapiro_francia_certificate needs "
            "transition_shapiro_wilk_certificate")
    if not isinstance(transition_anderson_darling_certificate, bool):
        raise ValueError(
            "transition_anderson_darling_certificate must be a bool")
    if transition_anderson_darling_certificate and \
            not transition_shapiro_francia_certificate:
        raise ValueError(
            "transition_anderson_darling_certificate needs "
            "transition_shapiro_francia_certificate")
    _validate_half_life(half_life_days)
    sessions = [list(s) for s in sessions]
    sessions.sort(key=lambda evs: min((e.ts for e in evs),
                                      default=0.0))
    outcomes = list(outcomes)
    # Double faults: sources refuted by verified outcomes at
    # the same timestamp failed one verified event together.
    # Outcomes without a timestamp cannot prove coincidence
    # and never pair. Sorted for as-of counting per session.
    refuted_at = {}
    for o in outcomes:
        if not o["verified"] and o.get("ts"):
            refuted_at.setdefault(o["ts"], set()).add(o["source"])
    fault_events = []  # (ts, frozenset({a, b}))
    for ts, sources in refuted_at.items():
        ordered = sorted(sources)
        for i, a in enumerate(ordered):
            for b in ordered[i + 1:]:
                fault_events.append((ts, frozenset((a, b))))
    fault_events.sort(key=lambda item: item[0])
    # Verified outcome events for the coincidence baseline:
    # sources sharing a timestamp were exposed to one event,
    # whatever their verdicts. Refuted wins a duplicate.
    outcome_events = {}
    for o in outcomes:
        if o.get("ts"):
            ev = outcome_events.setdefault(o["ts"], {})
            ev[o["source"]] = ev.get(o["source"], False) \
                or not o["verified"]
    outcome_events = sorted(outcome_events.items())
    if now is None:
        stamps = [e.ts for s in sessions for e in s]
        stamps += [o.get("ts") or 0 for o in outcomes]
        now = max(stamps) if stamps else time.time()
    from .fusion import fuse, shapley_sense_credit  # late import
    totals = {}
    dissent_pairs = {}  # frozenset({a,b}) -> conflict sessions

    def slot(source):
        return totals.setdefault(source, {
            "agreements": 0.0, "conflicts": 0.0, "sessions": 0,
            "outcomes": 0, "last_seen": None, "first_seen": None,
            "modalities": set(), "labels": set(), "partners": set(),
            "conf_sum": 0.0, "conf_count": 0,
            "verified_outcomes": 0, "unique_credit": 0.0,
            "partner_sessions": {}, "partner_paid": {},
            "diverse_credit": 0.0, "co_sessions": {},
            "standing_paid": {}, "standing_credit": 0.0,
            "standing_weights": {},
            "seeded_paid": {}, "seeded_credit": 0.0,
            "seeded_weights": {}, "substance_total": 0.0,
            "co_substance": {},
            "witness_paid": {}, "witness_credit": 0.0,
            "witness_weights": {}, "witness_counts": {},
            "witness_substance_total": 0.0,
            "co_witness_substance": {},
            "corr_paid": {}, "corr_credit": 0.0,
            "corr_weights": {}, "corr_rho": {},
            "corr_n_eff": {}, "corr_witness_sessions": {},
            "corr_corr_sum": 0.0, "corr_other_sum": 0.0,
            "corr_sessions": 0, "co_corr": {},
            "dissent_paid": {}, "dissent_credit": 0.0,
            "dissent_weights": {}, "dissent_rho": {},
            "dissent_n_eff": {}, "dissent_counts": {},
            "co_dissent": {},
            "claw_paid": {}, "claw_credit": 0.0,
            "claw_weights": {}, "claw_rho": {},
            "claw_n_eff": {}, "claw_counts": {},
            "co_claw": {},
            "exp_paid": {}, "exp_credit": 0.0,
            "exp_weights": {}, "exp_rho": {},
            "exp_n_eff": {}, "exp_counts": {},
            "co_exp": {},
            "strat_paid": {}, "strat_credit": 0.0,
            "strat_weights": {}, "strat_rho": {},
            "strat_n_eff": {}, "strat_counts": {},
            "strat_bands": {}, "co_strat": {},
            "soft_paid": {}, "soft_credit": 0.0,
            "soft_weights": {}, "soft_rho": {},
            "soft_n_eff": {}, "soft_counts": {},
            "soft_bands": {}, "soft_entropy": {},
            "co_soft": {},
            "split_paid": {}, "split_credit": 0.0,
            "split_weights": {}, "split_rho": {},
            "split_n_eff": {}, "split_counts": {},
            "split_correction": {}, "split_entropy": {},
            "co_split": {},
            "kish_paid": {}, "kish_credit": 0.0,
            "kish_weights": {}, "kish_rho": {},
            "kish_n_eff": {}, "kish_counts": {},
            "kish_bands": {}, "kish_band_n_eff": {},
            "kish_raw_counts": {},
            "kish_entropy": {}, "co_kish": {},
            "overlap_paid": {}, "overlap_credit": 0.0,
            "overlap_weights": {}, "overlap_rho": {},
            "overlap_n_eff": {}, "overlap_counts": {},
            "overlap_coefficient": {},
            "overlap_raw_counts": {},
            "overlap_pooled_counts": {},
            "overlap_separation": {},
            "overlap_separation_effective": {},
            "overlap_separation_n_h": {},
            "overlap_separation_n_info": {},
            "overlap_separation_mass_threshold": {},
            "overlap_separation_pooled_shrunk": {},
            "overlap_separation_known_exposure": {},
            "overlap_separation_pooled_known": {},
            "overlap_separation_unknown_share": {},
            "overlap_separation_priced_pooled": {},
            "overlap_separation_unknown_rate": {},
            "overlap_separation_solo_shadow": {},
            "overlap_separation_discordant_asymmetry": {},
            "overlap_separation_sign_evidence": {},
            "overlap_separation_mid_p_sign_evidence": {},
            "overlap_separation_prior_sensitivity_sign_evidence": {},
            "overlap_separation_prior_gap": {},
            "overlap_separation_epsilon_contamination_sign_evidence": {},
            "overlap_separation_contamination_gap": {},
            "overlap_separation_contamination_breakdown": {},
            "overlap_separation_maximum_bias_area": {},
            "overlap_separation_maximum_bias_gap": {},
            "overlap_separation_gross_error_sensitivity": {},
            "overlap_separation_evidence_half_life": {},
            "overlap_separation_distrust_elasticity": {},
            "overlap_separation_unit_elastic_point": {},
            "overlap_separation_elasticity_curvature": {},
            "overlap_separation_turning_point_curvature": {},
            "overlap_separation_transition_width": {},
            "overlap_separation_transition_skew": {},
            "overlap_separation_wide_window_skew": {},
            "overlap_separation_transition_kurtosis": {},
            "overlap_separation_transition_l_kurtosis": {},
            "overlap_separation_transition_l_skewness": {},
            "overlap_separation_transition_trimmed_l_skewness": {},
            "overlap_separation_transition_l_ratio_diagram_gap": {},
            "overlap_separation_transition_asymmetric_trim_split": {},
            "overlap_separation_transition_l_cv": {},
            "overlap_separation_transition_tau5": {},
            "overlap_separation_transition_filliben_ppcc": {},
            "overlap_separation_transition_shapiro_wilk": {},
            "overlap_separation_transition_shapiro_francia": {},
            "overlap_separation_transition_anderson_darling": {},
            "overlap_blend_weight": {},
            "overlap_entropy": {}, "co_overlap": {}})

    for session_idx, events in enumerate(sessions):
        if not events:
            continue
        by_id = {e.id: e for e in events}
        for e in events:
            t = slot(e.source)
            t["last_seen"] = max(t["last_seen"] or 0, e.ts)
            t["first_seen"] = e.ts if t["first_seen"] is None \
                else min(t["first_seen"], e.ts)
            t["modalities"].add(e.modality.value)
            t["labels"].add(e.label)
            t["conf_sum"] += e.confidence
            t["conf_count"] += 1
        seen_sources = {e.source for e in events}
        # Standing is read as-of this session: snapshot prior
        # session counts before this session increments them.
        prior_sessions = {s: slot(s)["sessions"]
                          for s in seen_sources}
        prior_substance = {s: slot(s)["substance_total"]
                           for s in seen_sources}
        prior_co_substance = {s: dict(slot(s)["co_substance"])
                              for s in seen_sources}
        prior_witness_substance = {
            s: slot(s)["witness_substance_total"]
            for s in seen_sources}
        prior_co_witness = {
            s: dict(slot(s)["co_witness_substance"])
            for s in seen_sources}
        prior_corr = {s: _correlation_stats(slot(s))
                      for s in seen_sources}
        prior_co_corr = {s: dict(slot(s)["co_corr"])
                         for s in seen_sources}
        prior_dissent = {s: _correlation_stats(
            slot(s), dissent_pairs) for s in seen_sources}
        prior_co_dissent = {s: dict(slot(s)["co_dissent"])
                            for s in seen_sources}
        prior_dissent_counts = {
            s: sum(len(dissent_pairs.get(
                frozenset((a, b)), ()))
                for i, a in enumerate(
                    slot(s)["corr_witness_sessions"])
                for b in list(
                    slot(s)["corr_witness_sessions"])[i + 1:])
            for s in seen_sources}
        # Double faults as-of this session: only verified
        # coincident failures journaled by session start claw
        # back relief priced now, never retroactively.
        session_start = min(e.ts for e in events)
        fault_counts = {}
        for ts, pair in fault_events:
            if ts > session_start:
                break
            fault_counts[pair] = fault_counts.get(pair, 0) + 1
        prior_claw = {s: _correlation_stats(
            slot(s), dissent_pairs, fault_counts)
            for s in seen_sources}
        prior_co_claw = {s: dict(slot(s)["co_claw"])
                         for s in seen_sources}
        prior_fault_counts = {
            s: sum(fault_counts.get(frozenset((a, b)), 0)
                   for i, a in enumerate(
                       slot(s)["corr_witness_sessions"])
                   for b in list(
                       slot(s)["corr_witness_sessions"])[i + 1:])
            for s in seen_sources}
        # Expected coincidence as-of this session: per pair,
        # exposure/refutations over shared verified events;
        # only faults above the shrunk base-rate expectation
        # claw back dissent credit.
        pair_stats = {}
        band_stats = {}  # pair -> band -> [exposed, ref_a, ref_b]
        unknown_2x2 = {}  # pair -> [joint, solo_a, solo_b, clean]
        soft_stats = {}  # same, fractional membership
        soft_entropy = {}  # pair -> [entropy sum, known events]
        soft_split = {}  # pair -> sum of w(1-w), known events
        soft_split_band = {}  # pair -> band -> sum share(1-share)
        soft_overlap = {}  # pair -> [sum min(w,1-w), known]
        for ts, ev in outcome_events:
            if ts > session_start:
                break
            ordered = sorted(ev)
            for i, a in enumerate(ordered):
                for b in ordered[i + 1:]:
                    pair = frozenset((a, b))
                    st = pair_stats.setdefault(pair, [0, 0, 0])
                    st[0] += 1
                    st[1] += 1 if ev[a] else 0
                    st[2] += 1 if ev[b] else 0
                    # Difficulty is leave-pair-out: the pair's
                    # own verdicts never label its event hard.
                    others = [x for x in ordered
                              if x != a and x != b]
                    if not others:
                        band = "unknown"
                    elif (sum(1 for x in others if ev[x])
                            / len(others)) < 1.0 / 3.0:
                        band = "easy"
                    else:
                        band = "hard"
                    bst = band_stats.setdefault(
                        pair, {}).setdefault(band, [0, 0, 0])
                    bst[0] += 1
                    bst[1] += 1 if ev[a] else 0
                    bst[2] += 1 if ev[b] else 0
                    if band == "unknown":
                        cell = unknown_2x2.setdefault(
                            pair, [0, 0, 0, 0])
                        cell[(0 if ev[a] and ev[b] else
                              1 if ev[a] else
                              2 if ev[b] else 3)] += 1
                    # Soft twin: easy membership 1 at
                    # d <= 1/6, 0 at d >= 1/2, linear
                    # between (50/50 at the old 1/3 edge);
                    # memberships sum to 1 per event.
                    if band == "unknown":
                        shares = (("unknown", 1.0),)
                    else:
                        d = (sum(1 for x in others if ev[x])
                             / len(others))
                        easy_w = min(1.0, max(
                            0.0, (0.5 - d) * 3.0))
                        shares = (("easy", easy_w),
                                  ("hard", 1.0 - easy_w))
                        ent = soft_entropy.setdefault(
                            pair, [0.0, 0])
                        if 0.0 < easy_w < 1.0:
                            ent[0] += -(
                                easy_w * math.log2(easy_w)
                                + (1.0 - easy_w) * math.log2(
                                    1.0 - easy_w))
                        ent[1] += 1
                        soft_split[pair] = soft_split.get(
                            pair, 0.0) + easy_w * (1.0 - easy_w)
                        ov = soft_overlap.setdefault(
                            pair, [0.0, 0])
                        ov[0] += min(easy_w, 1.0 - easy_w)
                        ov[1] += 1
                    for sband, share in shares:
                        if sband != "unknown":
                            sb = soft_split_band.setdefault(
                                pair, {})
                            sb[sband] = sb.get(sband, 0.0) \
                                + share * (1.0 - share)
                        if share <= 0.0:
                            continue
                        sst = soft_stats.setdefault(
                            pair, {}).setdefault(
                                sband, [0.0, 0.0, 0.0])
                        sst[0] += share
                        sst[1] += share if ev[a] else 0.0
                        sst[2] += share if ev[b] else 0.0
        excess_counts, expected_counts = {}, {}
        strat_excess, strat_expected, strat_bands = {}, {}, {}
        soft_excess, soft_expected, soft_bands = {}, {}, {}
        split_excess, split_expected = {}, {}
        split_correction = {}
        kish_excess, kish_expected, kish_bands = {}, {}, {}
        kish_band_n_eff = {}
        kish_raw_expected = {}
        overlap_excess, overlap_expected = {}, {}
        overlap_coefficient, overlap_raw_expected = {}, {}
        overlap_pooled_expected = {}
        overlap_separation, overlap_blend_weight = {}, {}
        overlap_sep_eff, overlap_sep_n_h = {}, {}
        overlap_sep_n_info = {}
        overlap_sep_threshold = {}
        overlap_sep_pooled_shrunk = {}
        overlap_sep_known_exposure = {}
        overlap_sep_pooled_known = {}
        overlap_sep_unknown_share = {}
        overlap_sep_priced_pooled = {}
        overlap_sep_unknown_rate = {}
        overlap_sep_solo_shadow = {}
        overlap_sep_asymmetry = {}
        overlap_sep_sign_evidence = {}
        overlap_sep_mid_p_sign_evidence = {}
        overlap_sep_prior_sensitivity = {}
        overlap_sep_prior_gap = {}
        overlap_sep_epsilon_contamination = {}
        overlap_sep_contamination_gap = {}
        overlap_sep_contamination_breakdown = {}
        overlap_sep_maximum_bias_area = {}
        overlap_sep_maximum_bias_gap = {}
        overlap_sep_gross_error_sensitivity = {}
        overlap_sep_evidence_half_life = {}
        overlap_sep_distrust_elasticity = {}
        overlap_sep_unit_elastic_point = {}
        overlap_sep_elasticity_curvature = {}
        overlap_sep_turning_point_curvature = {}
        overlap_sep_transition_width = {}
        overlap_sep_transition_skew = {}
        overlap_sep_wide_window_skew = {}
        overlap_sep_transition_kurtosis = {}
        overlap_sep_transition_l_kurtosis = {}
        overlap_sep_transition_l_skewness = {}
        overlap_sep_transition_trimmed_l_skewness = {}
        overlap_sep_transition_l_ratio_diagram_gap = {}
        overlap_sep_transition_asymmetric_trim_split = {}
        overlap_sep_transition_l_cv = {}
        overlap_sep_transition_tau5 = {}
        overlap_sep_transition_filliben_ppcc = {}
        overlap_sep_transition_shapiro_wilk = {}
        overlap_sep_transition_shapiro_francia = {}
        overlap_sep_transition_anderson_darling = {}
        for pair, (exposed, ref_a, ref_b) in \
                pair_stats.items():
            expected = (ref_a * ref_b / exposed
                        * exposed / (exposed + 2.0))
            expected_counts[pair] = expected
            excess_counts[pair] = max(
                0.0, fault_counts.get(pair, 0) - expected)
            # Stratified: per-band expected, shrunk per band;
            # thin bands (<2 exposed) and unknown difficulty
            # contribute the pooled per-event rate.
            pooled_rate = expected / exposed if exposed else 0.0
            bands = {"easy": 0.0, "hard": 0.0, "unknown": 0.0}
            for band, (b_exp, b_a, b_b) in \
                    band_stats.get(pair, {}).items():
                if band == "unknown" or b_exp < 2:
                    bands[band] += pooled_rate * b_exp
                else:
                    bands[band] += (b_a * b_b / b_exp
                                    * b_exp / (b_exp + 2.0))
            strat_bands[pair] = bands
            strat_expected[pair] = sum(bands.values())
            strat_excess[pair] = max(
                0.0, fault_counts.get(pair, 0)
                - strat_expected[pair])
            # Soft twin: same per-band formula on fractional
            # exposed/refuted; thin fractional bands and
            # unknown difficulty at the pooled per-event rate.
            sbands = {"easy": 0.0, "hard": 0.0, "unknown": 0.0}
            for band, (b_exp, b_a, b_b) in \
                    soft_stats.get(pair, {}).items():
                if band == "unknown" or b_exp < 2:
                    sbands[band] += pooled_rate * b_exp
                else:
                    sbands[band] += (b_a * b_b / b_exp
                                     * b_exp / (b_exp + 2.0))
            soft_bands[pair] = sbands
            soft_expected[pair] = sum(sbands.values())
            soft_excess[pair] = max(
                0.0, fault_counts.get(pair, 0)
                - soft_expected[pair])
            # Split-dilution correction: co-membership
            # covariance w(1-w) x pooled rate, capped so
            # corrected expected never exceeds stratified
            # (never more relief than stratified); zero
            # when soft already sits above stratified.
            raw_correction = (soft_split.get(pair, 0.0)
                              * pooled_rate)
            correction = max(0.0, min(
                raw_correction,
                strat_expected[pair] - soft_expected[pair]))
            split_correction[pair] = correction
            split_expected[pair] = (soft_expected[pair]
                                    + correction)
            split_excess[pair] = max(
                0.0, fault_counts.get(pair, 0)
                - split_expected[pair])
            # Kish-deflated twin: per-band n_eff = exposed
            # minus co-membership mass; n_eff drives the
            # thin-band fallback and the shrink. Dilution
            # correction on top, floored at split expected.
            kbands = {"easy": 0.0, "hard": 0.0,
                      "unknown": 0.0}
            k_neff = {"easy": 0.0, "hard": 0.0,
                      "unknown": 0.0}
            for band, (b_exp, b_a, b_b) in \
                    soft_stats.get(pair, {}).items():
                n_eff = b_exp - soft_split_band.get(
                    pair, {}).get(band, 0.0)
                k_neff[band] = max(0.0, n_eff)
                if band == "unknown" or n_eff < 2:
                    kbands[band] += pooled_rate * b_exp
                else:
                    kbands[band] += (b_a * b_b / b_exp
                                     * n_eff / (n_eff + 2.0))
            kish_bands[pair] = kbands
            kish_band_n_eff[pair] = k_neff
            kish_raw = sum(kbands.values())
            kish_corr = max(0.0, min(
                raw_correction,
                strat_expected[pair] - kish_raw))
            kish_raw_expected[pair] = kish_raw + kish_corr
            kish_expected[pair] = max(
                split_expected[pair], kish_raw + kish_corr)
            kish_excess[pair] = max(
                0.0, fault_counts.get(pair, 0)
                - kish_expected[pair])
            # Band-overlap blend: near-copy bands earn
            # nothing over pooled. o = 2 x mean min(w,1-w)
            # over known events; raw blends kish toward
            # pooled, floored at split, capped at
            # stratified (cap never below the floor).
            ov_sum, ov_n = soft_overlap.get(pair, [0.0, 0])
            coeff = 2.0 * ov_sum / ov_n if ov_n else 0.0
            overlap_coefficient[pair] = coeff
            overlap_pooled_expected[pair] = expected
            # Separation: relative gap between kish
            # per-event band rates. One band absent or
            # both rates zero -> sep 0 (no separation
            # evidence); no known events -> weight 0.
            rates = {}
            for band in ("easy", "hard"):
                b_exp = soft_stats.get(pair, {}).get(
                    band, [0.0])[0]
                if b_exp > 0:
                    rates[band] = kbands[band] / b_exp
            if len(rates) == 2 and sum(rates.values()) > 0:
                sep = (abs(rates["easy"] - rates["hard"])
                       / sum(rates.values()))
            else:
                sep = 0.0
            overlap_separation[pair] = sep
            # Evidence weight: harmonic mean of kish band
            # n_eff, thinner band dominates; sep shrinks
            # by n_h/(n_h+2) so thin bands cannot fake
            # full separation on luck.
            n_easy = k_neff.get("easy", 0.0)
            n_hard = k_neff.get("hard", 0.0)
            if ov_n and n_easy > 0 and n_hard > 0:
                n_h = 2.0 / (1.0 / n_easy + 1.0 / n_hard)
            else:
                n_h = 0.0
            overlap_sep_n_h[pair] = n_h
            # Rate-variance pricing: relative gaps on
            # near-zero rate mass are weak evidence
            # (relative SE explodes as p -> 0), so the
            # evidence count scales by m/(m+0.1).
            mass = sum(rates.values()) \
                if len(rates) == 2 else 0.0
            # Pooled-relative threshold: adapt to the
            # journal's own sparsity, capped at the
            # absolute 0.1, floored at 0.02.
            # Shrunk-pooled: pooled from few exposed is
            # noisy; shrink toward the 0.1 prior with
            # k=2 pseudo-exposures before pricing t.
            # Known-exposure weight: unknown-difficulty
            # events say nothing about separation, so
            # only ov_n earns relief when on.
            shrink_n = (ov_n
                        if known_exposure_shrink_weight
                        else exposed)
            # Known-only pooled: same expected-
            # coincidence shrink over known-difficulty
            # events only; unknown padding dilutes
            # neither numerator nor denominator.
            k_exp = sum(band_stats.get(pair, {}).get(
                band, [0, 0, 0])[0]
                for band in ("easy", "hard"))
            k_a = sum(band_stats.get(pair, {}).get(
                band, [0, 0, 0])[1]
                for band in ("easy", "hard"))
            k_b = sum(band_stats.get(pair, {}).get(
                band, [0, 0, 0])[2]
                for band in ("easy", "hard"))
            pooled_known = (
                k_a * k_b / k_exp / (k_exp + 2.0)
                if k_exp else 0.1)
            overlap_sep_pooled_known[pair] = \
                pooled_known
            # Missingness-share priced prior: the
            # unknown pattern is priced at the 0.1
            # prior, weighted by its share, instead
            # of excluded free (pattern-mixture).
            unknown_share = ((exposed - k_exp) / exposed
                             if exposed else 0.0)
            # Unknown-pattern fault delta: verdicts in
            # the unknown band are observed even though
            # difficulty is not, so price that pattern
            # at max(prior, its own shrunk coincidence
            # rate) instead of the flat prior alone.
            u_exp, u_a, u_b = band_stats.get(
                pair, {}).get("unknown", [0, 0, 0])
            unknown_rate = (u_a * u_b / u_exp
                            / (u_exp + 2.0)
                            if u_exp else 0.0)
            overlap_sep_unknown_rate[pair] = \
                unknown_rate
            # One-sided unknown shadow: solo faulting
            # with a clean partner is discordant-pair
            # evidence; price it at half weight, joint
            # faults zero the partner-clean share.
            solo_shadow = (
                max(u_a, u_b) / (u_exp + 2.0)
                * (1.0 - min(u_a, u_b) / u_exp)
                if u_exp else 0.0)
            # Discordant asymmetry: exact solo split
            # b/c from the unknown 2x2; only imbalance
            # over the fair-coin split is one-sided.
            _, solo_a, solo_b, _ = unknown_2x2.get(
                pair, [0, 0, 0, 0])
            discordant = solo_a + solo_b
            asymmetry = (abs(solo_a - solo_b) / discordant
                         if discordant else 0.0)
            overlap_sep_asymmetry[pair] = asymmetry
            # Exact sign evidence: w = 1 - exact
            # two-sided sign p over discordant pairs.
            sign_evidence = 0.0
            if discordant:
                k = min(solo_a, solo_b)
                logs = [math.lgamma(discordant + 1)
                        - math.lgamma(i + 1)
                        - math.lgamma(discordant - i + 1)
                        - discordant * math.log(2.0)
                        for i in range(k + 1)]
                top = max(logs)
                tail = math.exp(top) * sum(
                    math.exp(x - top) for x in logs)
                sign_evidence = 1.0 - min(1.0, 2.0 * tail)
            overlap_sep_sign_evidence[pair] = \
                sign_evidence
            # Mid-p sign evidence: half the observed
            # mass, m >= 3 floor keeps exact w below.
            mid_p_sign_evidence = sign_evidence
            if discordant >= 3:
                k = min(solo_a, solo_b)
                logs = [math.lgamma(discordant + 1)
                        - math.lgamma(i + 1)
                        - math.lgamma(discordant - i + 1)
                        - discordant * math.log(2.0)
                        for i in range(k + 1)]
                top = max(logs)
                masses = [math.exp(x - top)
                          for x in logs]
                scale = math.exp(top)
                below = scale * sum(masses[:-1])
                at_k = scale * masses[-1]
                mid_p_sign_evidence = 1.0 - min(
                    1.0, 2.0 * (below + 0.5 * at_k))
            overlap_sep_mid_p_sign_evidence[pair] = \
                mid_p_sign_evidence
            # Prior-sensitivity sign evidence: price by
            # the min over symmetric Beta(a, a) priors,
            # a in {0.5, 1, 2}; m >= 3 floor keeps the
            # mid-p w below, gap is the class spread.
            prior_sensitivity = mid_p_sign_evidence
            prior_gap = 0.0
            if discordant >= 3:
                hi = max(solo_a, solo_b)
                lo = min(solo_a, solo_b)
                class_w = [
                    2.0 * (1.0 - _beta_cdf_half(
                        a + hi, a + lo)) - 1.0
                    for a in (0.5, 1.0, 2.0)]
                prior_sensitivity = max(
                    0.0, min(class_w))
                prior_gap = max(class_w) - min(class_w)
            overlap_sep_prior_sensitivity[pair] = \
                prior_sensitivity
            overlap_sep_prior_gap[pair] = prior_gap
            # Epsilon-contamination sign evidence: worst
            # q is a point mass at theta = 1/2; price by
            # min(robust w, contamination w), eps = 0.1,
            # m >= 3 floor keeps prior-sensitivity below.
            epsilon_contamination = prior_sensitivity
            contamination_gap = 0.0
            contamination_breakdown = 0.0
            maximum_bias_area = epsilon_contamination
            maximum_bias_gap = 0.0
            gross_error_sensitivity = 0.0
            evidence_half_life = 0.0
            distrust_elasticity = 0.0
            unit_elastic_point = 0.0
            elasticity_curvature = 0.0
            turning_point_curvature = 0.0
            transition_width = 0.0
            transition_skew = 0.0
            wide_window_skew = 0.0
            transition_kurtosis = 0.0
            transition_l_kurtosis = 0.0
            transition_l_skewness = 0.0
            transition_trimmed_l_skewness = 0.0
            transition_l_ratio_diagram_gap = 0.0
            transition_asymmetric_trim_split = 0.0
            transition_l_cv = 0.0
            transition_tau5 = 0.0
            transition_filliben_ppcc = 0.0
            transition_shapiro_wilk = 0.0
            transition_shapiro_francia = 0.0
            transition_anderson_darling = 0.0
            if discordant >= 3:
                hi = max(solo_a, solo_b)
                lo = min(solo_a, solo_b)
                p_uniform = 1.0 - _beta_cdf_half(
                    1 + hi, 1 + lo)
                log_beta = (math.lgamma(hi + 1)
                            + math.lgamma(lo + 1)
                            - math.lgamma(discordant + 2))
                log_ratio = (math.log(0.1 / 0.9)
                             - discordant * math.log(2.0)
                             - log_beta)
                ratio = math.exp(min(700.0, log_ratio))
                w_contaminated = max(
                    0.0,
                    2.0 * p_uniform / (1.0 + ratio) - 1.0)
                epsilon_contamination = min(
                    prior_sensitivity, w_contaminated)
                contamination_gap = (
                    prior_sensitivity
                    - epsilon_contamination)
                # Breakdown certificate: smallest eps
                # pushing contamination w to 0.5.
                r_break = p_uniform / 0.75 - 1.0
                if r_break > 0.0:
                    log_odds = (math.log(r_break)
                                + log_beta
                                + discordant
                                * math.log(2.0))
                    contamination_breakdown = (
                        1.0 / (1.0 + math.exp(
                            -min(700.0, log_odds)))
                        if log_odds > -700.0 else 0.0)
                # Maximum-bias area: mean of w(eps) over
                # eps in [0, 1/2], closed form. w(eps) =
                # max(0, (p - q eps)/(1 + r eps)) with
                # p = 2 P_U - 1, K = 1/(2^m B), q = p+K,
                # r = K - 1; clip at numerator zero.
                p_area = 2.0 * p_uniform - 1.0
                if p_area > 0.0:
                    log_k = (-discordant * math.log(2.0)
                             - log_beta)
                    k_area = math.exp(min(700.0, log_k))
                    q_area = p_area + k_area
                    r_area = k_area - 1.0
                    e_top = min(0.5, p_area / q_area)
                    if abs(r_area * e_top) < 1e-4:
                        # Series: (p - q e)(1 - r e + ...)
                        integral = (
                            p_area * e_top
                            - (q_area + p_area * r_area)
                            * e_top ** 2 / 2.0
                            + (q_area * r_area
                               + p_area * r_area ** 2)
                            * e_top ** 3 / 3.0)
                    else:
                        integral = (
                            -q_area / r_area * e_top
                            + (p_area + q_area / r_area)
                            / r_area
                            * math.log1p(r_area * e_top))
                    maximum_bias_area = min(
                        epsilon_contamination,
                        max(0.0, 2.0 * integral))
                    # Gross-error sensitivity: -w'(0).
                    gross_error_sensitivity = (
                        2.0 * p_uniform * k_area)
                    # Evidence half-life: eps halving w,
                    # (p - q e)/(1 + r e) = p/2 closed form.
                    evidence_half_life = (
                        p_area / (2.0 * q_area
                                  + p_area * r_area))
                    # Distrust elasticity at eps=0.1:
                    # -eps w'(eps)/w(eps), 0 if w=0 there.
                    w_slice = ((p_area - 0.1 * q_area)
                               / (1.0 + 0.1 * r_area))
                    if w_slice > 0.0:
                        distrust_elasticity = (
                            0.1 * gross_error_sensitivity
                            / ((1.0 + 0.1 * r_area) ** 2
                               * w_slice))
                    # Unit-elastic point: eta(eps_1) = 1,
                    # stable root p/(q + sqrt(q*gamma)).
                    unit_elastic_point = (
                        p_area / (q_area + math.sqrt(
                            q_area
                            * gross_error_sensitivity)))
                    # Elasticity curvature at eps=0.1:
                    # d ln eta / d ln eps, 0 if w=0 there.
                    if w_slice > 0.0:
                        elasticity_curvature = (
                            1.0 - 0.1 * r_area
                            / (1.0 + 0.1 * r_area)
                            + 0.1 * q_area
                            / (p_area - 0.1 * q_area))
                    # Turning-point curvature: kappa at
                    # eps_1 (always below p/q, so the
                    # denominator stays positive).
                    turning_point_curvature = (
                        1.0 - unit_elastic_point * r_area
                        / (1.0 + unit_elastic_point
                           * r_area)
                        + unit_elastic_point * q_area
                        / (p_area - unit_elastic_point
                           * q_area))
                    # Transition width: ln ratio of
                    # eps where eta = 2 vs eta = 0.5,
                    # roots of t(1+re)(p-qe) = gamma e
                    # in (0, p/q).
                    eps_cross = []
                    for t_level in (0.25, 0.5, 2.0, 4.0):
                        a_q = -t_level * r_area * q_area
                        b_q = (t_level * (p_area * r_area
                                          - q_area)
                               - gross_error_sensitivity)
                        c_q = t_level * p_area
                        if abs(a_q) < 1e-15:
                            cand_e = [-c_q / b_q]
                        else:
                            disc = math.sqrt(max(
                                0.0, b_q * b_q
                                - 4.0 * a_q * c_q))
                            cand_e = [
                                (-b_q + disc) / (2.0 * a_q),
                                (-b_q - disc) / (2.0 * a_q)]
                        in_range = [
                            e for e in cand_e
                            if 0.0 < e < p_area / q_area]
                        if in_range:
                            eps_cross.append(min(in_range))
                        else:
                            # Strong evidence: roots sit
                            # at eps ~ 1 and the quadratic
                            # cancels; eta is monotone on
                            # (0, p/q), so bisect it.
                            lo_e = 0.0
                            hi_e = p_area / q_area
                            for _ in range(200):
                                mid_e = (lo_e + hi_e) / 2.0
                                eta_e = (
                                    mid_e
                                    * gross_error_sensitivity
                                    / ((1.0 + r_area * mid_e)
                                       * (p_area
                                          - q_area * mid_e)))
                                if eta_e < t_level:
                                    lo_e = mid_e
                                else:
                                    hi_e = mid_e
                            eps_cross.append(
                                (lo_e + hi_e) / 2.0)
                    transition_width = math.log(
                        eps_cross[2] / eps_cross[1])
                    # Transition skew: upper vs lower
                    # half-width around eps_1 in log-eps.
                    lower_half = math.log(
                        unit_elastic_point / eps_cross[1])
                    if lower_half > 0.0:
                        transition_skew = (
                            math.log(eps_cross[2]
                                     / unit_elastic_point)
                            / lower_half)
                    # Wide-window skew: same ratio over
                    # the eta 0.25 -> 4 window (Hinkley/
                    # Kelly widening); S4 < S = asymmetry
                    # grows into the tails.
                    wide_lower = math.log(
                        unit_elastic_point / eps_cross[0])
                    if wide_lower > 0.0:
                        wide_window_skew = (
                            math.log(eps_cross[3]
                                     / unit_elastic_point)
                            / wide_lower)
                    # Transition kurtosis (Moors octile):
                    # outer-layer spreads over middle W.
                    if transition_width > 0.0:
                        transition_kurtosis = (
                            (math.log(eps_cross[3]
                                      / eps_cross[2])
                             + math.log(eps_cross[1]
                                        / eps_cross[0]))
                            / transition_width)
                    # Transition L-kurtosis (Hosking):
                    # crossings as order statistics,
                    # PWM b_r (n=4), tau4=lambda4/lambda2.
                    xs = [math.log(e) for e in eps_cross]
                    b0 = sum(xs) / 4.0
                    b1 = (xs[1] / 3.0 + 2.0 * xs[2] / 3.0
                          + xs[3]) / 4.0
                    b2 = (xs[2] / 3.0 + xs[3]) / 4.0
                    b3 = xs[3] / 4.0
                    lam2 = 2.0 * b1 - b0
                    if lam2 > 0.0:
                        lam4 = (20.0 * b3 - 30.0 * b2
                                + 12.0 * b1 - b0)
                        transition_l_kurtosis = lam4 / lam2
                        lam3 = 6.0 * b2 - 6.0 * b1 + b0
                        transition_l_skewness = lam3 / lam2
                    # Trimmed L-skewness (Elamir &
                    # Seheult): five crossings, trim
                    # both extremes, inner three
                    # (eta .5/1/2) as order statistics,
                    # PWM b_r (n=3).
                    inner = [math.log(eps_cross[1]),
                             math.log(unit_elastic_point),
                             math.log(eps_cross[2])]
                    ib0 = sum(inner) / 3.0
                    ib1 = (inner[1] / 2.0
                           + inner[2]) / 3.0
                    ib2 = inner[2] / 3.0
                    ilam2 = 2.0 * ib1 - ib0
                    if ilam2 > 0.0:
                        transition_trimmed_l_skewness = (
                            (6.0 * ib2 - 6.0 * ib1 + ib0)
                            / ilam2)
                    # L-ratio-diagram gap (Hosking &
                    # Wallis): signed distance of the
                    # (tau3, tau4) point below the
                    # feasible-region floor
                    # tau4 >= (5*tau3^2 - 1)/4.
                    if lam2 > 0.0:
                        transition_l_ratio_diagram_gap = (
                            transition_l_kurtosis
                            - (5.0
                               * transition_l_skewness ** 2
                               - 1.0) / 4.0)
                    # Asymmetric-trim split: TL(1,0)
                    # upper four vs TL(0,1) lower four
                    # of the five crossings, tau3 each
                    # (n=4 PWM), D = upper - lower.
                    five = [xs[0], xs[1],
                            math.log(unit_elastic_point),
                            xs[2], xs[3]]
                    def _tau3(ys):
                        yb0 = sum(ys) / 4.0
                        yb1 = (ys[1] / 3.0
                               + 2.0 * ys[2] / 3.0
                               + ys[3]) / 4.0
                        yb2 = (ys[2] / 3.0 + ys[3]) / 4.0
                        ylam2 = 2.0 * yb1 - yb0
                        if ylam2 <= 0.0:
                            return 0.0
                        return ((6.0 * yb2 - 6.0 * yb1
                                 + yb0) / ylam2)
                    transition_asymmetric_trim_split = (
                        _tau3(five[1:]) - _tau3(five[:4]))
                    # L-CV (Hosking): tau=lambda2/lambda1
                    # on the five eps crossings (positive,
                    # n=5 PWM), in (0,1).
                    eps_five = [eps_cross[0], eps_cross[1],
                                unit_elastic_point,
                                eps_cross[2], eps_cross[3]]
                    eb0 = sum(eps_five) / 5.0
                    eb1 = (eps_five[1] / 4.0
                           + eps_five[2] / 2.0
                           + 3.0 * eps_five[3] / 4.0
                           + eps_five[4]) / 5.0
                    if eb0 > 0.0:
                        transition_l_cv = (
                            (2.0 * eb1 - eb0) / eb0)
                    # Tau5 (Hosking): lambda5/lambda2
                    # on the five log-eps crossings
                    # (n=5 PWM, minimum sample).
                    fb0 = sum(five) / 5.0
                    fb1 = (five[1] / 4.0 + five[2] / 2.0
                           + 3.0 * five[3] / 4.0
                           + five[4]) / 5.0
                    fb2 = (five[2] / 6.0 + five[3] / 2.0
                           + five[4]) / 5.0
                    fb3 = (five[3] / 4.0 + five[4]) / 5.0
                    fb4 = five[4] / 5.0
                    flam2 = 2.0 * fb1 - fb0
                    if flam2 > 0.0:
                        transition_tau5 = (
                            (70.0 * fb4 - 140.0 * fb3
                             + 90.0 * fb2 - 20.0 * fb1
                             + fb0) / flam2)
                    # Filliben PPCC: Pearson r of the
                    # five log-eps crossings against
                    # normal medians M (n=5, mean 0).
                    _med = (-1.128998, -0.485653, 0.0,
                            0.485653, 1.128998)
                    _num = sum((x - fb0) * mi
                               for x, mi
                               in zip(five, _med))
                    _den = math.sqrt(
                        sum((x - fb0) ** 2
                            for x in five)
                        * sum(mi * mi for mi in _med))
                    if _den > 0.0:
                        transition_filliben_ppcc = (
                            _num / _den)
                    # Shapiro-Wilk W: GLS-weighted
                    # twin of PPCC, n=5 coefficients.
                    _a = (-0.6646, -0.2413, 0.0,
                          0.2413, 0.6646)
                    _ss = sum((x - fb0) ** 2
                              for x in five)
                    if _ss > 0.0:
                        transition_shapiro_wilk = (
                            sum(ai * x for ai, x
                                in zip(_a, five)) ** 2
                            / _ss)
                    # Shapiro-Francia W': Blom-score
                    # correlation twin, n=5 scores.
                    _m = (-1.1798, -0.4972, 0.0,
                          0.4972, 1.1798)
                    _ss = sum((x - fb0) ** 2
                              for x in five)
                    if _ss > 0.0:
                        transition_shapiro_francia = (
                            sum(mi * x for mi, x
                                in zip(_m, five)) ** 2
                            / (sum(mi * mi for mi in _m)
                               * _ss))
                    # Anderson-Darling A^2: tail-
                    # weighted EDF lens, standardized
                    # by mean and sample sd (n-1).
                    _ss = sum((x - fb0) ** 2
                              for x in five)
                    if _ss > 0.0:
                        _sd = math.sqrt(_ss / 4.0)
                        _z = sorted((x - fb0) / _sd
                                    for x in five)
                        _phi = [0.5 * (1.0 + math.erf(
                            zi / math.sqrt(2.0)))
                            for zi in _z]
                        transition_anderson_darling = (
                            -5.0 - sum(
                                (2 * i + 1) * (
                                    math.log(_phi[i])
                                    + math.log(
                                        1.0 - _phi[4 - i]))
                                for i in range(5)) / 5.0)
                else:
                    maximum_bias_area = 0.0
                maximum_bias_gap = (
                    epsilon_contamination
                    - maximum_bias_area)
            overlap_sep_epsilon_contamination[pair] = \
                epsilon_contamination
            overlap_sep_contamination_gap[pair] = \
                contamination_gap
            overlap_sep_contamination_breakdown[pair] = \
                contamination_breakdown
            overlap_sep_maximum_bias_area[pair] = \
                maximum_bias_area
            overlap_sep_maximum_bias_gap[pair] = \
                maximum_bias_gap
            overlap_sep_gross_error_sensitivity[pair] = \
                gross_error_sensitivity
            overlap_sep_evidence_half_life[pair] = \
                evidence_half_life
            overlap_sep_distrust_elasticity[pair] = \
                distrust_elasticity
            overlap_sep_unit_elastic_point[pair] = \
                unit_elastic_point
            overlap_sep_elasticity_curvature[pair] = \
                elasticity_curvature
            overlap_sep_turning_point_curvature[pair] = \
                turning_point_curvature
            overlap_sep_transition_width[pair] = \
                transition_width
            overlap_sep_transition_skew[pair] = \
                transition_skew
            overlap_sep_wide_window_skew[pair] = \
                wide_window_skew
            overlap_sep_transition_kurtosis[pair] = \
                transition_kurtosis
            overlap_sep_transition_l_kurtosis[pair] = \
                transition_l_kurtosis
            overlap_sep_transition_l_skewness[pair] = \
                transition_l_skewness
            overlap_sep_transition_trimmed_l_skewness[
                pair] = transition_trimmed_l_skewness
            overlap_sep_transition_l_ratio_diagram_gap[
                pair] = transition_l_ratio_diagram_gap
            overlap_sep_transition_asymmetric_trim_split[
                pair] = transition_asymmetric_trim_split
            overlap_sep_transition_l_cv[pair] = \
                transition_l_cv
            overlap_sep_transition_tau5[pair] = \
                transition_tau5
            overlap_sep_transition_filliben_ppcc[pair] = \
                transition_filliben_ppcc
            overlap_sep_transition_shapiro_wilk[pair] = \
                transition_shapiro_wilk
            overlap_sep_transition_shapiro_francia[pair] = \
                transition_shapiro_francia
            overlap_sep_transition_anderson_darling[pair] = \
                transition_anderson_darling
            if discordant_asymmetry_shadow:
                solo_shadow = (
                    max(solo_a, solo_b) / (u_exp + 2.0)
                    * asymmetry
                    * (maximum_bias_area
                       if maximum_bias_area_shadow
                       else epsilon_contamination
                       if epsilon_contamination_sign_shadow
                       else prior_sensitivity
                       if prior_sensitivity_sign_shadow
                       else mid_p_sign_evidence
                       if mid_p_sign_evidence_shadow
                       else sign_evidence
                       if exact_sign_evidence_shadow
                       else 1.0)
                    if u_exp else 0.0)
            overlap_sep_solo_shadow[pair] = solo_shadow
            priced_unknown = (max(0.1, unknown_rate,
                                  0.5 * solo_shadow)
                              if one_sided_unknown_shadow
                              else max(0.1, unknown_rate)
                              if unknown_pattern_fault_delta
                              else 0.1)
            priced_missing = ((1.0 - unknown_share)
                              * pooled_known
                              + unknown_share
                              * priced_unknown)
            overlap_sep_unknown_share[pair] = \
                unknown_share
            overlap_sep_priced_pooled[pair] = \
                priced_missing
            priced_pooled = (priced_missing
                             if missingness_share_priced_prior
                             else pooled_known
                             if known_only_pooled_rate
                             else pooled_rate)
            pooled_shrunk = ((shrink_n * priced_pooled
                              + 2.0 * 0.1)
                             / (shrink_n + 2.0))
            overlap_sep_pooled_shrunk[pair] = \
                pooled_shrunk
            overlap_sep_known_exposure[pair] = ov_n
            priced_rate = (pooled_shrunk
                           if shrunk_pooled_threshold
                           else pooled_rate)
            threshold = (min(0.1, max(0.02, priced_rate))
                         if pooled_relative_mass_threshold
                         else 0.1)
            overlap_sep_threshold[pair] = threshold
            n_info = n_h * mass / (mass + threshold) \
                if mass > 0 else 0.0
            overlap_sep_n_info[pair] = n_info
            n_used = (n_info
                      if rate_variance_priced_separation
                      else n_h)
            sep_eff = sep * n_used / (n_used + 2.0)
            overlap_sep_eff[pair] = sep_eff
            if separation_weighted_overlap and ov_n:
                used_sep = (sep_eff
                            if evidence_weighted_separation
                            else sep)
                weight = 1.0 - (1.0 - coeff) * used_sep
            else:
                weight = coeff
            overlap_blend_weight[pair] = weight
            raw_blend = ((1.0 - weight) * kish_expected[pair]
                         + weight * expected)
            overlap_raw_expected[pair] = raw_blend
            overlap_expected[pair] = max(
                split_expected[pair],
                min(max(strat_expected[pair],
                        split_expected[pair]), raw_blend))
            overlap_excess[pair] = max(
                0.0, fault_counts.get(pair, 0)
                - overlap_expected[pair])
        prior_exp = {s: _correlation_stats(
            slot(s), dissent_pairs, excess_counts)
            for s in seen_sources}
        prior_co_exp = {s: dict(slot(s)["co_exp"])
                        for s in seen_sources}
        prior_expected_counts = {
            s: sum(expected_counts.get(frozenset((a, b)), 0.0)
                   for i, a in enumerate(
                       slot(s)["corr_witness_sessions"])
                   for b in list(
                       slot(s)["corr_witness_sessions"])[i + 1:])
            for s in seen_sources}
        prior_strat = {s: _correlation_stats(
            slot(s), dissent_pairs, strat_excess)
            for s in seen_sources}
        prior_co_strat = {s: dict(slot(s)["co_strat"])
                          for s in seen_sources}
        prior_soft = {s: _correlation_stats(
            slot(s), dissent_pairs, soft_excess)
            for s in seen_sources}
        prior_co_soft = {s: dict(slot(s)["co_soft"])
                         for s in seen_sources}
        prior_split = {s: _correlation_stats(
            slot(s), dissent_pairs, split_excess)
            for s in seen_sources}
        prior_co_split = {s: dict(slot(s)["co_split"])
                          for s in seen_sources}
        prior_kish = {s: _correlation_stats(
            slot(s), dissent_pairs, kish_excess)
            for s in seen_sources}
        prior_co_kish = {s: dict(slot(s)["co_kish"])
                         for s in seen_sources}
        prior_overlap = {s: _correlation_stats(
            slot(s), dissent_pairs, overlap_excess)
            for s in seen_sources}
        prior_co_overlap = {s: dict(slot(s)["co_overlap"])
                            for s in seen_sources}
        prior_strat_counts = {}
        prior_strat_bands = {}
        prior_soft_counts = {}
        prior_soft_bands = {}
        prior_soft_entropy = {}
        prior_split_counts = {}
        prior_split_correction = {}
        prior_kish_counts = {}
        prior_kish_bands = {}
        prior_kish_band_n_eff = {}
        prior_kish_raw = {}
        prior_overlap_counts = {}
        prior_overlap_coefficient = {}
        prior_overlap_raw = {}
        prior_overlap_pooled = {}
        prior_overlap_separation = {}
        prior_overlap_sep_eff = {}
        prior_overlap_sep_n_h = {}
        prior_overlap_sep_n_info = {}
        prior_overlap_sep_threshold = {}
        prior_overlap_sep_pooled_shrunk = {}
        prior_overlap_sep_known_exposure = {}
        prior_overlap_sep_pooled_known = {}
        prior_overlap_sep_unknown_share = {}
        prior_overlap_sep_priced_pooled = {}
        prior_overlap_sep_unknown_rate = {}
        prior_overlap_sep_solo_shadow = {}
        prior_overlap_sep_asymmetry = {}
        prior_overlap_sep_sign_evidence = {}
        prior_overlap_sep_mid_p_sign_evidence = {}
        prior_overlap_sep_prior_sensitivity = {}
        prior_overlap_sep_prior_gap = {}
        prior_overlap_sep_epsilon_contamination = {}
        prior_overlap_sep_contamination_gap = {}
        prior_overlap_sep_contamination_breakdown = {}
        prior_overlap_sep_maximum_bias_area = {}
        prior_overlap_sep_maximum_bias_gap = {}
        prior_overlap_sep_gross_error_sensitivity = {}
        prior_overlap_sep_evidence_half_life = {}
        prior_overlap_sep_distrust_elasticity = {}
        prior_overlap_sep_unit_elastic_point = {}
        prior_overlap_sep_elasticity_curvature = {}
        prior_overlap_sep_turning_point_curvature = {}
        prior_overlap_sep_transition_width = {}
        prior_overlap_sep_transition_skew = {}
        prior_overlap_sep_wide_window_skew = {}
        prior_overlap_sep_transition_kurtosis = {}
        prior_overlap_sep_transition_l_kurtosis = {}
        prior_overlap_sep_transition_l_skewness = {}
        prior_overlap_sep_transition_trimmed_l_skewness = {}
        prior_overlap_sep_transition_l_ratio_diagram_gap = {}
        prior_overlap_sep_transition_asymmetric_trim_split = {}
        prior_overlap_sep_transition_l_cv = {}
        prior_overlap_sep_transition_tau5 = {}
        prior_overlap_sep_transition_filliben_ppcc = {}
        prior_overlap_sep_transition_shapiro_wilk = {}
        prior_overlap_sep_transition_shapiro_francia = {}
        prior_overlap_sep_transition_anderson_darling = {}
        prior_overlap_weight = {}
        for s in seen_sources:
            witnesses_s = list(
                slot(s)["corr_witness_sessions"])
            pairs_s = [frozenset((a, b)) for i, a in
                       enumerate(witnesses_s)
                       for b in witnesses_s[i + 1:]]
            prior_strat_counts[s] = sum(
                strat_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_strat_bands[s] = {
                band: sum(strat_bands.get(pair, {}).get(
                    band, 0.0) for pair in pairs_s)
                for band in ("easy", "hard", "unknown")}
            prior_soft_counts[s] = sum(
                soft_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_soft_bands[s] = {
                band: sum(soft_bands.get(pair, {}).get(
                    band, 0.0) for pair in pairs_s)
                for band in ("easy", "hard", "unknown")}
            ent_sum = sum(soft_entropy.get(pair, [0.0, 0])[0]
                          for pair in pairs_s)
            ent_n = sum(soft_entropy.get(pair, [0.0, 0])[1]
                        for pair in pairs_s)
            prior_soft_entropy[s] = (ent_sum / ent_n
                                     if ent_n else 0.0)
            prior_split_counts[s] = sum(
                split_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_split_correction[s] = sum(
                split_correction.get(pair, 0.0)
                for pair in pairs_s)
            prior_kish_counts[s] = sum(
                kish_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_kish_bands[s] = {
                band: sum(kish_bands.get(pair, {}).get(
                    band, 0.0) for pair in pairs_s)
                for band in ("easy", "hard", "unknown")}
            prior_kish_band_n_eff[s] = {
                band: sum(kish_band_n_eff.get(pair, {}).get(
                    band, 0.0) for pair in pairs_s)
                for band in ("easy", "hard", "unknown")}
            prior_kish_raw[s] = sum(
                kish_raw_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_overlap_counts[s] = sum(
                overlap_expected.get(pair, 0.0)
                for pair in pairs_s)
            ov_sum = sum(soft_overlap.get(pair, [0.0, 0])[0]
                         for pair in pairs_s)
            ov_n = sum(soft_overlap.get(pair, [0.0, 0])[1]
                       for pair in pairs_s)
            prior_overlap_coefficient[s] = (
                2.0 * ov_sum / ov_n if ov_n else 0.0)
            prior_overlap_raw[s] = sum(
                overlap_raw_expected.get(pair, 0.0)
                for pair in pairs_s)
            prior_overlap_pooled[s] = sum(
                overlap_pooled_expected.get(pair, 0.0)
                for pair in pairs_s)
            # Separation/weight aggregate weighted by
            # known-difficulty count across witness pairs.
            sep_n = sum(soft_overlap.get(pair, [0.0, 0])[1]
                        for pair in pairs_s)
            prior_overlap_separation[s] = (
                sum(overlap_separation.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_weight[s] = (
                sum(overlap_blend_weight.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_eff[s] = (
                sum(overlap_sep_eff.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_n_h[s] = (
                sum(overlap_sep_n_h.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_n_info[s] = (
                sum(overlap_sep_n_info.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_threshold[s] = (
                sum(overlap_sep_threshold.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_pooled_shrunk[s] = (
                sum(overlap_sep_pooled_shrunk.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            prior_overlap_sep_known_exposure[s] = (
                sum(overlap_sep_known_exposure.get(
                    pair, 0)
                    for pair in pairs_s))
            prior_overlap_sep_pooled_known[s] = (
                sum(overlap_sep_pooled_known.get(pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.0)
            # Unknown share weights by exposed, not
            # known: a no-known pair is share 1, not 0.
            exp_n = sum(pair_stats.get(pair, [0])[0]
                        for pair in pairs_s)
            prior_overlap_sep_unknown_share[s] = (
                sum(overlap_sep_unknown_share.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_priced_pooled[s] = (
                sum(overlap_sep_priced_pooled.get(
                        pair, 0.0)
                    * soft_overlap.get(pair, [0.0, 0])[1]
                    for pair in pairs_s) / sep_n
                if sep_n else 0.1)
            prior_overlap_sep_unknown_rate[s] = (
                sum(overlap_sep_unknown_rate.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_solo_shadow[s] = (
                sum(overlap_sep_solo_shadow.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_asymmetry[s] = (
                sum(overlap_sep_asymmetry.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_sign_evidence[s] = (
                sum(overlap_sep_sign_evidence.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_mid_p_sign_evidence[s] = (
                sum(overlap_sep_mid_p_sign_evidence.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_prior_sensitivity[s] = (
                sum(overlap_sep_prior_sensitivity.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_prior_gap[s] = (
                sum(overlap_sep_prior_gap.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_epsilon_contamination[s] = (
                sum(overlap_sep_epsilon_contamination.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_contamination_gap[s] = (
                sum(overlap_sep_contamination_gap.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_contamination_breakdown[s] = (
                sum(overlap_sep_contamination_breakdown.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_maximum_bias_area[s] = (
                sum(overlap_sep_maximum_bias_area.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_maximum_bias_gap[s] = (
                sum(overlap_sep_maximum_bias_gap.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_gross_error_sensitivity[s] = (
                sum(overlap_sep_gross_error_sensitivity.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_evidence_half_life[s] = (
                sum(overlap_sep_evidence_half_life.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_distrust_elasticity[s] = (
                sum(overlap_sep_distrust_elasticity.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_unit_elastic_point[s] = (
                sum(overlap_sep_unit_elastic_point.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_elasticity_curvature[s] = (
                sum(overlap_sep_elasticity_curvature.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_turning_point_curvature[s] = (
                sum(overlap_sep_turning_point_curvature.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_width[s] = (
                sum(overlap_sep_transition_width.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_skew[s] = (
                sum(overlap_sep_transition_skew.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_wide_window_skew[s] = (
                sum(overlap_sep_wide_window_skew.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_kurtosis[s] = (
                sum(overlap_sep_transition_kurtosis.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_l_kurtosis[s] = (
                sum(overlap_sep_transition_l_kurtosis.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_l_skewness[s] = (
                sum(overlap_sep_transition_l_skewness.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_trimmed_l_skewness[s] = (
                sum(overlap_sep_transition_trimmed_l_skewness.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_l_ratio_diagram_gap[s] = (
                sum(overlap_sep_transition_l_ratio_diagram_gap.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_asymmetric_trim_split[s] = (
                sum(overlap_sep_transition_asymmetric_trim_split.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_l_cv[s] = (
                sum(overlap_sep_transition_l_cv.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_tau5[s] = (
                sum(overlap_sep_transition_tau5.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_filliben_ppcc[s] = (
                sum(overlap_sep_transition_filliben_ppcc.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_shapiro_wilk[s] = (
                sum(overlap_sep_transition_shapiro_wilk.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_shapiro_francia[s] = (
                sum(overlap_sep_transition_shapiro_francia.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
            prior_overlap_sep_transition_anderson_darling[s] = (
                sum(overlap_sep_transition_anderson_darling.get(
                        pair, 0.0)
                    * pair_stats.get(pair, [0])[0]
                    for pair in pairs_s) / exp_n
                if exp_n else 0.0)
        for source in seen_sources:
            slot(source)["sessions"] += 1
        fused = fuse(events, sense_credit=unique_proof
                     or inheritance_forgiveness)
        # Session substance per source (seeded standing): what
        # this session cost the source. Contradiction caps the
        # session at 0.5 even beside a corroboration.
        substance = {s: SUBSTANCE_UNTESTED for s in seen_sources}
        witnesses = {s: set() for s in seen_sources}
        for claim in fused["corroboration"]:
            support = [by_id[i] for i in claim["events"]
                       if i in by_id]
            if len({e.source for e in support}) >= 2 and \
                    len({e.modality for e in support}) >= 2:
                for e in support:
                    substance[e.source] = SUBSTANCE_CORROBORATED
                    witnesses[e.source] |= {
                        o.source for o in support
                        if o.source != e.source
                        and o.modality != e.modality}
        for conflict in fused["conflicts"]:
            for i in conflict["events"]:
                if i in by_id:
                    substance[by_id[i].source] = \
                        SUBSTANCE_CONTRADICTED
        # Witness-diversity twin of substance: corroborated
        # substance split across distinct-modality witnesses,
        # each slice decayed by that witness's prior repeat
        # count, floored at the solo rate. Contradicted and
        # untested substance pass through unchanged. Counts
        # increment only on a corroborated (not contradicted)
        # session, after pricing, so repeats price as-of.
        witness_substance = {}
        for source in seen_sources:
            if substance[source] == SUBSTANCE_CORROBORATED \
                    and witnesses[source]:
                counts = slot(source)["witness_counts"]
                slices = [
                    max(WITNESS_FLOOR,
                        WITNESS_REPEAT_DECAY
                        ** counts.get(w, 0))
                    for w in witnesses[source]]
                witness_substance[source] = max(
                    SUBSTANCE_UNTESTED,
                    sum(slices) / len(slices))
            else:
                witness_substance[source] = substance[source]
        credit, debit, unique_bank = {}, {}, {}
        partner_bank = {}  # source -> {partner: amount}
        for claim in fused["corroboration"]:
            support = [by_id[i] for i in claim["events"] if i in by_id]
            sources = {e.source for e in support}
            modalities = {e.modality for e in support}
            if len(sources) < 2 or len(modalities) < 2:
                continue  # self-agreement earns nothing
            ts = max(e.ts for e in support)
            decay = _decay(ts, now, half_life_days)
            if unique_proof or inheritance_forgiveness:
                # Unique proof per source: pays agreements under
                # unique_proof, and banks toward forgiveness
                # either way. The shared pool earns neither.
                by_modality = {}
                for e in support:
                    by_modality.setdefault(
                        e.modality.value, set()).add(e.source)
                for modality, amount in \
                        claim.get("unique_credit", {}).items():
                    holders = by_modality.get(modality, set())
                    if holders:
                        share = decay * amount / len(holders)
                        for source in holders:
                            unique_bank[source] = (
                                unique_bank.get(source, 0.0)
                                + share)
                            partners = sources - {source}
                            if partners:
                                split = share / len(partners)
                                per = partner_bank.setdefault(
                                    source, {})
                                for partner in partners:
                                    per[partner] = (
                                        per.get(partner, 0.0)
                                        + split)
                            if unique_proof:
                                credit[source] = (
                                    credit.get(source, 0.0)
                                    + share)
            if not unique_proof:
                weight = decay * claim["score"]
                for source in sources:
                    credit[source] = credit.get(source, 0.0) + weight
        for conflict in fused["conflicts"]:
            support = [by_id[i] for i in conflict["events"]
                       if i in by_id]
            if not support:
                continue
            partners = {e.source for e in support}
            for source in partners:
                slot(source)["partners"] |= partners - {source}
            ts = max(e.ts for e in support)
            decay = _decay(ts, now, half_life_days)
            if unique_proof:
                # Blame split by Shapley share of the contradicted
                # claim (strongest confidence per modality), total
                # conserved at severity -- praise needs unique
                # proof, blame only needs your share of the claim.
                effective, holders = {}, {}
                for e in support:
                    m = e.modality.value
                    effective[m] = max(effective.get(m, 0.0),
                                       e.confidence)
                    holders.setdefault(m, set()).add(e.source)
                shares = shapley_sense_credit(effective)
                total = sum(shares.values())
                for modality, amount in shares.items():
                    if total > 0 and holders.get(modality):
                        part = (decay * conflict["severity"]
                                * amount / total
                                / len(holders[modality]))
                        for source in holders[modality]:
                            debit[source] = (debit.get(source, 0.0)
                                             + part)
            else:
                weight = decay * conflict["severity"]
                for source in {e.source for e in support}:
                    debit[source] = debit.get(source, 0.0) + weight
        for source, amount in credit.items():
            slot(source)["agreements"] += min(SESSION_CAP, amount)
        for source, amount in debit.items():
            slot(source)["conflicts"] += min(SESSION_CAP, amount)
        for source, amount in unique_bank.items():
            capped = min(SESSION_CAP, amount)
            t = slot(source)
            t["unique_credit"] += capped
            # Diversity-weighted twin of the same bank: scale by
            # the session cap first, then weight each partner's
            # slice by how often that partner has corroborated
            # this source before, capped per partner.
            scale = capped / amount if amount > 0 else 0.0
            for partner, slice_ in partner_bank.get(
                    source, {}).items():
                repeats = t["partner_sessions"].get(partner, 0)
                weighted = (slice_ * scale
                            * PARTNER_REPEAT_DECAY ** repeats)
                room = PARTNER_CAP - t["partner_paid"].get(
                    partner, 0.0)
                paid = max(0.0, min(weighted, room))
                t["partner_paid"][partner] = (
                    t["partner_paid"].get(partner, 0.0) + paid)
                t["diverse_credit"] += paid
                # Standing twin: price the same slice by the
                # partner's independent prior history (sessions
                # before this one, excluding co-presence with
                # this source). Fresh label = 1/3, never zero.
                independent = max(
                    0, prior_sessions.get(partner, 0)
                    - t["co_sessions"].get(partner, 0))
                weight = (independent + 1) / (independent + 3)
                t["standing_weights"][partner] = weight
                s_room = PARTNER_CAP - t["standing_paid"].get(
                    partner, 0.0)
                s_paid = max(0.0, min(weighted * weight, s_room))
                t["standing_paid"][partner] = (
                    t["standing_paid"].get(partner, 0.0) + s_paid)
                t["standing_credit"] += s_paid
                # Seeded twin: same slice, but the partner's
                # independent history is substance-weighted --
                # solo seeding pays a quarter per session.
                weighted_independent = max(
                    0.0, prior_substance.get(partner, 0.0)
                    - prior_co_substance.get(partner, {}).get(
                        source, 0.0))
                seed_weight = ((weighted_independent + 1)
                               / (weighted_independent + 3))
                t["seeded_weights"][partner] = seed_weight
                seed_room = PARTNER_CAP - t["seeded_paid"].get(
                    partner, 0.0)
                seed_paid = max(
                    0.0, min(weighted * seed_weight, seed_room))
                t["seeded_paid"][partner] = (
                    t["seeded_paid"].get(partner, 0.0) + seed_paid)
                t["seeded_credit"] += seed_paid
                # Witness twin: same slice, but the partner's
                # independent substance is witness-decayed --
                # one witness repeated is not many witnesses.
                wit_independent = max(
                    0.0, prior_witness_substance.get(partner, 0.0)
                    - prior_co_witness.get(partner, {}).get(
                        source, 0.0))
                wit_weight = ((wit_independent + 1)
                              / (wit_independent + 3))
                t["witness_weights"][partner] = wit_weight
                wit_room = PARTNER_CAP - t["witness_paid"].get(
                    partner, 0.0)
                wit_paid = max(
                    0.0, min(weighted * wit_weight, wit_room))
                t["witness_paid"][partner] = (
                    t["witness_paid"].get(partner, 0.0) + wit_paid)
                t["witness_credit"] += wit_paid
                # Correlation twin: same slice, but the
                # partner's corroborated substance is capped
                # by its witnesses' effective count -- a bloc
                # that always agrees together is one witness.
                corr_rho, corr_n_eff, corr_total = \
                    prior_corr.get(partner, (0.0, 0.0, 0.0))
                corr_independent = max(
                    0.0, corr_total
                    - prior_co_corr.get(partner, {}).get(
                        source, 0.0))
                corr_weight = ((corr_independent + 1)
                               / (corr_independent + 3))
                t["corr_weights"][partner] = corr_weight
                t["corr_rho"][partner] = corr_rho
                t["corr_n_eff"][partner] = corr_n_eff
                corr_room = PARTNER_CAP - t["corr_paid"].get(
                    partner, 0.0)
                corr_paid = max(
                    0.0, min(weighted * corr_weight, corr_room))
                t["corr_paid"][partner] = (
                    t["corr_paid"].get(partner, 0.0) + corr_paid)
                t["corr_credit"] += corr_paid
                # Dissent twin: same slice, but the partner's
                # witness-pair rho is discounted by journaled
                # disagreement between the witnesses -- a bloc
                # that sometimes splits has proven it can err
                # differently. Discount-only vs the ceiling.
                dis_rho, dis_n_eff, dis_total = \
                    prior_dissent.get(partner, (0.0, 0.0, 0.0))
                dis_independent = max(
                    0.0, dis_total
                    - prior_co_dissent.get(partner, {}).get(
                        source, 0.0))
                dis_weight = ((dis_independent + 1)
                              / (dis_independent + 3))
                t["dissent_weights"][partner] = dis_weight
                t["dissent_rho"][partner] = dis_rho
                t["dissent_n_eff"][partner] = dis_n_eff
                t["dissent_counts"][partner] = \
                    prior_dissent_counts.get(partner, 0)
                dis_room = PARTNER_CAP - t["dissent_paid"].get(
                    partner, 0.0)
                dis_paid = max(
                    0.0, min(weighted * dis_weight, dis_room))
                t["dissent_paid"][partner] = (
                    t["dissent_paid"].get(partner, 0.0) + dis_paid)
                t["dissent_credit"] += dis_paid
                # Clawback twin: same slice, but dissent
                # relief is escrowed against shared failure --
                # each journaled double fault between the
                # witnesses claws back one dissent credit, so
                # theatrical splits that still fail together
                # earn nothing. Never above the ceiling rho.
                claw_rho, claw_n_eff, claw_total = \
                    prior_claw.get(partner, (0.0, 0.0, 0.0))
                claw_independent = max(
                    0.0, claw_total
                    - prior_co_claw.get(partner, {}).get(
                        source, 0.0))
                claw_weight = ((claw_independent + 1)
                               / (claw_independent + 3))
                t["claw_weights"][partner] = claw_weight
                t["claw_rho"][partner] = claw_rho
                t["claw_n_eff"][partner] = claw_n_eff
                t["claw_counts"][partner] = \
                    prior_fault_counts.get(partner, 0)
                claw_room = PARTNER_CAP - t["claw_paid"].get(
                    partner, 0.0)
                claw_paid = max(
                    0.0, min(weighted * claw_weight, claw_room))
                t["claw_paid"][partner] = (
                    t["claw_paid"].get(partner, 0.0) + claw_paid)
                t["claw_credit"] += claw_paid
                # Baseline twin: same slice, but only double
                # faults above the pair's base-rate expected
                # coincidence claw back -- flaky independence
                # is not taxed for arithmetic.
                exp_rho, exp_n_eff, exp_total = \
                    prior_exp.get(partner, (0.0, 0.0, 0.0))
                exp_independent = max(
                    0.0, exp_total
                    - prior_co_exp.get(partner, {}).get(
                        source, 0.0))
                exp_weight = ((exp_independent + 1)
                              / (exp_independent + 3))
                t["exp_weights"][partner] = exp_weight
                t["exp_rho"][partner] = exp_rho
                t["exp_n_eff"][partner] = exp_n_eff
                t["exp_counts"][partner] = \
                    prior_expected_counts.get(partner, 0.0)
                exp_room = PARTNER_CAP - t["exp_paid"].get(
                    partner, 0.0)
                exp_paid = max(
                    0.0, min(weighted * exp_weight, exp_room))
                t["exp_paid"][partner] = (
                    t["exp_paid"].get(partner, 0.0) + exp_paid)
                t["exp_credit"] += exp_paid
                # Stratified twin: same slice, but expected
                # coincidence is summed per difficulty band,
                # so hard-event base rates cannot forgive
                # easy-event double faults.
                strat_rho, strat_n_eff, strat_total = \
                    prior_strat.get(partner, (0.0, 0.0, 0.0))
                strat_independent = max(
                    0.0, strat_total
                    - prior_co_strat.get(partner, {}).get(
                        source, 0.0))
                strat_weight = ((strat_independent + 1)
                                / (strat_independent + 3))
                t["strat_weights"][partner] = strat_weight
                t["strat_rho"][partner] = strat_rho
                t["strat_n_eff"][partner] = strat_n_eff
                t["strat_counts"][partner] = \
                    prior_strat_counts.get(partner, 0.0)
                t["strat_bands"][partner] = \
                    prior_strat_bands.get(
                        partner, {"easy": 0.0, "hard": 0.0,
                                  "unknown": 0.0})
                strat_room = PARTNER_CAP - t["strat_paid"].get(
                    partner, 0.0)
                strat_paid = max(
                    0.0, min(weighted * strat_weight,
                             strat_room))
                t["strat_paid"][partner] = (
                    t["strat_paid"].get(partner, 0.0)
                    + strat_paid)
                t["strat_credit"] += strat_paid
                # Soft twin: same slice, fractional bands.
                soft_rho, soft_n_eff, soft_total = \
                    prior_soft.get(partner, (0.0, 0.0, 0.0))
                soft_independent = max(
                    0.0, soft_total
                    - prior_co_soft.get(partner, {}).get(
                        source, 0.0))
                soft_weight = ((soft_independent + 1)
                               / (soft_independent + 3))
                t["soft_weights"][partner] = soft_weight
                t["soft_rho"][partner] = soft_rho
                t["soft_n_eff"][partner] = soft_n_eff
                t["soft_counts"][partner] = \
                    prior_soft_counts.get(partner, 0.0)
                t["soft_bands"][partner] = \
                    prior_soft_bands.get(
                        partner, {"easy": 0.0, "hard": 0.0,
                                  "unknown": 0.0})
                t["soft_entropy"][partner] = \
                    prior_soft_entropy.get(partner, 0.0)
                soft_room = PARTNER_CAP - t["soft_paid"].get(
                    partner, 0.0)
                soft_paid = max(
                    0.0, min(weighted * soft_weight, soft_room))
                t["soft_paid"][partner] = (
                    t["soft_paid"].get(partner, 0.0) + soft_paid)
                t["soft_credit"] += soft_paid
                # Split twin: same slice, dilution-corrected
                # expected (co-membership covariance added,
                # capped at stratified).
                split_rho, split_n_eff, split_total = \
                    prior_split.get(partner, (0.0, 0.0, 0.0))
                split_independent = max(
                    0.0, split_total
                    - prior_co_split.get(partner, {}).get(
                        source, 0.0))
                split_weight = ((split_independent + 1)
                                / (split_independent + 3))
                t["split_weights"][partner] = split_weight
                t["split_rho"][partner] = split_rho
                t["split_n_eff"][partner] = split_n_eff
                t["split_counts"][partner] = \
                    prior_split_counts.get(partner, 0.0)
                t["split_correction"][partner] = \
                    prior_split_correction.get(partner, 0.0)
                t["split_entropy"][partner] = \
                    prior_soft_entropy.get(partner, 0.0)
                split_room = PARTNER_CAP - t["split_paid"].get(
                    partner, 0.0)
                split_paid = max(
                    0.0, min(weighted * split_weight,
                             split_room))
                t["split_paid"][partner] = (
                    t["split_paid"].get(partner, 0.0)
                    + split_paid)
                t["split_credit"] += split_paid
                # Kish twin: same slice, deflated band
                # shrink / thin fallback, floored at split.
                kish_rho, kish_n_eff, kish_total = \
                    prior_kish.get(partner, (0.0, 0.0, 0.0))
                kish_independent = max(
                    0.0, kish_total
                    - prior_co_kish.get(partner, {}).get(
                        source, 0.0))
                kish_weight = ((kish_independent + 1)
                               / (kish_independent + 3))
                t["kish_weights"][partner] = kish_weight
                t["kish_rho"][partner] = kish_rho
                t["kish_n_eff"][partner] = kish_n_eff
                t["kish_counts"][partner] = \
                    prior_kish_counts.get(partner, 0.0)
                t["kish_bands"][partner] = \
                    prior_kish_bands.get(
                        partner, {"easy": 0.0, "hard": 0.0,
                                  "unknown": 0.0})
                t["kish_band_n_eff"][partner] = \
                    prior_kish_band_n_eff.get(
                        partner, {"easy": 0.0, "hard": 0.0,
                                  "unknown": 0.0})
                t["kish_raw_counts"][partner] = \
                    prior_kish_raw.get(partner, 0.0)
                t["kish_entropy"][partner] = \
                    prior_soft_entropy.get(partner, 0.0)
                kish_room = PARTNER_CAP - t["kish_paid"].get(
                    partner, 0.0)
                kish_paid = max(
                    0.0, min(weighted * kish_weight,
                             kish_room))
                t["kish_paid"][partner] = (
                    t["kish_paid"].get(partner, 0.0)
                    + kish_paid)
                t["kish_credit"] += kish_paid
                # Overlap twin: same slice, kish blended
                # toward pooled by band overlap.
                overlap_rho, overlap_n_eff, overlap_total = \
                    prior_overlap.get(partner, (0.0, 0.0, 0.0))
                overlap_independent = max(
                    0.0, overlap_total
                    - prior_co_overlap.get(partner, {}).get(
                        source, 0.0))
                overlap_weight = ((overlap_independent + 1)
                                  / (overlap_independent + 3))
                t["overlap_weights"][partner] = overlap_weight
                t["overlap_rho"][partner] = overlap_rho
                t["overlap_n_eff"][partner] = overlap_n_eff
                t["overlap_counts"][partner] = \
                    prior_overlap_counts.get(partner, 0.0)
                t["overlap_coefficient"][partner] = \
                    prior_overlap_coefficient.get(partner, 0.0)
                t["overlap_raw_counts"][partner] = \
                    prior_overlap_raw.get(partner, 0.0)
                t["overlap_pooled_counts"][partner] = \
                    prior_overlap_pooled.get(partner, 0.0)
                t["overlap_separation"][partner] = \
                    prior_overlap_separation.get(partner, 0.0)
                t["overlap_blend_weight"][partner] = \
                    prior_overlap_weight.get(partner, 0.0)
                t["overlap_separation_effective"][partner] = \
                    prior_overlap_sep_eff.get(partner, 0.0)
                t["overlap_separation_n_h"][partner] = \
                    prior_overlap_sep_n_h.get(partner, 0.0)
                t["overlap_separation_n_info"][partner] = \
                    prior_overlap_sep_n_info.get(partner,
                                                 0.0)
                t["overlap_separation_mass_threshold"][
                    partner] = \
                    prior_overlap_sep_threshold.get(
                        partner, 0.0)
                t["overlap_separation_pooled_shrunk"][
                    partner] = \
                    prior_overlap_sep_pooled_shrunk.get(
                        partner, 0.0)
                t["overlap_separation_known_exposure"][
                    partner] = \
                    prior_overlap_sep_known_exposure.get(
                        partner, 0)
                t["overlap_separation_pooled_known"][
                    partner] = \
                    prior_overlap_sep_pooled_known.get(
                        partner, 0.0)
                t["overlap_separation_unknown_share"][
                    partner] = \
                    prior_overlap_sep_unknown_share.get(
                        partner, 0.0)
                t["overlap_separation_priced_pooled"][
                    partner] = \
                    prior_overlap_sep_priced_pooled.get(
                        partner, 0.1)
                t["overlap_separation_unknown_rate"][
                    partner] = \
                    prior_overlap_sep_unknown_rate.get(
                        partner, 0.0)
                t["overlap_separation_solo_shadow"][
                    partner] = \
                    prior_overlap_sep_solo_shadow.get(
                        partner, 0.0)
                t["overlap_separation_discordant_asymmetry"][
                    partner] = \
                    prior_overlap_sep_asymmetry.get(
                        partner, 0.0)
                t["overlap_separation_sign_evidence"][
                    partner] = \
                    prior_overlap_sep_sign_evidence.get(
                        partner, 0.0)
                t["overlap_separation_mid_p_sign_evidence"][
                    partner] = \
                    prior_overlap_sep_mid_p_sign_evidence.get(
                        partner, 0.0)
                t["overlap_separation_prior_sensitivity_sign_evidence"][
                    partner] = \
                    prior_overlap_sep_prior_sensitivity.get(
                        partner, 0.0)
                t["overlap_separation_prior_gap"][
                    partner] = \
                    prior_overlap_sep_prior_gap.get(
                        partner, 0.0)
                t["overlap_separation_epsilon_contamination_sign_evidence"][
                    partner] = \
                    prior_overlap_sep_epsilon_contamination.get(
                        partner, 0.0)
                t["overlap_separation_contamination_gap"][
                    partner] = \
                    prior_overlap_sep_contamination_gap.get(
                        partner, 0.0)
                t["overlap_separation_contamination_breakdown"][
                    partner] = \
                    prior_overlap_sep_contamination_breakdown.get(
                        partner, 0.0)
                t["overlap_separation_maximum_bias_area"][
                    partner] = \
                    prior_overlap_sep_maximum_bias_area.get(
                        partner, 0.0)
                t["overlap_separation_maximum_bias_gap"][
                    partner] = \
                    prior_overlap_sep_maximum_bias_gap.get(
                        partner, 0.0)
                t["overlap_separation_gross_error_sensitivity"][
                    partner] = \
                    prior_overlap_sep_gross_error_sensitivity.get(
                        partner, 0.0)
                t["overlap_separation_evidence_half_life"][
                    partner] = \
                    prior_overlap_sep_evidence_half_life.get(
                        partner, 0.0)
                t["overlap_separation_distrust_elasticity"][
                    partner] = \
                    prior_overlap_sep_distrust_elasticity.get(
                        partner, 0.0)
                t["overlap_separation_unit_elastic_point"][
                    partner] = \
                    prior_overlap_sep_unit_elastic_point.get(
                        partner, 0.0)
                t["overlap_separation_elasticity_curvature"][
                    partner] = \
                    prior_overlap_sep_elasticity_curvature.get(
                        partner, 0.0)
                t["overlap_separation_turning_point_curvature"][
                    partner] = \
                    prior_overlap_sep_turning_point_curvature.get(
                        partner, 0.0)
                t["overlap_separation_transition_width"][
                    partner] = \
                    prior_overlap_sep_transition_width.get(
                        partner, 0.0)
                t["overlap_separation_transition_skew"][
                    partner] = \
                    prior_overlap_sep_transition_skew.get(
                        partner, 0.0)
                t["overlap_separation_wide_window_skew"][
                    partner] = \
                    prior_overlap_sep_wide_window_skew.get(
                        partner, 0.0)
                t["overlap_separation_transition_kurtosis"][
                    partner] = \
                    prior_overlap_sep_transition_kurtosis.get(
                        partner, 0.0)
                t["overlap_separation_transition_l_kurtosis"][
                    partner] = \
                    prior_overlap_sep_transition_l_kurtosis.get(
                        partner, 0.0)
                t["overlap_separation_transition_l_skewness"][
                    partner] = \
                    prior_overlap_sep_transition_l_skewness.get(
                        partner, 0.0)
                t["overlap_separation_transition_trimmed_l_skewness"][
                    partner] = \
                    prior_overlap_sep_transition_trimmed_l_skewness.get(
                        partner, 0.0)
                t["overlap_separation_transition_l_ratio_diagram_gap"][
                    partner] = \
                    prior_overlap_sep_transition_l_ratio_diagram_gap.get(
                        partner, 0.0)
                t["overlap_separation_transition_asymmetric_trim_split"][
                    partner] = \
                    prior_overlap_sep_transition_asymmetric_trim_split.get(
                        partner, 0.0)
                t["overlap_separation_transition_l_cv"][
                    partner] = \
                    prior_overlap_sep_transition_l_cv.get(
                        partner, 0.0)
                t["overlap_separation_transition_tau5"][
                    partner] = \
                    prior_overlap_sep_transition_tau5.get(
                        partner, 0.0)
                t["overlap_separation_transition_filliben_ppcc"][
                    partner] = \
                    prior_overlap_sep_transition_filliben_ppcc.get(
                        partner, 0.0)
                t["overlap_separation_transition_shapiro_wilk"][
                    partner] = \
                    prior_overlap_sep_transition_shapiro_wilk.get(
                        partner, 0.0)
                t["overlap_separation_transition_shapiro_francia"][
                    partner] = \
                    prior_overlap_sep_transition_shapiro_francia.get(
                        partner, 0.0)
                t["overlap_separation_transition_anderson_darling"][
                    partner] = \
                    prior_overlap_sep_transition_anderson_darling.get(
                        partner, 0.0)
                t["overlap_entropy"][partner] = \
                    prior_soft_entropy.get(partner, 0.0)
                overlap_room = PARTNER_CAP - t[
                    "overlap_paid"].get(partner, 0.0)
                overlap_paid = max(
                    0.0, min(weighted * overlap_weight,
                             overlap_room))
                t["overlap_paid"][partner] = (
                    t["overlap_paid"].get(partner, 0.0)
                    + overlap_paid)
                t["overlap_credit"] += overlap_paid
                t["partner_sessions"][partner] = repeats + 1

        # Journaled dissent: every pair of sources sharing a
        # conflict this session. Recorded after pricing, so
        # relief is as-of later sessions, never retroactive.
        for conflict in fused["conflicts"]:
            parties = sorted({by_id[i].source
                              for i in conflict["events"]
                              if i in by_id})
            for i, a in enumerate(parties):
                for b in parties[i + 1:]:
                    dissent_pairs.setdefault(
                        frozenset((a, b)), set()).add(session_idx)
        for source in seen_sources:
            t = slot(source)
            t["substance_total"] += substance[source]
            t["witness_substance_total"] += \
                witness_substance[source]
            if substance[source] == SUBSTANCE_CORROBORATED:
                for w in witnesses[source]:
                    t["witness_counts"][w] = \
                        t["witness_counts"].get(w, 0) + 1
            if substance[source] == SUBSTANCE_CORROBORATED \
                    and witnesses[source]:
                t["corr_corr_sum"] += witness_substance[source]
                t["corr_sessions"] += 1
                for w in witnesses[source]:
                    t["corr_witness_sessions"].setdefault(
                        w, set()).add(session_idx)
            else:
                t["corr_other_sum"] += witness_substance[source]
            corr_delta = max(
                0.0, _correlation_stats(t)[2]
                - prior_corr.get(source, (0.0, 0.0, 0.0))[2])
            dissent_delta = max(
                0.0, _correlation_stats(t, dissent_pairs)[2]
                - prior_dissent.get(source, (0.0, 0.0, 0.0))[2])
            claw_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, fault_counts)[2]
                - prior_claw.get(source, (0.0, 0.0, 0.0))[2])
            exp_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, excess_counts)[2]
                - prior_exp.get(source, (0.0, 0.0, 0.0))[2])
            strat_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, strat_excess)[2]
                - prior_strat.get(source, (0.0, 0.0, 0.0))[2])
            soft_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, soft_excess)[2]
                - prior_soft.get(source, (0.0, 0.0, 0.0))[2])
            split_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, split_excess)[2]
                - prior_split.get(source, (0.0, 0.0, 0.0))[2])
            kish_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, kish_excess)[2]
                - prior_kish.get(source, (0.0, 0.0, 0.0))[2])
            overlap_delta = max(
                0.0, _correlation_stats(
                    t, dissent_pairs, overlap_excess)[2]
                - prior_overlap.get(
                    source, (0.0, 0.0, 0.0))[2])
            co = t["co_sessions"]
            co_sub = t["co_substance"]
            co_wit = t["co_witness_substance"]
            co_corr = t["co_corr"]
            co_dissent = t["co_dissent"]
            co_claw = t["co_claw"]
            co_exp = t["co_exp"]
            co_strat = t["co_strat"]
            co_soft = t["co_soft"]
            co_split = t["co_split"]
            co_kish = t["co_kish"]
            co_overlap = t["co_overlap"]
            for other in seen_sources - {source}:
                co[other] = co.get(other, 0) + 1
                co_sub[other] = (co_sub.get(other, 0.0)
                                 + substance[source])
                co_wit[other] = (co_wit.get(other, 0.0)
                                 + witness_substance[source])
                co_corr[other] = (co_corr.get(other, 0.0)
                                  + corr_delta)
                co_dissent[other] = (co_dissent.get(other, 0.0)
                                     + dissent_delta)
                co_claw[other] = (co_claw.get(other, 0.0)
                                  + claw_delta)
                co_exp[other] = (co_exp.get(other, 0.0)
                                 + exp_delta)
                co_strat[other] = (co_strat.get(other, 0.0)
                                   + strat_delta)
                co_soft[other] = (co_soft.get(other, 0.0)
                                  + soft_delta)
                co_split[other] = (co_split.get(other, 0.0)
                                   + split_delta)
                co_kish[other] = (co_kish.get(other, 0.0)
                                  + kish_delta)
                co_overlap[other] = (
                    co_overlap.get(other, 0.0)
                    + overlap_delta)

    for outcome in outcomes:
        source = outcome["source"]
        weight = float(outcome.get("weight", 1.0))
        if not 0 < weight <= 5:
            raise ValueError("outcome weight must be in (0, 5]")
        ts = outcome.get("ts") or now
        amount = weight * _decay(ts, now, half_life_days)
        t = slot(source)
        t["outcomes"] += 1
        if outcome["verified"]:
            t["verified_outcomes"] += 1
        t["last_seen"] = max(t["last_seen"] or 0, ts)
        if outcome["verified"]:
            t["agreements"] += amount
        else:
            t["conflicts"] += amount * REFUTED_WEIGHT

    sources = _report(totals)
    if whitewash_guard:
        by_source = {s["source"]: s for s in sources}
        for cand in sources:
            ct = totals[cand["source"]]
            if ct["sessions"] < 2 or ct["verified_outcomes"] \
                    or ct["first_seen"] is None:
                continue
            best = None
            for pred in sources:
                if pred["source"] == cand["source"] \
                        or pred["discount"] >= 1.0:
                    continue
                pt = totals[pred["source"]]
                if pt["sessions"] < 3 or pt["last_seen"] is None:
                    continue
                gap_days = (ct["first_seen"]
                            - pt["last_seen"]) / 86400.0
                if not 0 < gap_days <= WHITEWASH_WINDOW_DAYS:
                    continue
                axes = _whitewash_axes(ct, pt)
                if "modality" not in axes or len(axes) < 2:
                    continue
                inherited = round(
                    1.0 - WHITEWASH_INHERIT
                    * (1.0 - pred["discount"]), 4)
                if inherited >= cand["discount"]:
                    continue  # relabel gains nothing; own record
                forgiven = 0.0
                if inheritance_forgiveness:
                    banked = (ct["overlap_credit"]
                              if band_overlap_blend
                              else ct["kish_credit"]
                              if kish_deflated_band_shrink
                              else ct["split_credit"]
                              if split_dilution_correction
                              else ct["soft_credit"]
                              if soft_band_membership
                              else ct["strat_credit"]
                              if difficulty_stratified_baseline
                              else ct["exp_credit"]
                              if expected_coincidence_baseline
                              else ct["claw_credit"]
                              if double_fault_clawback
                              else ct["dissent_credit"]
                              if dissent_proven_independence
                              else ct["corr_credit"]
                              if correlation_ceiling
                              else ct["witness_credit"]
                              if witness_diversity
                              else ct["seeded_credit"]
                              if seeded_standing
                              else ct["standing_credit"]
                              if partner_standing
                              else ct["diverse_credit"]
                              if partner_diversity
                              else ct["unique_credit"])
                    forgiven = min(
                        1.0, banked / FORGIVENESS_FULL)
                    inherited = round(
                        1.0 - (1.0 - inherited)
                        * (1.0 - forgiven), 4)
                key = (inherited, pred["source"])
                if best is None or key < best[0]:
                    best = (key, pred["source"], axes, inherited,
                            forgiven)
            if best is not None:
                cand["discount_before_inheritance"] = \
                    cand["discount"]
                cand["discount"] = min(cand["discount"], best[3])
                cand["inherited_discount_from"] = best[1]
                cand["fingerprint_axes"] = best[2]
                if inheritance_forgiveness:
                    cand["unique_proof_banked"] = round(
                        ct["unique_credit"], 4)
                    cand["inheritance_forgiven"] = round(best[4], 4)
                    if partner_diversity:
                        cand["partner_diversity_banked"] = round(
                            ct["diverse_credit"], 4)
                        cand["forgiveness_partners"] = len(
                            ct["partner_sessions"])
                        if partner_standing:
                            cand["partner_standing_banked"] = \
                                round(ct["standing_credit"], 4)
                            cand["partner_standing_weights"] = {
                                p: round(w, 4) for p, w in
                                sorted(ct["standing_weights"]
                                       .items())}
                            if seeded_standing:
                                cand["seeded_standing_banked"] = \
                                    round(ct["seeded_credit"], 4)
                                cand["seeded_standing_weights"] = {
                                    p: round(w, 4) for p, w in
                                    sorted(ct["seeded_weights"]
                                           .items())}
                                if witness_diversity:
                                    cand["witness_diversity_banked"] = \
                                        round(ct["witness_credit"],
                                              4)
                                    cand["witness_diversity_weights"] = {
                                        p: round(w, 4)
                                        for p, w in sorted(
                                            ct["witness_weights"]
                                            .items())}
                                    if correlation_ceiling:
                                        cand["correlation_ceiling_banked"] = \
                                            round(ct["corr_credit"],
                                                  4)
                                        cand["correlation_ceiling_weights"] = {
                                            p: round(w, 4)
                                            for p, w in sorted(
                                                ct["corr_weights"]
                                                .items())}
                                        cand["correlation_ceiling_rho"] = {
                                            p: round(w, 4)
                                            for p, w in sorted(
                                                ct["corr_rho"]
                                                .items())}
                                        cand["correlation_ceiling_n_eff"] = {
                                            p: round(w, 4)
                                            for p, w in sorted(
                                                ct["corr_n_eff"]
                                                .items())}
                                        if dissent_proven_independence:
                                            cand["dissent_proven_banked"] = \
                                                round(ct["dissent_credit"],
                                                      4)
                                            cand["dissent_proven_weights"] = {
                                                p: round(w, 4)
                                                for p, w in sorted(
                                                    ct["dissent_weights"]
                                                    .items())}
                                            cand["dissent_proven_rho"] = {
                                                p: round(w, 4)
                                                for p, w in sorted(
                                                    ct["dissent_rho"]
                                                    .items())}
                                            cand["dissent_proven_n_eff"] = {
                                                p: round(w, 4)
                                                for p, w in sorted(
                                                    ct["dissent_n_eff"]
                                                    .items())}
                                            cand["dissent_proven_dissent"] = {
                                                p: w for p, w in sorted(
                                                    ct["dissent_counts"]
                                                    .items())}
                                            if double_fault_clawback:
                                                cand["double_fault_banked"] = \
                                                    round(ct["claw_credit"],
                                                          4)
                                                cand["double_fault_weights"] = {
                                                    p: round(w, 4)
                                                    for p, w in sorted(
                                                        ct["claw_weights"]
                                                        .items())}
                                                cand["double_fault_rho"] = {
                                                    p: round(w, 4)
                                                    for p, w in sorted(
                                                        ct["claw_rho"]
                                                        .items())}
                                                cand["double_fault_n_eff"] = {
                                                    p: round(w, 4)
                                                    for p, w in sorted(
                                                        ct["claw_n_eff"]
                                                        .items())}
                                                cand["double_fault_faults"] = {
                                                    p: w for p, w in sorted(
                                                        ct["claw_counts"]
                                                        .items())}
                                                if expected_coincidence_baseline:
                                                    cand["expected_coincidence_banked"] = \
                                                        round(ct["exp_credit"], 4)
                                                    cand["expected_coincidence_weights"] = {
                                                        p: round(w, 4)
                                                        for p, w in sorted(
                                                            ct["exp_weights"]
                                                            .items())}
                                                    cand["expected_coincidence_rho"] = {
                                                        p: round(w, 4)
                                                        for p, w in sorted(
                                                            ct["exp_rho"]
                                                            .items())}
                                                    cand["expected_coincidence_n_eff"] = {
                                                        p: round(w, 4)
                                                        for p, w in sorted(
                                                            ct["exp_n_eff"]
                                                            .items())}
                                                    cand["expected_coincidence_expected"] = {
                                                        p: round(w, 4)
                                                        for p, w in sorted(
                                                            ct["exp_counts"]
                                                            .items())}
                                                    if difficulty_stratified_baseline:
                                                        cand["difficulty_stratified_banked"] = \
                                                            round(ct["strat_credit"], 4)
                                                        cand["difficulty_stratified_weights"] = {
                                                            p: round(w, 4)
                                                            for p, w in sorted(
                                                                ct["strat_weights"]
                                                                .items())}
                                                        cand["difficulty_stratified_rho"] = {
                                                            p: round(w, 4)
                                                            for p, w in sorted(
                                                                ct["strat_rho"]
                                                                .items())}
                                                        cand["difficulty_stratified_n_eff"] = {
                                                            p: round(w, 4)
                                                            for p, w in sorted(
                                                                ct["strat_n_eff"]
                                                                .items())}
                                                        cand["difficulty_stratified_expected"] = {
                                                            p: round(w, 4)
                                                            for p, w in sorted(
                                                                ct["strat_counts"]
                                                                .items())}
                                                        cand["difficulty_stratified_bands"] = {
                                                            p: {band: round(v, 4)
                                                                for band, v in
                                                                sorted(bands.items())}
                                                            for p, bands in sorted(
                                                                ct["strat_bands"]
                                                                .items())}
                                                        if soft_band_membership:
                                                            cand["soft_band_banked"] = \
                                                                round(ct["soft_credit"], 4)
                                                            cand["soft_band_weights"] = {
                                                                p: round(w, 4)
                                                                for p, w in sorted(
                                                                    ct["soft_weights"]
                                                                    .items())}
                                                            cand["soft_band_rho"] = {
                                                                p: round(w, 4)
                                                                for p, w in sorted(
                                                                    ct["soft_rho"]
                                                                    .items())}
                                                            cand["soft_band_n_eff"] = {
                                                                p: round(w, 4)
                                                                for p, w in sorted(
                                                                    ct["soft_n_eff"]
                                                                    .items())}
                                                            cand["soft_band_expected"] = {
                                                                p: round(w, 4)
                                                                for p, w in sorted(
                                                                    ct["soft_counts"]
                                                                    .items())}
                                                            cand["soft_band_bands"] = {
                                                                p: {band: round(v, 4)
                                                                    for band, v in
                                                                    sorted(bands.items())}
                                                                for p, bands in sorted(
                                                                    ct["soft_bands"]
                                                                    .items())}
                                                            cand["soft_band_entropy"] = {
                                                                p: round(w, 4)
                                                                for p, w in sorted(
                                                                    ct["soft_entropy"]
                                                                    .items())}
                                                            if split_dilution_correction:
                                                                cand["split_dilution_banked"] = \
                                                                    round(ct["split_credit"], 4)
                                                                cand["split_dilution_weights"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_weights"]
                                                                        .items())}
                                                                cand["split_dilution_rho"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_rho"]
                                                                        .items())}
                                                                cand["split_dilution_n_eff"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_n_eff"]
                                                                        .items())}
                                                                cand["split_dilution_expected"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_counts"]
                                                                        .items())}
                                                                cand["split_dilution_correction"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_correction"]
                                                                        .items())}
                                                                cand["split_dilution_entropy"] = {
                                                                    p: round(w, 4)
                                                                    for p, w in sorted(
                                                                        ct["split_entropy"]
                                                                        .items())}
                                                                if kish_deflated_band_shrink:
                                                                    cand["kish_banked"] = \
                                                                        round(ct["kish_credit"], 4)
                                                                    cand["kish_weights"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_weights"]
                                                                            .items())}
                                                                    cand["kish_rho"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_rho"]
                                                                            .items())}
                                                                    cand["kish_n_eff"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_n_eff"]
                                                                            .items())}
                                                                    cand["kish_expected"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_counts"]
                                                                            .items())}
                                                                    cand["kish_bands"] = {
                                                                        p: {band: round(v, 4)
                                                                            for band, v in
                                                                            sorted(bands.items())}
                                                                        for p, bands in sorted(
                                                                            ct["kish_bands"]
                                                                            .items())}
                                                                    cand["kish_band_n_eff"] = {
                                                                        p: {band: round(v, 4)
                                                                            for band, v in
                                                                            sorted(bands.items())}
                                                                        for p, bands in sorted(
                                                                            ct["kish_band_n_eff"]
                                                                            .items())}
                                                                    cand["kish_raw_expected"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_raw_counts"]
                                                                            .items())}
                                                                    cand["kish_entropy"] = {
                                                                        p: round(w, 4)
                                                                        for p, w in sorted(
                                                                            ct["kish_entropy"]
                                                                            .items())}
                                                                    if band_overlap_blend:
                                                                        cand["overlap_banked"] = \
                                                                            round(ct["overlap_credit"], 4)
                                                                        cand["overlap_weights"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_weights"]
                                                                                .items())}
                                                                        cand["overlap_rho"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_rho"]
                                                                                .items())}
                                                                        cand["overlap_n_eff"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_n_eff"]
                                                                                .items())}
                                                                        cand["overlap_expected"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_counts"]
                                                                                .items())}
                                                                        cand["overlap_coefficient"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_coefficient"]
                                                                                .items())}
                                                                        cand["overlap_raw_expected"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_raw_counts"]
                                                                                .items())}
                                                                        cand["overlap_pooled_expected"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_pooled_counts"]
                                                                                .items())}
                                                                        cand["overlap_entropy"] = {
                                                                            p: round(w, 4)
                                                                            for p, w in sorted(
                                                                                ct["overlap_entropy"]
                                                                                .items())}
                                                                        if separation_weighted_overlap:
                                                                            cand["overlap_separation"] = {
                                                                                p: round(w, 4)
                                                                                for p, w in sorted(
                                                                                    ct["overlap_separation"]
                                                                                    .items())}
                                                                            cand["overlap_blend_weight"] = {
                                                                                p: round(w, 4)
                                                                                for p, w in sorted(
                                                                                    ct["overlap_blend_weight"]
                                                                                    .items())}
                                                                            if evidence_weighted_separation:
                                                                                cand["overlap_separation_effective"] = {
                                                                                    p: round(w, 4)
                                                                                    for p, w in sorted(
                                                                                        ct["overlap_separation_effective"]
                                                                                        .items())}
                                                                                cand["overlap_separation_n_h"] = {
                                                                                    p: round(w, 4)
                                                                                    for p, w in sorted(
                                                                                        ct["overlap_separation_n_h"]
                                                                                        .items())}
                                                                                if rate_variance_priced_separation:
                                                                                    cand["overlap_separation_n_info"] = {
                                                                                        p: round(w, 4)
                                                                                        for p, w in sorted(
                                                                                            ct["overlap_separation_n_info"]
                                                                                            .items())}
                                                                                    if pooled_relative_mass_threshold:
                                                                                        cand["overlap_separation_mass_threshold"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_mass_threshold"]
                                                                                                .items())}
                                                                                    if shrunk_pooled_threshold:
                                                                                        cand["overlap_separation_pooled_shrunk"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_pooled_shrunk"]
                                                                                                .items())}
                                                                                    if known_exposure_shrink_weight:
                                                                                        cand["overlap_separation_known_exposure"] = {
                                                                                            p: w
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_known_exposure"]
                                                                                                .items())}
                                                                                    if known_only_pooled_rate:
                                                                                        cand["overlap_separation_pooled_known"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_pooled_known"]
                                                                                                .items())}
                                                                                    if missingness_share_priced_prior:
                                                                                        cand["overlap_separation_unknown_share"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_unknown_share"]
                                                                                                .items())}
                                                                                        cand["overlap_separation_priced_pooled"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_priced_pooled"]
                                                                                                .items())}
                                                                                    if unknown_pattern_fault_delta:
                                                                                        cand["overlap_separation_unknown_rate"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_unknown_rate"]
                                                                                                .items())}
                                                                                    if one_sided_unknown_shadow:
                                                                                        cand["overlap_separation_solo_shadow"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_solo_shadow"]
                                                                                                .items())}
                                                                                    if discordant_asymmetry_shadow:
                                                                                        cand["overlap_separation_discordant_asymmetry"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_discordant_asymmetry"]
                                                                                                .items())}
                                                                                    if exact_sign_evidence_shadow:
                                                                                        cand["overlap_separation_sign_evidence"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_sign_evidence"]
                                                                                                .items())}
                                                                                    if mid_p_sign_evidence_shadow:
                                                                                        cand["overlap_separation_mid_p_sign_evidence"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_mid_p_sign_evidence"]
                                                                                                .items())}
                                                                                    if prior_sensitivity_sign_shadow:
                                                                                        cand["overlap_separation_prior_sensitivity_sign_evidence"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_prior_sensitivity_sign_evidence"]
                                                                                                .items())}
                                                                                        cand["overlap_separation_prior_gap"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_prior_gap"]
                                                                                                .items())}
                                                                                    if epsilon_contamination_sign_shadow:
                                                                                        cand["overlap_separation_epsilon_contamination_sign_evidence"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_epsilon_contamination_sign_evidence"]
                                                                                                .items())}
                                                                                        cand["overlap_separation_contamination_gap"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_contamination_gap"]
                                                                                                .items())}
                                                                                    if contamination_breakdown_certificate:
                                                                                        cand["overlap_separation_contamination_breakdown"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_contamination_breakdown"]
                                                                                                .items())}
                                                                                    if maximum_bias_area_shadow:
                                                                                        cand["overlap_separation_maximum_bias_area"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_maximum_bias_area"]
                                                                                                .items())}
                                                                                        cand["overlap_separation_maximum_bias_gap"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_maximum_bias_gap"]
                                                                                                .items())}
                                                                                    if gross_error_sensitivity_certificate:
                                                                                        cand["overlap_separation_gross_error_sensitivity"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_gross_error_sensitivity"]
                                                                                                .items())}
                                                                                    if evidence_half_life_certificate:
                                                                                        cand["overlap_separation_evidence_half_life"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_evidence_half_life"]
                                                                                                .items())}
                                                                                    if distrust_elasticity_certificate:
                                                                                        cand["overlap_separation_distrust_elasticity"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_distrust_elasticity"]
                                                                                                .items())}
                                                                                    if unit_elastic_point_certificate:
                                                                                        cand["overlap_separation_unit_elastic_point"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_unit_elastic_point"]
                                                                                                .items())}
                                                                                    if elasticity_curvature_certificate:
                                                                                        cand["overlap_separation_elasticity_curvature"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_elasticity_curvature"]
                                                                                                .items())}
                                                                                    if turning_point_curvature_certificate:
                                                                                        cand["overlap_separation_turning_point_curvature"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_turning_point_curvature"]
                                                                                                .items())}
                                                                                    if transition_width_certificate:
                                                                                        cand["overlap_separation_transition_width"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_width"]
                                                                                                .items())}
                                                                                    if transition_skew_certificate:
                                                                                        cand["overlap_separation_transition_skew"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_skew"]
                                                                                                .items())}
                                                                                    if wide_window_skew_certificate:
                                                                                        cand["overlap_separation_wide_window_skew"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_wide_window_skew"]
                                                                                                .items())}
                                                                                    if transition_kurtosis_certificate:
                                                                                        cand["overlap_separation_transition_kurtosis"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_kurtosis"]
                                                                                                .items())}
                                                                                    if transition_l_kurtosis_certificate:
                                                                                        cand["overlap_separation_transition_l_kurtosis"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_l_kurtosis"]
                                                                                                .items())}
                                                                                    if transition_l_skewness_certificate:
                                                                                        cand["overlap_separation_transition_l_skewness"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_l_skewness"]
                                                                                                .items())}
                                                                                    if transition_trimmed_l_skewness_certificate:
                                                                                        cand["overlap_separation_transition_trimmed_l_skewness"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_trimmed_l_skewness"]
                                                                                                .items())}
                                                                                    if transition_l_ratio_diagram_gap_certificate:
                                                                                        cand["overlap_separation_transition_l_ratio_diagram_gap"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_l_ratio_diagram_gap"]
                                                                                                .items())}
                                                                                    if transition_asymmetric_trim_split_certificate:
                                                                                        cand["overlap_separation_transition_asymmetric_trim_split"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_asymmetric_trim_split"]
                                                                                                .items())}
                                                                                    if transition_l_cv_certificate:
                                                                                        cand["overlap_separation_transition_l_cv"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_l_cv"]
                                                                                                .items())}
                                                                                    if transition_tau5_certificate:
                                                                                        cand["overlap_separation_transition_tau5"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_tau5"]
                                                                                                .items())}
                                                                                    if transition_filliben_ppcc_certificate:
                                                                                        cand["overlap_separation_transition_filliben_ppcc"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_filliben_ppcc"]
                                                                                                .items())}
                                                                                    if transition_shapiro_wilk_certificate:
                                                                                        cand["overlap_separation_transition_shapiro_wilk"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_shapiro_wilk"]
                                                                                                .items())}
                                                                                    if transition_shapiro_francia_certificate:
                                                                                        cand["overlap_separation_transition_shapiro_francia"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_shapiro_francia"]
                                                                                                .items())}
                                                                                    if transition_anderson_darling_certificate:
                                                                                        cand["overlap_separation_transition_anderson_darling"] = {
                                                                                            p: round(w, 4)
                                                                                            for p, w in sorted(
                                                                                                ct["overlap_separation_transition_anderson_darling"]
                                                                                                .items())}
                cand["standing"] = (
                    "inheritance_forgiven" if best[4] >= 1.0
                    else "inherited_discount"
                    if cand["discount"]
                    < cand["discount_before_inheritance"]
                    else cand["standing"])
        sources.sort(key=lambda s: (s["discount"], s["source"]))
    report = {"sources": sources,
            "discounts": {s["source"]: s["discount"] for s in sources},
            "half_life_days": half_life_days}
    if unique_proof:
        report["unique_proof"] = True
    if whitewash_guard:
        report["whitewash_guard"] = True
    if inheritance_forgiveness:
        report["inheritance_forgiveness"] = True
    if partner_diversity:
        report["partner_diversity"] = True
    if partner_standing:
        report["partner_standing"] = True
    if seeded_standing:
        report["seeded_standing"] = True
    if witness_diversity:
        report["witness_diversity"] = True
    if correlation_ceiling:
        report["correlation_ceiling"] = True
    if dissent_proven_independence:
        report["dissent_proven_independence"] = True
    if double_fault_clawback:
        report["double_fault_clawback"] = True
    if expected_coincidence_baseline:
        report["expected_coincidence_baseline"] = True
    if difficulty_stratified_baseline:
        report["difficulty_stratified_baseline"] = True
    if soft_band_membership:
        report["soft_band_membership"] = True
    if split_dilution_correction:
        report["split_dilution_correction"] = True
    if kish_deflated_band_shrink:
        report["kish_deflated_band_shrink"] = True
    if band_overlap_blend:
        report["band_overlap_blend"] = True
    if separation_weighted_overlap:
        report["separation_weighted_overlap"] = True
    if evidence_weighted_separation:
        report["evidence_weighted_separation"] = True
    if rate_variance_priced_separation:
        report["rate_variance_priced_separation"] = True
    if pooled_relative_mass_threshold:
        report["pooled_relative_mass_threshold"] = True
    if shrunk_pooled_threshold:
        report["shrunk_pooled_threshold"] = True
    if known_exposure_shrink_weight:
        report["known_exposure_shrink_weight"] = True
    if known_only_pooled_rate:
        report["known_only_pooled_rate"] = True
    if missingness_share_priced_prior:
        report["missingness_share_priced_prior"] = True
    if unknown_pattern_fault_delta:
        report["unknown_pattern_fault_delta"] = True
    if one_sided_unknown_shadow:
        report["one_sided_unknown_shadow"] = True
    if discordant_asymmetry_shadow:
        report["discordant_asymmetry_shadow"] = True
    if exact_sign_evidence_shadow:
        report["exact_sign_evidence_shadow"] = True
    if mid_p_sign_evidence_shadow:
        report["mid_p_sign_evidence_shadow"] = True
    if prior_sensitivity_sign_shadow:
        report["prior_sensitivity_sign_shadow"] = True
    if epsilon_contamination_sign_shadow:
        report["epsilon_contamination_sign_shadow"] = True
    if contamination_breakdown_certificate:
        report["contamination_breakdown_certificate"] = True
    if maximum_bias_area_shadow:
        report["maximum_bias_area_shadow"] = True
    if gross_error_sensitivity_certificate:
        report["gross_error_sensitivity_certificate"] = True
    if evidence_half_life_certificate:
        report["evidence_half_life_certificate"] = True
    if distrust_elasticity_certificate:
        report["distrust_elasticity_certificate"] = True
    if unit_elastic_point_certificate:
        report["unit_elastic_point_certificate"] = True
    if elasticity_curvature_certificate:
        report["elasticity_curvature_certificate"] = True
    if turning_point_curvature_certificate:
        report["turning_point_curvature_certificate"] = True
    if transition_width_certificate:
        report["transition_width_certificate"] = True
    if transition_skew_certificate:
        report["transition_skew_certificate"] = True
    if wide_window_skew_certificate:
        report["wide_window_skew_certificate"] = True
    if transition_kurtosis_certificate:
        report["transition_kurtosis_certificate"] = True
    if transition_l_kurtosis_certificate:
        report["transition_l_kurtosis_certificate"] = True
    if transition_l_skewness_certificate:
        report["transition_l_skewness_certificate"] = True
    if transition_trimmed_l_skewness_certificate:
        report["transition_trimmed_l_skewness_certificate"] = True
    if transition_l_ratio_diagram_gap_certificate:
        report["transition_l_ratio_diagram_gap_certificate"] = True
    if transition_asymmetric_trim_split_certificate:
        report["transition_asymmetric_trim_split_certificate"] = True
    if transition_l_cv_certificate:
        report["transition_l_cv_certificate"] = True
    if transition_tau5_certificate:
        report["transition_tau5_certificate"] = True
    if transition_filliben_ppcc_certificate:
        report["transition_filliben_ppcc_certificate"] = True
    if transition_shapiro_wilk_certificate:
        report["transition_shapiro_wilk_certificate"] = True
    if transition_shapiro_francia_certificate:
        report["transition_shapiro_francia_certificate"] = True
    if transition_anderson_darling_certificate:
        report["transition_anderson_darling_certificate"] = True
    return report


def validate_discounts(credibility):
    """Normalize a fuse(credibility=) argument or raise ValueError.

    Accepts {source: discount} or a credibility_from_sessions()
    report. Discounts outside (0, 1] are rejected, never clamped
    silently: a discount above 1 would manufacture trust.
    """
    if credibility is None:
        return {}
    if isinstance(credibility, dict) and "discounts" in credibility:
        credibility = credibility["discounts"]
    if not isinstance(credibility, dict):
        raise ValueError("credibility must be a {source: discount} "
                         "mapping or a credibility report")
    out = {}
    for source, discount in credibility.items():
        discount = float(discount)
        if not 0 < discount <= 1.0:
            raise ValueError(
                f"credibility discount for {source!r} must be in "
                f"(0, 1], got {discount} (history never boosts)")
        out[str(source)] = discount
    return out

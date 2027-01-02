# Examples

37 runnable examples, numbered in the order the ideas were built.
Every one runs with zero dependencies and no models installed:

```bash
git clone https://github.com/badrafinds/siraj-senses
cd siraj-senses
PYTHONPATH=src python3 examples/01_fusion.py
```

Swap in any file below. Where an optional extra would add a real
model or parser, the example degrades honestly — it names what is
missing and what it would unlock instead of faking a result
(example 02 without the `[documents]` extra is the clearest case).

## Start here

- [01_fusion.py](01_fusion.py) — grounding, zero dependencies
- [03_mcp_client.py](03_mcp_client.py) — MCP handshake + `senses_vad` over stdio, zero dependencies
- [04_streaming_ears.py](04_streaming_ears.py) — streaming VAD: utterances close live, chunk-size independent
- [02_read_and_replay.py](02_read_and_replay.py) — read a DOCX, journal, replay (`[documents]` extra for the full path)

## When senses disagree about numbers

- [05_turn_taking.py](05_turn_taking.py) — semantic turn-taking: commit fast when finished, wait through thinking pauses
- [06_numeric_conflicts.py](06_numeric_conflicts.py) — numeric slot conflicts: separators never guessed
- [07_credibility.py](07_credibility.py) — journal-driven credibility: history discounts, never boosts
- [08_reconcile.py](08_reconcile.py) — arithmetic reconciliation: the invoice checks itself
- [09_spoken_numbers.py](09_spoken_numbers.py) — ears write "fifty", eyes write "15", fusion names the teen/tens confusion
- [10_numeric_agreement.py](10_numeric_agreement.py) — shared ambiguity is not agreement

## Read-back and identifiers

- [11_readback.py](11_readback.py) — verify digit-by-digit in a different encoding; yes/roger confirm nothing
- [12_checkdigit_readback.py](12_checkdigit_readback.py) — checksum eliminates, never confirms
- [13_identifier_repair.py](13_identifier_repair.py) — repair suspects named, nothing auto-applied
- [14_identifier_fusion.py](14_identifier_fusion.py) — the checksum as a third sense
- [15_identifier_readback.py](15_identifier_readback.py) — NATO-word read-back closes the circuit
- [16_chunked_identifier_readback.py](16_chunked_identifier_readback.py) — IBAN groups of four; a slip stays in its group
- [17_readback_budget.py](17_readback_budget.py) — one changed-strategy retry, then switch channel

## Escalation and handoffs

- [18_escalation_packet.py](18_escalation_packet.py) — warm handoff: the caller repeats nothing
- [19_escalation_outcome.py](19_escalation_outcome.py) — handoffs learn from real resolutions
- [20_reescalation.py](20_reescalation.py) — nobody picked it up: stakes-scaled re-escalation
- [21_repeat_ask_ranking.py](21_repeat_ask_ranking.py) — the field receivers re-ask most becomes check-first
- [22_hop_journal.py](22_hop_journal.py) — hop journal, total-wait cap, half-open voice probe
- [23_promotion_hysteresis.py](23_promotion_hysteresis.py) — promotion holds through a deadband, no flip-flopping
- [24_promotion_debounce.py](24_promotion_debounce.py) — two re-asks in one shift are one incident
- [25_probe_ramp_censored.py](25_probe_ramp_censored.py) — probe budget returns one try per clean pair

## Zero-model senses and honest degradation

- [26_image_facts.py](26_image_facts.py) — image header facts; `look()` degrades honestly
- [27_audio_facts.py](27_audio_facts.py) — WAV signal facts and an ASR-readiness verdict
- [28_document_facts.py](28_document_facts.py) — container facts before any parser runs
- [29_degradation_gates.py](29_degradation_gates.py) — every sense honest without models
- [30_gate_extensions.py](30_gate_extensions.py) — speak() mirror, sayability audit, scanned-PDF census
- [31_external_relationships.py](31_external_relationships.py) — a macro-free DOCX can still phone home; targets redacted, never fetched
- [32_pdf_action_ladder.py](32_pdf_action_ladder.py) — PDF action type x trigger; hex-obfuscated names deobfuscated
- [33_pdf_embedded_files.py](33_pdf_embedded_files.py) — embedded attachments ranked extension x disguise x opener
- [34_ooxml_embedded_objects.py](34_ooxml_embedded_objects.py) — altChunk/OLE Package/ActiveX ranked part x magic x trigger x size-share
- [35_image_container.py](35_image_container.py) — trailing payload after logical end + metadata-leak census, share_gate verdict
- [36_image_strip.py](36_image_strip.py) — selective lossless strip with payload-hash proof receipt; orientation/ICC/C2PA kept by default
- [37_audio_container.py](37_audio_container.py) — audio container ladder + lossless strip; WAV/MP3 census presence-only, share_gate, payload-hash proof, C2PA kept by default
- [38_flac_ogg_container.py](38_flac_ogg_container.py) — FLAC/Ogg mirror: Vorbis-comment keys, nonzero padding, chained Ogg links, re-page strip with payload-hash proof
- [39_video_container.py](39_video_container.py) — video container mirror: MP4/MOV + WebM/MKV leak census presence-only, MP4 strip with stco/co64 offset rewrite + mdat payload-hash proof
- [40_timed_telemetry_tracks.py](40_timed_telemetry_tracks.py) — timed telemetry tracks: gpmd/djmd/camm GPS-track census rank 4, Matroska subtitle tracks, strip RETAINED warning
- [41_sidecar_join.py](41_sidecar_join.py) — sidecar join: same-stem .SRT flight log rank 4, GPX/KML/.THM/.LRV/.LRF/.M4A siblings in the share gate
- [42_archive_mirror.py](42_archive_mirror.py) — archive mirror: ZIP central-directory leak census (uid/gid extras, comments, __MACOSX junk, timezone inference) + rebuild strip with payload-hash proof
- [43_tar_mirror.py](43_tar_mirror.py) — TAR mirror: uname/gname + pax atime/comment/xattr leak census + plain-ustar rebuild strip with payload-hash proof
- [44_wrapper_mirror.py](44_wrapper_mirror.py) — wrapper mirror: xz/bzip2 inner census + check/filter/concatenated/trailing census, zstd skippable-frame walk
- [45_sqlite_mirror.py](45_sqlite_mirror.py) — SQLite mirror: deleted-content remnant census + VACUUM INTO rebuild strip
- [46_font_mirror.py](46_font_mirror.py) — font mirror: name-table people/licensee census + rebuild strip with glyph-hash proof
- [47_sevenzip_mirror.py](47_sevenzip_mirror.py) — 7z mirror: header inventory lists without the password unless header-encrypted, anti-items name deleted files, strip drops times/attributes with payload-hash proof
- [48_rar_mirror.py](48_rar_mirror.py) — RAR mirror: -p hides contents, not inventory (original archive name, comment, Unix owner names, ACL/alternate streams; only -hp hides names); rebuild strip, payload SHA-256 proven
- [49_iso_mirror.py](49_iso_mirror.py) — ISO mirror: one disc, three inventories (plain/Joliet/Rock Ridge trees, publisher/preparer IDs, El Torito boot, UDF named not-censused); blank-in-place strip, payload SHA-256 proven
- [50_elf_mirror.py](50_elf_mirror.py) — ELF mirror: the binary names its builder (DWARF home paths, .comment, build-id/debuglink join key, RPATH, Go buildinfo, overlay); blank-in-place strip, executable sections SHA-256 proven
- [51_pe_mirror.py](51_pe_mirror.py) — PE mirror: PDB path class/GUID, embedded PDB, Rich header, witness divergence; blank-in-place strip, signed refused
- [52_macho_mirror.py](52_macho_mirror.py) — Mach-O mirror: LC_UUID dSYM join, rpath classes, signature team/entitlements, fat-slice divergence; blank-in-place strip, signed refused
- [53_context_carry.py](53_context_carry.py) — context-reset guard: trust-gated carry, loop/long-pause never seeds next decode
- [54_speaker_carry.py](54_speaker_carry.py) — speaker-scoped carry bank: speaker change resets, A-B-A restores own trusted tail, poison evicts bank
- [55_prompt_digit_masking.py](55_prompt_digit_masking.py) — prompt digit-masking: carried prompts keep names/style, not values; numbers/amounts/identifiers/spelled readbacks masked, continued utterances exempt
- [56_overlap_guard.py](56_overlap_guard.py) — overlap guard: overlapped turns never seed, never get primed, never bank; backchannel ratio tolerated
- [57_reanchor_guard.py](57_reanchor_guard.py) — post-overlap re-anchor: short post-overlap turn gets no restore/bank, halved seed cap
- [58_boundary_fragility.py](58_boundary_fragility.py) — boundary-fragility: flip distance ≤0.1s, label not proof, no restore/bank, halved seed cap
- [59_fragility_weighted_cap.py](59_fragility_weighted_cap.py) — fragility-weighted cap: soft band 0.1–0.5s scales prompt cap linearly with flip distance, soft turns never bank
- [60_soft_bank_ratio_memory.py](60_soft_bank_ratio_memory.py) — soft-bank ratio memory: soft tail banks with its ratio, restored later at scaled cap, never full
- [61_soft_bank_ageing.py](61_soft_bank_ageing.py) — soft-bank ageing: stored soft ratio decays to the floor across the return window; proof + freshness priced
- [62_aged_soft_slot_admission.py](62_aged_soft_slot_admission.py) — aged admission: fresher softer tail beats older stronger one once ageing prices the incumbent below it
- [63_fading_schmitt_admission.py](63_fading_schmitt_admission.py) — fading Schmitt admission: hysteresis margin stops crossover thrash and fades with incumbent age
- [64_flap_penalty_margin.py](64_flap_penalty_margin.py) — flap-penalty margin: each soft-slot flip raises the next bar (route-flap damping), score decays and is capped
- [65_tenure_hangover.py](65_tenure_hangover.py) — tenure hangover: a newborn soft incumbent demands a clear win, extra bar fades with tenure
- [66_reuse_threshold_split.py](66_reuse_threshold_split.py) — reuse-threshold split: churned slot primes at floor cap unless aged ratio clears floor + flap score/2
- [67_challenger_probation.py](67_challenger_probation.py) — challenger probation: second soft turn clearing the plain bar promotes past the tenure hangover
- [68_half_open_probe_credit.py](68_half_open_probe_credit.py) — half-open probe credit: demoted restore is a probe; solid halves the score, a flip re-opens
- [69_ticket_decay.py](69_ticket_decay.py) — ticket decay: probation waiver strength decays half-life hangover/2; a late second turn waives little
- [70_one_cut_per_round_flap.py](70_one_cut_per_round_flap.py) — one-cut-per-round flap: penalty charged once per return round; a burst cannot stack to the cap
- [71_single_clock_waiver.py](71_single_clock_waiver.py) — single-clock waiver budget: one elapsed second buys relief from one clock, never both
- [72_deb_mirror.py](72_deb_mirror.py) — Debian package mirror: three nested witnesses + three-inventory divergence census; rebuild strip realigns md5sums, signed refused
- [73_two_flap_arming.py](73_two_flap_arming.py) — two-flap arming: first flip free/pending, second inside the window charges; lone flip never prices the slot
- [74_missing_sense_ignorance.py](74_missing_sense_ignorance.py) — missing-sense ignorance mass: an absent expected sense caps corroboration at 1-ignorance instead of survivors renormalising to full confidence
- [75_keep_priced_for.py](75_keep_priced_for.py) — keep-priced-for: charged flap score held at full price for return-window/4 before decay starts; brief quiet cannot launder churn
- [76_per_claim_vacuity.py](76_per_claim_vacuity.py) — per-claim vacuity: a missing sense caps only claims it could have contradicted, vacuity vector + cap_lift_sense named
- [77_two_half_life_decay.py](77_two_half_life_decay.py) — two-half-life decay: seeding returns decay the flap score at window/2 half-life, idle time at window; forgiveness earned by use
- [78_shapley_sense_credit.py](78_shapley_sense_credit.py) — Shapley sense credit: exact modality-coalition credit summing to the score; riding-along senses named, cooperation priced
- [79_cause_tagged_flap.py](79_cause_tagged_flap.py) — cause-tagged flap: probe-reopen component decays twice as slowly as ordinary flips; halving cuts ordinary first
- [80_unique_credit_ledger.py](80_unique_credit_ledger.py) — unique-credit ledger: leave-one-sense-out unique proof vs shared pool no single sense owns; pool-dominant flagged
- [81_probe_workload_credit.py](81_probe_workload_credit.py) — workload-validated probe credit: halving scales with probe-turn duration; trivial turns earn nothing and stay on probe
- [82_cumulative_probe_receipts.py](82_cumulative_probe_receipts.py) — cumulative probe receipts: small solid probe turns add up in a decayed ledger; stale receipts earn nothing
- [83_unique_proof_reputation.py](83_unique_proof_reputation.py) — unique-proof reputation: echo sessions bank 9.8 each by default, 1.8/0.8 with unique_proof on
- [84_executable_proof_table.py](84_executable_proof_table.py) — executable proof table: README proof commands extracted, allowlisted, run in CI; a lying row fails
- [85_registry_handshake.py](85_registry_handshake.py) — registry handshake rehearsal: draft server.json locked to the package, indexer initialize+tools/list proven, published: false
- [86_allowance_discounted_receipts.py](86_allowance_discounted_receipts.py) — allowance-discounted receipts: slicing earns zero, genuine turns accumulate, full turn exactly 1.0
- [87_whitewash_guard.py](87_whitewash_guard.py) — whitewashing fingerprint: relabelled discounted source inherits half its penalty, never silently
- [88_draining_allowance.py](88_draining_allowance.py) — draining allowance: padding costs receipts, ledger floors at 0, never debt
- [89_inheritance_forgiveness.py](89_inheritance_forgiveness.py) — inheritance forgiveness: banked unique proof forgives an inherited whitewash penalty linearly, echo forgives nothing
- [90_escrowed_drain.py](90_escrowed_drain.py) — escrowed drain: backchannel forgiven decayed, sustained padding forfeits
- [91_partner_diversity.py](91_partner_diversity.py) — partner-diversity forgiveness: one accomplice stalls at half, varied partners clear it
- [92_escrow_content_gate.py](92_escrow_content_gate.py) — escrow content gate: continuer full, correction none, filler half, unknown full
- [93_partner_standing.py](93_partner_standing.py) — partner standing: novelty is not independence, fresh sockpuppets corroborate at 1/3, established partners clear it
- [94_correction_charge.py](94_correction_charge.py) — correction charge: uh-uh during an open probe adds 0.0625 to the flap probe component, stacks to cap, outside a probe charges nothing
- [95_share_check.py](95_share_check.py) — share check: one gate for any file, magic over name, lying extension escalates, unknown never clean
- [96_seeded_standing.py](96_seeded_standing.py) — seeded standing: presence is not substance, solo seeding costs 4x, corroborated history pays full
- [97_repair_grading.py](97_repair_grading.py) — repair grading: open huh? charges 1/3, category who? 2/3, correction uh-uh full; open/category escrow half, ambiguous charges nothing
- [98_witness_diversity.py](98_witness_diversity.py) — witness diversity: one witness repeated is not many, sockpuppet pair stalls, varied witnesses clear it
- [99_repair_escalation.py](99_repair_escalation.py) — repair escalation: consecutive huh? charges 0.021/0.031/0.042 capped x2, continuer holds the streak, genuine turn resets
- [100_correlation_ceiling.py](100_correlation_ceiling.py) — correlation ceiling: bloc witnesses always together price as one effective witness (rho from journal co-presence, n_eff ceiling), varied witnesses pay full
- [101_repair_trajectory.py](101_repair_trajectory.py) — repair trajectory slope: huh? -> who? rising keeps x1.5, who? -> huh? falling jumps to x2, correction pins x2, continuer keeps the grade
- [102_dissent_proven.py](102_dissent_proven.py) — dissent-proven independence: bloc witnesses that sometimes split earn back effective witnesses (rho discounted by agree/(agree+dissent)), never-splitting bloc keeps the ceiling exactly
- [103_repair_offer.py](103_repair_offer.py) — restricted-offer ledger: "you mean X?" charges open rate, holds category difference; confirmation forfeits escrow, next initiator collects it, silence expires uncharged
- [104_double_fault.py](104_double_fault.py) — double-fault clawback: dissent relief escrowed against shared failure, each coincident verified refutation claws back one dissent credit
- [105_offer_overlap.py](105_offer_overlap.py) — candidate-overlap weighted settlement: partial repeat forfeits its share of offer escrow, collects the unconfirmed remainder; full confirms, zero expires uncharged
- [106_expected_coincidence.py](106_expected_coincidence.py) — expected-coincidence baseline: only double faults above base-rate expected coincidence claw back dissent; flaky independence untaxed, reliable pairs failing together taxed
- [107_offer_overlap_rarity.py](107_offer_overlap_rarity.py) — rarity-weighted overlap: rare candidate repeat is stronger acceptance evidence than a common one; weights 1/(1+prior count) capped at half, settlement by f_w
- [108_difficulty_stratified.py](108_difficulty_stratified.py) — difficulty-stratified baseline: expected coincidence summed per difficulty band (leave-pair-out refuted fraction of other exposed sources), so hard-event base rates cannot forgive easy-event double faults
- [109_offer_overlap_priming.py](109_offer_overlap_priming.py) — priming-echo discount: a candidate token primed in the turn before the offer echoes rather than accepts (interactive alignment); its rarity weight is halved before the cap, unprimed repeats credit more, uniform prime cancels
- [110_soft_band.py](110_soft_band.py) — soft band membership: fuzzy easy/hard membership (1 at d<=1/6 to 0 at d>=1/2) replaces the 1/3 difficulty cliff, fractional band counts, entropy reported
- [111_prime_recency.py](111_prime_recency.py) — prime-recency gradient: candidate token last seen d turns before the offer weighted 1 - 0.5**d (4-turn lookback, nearest only, distances reported); d=1 priming exactly, discount fades smoothly, past window rarity alone
- [112_split_dilution.py](112_split_dilution.py) — split-dilution correction: co-membership covariance w(1-w) x pooled rate added to soft expected (capped at stratified), so borderline expected 0.425 sits between the crisp endpoints instead of dipping to 0.375; far from edge soft exactly
- [113_prime_interference.py](113_prime_interference.py) — interference-weighted recency: effective distance d_eff = d + intervening_words/20 capped at d+1 (lag is intervening material, Deacon et al. 2004), multiplier 1 - 0.5**d_eff, words reported; d=1 recency exactly, long filler one step weaker, cap never crosses next integer
- [114_kish_deflated.py](114_kish_deflated.py) — Kish-deflated band shrink: per-band n_eff = exposed − Σshare(1−share) drives thin fallback + shrink, floored at split expected; borderline hard n_eff 1 thin pooled 0.1, raw 0.269 floored to 0.425
- [115_band_overlap.py](115_band_overlap.py) — Band-overlap blend: o = 2×mean(min(w,1−w)) blends kish expected toward pooled, floored at split, capped at stratified; borderline o 0.5 raw 0.4125 floored 0.425, spread o 0.25 1.5857 → 1.5893
- [116_separation_overlap.py](116_separation_overlap.py) — Separation-weighted overlap: w = 1−(1−o)×sep replaces o; identical crisp raw pooled 1.6, separated crisp kish 1.5, spread sep 0.603 w 0.5478 → 1.5935
- [117_evidence_separation.py](117_evidence_separation.py) — Evidence-weighted separation: sep_eff = sep×n_h/(n_h+2), n_h harmonic kish band n_eff; separated crisp sep 1 → 0.6667 raw 1.3, spread 0.603 → 0.3717 → 1.596
- [118_rate_variance_separation.py](118_rate_variance_separation.py) — Rate-variance-priced separation: n_info = n_h×m/(m+0.1), m band rate mass; separated crisp sep 1 → 0.6122 raw 1.2673, spread 0.603 → 0.3309 → 1.5965
- [119_pooled_relative_mass.py](119_pooled_relative_mass.py) — Pooled-relative mass threshold: t = min(0.1, max(0.02, pooled_rate)); low-fault t 0.02 n_info 2.3166 sep_eff 0.5367, borderline t 0.05, normal capped 0.1 unchanged
- [120_shrunk_pooled.py](120_shrunk_pooled.py) — Shrunk-pooled threshold: pooled_shrunk = (exposed×pooled+0.2)/(exposed+2); thin low-fault shrunk 0.0346 n_info 1.8739 sep_eff 0.4837, borderline 0.06, normal capped 0.1 unchanged
- [121_known_exposure.py](121_known_exposure.py) — known-exposure shrink weight: pooled_shrunk = (ov_n×pooled+0.2)/(ov_n+2); +63 unknown events shrunk 0.0224 not 0.02 floor, all-known exact
- [122_known_only_pooled.py](122_known_only_pooled.py) — known-only pooled rate: shrink priced from pooled_known over known-difficulty events only; +63 unknown padding shrunk stays 0.0346 exactly, all-known exact
- [123_missingness_share.py](123_missingness_share.py) — missingness-share priced prior: unknown share priced at the 0.1 prior (pattern-mixture); +63 unknown s 0.8986 priced 0.0915 shrunk 0.0934, all-known exact
- [124_unknown_pattern_delta.py](124_unknown_pattern_delta.py) — unknown-pattern fault delta: unknown pattern priced at max(0.1, its observed joint-fault rate); +7 fault unknown rate 0.7778 priced 0.3968, clean padding floor exact
- [125_one_sided_shadow.py](125_one_sided_shadow.py) — one-sided unknown shadow: solo faulting in the unknown band priced at half weight above the prior; +7 solo unknown shadow 0.7778 priced 0.2024, joint/clean exact
- [127_discordant_asymmetry.py](127_discordant_asymmetry.py) — discordant asymmetry shadow: exact unknown 2×2 solo split scaled by |b−c|/(b+c); alternating b=c=4 shadow 0 priced 0.1141, pure 7/0 exact, mixed 6/1 priced 0.127
- [128_exact_sign_evidence.py](128_exact_sign_evidence.py) — exact sign-evidence shadow: solo term scaled by 1 − exact two-sided sign p over discordant pairs; b=1,c=0 w 0, b=7,c=0 w 0.9844 priced 0.1993, same-asymmetry splits separated by scale
- [129_mid_p_sign_evidence.py](129_mid_p_sign_evidence.py) — mid-p sign-evidence shadow: half the observed split mass (Lancaster), m≥3 floor; b=1,c=0 w 0, b=3,c=0 w 0.875, b=7,c=0 w 0.9922 priced 0.2009
- [130_prior_sensitivity_sign.py](130_prior_sensitivity_sign.py) — prior-sensitivity sign shadow: min over Beta(a,a) prior class a∈{0.5,1,2}, gap reported, m≥3 floor; b=1,c=0 w 0, b=3,c=0 w 0.7812 gap 0.1525, b=7,c=0 w 0.9785 priced 0.1982
- [131_epsilon_contamination_sign.py](131_epsilon_contamination_sign.py) — epsilon-contamination sign shadow: min(robust w, eps=0.1 contamination w, worst q point mass at theta=1/2), gap reported, m≥3 floor; b=1,c=0 w 0, b=3,c=0 w 0.7763 gap 0.0049, b=20,c=10 w 0.7596 vs robust 0.9199
- [132_contamination_breakdown.py](132_contamination_breakdown.py) — contamination breakdown certificate: eps* smallest prior contamination pushing w to 0.5, closed form, pricing unchanged; b=3,c=0 eps* 0.3333, b=7,c=0 eps* 0.84, b=20,c=10 eps* 0.2481 vs b=6,c=1 0.3957
- [133_maximum_bias_area.py](133_maximum_bias_area.py) — maximum-bias area shadow: mean of w(eps) over eps in [0, 1/2], closed form; b=3,c=0 0.5924 vs eps=0.1 0.7763, b=20,c=10 0.4914 vs 0.7596
- [134_gross_error_sensitivity.py](134_gross_error_sensitivity.py) — gross-error sensitivity certificate: γ=-w'(0)=2·P_U·K beside area + eps*, pricing unchanged; b=3,c=0 0.9375, b=20,c=10 1.6735 locally fragile
- [135_evidence_half_life.py](135_evidence_half_life.py) — evidence half-life certificate: eps_half=p/(2q+p·r), contamination halving w, beside the Huber trio, pricing unchanged; b=3,c=0 0.3784, b=7,c=0 0.8414, b=20,c=10 0.2678
- [136_distrust_elasticity.py](136_distrust_elasticity.py) — distrust elasticity certificate: eta=-eps·w'(eps)/w(eps) at eps=0.1, relative fragility at the priced slice, beside half-life, pricing unchanged; b=3,c=0 0.1338, b=7,c=0 0.0155, b=2,c=1 1.0476 elastic
- [137_unit_elastic_point.py](137_unit_elastic_point.py) — unit-elastic point certificate: eps_1=p/(q+√(q·γ)), where eta turns elastic, beside elasticity, pricing unchanged; b=3,c=0 0.3486, b=7,c=0 0.7002, b=2,c=1 0.0976
- [138_elasticity_curvature.py](138_elasticity_curvature.py) — elasticity curvature certificate: kappa=d ln eta/d ln eps at eps=0.1, how fast fragility accelerates, beside eps_1, pricing unchanged; b=3,c=0 1.2391, b=7,c=0 1.2224, b=2,c=1 1.9524
- [139_turning_point_curvature.py](139_turning_point_curvature.py) — turning-point curvature certificate: kappa(eps_1), how violently evidence turns elastic once it turns, beside slice kappa, pricing unchanged; b=3,c=0 2.4221, b=7,c=0 5.8209, b=2,c=1 1.9069
- [140_transition_width.py](140_transition_width.py) — transition-width certificate: W=ln(eps_{eta=2}/eps_{eta=0.5}), sharp cliff vs coarse fade, beside turning kappa, pricing unchanged; b=3,c=0 0.5759, b=7,c=0 0.2424, b=2,c=1 0.7256
- [141_transition_skew.py](141_transition_skew.py) — transition-skew certificate: S=ln(eps_{eta=2}/eps_1)/ln(eps_1/eps_{eta=0.5}), upper vs lower half-width, beside W, pricing unchanged; b=3,c=0 0.7088, b=7,c=0 0.7074, b=2,c=1 0.7097
- [142_wide_window_skew.py](142_wide_window_skew.py) — wide-window skew certificate: S4=ln(eps_{eta=4}/eps_1)/ln(eps_1/eps_{eta=0.25}), Hinkley/Kelly widening beside S, pricing unchanged; b=3,c=0 0.5093, b=7,c=0 0.5018, b=2,c=1 0.5140
- [143_transition_kurtosis.py](143_transition_kurtosis.py) — transition-kurtosis certificate: K=[ln(eps_{eta=4}/eps_{eta=2})+ln(eps_{eta=0.5}/eps_{eta=0.25})]/W, Moors octile kurtosis beside S4, pricing unchanged; b=3,c=0 1.0327, b=7,c=0 1.1037, b=2,c=1 0.9906
- [144_transition_l_kurtosis.py](144_transition_l_kurtosis.py) — transition L-kurtosis certificate: tau4=lambda4/lambda2, Hosking L-kurtosis of log-eps crossings beside K, pricing unchanged; b=3,c=0 -0.4088, b=7,c=0 -0.3678, b=2,c=1 -0.4344
- [145_transition_l_skewness.py](145_transition_l_skewness.py) — transition L-skewness certificate: tau3=lambda3/lambda2, Hosking L-skewness of log-eps crossings beside tau4, pricing unchanged; b=3,c=0 -0.2073, b=7,c=0 -0.2160, b=2,c=1 -0.2019
- [146_transition_trimmed_l_skewness.py](146_transition_trimmed_l_skewness.py) — transition trimmed L-skewness certificate: inner-three L-skewness, extremes zero-weighted, beside tau3, pricing unchanged; b=3,c=0 -0.1704, b=7,c=0 -0.1714, b=2,c=1 -0.1698
- [126_share_check_tree.py](126_share_check_tree.py) — share-check a whole folder: one tree verdict, symlinks never followed, hidden files flagged, truncation never clean

The same list with longer descriptions lives in the
[main README](../README.md#examples-all-verified-runnable).
Found a counterexample to any rule above? That is exactly what
[Discussions](https://github.com/badrafinds/siraj-senses/discussions)
and [issues](https://github.com/badrafinds/siraj-senses/issues) are for.
- [147_transition_l_ratio_diagram_gap.py](147_transition_l_ratio_diagram_gap.py) — transition L-ratio-diagram gap certificate: G=tau4-(5*tau3^2-1)/4 below the Hosking-Wallis floor, beside trimmed tau3, pricing unchanged; b=3,c=0 -0.2125, b=7,c=0 -0.1761, b=2,c=1 -0.2353
- [148_transition_asymmetric_trim_split.py](148_transition_asymmetric_trim_split.py) — transition asymmetric-trim split certificate: D=tau3_TL(1,0)-tau3_TL(0,1) upper-four minus lower-four L-skew, beside G, pricing unchanged; b=3,c=0 -0.0456, b=7,c=0 -0.0089, b=2,c=1 -0.0682
- [149_transition_l_cv.py](149_transition_l_cv.py) — transition L-CV certificate: tau=lambda2/lambda1 Hosking L-CV of five eps crossings, beside D, pricing unchanged; b=3,c=0 0.2642, b=7,c=0 0.1217, b=2,c=1 0.3178
- [150_transition_tau5.py](150_transition_tau5.py) — transition tau5 certificate: tau5=lambda5/lambda2 fifth L-moment ratio of five log-eps crossings, beside tau, pricing unchanged; b=3,c=0 0.0082, b=7,c=0 -0.0048, b=2,c=1 0.0161
- [151_transition_filliben_ppcc.py](151_transition_filliben_ppcc.py) — transition Filliben PPCC certificate: r of five log-eps crossings vs normal medians, beside tau5, pricing unchanged; b=3,c=0 0.9808, b=7,c=0 0.9801, b=2,c=1 0.9810
- [152_transition_shapiro_wilk.py](152_transition_shapiro_wilk.py) — transition Shapiro-Wilk certificate: W of five log-eps crossings, beside PPCC r, pricing unchanged; b=3,c=0 0.9529, b=7,c=0 0.9531, b=2,c=1 0.9525
- [153_transition_shapiro_francia.py](153_transition_shapiro_francia.py) — transition Shapiro-Francia certificate: W' of five log-eps crossings, beside Wilk W, pricing unchanged; b=3,c=0 0.9611, b=7,c=0 0.9601, b=2,c=1 0.9616
- [154_transition_anderson_darling.py](154_transition_anderson_darling.py) — transition Anderson-Darling certificate: A^2 of five log-eps crossings, beside W', pricing unchanged; b=3,c=0 0.2059, b=7,c=0 0.2066, b=15,c=1 0.2069
- [155_rpm_mirror.py](155_rpm_mirror.py) — RPM package mirror: build host/packager/cookie/changelog census, scriptlet home paths/fetches, header-vs-cpio-vs-FILEDIGESTS divergence, rebuild strip with recomputed hashes, signed/zstd refused; share-check routes by magic

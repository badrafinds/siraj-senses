"""Event journal: every sense event, persisted and replayable.

SQLite (stdlib), one row per SenseEvent, grouped by session. Replay
re-runs the fusion brain over a stored session, so an agent can ask
"what did I see/hear then?" and get the same grounded timeline —
no model re-run, no invented memory.
"""
import json, sqlite3, threading, time, uuid
from .events import SenseEvent
from .fusion import fuse

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
  rowid INTEGER PRIMARY KEY AUTOINCREMENT,
  session TEXT NOT NULL,
  event_id TEXT NOT NULL,
  modality TEXT NOT NULL,
  label TEXT NOT NULL,
  confidence REAL NOT NULL,
  ts REAL NOT NULL,
  payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session, rowid);
CREATE INDEX IF NOT EXISTS idx_events_modality ON events(modality, ts);
CREATE TABLE IF NOT EXISTS outcomes(
  rowid INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL,
  verified INTEGER NOT NULL,
  weight REAL NOT NULL,
  ts REAL NOT NULL,
  note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS escalations(
  rowid INTEGER PRIMARY KEY AUTOINCREMENT,
  slot TEXT, scheme TEXT, channel TEXT NOT NULL,
  resolved INTEGER NOT NULL, acknowledged INTEGER NOT NULL,
  repeat_asked TEXT NOT NULL DEFAULT '[]',
  avoidable_repeat_count INTEGER NOT NULL DEFAULT 0,
  diagnosis TEXT, trigger TEXT, ts REAL NOT NULL,
  ack_latency_seconds REAL, hop INTEGER NOT NULL DEFAULT 1);
"""

class EventJournal:
    def __init__(self, path="siraj-senses-journal.db"):
        self.path = str(path)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.executescript(_SCHEMA)
        # Migrate pre-hop journals in place; old rows keep NULL
        # latency (unmeasured, never invented) and hop 1.
        cols = {r[1] for r in self._db.execute(
            "PRAGMA table_info(escalations)")}
        if "ack_latency_seconds" not in cols:
            self._db.execute("ALTER TABLE escalations ADD COLUMN"
                             " ack_latency_seconds REAL")
        if "hop" not in cols:
            self._db.execute("ALTER TABLE escalations ADD COLUMN"
                             " hop INTEGER NOT NULL DEFAULT 1")
        self._db.commit()

    def record(self, events, session=None):
        """Store events under a session id (generated if not given)."""
        session = session or f"s-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        rows = [(session, e.id, e.modality.value, e.label, e.confidence, e.ts,
                 json.dumps(e.to_dict())) for e in events]
        with self._lock:
            self._db.executemany(
                "INSERT INTO events(session,event_id,modality,label,confidence,ts,payload)"
                " VALUES(?,?,?,?,?,?,?)", rows)
            self._db.commit()
        return {"session": session, "recorded": len(rows)}

    def sessions(self):
        cur = self._db.execute(
            "SELECT session, COUNT(*), MIN(ts), MAX(ts) FROM events"
            " GROUP BY session ORDER BY MIN(ts)")
        return [{"session": s, "events": n, "first_ts": a, "last_ts": b}
                for s, n, a, b in cur.fetchall()]

    def events(self, session=None, modality=None, since=None, limit=1000):
        q, args = "SELECT payload FROM events WHERE 1=1", []
        if session: q += " AND session=?"; args.append(session)
        if modality: q += " AND modality=?"; args.append(str(modality))
        if since is not None: q += " AND ts>=?"; args.append(float(since))
        q += " ORDER BY rowid LIMIT ?"; args.append(int(limit))
        return [SenseEvent.from_dict(json.loads(r[0]))
                for r in self._db.execute(q, args).fetchall()]

    def replay(self, session, min_confidence=0.25):
        """Re-fuse a stored session: same brain, same answer, any time."""
        ev = self.events(session=session)
        if not ev:
            raise KeyError(f"unknown or empty session: {session}")
        out = fuse(ev, min_confidence=min_confidence)
        out["session"] = session
        return out

    def record_outcome(self, source, verified, weight=1.0, note=""):
        """Record explicit verification of a source's claim.

        Ground truth for credibility learning: verified credits the
        source, refuted debits it twice as much (credibility.py).
        """
        if not str(source).strip():
            raise ValueError("outcome source must be non-empty")
        if not 0 < float(weight) <= 5:
            raise ValueError("outcome weight must be in (0, 5]")
        with self._lock:
            self._db.execute(
                "INSERT INTO outcomes(source,verified,weight,ts,note)"
                " VALUES(?,?,?,?,?)",
                (str(source), 1 if verified else 0, float(weight),
                 time.time(), str(note)))
            self._db.commit()
        return {"source": str(source), "verified": bool(verified),
                "weight": float(weight), "recorded": True}

    def outcomes(self):
        cur = self._db.execute(
            "SELECT source,verified,weight,ts,note FROM outcomes"
            " ORDER BY rowid")
        return [{"source": s, "verified": bool(v), "weight": w,
                 "ts": ts, "note": n} for s, v, w, ts, n in cur]

    def credibility(self, half_life_days=30.0, now=None,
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
        """Per-source credibility learned from every journaled
        session plus recorded outcomes (see credibility.py).
        Pass the result straight to fuse(credibility=...)."""
        from .credibility import credibility_from_sessions
        grouped = [self.events(session=row["session"], limit=10**9)
                   for row in self.sessions()]
        return credibility_from_sessions(
            grouped, outcomes=self.outcomes(),
            half_life_days=half_life_days, now=now,
            unique_proof=unique_proof,
            whitewash_guard=whitewash_guard,
            inheritance_forgiveness=inheritance_forgiveness,
            partner_diversity=partner_diversity,
            partner_standing=partner_standing,
            seeded_standing=seeded_standing,
            witness_diversity=witness_diversity,
            correlation_ceiling=correlation_ceiling,
            dissent_proven_independence=dissent_proven_independence,
            double_fault_clawback=double_fault_clawback,
            expected_coincidence_baseline=(
                expected_coincidence_baseline),
            difficulty_stratified_baseline=(
                difficulty_stratified_baseline),
            soft_band_membership=soft_band_membership,
            split_dilution_correction=(
                split_dilution_correction),
            kish_deflated_band_shrink=(
                kish_deflated_band_shrink),
            band_overlap_blend=band_overlap_blend,
            separation_weighted_overlap=(
                separation_weighted_overlap),
            evidence_weighted_separation=(
                evidence_weighted_separation),
            rate_variance_priced_separation=(
                rate_variance_priced_separation),
            pooled_relative_mass_threshold=(
                pooled_relative_mass_threshold),
            shrunk_pooled_threshold=(
                shrunk_pooled_threshold),
            known_exposure_shrink_weight=(
                known_exposure_shrink_weight),
            known_only_pooled_rate=(
                known_only_pooled_rate),
            missingness_share_priced_prior=(
                missingness_share_priced_prior),
            unknown_pattern_fault_delta=(
                unknown_pattern_fault_delta),
            one_sided_unknown_shadow=(
                one_sided_unknown_shadow),
            discordant_asymmetry_shadow=(
                discordant_asymmetry_shadow),
            exact_sign_evidence_shadow=(
                exact_sign_evidence_shadow),
            mid_p_sign_evidence_shadow=(
                mid_p_sign_evidence_shadow),
            prior_sensitivity_sign_shadow=(
                prior_sensitivity_sign_shadow),
            epsilon_contamination_sign_shadow=(
                epsilon_contamination_sign_shadow),
            contamination_breakdown_certificate=(
                contamination_breakdown_certificate),
            maximum_bias_area_shadow=(
                maximum_bias_area_shadow),
            gross_error_sensitivity_certificate=(
                gross_error_sensitivity_certificate),
            evidence_half_life_certificate=(
                evidence_half_life_certificate),
            distrust_elasticity_certificate=(
                distrust_elasticity_certificate),
            unit_elastic_point_certificate=(
                unit_elastic_point_certificate),
            elasticity_curvature_certificate=(
                elasticity_curvature_certificate),
            turning_point_curvature_certificate=(
                turning_point_curvature_certificate),
            transition_width_certificate=(
                transition_width_certificate),
            transition_skew_certificate=(
                transition_skew_certificate),
            wide_window_skew_certificate=(
                wide_window_skew_certificate),
            transition_kurtosis_certificate=(
                transition_kurtosis_certificate),
            transition_l_kurtosis_certificate=(
                transition_l_kurtosis_certificate),
            transition_l_skewness_certificate=(
                transition_l_skewness_certificate),
            transition_trimmed_l_skewness_certificate=(
                transition_trimmed_l_skewness_certificate),
            transition_l_ratio_diagram_gap_certificate=(
                transition_l_ratio_diagram_gap_certificate),
            transition_asymmetric_trim_split_certificate=(
                transition_asymmetric_trim_split_certificate),
            transition_l_cv_certificate=(
                transition_l_cv_certificate),
            transition_tau5_certificate=(
                transition_tau5_certificate),
            transition_filliben_ppcc_certificate=(
                transition_filliben_ppcc_certificate),
            transition_shapiro_wilk_certificate=(
                transition_shapiro_wilk_certificate),
            transition_shapiro_francia_certificate=(
                transition_shapiro_francia_certificate),
            transition_anderson_darling_certificate=(
                transition_anderson_darling_certificate))

    def record_escalation(self, outcome):
        """Journal one escalation_outcome dict (readback.py):
        which channel/human got the packet, whether they picked
        it up and resolved the slot, and what they re-asked.
        Feeds learned_channel_order; unacknowledged packets stay
        visible instead of assumed complete."""
        if not isinstance(outcome, dict) or \
                outcome.get("kind") != "escalation_outcome":
            raise ValueError("outcome must be an "
                             "escalation_outcome dict")
        with self._lock:
            self._db.execute(
                "INSERT INTO escalations(slot,scheme,channel,"
                "resolved,acknowledged,repeat_asked,"
                "avoidable_repeat_count,diagnosis,trigger,ts,"
                "ack_latency_seconds,hop)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (outcome.get("slot"), outcome.get("scheme"),
                 outcome["channel"],
                 1 if outcome["resolved"] else 0,
                 1 if outcome["acknowledged"] else 0,
                 json.dumps(outcome.get("repeat_asked") or []),
                 int(outcome.get("avoidable_repeat_count") or 0),
                 outcome.get("diagnosis"),
                 outcome.get("trigger"),
                 outcome.get("ts")
                 if outcome.get("ts") is not None
                 else time.time(),
                 outcome.get("ack_latency_seconds"),
                 int(outcome.get("hop") or 1)))
            self._db.commit()
        return {"slot": outcome.get("slot"),
                "channel": outcome["channel"],
                "verdict": outcome.get("verdict"),
                "recorded": True}

    def escalations(self, slot=None):
        q, args = ("SELECT slot,scheme,channel,resolved,"
                   "acknowledged,repeat_asked,"
                   "avoidable_repeat_count,diagnosis,trigger,ts,"
                   "ack_latency_seconds,hop"
                   " FROM escalations"), []
        if slot is not None:
            q += " WHERE slot=?"; args.append(slot)
        q += " ORDER BY rowid"
        return [{"kind": "escalation_outcome", "slot": a,
                 "scheme": b, "channel": c, "resolved": bool(d),
                 "acknowledged": bool(e),
                 "repeat_asked": json.loads(f),
                 "avoidable_repeat_count": g, "diagnosis": h,
                 "trigger": i, "ts": j,
                 "ack_latency_seconds": k, "hop": l}
                for a, b, c, d, e, f, g, h, i, j, k, l
                in self._db.execute(q, args).fetchall()]

    def export_jsonl(self, path, session=None):
        ev = self.events(session=session, limit=10**9)
        with open(path, "w", encoding="utf-8") as f:
            for e in ev:
                f.write(json.dumps(e.to_dict()) + "\n")
        return {"exported": len(ev), "path": str(path)}

    def close(self):
        with self._lock:
            self._db.close()

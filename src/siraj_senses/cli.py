import os
import argparse, json, sys
from .events import SenseEvent, Modality
from .fusion import fuse

def _print(obj): print(json.dumps(obj, indent=2))

def _load_events(path):
    """Event list from a JSON file, or raise with a readable reason.

    fuse / journal record used to dump a raw traceback on a missing
    file, invalid JSON, or a malformed event, while every other
    command returns a JSON error + hint. Callers catch the same
    exception family the readback/reconcile commands already catch.
    """
    with open(path) as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("event file must be a JSON list of "
                         "sense events, e.g. examples/demo_events.json")
    return [SenseEvent.from_dict(d) for d in data]

def main(argv=None):
    p = argparse.ArgumentParser(prog="siraj-senses",
        description="Eyes, ears, mouth, documents, fusion brain for AI agents.")
    from . import __version__
    p.add_argument("--version", action="version",
                   version=f"siraj-senses {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="audited adapters + install state")
    f = sub.add_parser("fuse", help="fuse a JSON list of sense events")
    f.add_argument("file")
    sub.add_parser("demo", help="fusion brain on built-in sample events")
    sub.add_parser("tools", help="print MCP-shaped agent tool schemas (JSON)")
    sub.add_parser("mcp", help="MCP stdio server (JSON-RPC 2.0 on stdin/stdout)")
    t = sub.add_parser("tool", help="run one agent tool: tool NAME '{json args}'")
    t.add_argument("name"); t.add_argument("args", nargs="?", default="{}")
    j = sub.add_parser("journal", help="event journal: record / sessions / replay / credibility / outcome")
    jsub = j.add_subparsers(dest="jcmd", required=True)
    jr = jsub.add_parser("record", help="record a JSON event list")
    jr.add_argument("file"); jr.add_argument("--db", default="siraj-senses-journal.db")
    jr.add_argument("--session")
    js = jsub.add_parser("sessions", help="list journaled sessions")
    js.add_argument("--db", default="siraj-senses-journal.db")
    jp = jsub.add_parser("replay", help="re-fuse a journaled session")
    jp.add_argument("session"); jp.add_argument("--db", default="siraj-senses-journal.db")
    jc = jsub.add_parser("credibility", help="per-source credibility learned from the journal")
    jc.add_argument("--db", default="siraj-senses-journal.db")
    jc.add_argument("--half-life-days", type=float, default=30.0)
    jo = jsub.add_parser("outcome", help="record verified/refuted ground truth for a source")
    jo.add_argument("source"); jo.add_argument("verdict", choices=["verified", "refuted"])
    jo.add_argument("--db", default="siraj-senses-journal.db")
    jo.add_argument("--weight", type=float, default=1.0); jo.add_argument("--note", default="")
    rd = sub.add_parser("read", help="read a local document as Markdown (MarkItDown, local only)")
    rd.add_argument("file"); rd.add_argument("--max-bytes", type=int, default=25*1024*1024)
    rd.add_argument("--db", help="journal the document event into this SQLite db")
    rd.add_argument("--session", help="journal session id (with --db)")
    rd.add_argument("--json", action="store_true", help="print full JSON (markdown + fusion + journal)")
    lk = sub.add_parser("look", help="see an image: header facts always (zero models), YOLO + OCR when installed, named hints when not")
    lk.add_argument("file")
    au = sub.add_parser("audio", help="zero-model ears: WAV signal facts + ASR-readiness verdict (peak/RMS/clipping/silence/dead channel)")
    au.add_argument("file")
    vi = sub.add_parser("video", help="zero-model video container: MP4/MOV/WebM/MKV leak census + share_gate (GPS/device/attachments/trailing bytes, presence-only)")
    vi.add_argument("file")
    ar = sub.add_parser("archive", help="zero-model ZIP archive: central-directory leak census + share_gate (uid/gid extras, comments, __MACOSX junk, stub/appended bytes, presence-only)")
    ar.add_argument("file")
    tr = sub.add_parser("tar", help="zero-model TAR archive: header/pax leak census + share_gate (uname/gname, uid/gid, atime/ctime/comment/xattr pax keys, gzip/xz/bzip2/zstd wrapper census, appended bytes, presence-only)")
    tr.add_argument("file")
    sq = sub.add_parser("sqlite", help="zero-model SQLite database: deleted-content remnant census + share_gate (freelist/freeblocks/unallocated, app fingerprint, WAL sidecars, presence-only, never opened)")
    sq.add_argument("file")
    ft = sub.add_parser("font", help="zero-model font container: name-table people/licensee census + share_gate (designer/manufacturer/unique-ID, timestamps, vendor code, DSIG signer, WOFF licensee/private blocks, presence-only)")
    ft.add_argument("file")
    sz = sub.add_parser("sevenzip", help="zero-model 7z archive: header leak census + share_gate (names visible without password unless header-encrypted, FILETIMEs, attributes/Unix mode, anti-items, dummy padding, appended bytes, presence-only)")
    sz.add_argument("file")
    rr = sub.add_parser("rar", help="zero-model RAR archive: header leak census + share_gate (names visible without password unless header-encrypted, original archive name, comment, Unix owner names, ACL/alternate streams, old versions, SFX prefix, presence-only)")
    rr.add_argument("file")
    iso = sub.add_parser("iso", help="zero-model ISO 9660 image: three-inventory leak census + share_gate (plain/Joliet/Rock Ridge trees, publisher/preparer IDs, El Torito boot, isohybrid system area, UDF named not-censused, presence-only)")
    iso.add_argument("file")
    elf = sub.add_parser("elf", help="zero-model ELF binary: builder-identity leak census + share_gate (DWARF home paths, .comment compiler, build-id, RPATH, Go buildinfo, overlay, presence-only)")
    elf.add_argument("file")
    pe = sub.add_parser("pe", help="zero-model PE executable: build-machine witness census + share_gate (PDB path class/GUID, embedded PDB, Rich header, version identity, certificate, overlay, presence-only)")
    pe.add_argument("file")
    mo = sub.add_parser("macho", help="zero-model Mach-O executable: load-command witness census + share_gate (LC_UUID dSYM join key, rpath/install-name classes, symbol/stab names, code-signature team/entitlements, fat-slice divergence, overlay, presence-only)")
    mo.add_argument("file")
    db = sub.add_parser("deb", help="zero-model Debian package: three-inventory witness census + share_gate (ar stamps, control maintainer identity, script home paths/fetches, data-tar owners, changelog authors, md5sums/conffiles/data divergence, presence-only)")
    db.add_argument("file")
    rp = sub.add_parser("rpm", help="zero-model RPM package: header-vs-payload witness census + share_gate (build host, packager, cookie, changelog authors, scriptlet home paths/fetches, file owners, header/cpio/digest divergence, presence-only)")
    rp.add_argument("file")
    dc = sub.add_parser("document", help="zero-model documents: container facts + parse-ready verdict before any parser (encryption, macros, zip-bomb shape, lying extension)")
    dc.add_argument("file")
    sc = sub.add_parser("share-check", help="one share gate for any file: sniff magic (never extension), route to the matching census, one verdict; exit 0 only when every file is clean/share-with-note")
    sc.add_argument("files", nargs="+")
    sc.add_argument("--brief", action="store_true", help="one line per file: verdict, detected format, reasons (no nested census)")
    sc.add_argument("--recursive", action="store_true", help="directory arguments are scanned as trees: one verdict for the folder, symlinks named never followed, hidden files included")
    sc.add_argument("--max-files", type=int, default=1000, help="tree scan cap (default 1000); truncation escalates, never clean")
    vd = sub.add_parser("vad", help="voice-activity windows in a WAV (Silero ONNX or stdlib energy fallback)")
    vd.add_argument("file"); vd.add_argument("--db"); vd.add_argument("--session")
    st = sub.add_parser("stream", help="streaming ears: replay a WAV as live PCM, utterances print as they close")
    st.add_argument("file"); st.add_argument("--chunk-ms", type=int, default=100)
    st.add_argument("--transcribe", action="store_true",
                    help="Whisper-transcribe each utterance as it closes")
    st.add_argument("--language")
    st.add_argument("--stakes", default="normal",
                    help="trust-guard stakes: low/normal/high/critical")
    tn = sub.add_parser("turn", help="semantic turn-taking: commit or wait, from partial transcript + silence")
    tn.add_argument("text"); tn.add_argument("--silence-ms", type=int, default=0)
    tn.add_argument("--eagerness", default="normal", help="low/normal/high")
    rb = sub.add_parser("readback", help="plan digit-by-digit read-back for a numeric claim JSON file, or judge a reply with --reply")
    rb.add_argument("file"); rb.add_argument("--stakes", default="normal")
    rb.add_argument("--reply", help="human reply to judge against the plan in the file")
    rb.add_argument("--sources-json", help='reading->source map JSON, e.g. {"15":"ocr","50":"asr"}; needs --db')
    rb.add_argument("--db", help="journal db: record read-back outcomes per source (with --reply + --sources-json)")
    rb.add_argument("--history-json", help='verdict history JSON for this slot, e.g. ["inconclusive","impossible_produced"]: returns the budget next action (retry changed / escalate channel)')
    rb.add_argument("--packet", action="store_true",
                    help="file is a read-back plan: with --history-json, print the warm-handoff escalation packet instead of the next action")
    rb.add_argument("--trigger", default="budget_exhausted",
                    help="escalation trigger with --packet: budget_exhausted/caller_requested/risk")
    rb.add_argument("--outcome-channel", help="file is an escalation packet: judge the handoff (channel it went to; needs --db to journal, --resolved if it resolved the slot)")
    rb.add_argument("--resolved", action="store_true", help="with --outcome-channel: the slot was resolved")
    rb.add_argument("--unacknowledged", action="store_true", help="with --outcome-channel: nobody picked the packet up")
    rb.add_argument("--elapsed-seconds", type=float,
                    help="file is an escalation packet: seconds since current hop sent; with --tried-channels, decide wait/stop/re-route")
    rb.add_argument("--tried-channels", help="with --elapsed-seconds: comma-separated channels already sent to unacknowledged, current hop last")
    rb.add_argument("--acknowledged", action="store_true", help="with --elapsed-seconds: the packet was acknowledged (stops the chain)")
    rb.add_argument("--repeat-asked", help="with --outcome-channel: comma-separated packet fields re-asked anyway (avoidable repeats)")
    rb.add_argument("--outcomes-json", help="journaled escalation outcomes JSON list: with --packet, learned channel + promoted field; alone with --field-ranking, rank re-asked fields")
    rb.add_argument("--field-ranking", action="store_true", help="file is an outcomes JSON list: rank packet fields re-asked avoidably (60-day decay, per-receiver slicing, hysteresis)")
    rb.add_argument("--currently-promoted", help="with --field-ranking/--packet: field the last packet promoted; it holds the whisper through the [0.5, 1.0) deadband")
    rb.add_argument("--target-receiver", help="with --field-ranking/--packet: receiver this packet is headed to; a receiver_specific field promotes only for its culprit receiver")
    rb.add_argument("--ack-latency-seconds", type=float, help="with --outcome-channel: measured seconds from hop sent to acknowledgement")
    rb.add_argument("--hop", type=int, default=1, help="with --outcome-channel: which escalation hop this was (1-based)")
    rb.add_argument("--total-elapsed-seconds", type=float, help="with --elapsed-seconds: seconds since the FIRST hop (total caller wait)")
    rb.add_argument("--total-wait-seconds", type=float, help="with --elapsed-seconds: caller total patience cap (default by stakes)")
    rb.add_argument("--wait-plan", action="store_true", help="file is an escalation packet: per-hop ack windows fitting the total-wait cap (uses --outcomes-json latencies)")
    rb.add_argument("--now", type=float, help="epoch seconds 'now' for decay of dated outcomes (reproducible, never hidden wall-clock)")
    rb.add_argument("--slot", help="with --field-ranking: only this slot")
    rb.add_argument("--scheme", help="with --field-ranking: only this scheme")
    rb.add_argument("--identifier", action="store_true",
                    help="identifier claim/conflict/plan: NATO-word read-back, eliminated readings never offered")
    ci = sub.add_parser("check-id", help="validate an identifier check digit (luhn/gs1/isbn10/isbn13/iban/verhoeff/damm); extra values = checksum tie-break; --repair names repair suspects (single ? = erasure)")
    ci.add_argument("scheme"); ci.add_argument("values", nargs="+")
    ci.add_argument("--repair", action="store_true",
                    help="name repair suspects for one failing reading; never auto-applies")
    rc = sub.add_parser("reconcile", help="invoice arithmetic self-check from a JSON file (lines/subtotal/tax/total...)")
    rc.add_argument("file")
    vc = sub.add_parser("voices", help="discover Piper voices + MODEL_CARD license verdicts")
    vc.add_argument("dirs", nargs="+")
    sv = sub.add_parser("serve", help="localhost-only HTTP API (POST /fuse)")
    sv.add_argument("--host", default="127.0.0.1"); sv.add_argument("--port", type=int, default=8765)
    a = p.parse_args(argv)

    if a.cmd == "doctor":
        from .tools import dispatch
        for ad in dispatch("senses_doctor")["adapters"]:
            print(f"{ad['sense']:5} {ad['name']:10} audit={ad['audit']:28} "
                  f"installed={ad['installed']}  {ad['install']}")
        return 0
    if a.cmd == "fuse":
        try:
            events = _load_events(a.file)
        except (OSError, ValueError, TypeError, KeyError) as e:
            _print({"error": "bad_events",
                    "hint": f"{a.file}: {e}"}); return 1
        _print(fuse(events)); return 0
    if a.cmd == "demo":
        events = [SenseEvent(Modality.VISION, "invoice", 0.94, bbox=(0.1,0.1,0.9,0.9), source="demo"),
                  SenseEvent(Modality.OCR, "text", 0.98, text="Total 4,900 DZD", bbox=(0.2,0.7,0.6,0.8), source="demo"),
                  SenseEvent(Modality.VOICE_ACTIVITY, "voice", 1.0, start=0.0, end=2.5, source="demo"),
                  SenseEvent(Modality.SPEECH, "speech", 1.0, text="Read the total please", start=0.1, end=2.4, source="demo")]
        _print(fuse(events)); return 0
    if a.cmd == "tools":
        from .tools import tool_schemas
        _print({"tools": tool_schemas()}); return 0
    if a.cmd == "mcp":
        from .mcp_server import serve_stdio
        return serve_stdio()
    if a.cmd == "tool":
        from .tools import dispatch
        try:
            tool_args = json.loads(a.args)
        except json.JSONDecodeError as e:
            _print({"error": "bad_json",
                    "hint": f"tool args must be a JSON object: {e}"})
            return 1
        out = dispatch(a.name, tool_args)
        _print(out)
        return 1 if "error" in out else 0
    if a.cmd == "journal":
        from .journal import EventJournal
        journal = EventJournal(a.db)
        try:
            if a.jcmd == "record":
                try:
                    events = _load_events(a.file)
                except (OSError, ValueError, TypeError, KeyError) as e:
                    _print({"error": "bad_events",
                            "hint": f"{a.file}: {e}"}); return 1
                _print(journal.record(events, session=a.session))
            elif a.jcmd == "sessions":
                _print({"sessions": journal.sessions()})
            elif a.jcmd == "replay":
                _print(journal.replay(a.session))
            elif a.jcmd == "credibility":
                _print(journal.credibility(half_life_days=a.half_life_days))
            elif a.jcmd == "outcome":
                _print(journal.record_outcome(
                    a.source, a.verdict == "verified",
                    weight=a.weight, note=a.note))
        finally:
            journal.close()
        return 0
    if a.cmd == "read":
        from .tools import dispatch
        args = {"document_path": a.file, "max_bytes": a.max_bytes}
        if a.db: args["journal_path"] = a.db
        if a.session: args["session"] = a.session
        out = dispatch("senses_read_document", args)
        if "markdown" in out and not a.json:
            print(out["markdown"])
            if "journal" in out:
                print(f"[journaled: session={out['journal']['session']} "
                      f"events={out['journal']['recorded']}]", file=sys.stderr)
        else: _print(out)
        return 0 if "markdown" in out else 1
    if a.cmd == "look":
        from .tools import dispatch
        out = dispatch("senses_look", {"image_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "audio":
        from .tools import dispatch
        out = dispatch("senses_audio_facts", {"audio_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "video":
        from .tools import dispatch
        out = dispatch("senses_video_facts", {"video_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "archive":
        from .tools import dispatch
        out = dispatch("senses_archive_facts", {"archive_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "tar":
        from .tools import dispatch
        out = dispatch("senses_tar_facts", {"archive_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "sqlite":
        from .tools import dispatch
        out = dispatch("senses_sqlite_facts", {"db_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "font":
        from .tools import dispatch
        out = dispatch("senses_font_facts", {"font_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "sevenzip":
        from .tools import dispatch
        out = dispatch("senses_sevenzip_facts", {"archive_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "rar":
        from .tools import dispatch
        out = dispatch("senses_rar_facts", {"archive_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "iso":
        from .tools import dispatch
        out = dispatch("senses_iso_facts", {"image_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "elf":
        from .tools import dispatch
        out = dispatch("senses_elf_facts", {"binary_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "pe":
        from .tools import dispatch
        out = dispatch("senses_pe_facts", {"binary_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "macho":
        from .tools import dispatch
        out = dispatch("senses_macho_facts", {"binary_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "deb":
        from .tools import dispatch
        out = dispatch("senses_deb_facts", {"package_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "rpm":
        from .tools import dispatch
        out = dispatch("senses_rpm_facts", {"package_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "document":
        from .tools import dispatch
        out = dispatch("senses_document_facts", {"document_path": a.file})
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "share-check":
        from .sharecheck import share_check, share_check_tree
        worst = 0
        results = []
        for path in a.files:
            try:
                if a.recursive and os.path.isdir(path):
                    out = share_check_tree(path,
                                           max_files=a.max_files)
                elif os.path.isdir(path):
                    out = {"path": path,
                           "verdict": "unknown_inspect_first",
                           "detected_format": None,
                           "reasons": ["is_directory_use_recursive"]}
                else:
                    out = share_check(path)
            except FileNotFoundError:
                out = {"path": path, "verdict": "unknown_inspect_first",
                       "detected_format": None,
                       "reasons": ["file_not_found"]}
            if out["verdict"] not in ("clean_to_share",
                                      "share_with_note"):
                worst = 1
            results.append(out)
            if a.brief and "files_scanned" in out:
                print(f"{out['verdict']:24} "
                      f"{out['files_scanned']} files  {path}  "
                      f"{out['summary']}")
                for f in out["files"]:
                    if f["verdict"] not in ("clean_to_share",
                                            "share_with_note"):
                        print(f"  {f['verdict']:24} {f['path']}"
                              f"  [{', '.join(f['reasons'])}]")
            elif a.brief:
                print(f"{out['verdict']:24} "
                      f"{str(out.get('detected_format')):12} {path}"
                      + (f"  [{', '.join(out['reasons'])}]"
                         if out["reasons"] else ""))
        if not a.brief:
            _print(results[0] if len(results) == 1 else
                   {"files": results,
                    "summary": {v: sum(1 for r in results
                                        if r["verdict"] == v)
                                for v in sorted(
                                    {r["verdict"] for r in results})}})
        return worst
    if a.cmd == "vad":
        from .tools import dispatch
        args = {"audio_path": a.file}
        if a.db: args["journal_path"] = a.db
        if a.session: args["session"] = a.session
        out = dispatch("senses_vad", args)
        _print(out)
        return 0 if "error" not in out else 1
    if a.cmd == "stream":
        from .streaming import listen_stream, wav_chunks, whisper_transcriber
        from .adapters import InstallHint
        try:
            rate, chunks = wav_chunks(a.file, a.chunk_ms)
        except FileNotFoundError:
            _print({"error": "audio_not_found",
                    "hint": f"no such audio file: {a.file}"}); return 1
        except (ValueError, EOFError) as e:
            _print({"error": "audio_unreadable", "hint": str(e)}); return 1
        transcriber = None
        if a.transcribe:
            import importlib.util
            if importlib.util.find_spec("whisper") is None:
                print("[no transcript: pip install openai-whisper — "
                      "segments below are real, nothing fabricated]",
                      file=sys.stderr)
            else:
                transcriber = whisper_transcriber(language=a.language)
        events = []
        try:
            for item in listen_stream(chunks, sample_rate=rate,
                                      transcriber=transcriber,
                                      stakes=a.stakes):
                seg = item["segment"]
                if item["type"] == "segment":
                    events.append(item["event"])
                    print(f"[{seg.start:6.2f}s -> {seg.end:6.2f}s] utterance "
                          f"({seg.duration:.2f}s, peak_rms={seg.peak_rms:.3f})",
                          flush=True)
                else:
                    events += item["events"]
                    for e in item["events"]:
                        print(f"[{e.start:6.2f}s -> {e.end:6.2f}s] {e.text}",
                              flush=True)
                    g = item["guard"]
                    print(f"  guard: {g['decision']} "
                          f"({'; '.join(g['reasons'])})", flush=True)
        except InstallHint as e:
            print(f"[no transcript: {e}]", file=sys.stderr)
        _print({"segments": sum(1 for e in events
                                 if e.modality == Modality.VOICE_ACTIVITY),
                "fusion": fuse(events)})
        return 0
    if a.cmd == "turn":
        from .turntaking import assess_turn
        try:
            _print(assess_turn(a.text, a.silence_ms, a.eagerness))
        except ValueError as e:
            _print({"error": "bad_eagerness", "hint": str(e)}); return 1
        return 0
    if a.cmd == "check-id":
        from .checkdigit import (checksum_tiebreak,
                                 identifier_check,
                                 identifier_repair)
        try:
            out = (identifier_repair(a.values[0], a.scheme)
                   if a.repair and len(a.values) == 1
                   else identifier_check(a.values[0], a.scheme)
                   if len(a.values) == 1
                   else checksum_tiebreak(a.values, a.scheme))
        except ValueError as e:
            _print({"error": "bad_identifier", "hint": str(e)}); return 1
        _print(out)
        return 0 if out.get("valid", out.get("decisive")) else 1
    if a.cmd == "readback":
        from .readback import (apply_identifier_readback,
                               apply_readback, escalation_outcome,
                               escalation_packet,
                               parse_identifier_reply,
                               parse_readback_reply,
                               plan_identifier_readback, plan_readback,
                               readback_next_action,
                               repeat_ask_field_ranking,
                               escalation_wait_plan,
                               reescalation_check)
        plan_fn = (plan_identifier_readback if a.identifier
                   else plan_readback)
        parse_fn = (parse_identifier_reply if a.identifier
                    else parse_readback_reply)
        apply_fn = (apply_identifier_readback if a.identifier
                    else apply_readback)
        try:
            with open(a.file) as fh:
                data = json.load(fh)
            if a.elapsed_seconds is not None:
                out = reescalation_check(
                    data, a.elapsed_seconds,
                    acknowledged=a.acknowledged,
                    tried_channels=[c.strip() for c in
                                    (a.tried_channels or "")
                                    .split(",") if c.strip()],
                    outcomes=(json.loads(a.outcomes_json)
                              if a.outcomes_json else None),
                    total_elapsed_seconds=
                    a.total_elapsed_seconds,
                    total_wait_seconds=a.total_wait_seconds)
                _print(out)
                return 0 if out["action"] in (
                    "wait", "stop_acknowledged") else 1
            if a.outcome_channel:
                out = escalation_outcome(
                    data, a.outcome_channel, a.resolved,
                    acknowledged=not a.unacknowledged,
                    repeat_asked=[f.strip() for f in
                                  (a.repeat_asked or "").split(",")
                                  if f.strip()],
                    ack_latency_seconds=a.ack_latency_seconds,
                    hop=a.hop)
                if a.db:
                    from .journal import EventJournal
                    journal = EventJournal(a.db)
                    try:
                        journal.record_escalation(out)
                    finally:
                        journal.close()
                    out["journaled"] = True
                _print(out)
                return 0 if out["verdict"] in (
                    "resolved_clean", "resolved_with_repeat") else 1
            if a.wait_plan:
                out = escalation_wait_plan(
                    data,
                    outcomes=(json.loads(a.outcomes_json)
                              if a.outcomes_json else None),
                    total_wait_seconds=a.total_wait_seconds)
                _print(out)
                return 0
            if a.field_ranking:
                out = repeat_ask_field_ranking(
                    data, slot=a.slot, scheme=a.scheme,
                    now=a.now,
                    currently_promoted=a.currently_promoted,
                    target_receiver=a.target_receiver)
                _print(out)
                return 0
            if a.history_json and a.packet:
                out = escalation_packet(
                    data, json.loads(a.history_json),
                    trigger=a.trigger,
                    outcomes=(json.loads(a.outcomes_json)
                              if a.outcomes_json else None),
                    now=a.now,
                    currently_promoted=a.currently_promoted,
                    target_receiver=a.target_receiver)
                _print(out)
                return 1
            if a.history_json:
                out = readback_next_action(
                    json.loads(a.history_json))
                _print(out)
                return 0 if out["action"] in ("ask", "retry",
                                              "done") else 1
            if a.reply and a.sources_json:
                if not a.db:
                    raise ValueError("--sources-json needs --db so "
                                     "outcomes are recorded")
                from .journal import EventJournal
                journal = EventJournal(a.db)
                try:
                    out = apply_fn(
                        journal, data, a.reply,
                        json.loads(a.sources_json))
                finally:
                    journal.close()
            else:
                out = (parse_fn(data, a.reply) if a.reply
                       else plan_fn(data, a.stakes))
        except (ValueError, TypeError, KeyError, OSError) as e:
            _print({"error": "bad_readback", "hint": str(e)}); return 1
        _print(out)
        return 1 if out.get("verdict") in (
            "inconclusive", "impossible_produced",
            "group_length_mismatch") else 0
    if a.cmd == "reconcile":
        from .reconcile import reconcile_invoice
        try:
            data = json.load(open(a.file))
            out = reconcile_invoice(**data)
        except (OSError, ValueError, TypeError) as e:
            _print({"error": "bad_invoice", "hint": str(e)}); return 1
        _print(out)
        return 1 if out["verdict"] == "failed" else 0
    if a.cmd == "voices":
        from .voices import discover_voices
        voices = discover_voices(a.dirs)
        for v in voices:
            verdict = {True: "commercial OK", False: "NON-COMMERCIAL",
                       None: "license UNKNOWN"}[v.commercial]
            print(f"{v.name:28} {v.language or '?':8} {v.sample_rate or '?'}Hz  "
                  f"{v.license_name:16} {verdict}")
        if not voices: print("no Piper voices (.onnx) found under:", *a.dirs)
        return 0
    if a.cmd == "serve":
        from .server import serve
        print(f"siraj-senses API on http://{a.host}:{a.port} (localhost only)")
        serve(a.host, a.port); return 0
if __name__ == "__main__": sys.exit(main())

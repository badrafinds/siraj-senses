# Siraj Senses 💡


![Siraj Senses — eyes, ears, mouth, documents, one honest ledger](assets/senses-card.jpg)

**Give your AI agent eyes, ears, a mouth, and document reading — local-first, audited, with the fusion brain none of the parts have alone.**

[![CI](https://github.com/badrafinds/siraj-senses/actions/workflows/ci.yml/badge.svg)](https://github.com/badrafinds/siraj-senses/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Seven great open-source projects give an agent senses. Each one alone is
a tool. Siraj Senses is the layer above them: one event model,
cross-modal grounding (which object is this text printed on? which
speech segment is real voice?), safety gates the upstreams lack, a
localhost-only API, an MCP server any agent client can call, and an
audit trail for every upstream before it is trusted.

## Check it in a minute

| Claim | Where to check |
|---|---|
| 1435 tests, 50 MCP tools, 155 examples. | `python3 -m unittest discover -s tests`, `PYTHONPATH=src python3 -m siraj_senses.cli tools`, [examples/](examples/) |
| The core runs with zero dependencies and no models. | `PYTHONPATH=src python3 -m siraj_senses.cli demo` on a fresh clone |
| A missing model returns an install hint. It never invents a result. | `PYTHONPATH=src python3 -m siraj_senses.cli doctor`, then any sense command without its extra installed |
| Fusion of 300 events takes about 4.6 ms median on the measured machine. | [docs/BENCHMARKS.md](docs/BENCHMARKS.md), with the method |
| Every upstream was source-scanned before listing. | [docs/AUDIT.md](docs/AUDIT.md) |

What it cannot do yet: there is no PyPI package, so you clone from
source or run the container image below for now. The heavy models stay out of the repo; you install
the extra for the sense you want. Semantic turn-taking cues are
English only, and other text returns `uncertain`. YOLO is AGPL-3.0
and Piper is GPL-3.0, so check those obligations before commercial
redistribution.

## 30-second quickstart (no models, no dependencies)

```bash
git clone https://github.com/badrafinds/siraj-senses
cd siraj-senses
PYTHONPATH=src python3 -m siraj_senses.cli demo     # fusion brain on sample events
PYTHONPATH=src python3 -m siraj_senses.cli doctor   # audited adapters + install state
PYTHONPATH=src python3 -m siraj_senses.cli tools    # MCP tool schemas (JSON)
python3 -m unittest discover -s tests               # full test suite
```

Use it from Python, or serve it to any MCP client:

```python
from siraj_senses import dispatch
dispatch("senses_doctor")                   # what's audited / installed
dispatch("senses_fuse", {"events": [...]})  # grounded timeline, no models
```

```bash
PYTHONPATH=src python3 -m siraj_senses.cli mcp   # MCP stdio server (JSON-RPC 2.0)
```

Or run the MCP server from the container image (zero
dependencies, non-root), published to GHCR and listed in
the official MCP Registry as
`io.github.badrafinds/siraj-senses`:

```bash
docker run --rm -i ghcr.io/badrafinds/siraj-senses:0.14.0
```

## Add a sense when you're ready

Adapters are lazy and honest: a missing model returns an install hint,
never a fake result. Install only the sense you need:

```bash
pip install -e ".[documents]"   # read PDF/Word/PowerPoint/Excel/HTML -> Markdown
pip install -e ".[ears]"        # Whisper + Silero VAD
pip install -e ".[vision]"      # YOLO eyes
pip install -e ".[ocr]"         # PaddleOCR
pip install -e ".[mouth]"       # Piper offline TTS
```

```bash
PYTHONPATH=src python3 -m siraj_senses.cli read invoice.pdf   # local file -> Markdown
PYTHONPATH=src python3 -m siraj_senses.cli read invoice.docx --db journal.db --session inv1  # + journal it
PYTHONPATH=src python3 -m siraj_senses.cli look photo.jpg   # header facts always; YOLO+OCR when installed, named hints when not
PYTHONPATH=src python3 -m siraj_senses.cli audio call.wav     # zero-model ears: signal facts + ASR-readiness, container leak census
PYTHONPATH=src python3 -m siraj_senses.cli video clip.mp4     # zero-model video container: GPS/device/attachment leak census + share_gate
PYTHONPATH=src python3 -m siraj_senses.cli archive share.zip  # zero-model ZIP: central-directory leak census + share_gate
PYTHONPATH=src python3 -m siraj_senses.cli tar share.tar  # zero-model TAR: header/pax leak census + share_gate (uname/gname, atime/ctime/comment/xattr keys)
PYTHONPATH=src python3 -m siraj_senses.cli sqlite app.db      # zero-model SQLite: deleted-content remnant census + share_gate (never opened)
PYTHONPATH=src python3 -m siraj_senses.cli font brand.ttf      # zero-model font: name-table people/licensee census + share_gate (designer/unique-ID/WOFF licensee, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli sevenzip share.7z   # zero-model 7z: header census + share_gate (names visible unless header-encrypted, FILETIMEs, anti-items, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli rar share.rar   # zero-model RAR: header census + share_gate (names visible unless header-encrypted, original archive name, comment, Unix owner names, ACL/alternate streams, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli iso share.iso   # zero-model ISO 9660: three-inventory census + share_gate (plain/Joliet/Rock Ridge trees, publisher/preparer IDs, El Torito boot, UDF named not-censused, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli pe app.exe       # zero-model PE: build-machine witness census + share_gate (PDB path class/GUID, embedded PDB, Rich header, version identity, certificate, overlay, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli macho ./app       # zero-model Mach-O: load-command witness census + share_gate (LC_UUID dSYM join, rpath classes, signature team/entitlements, fat-slice divergence, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli elf ./prog        # zero-model ELF: builder-identity census + share_gate (DWARF home paths, .comment compiler, build-id, RPATH, Go buildinfo, overlay, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli deb mypkg.deb       # zero-model .deb: three-inventory witness census + share_gate (ar stamps, maintainer identity, script home paths/fetches, changelog authors, md5sums/conffiles/data divergence, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli rpm mypkg.rpm       # zero-model .rpm: header-vs-payload witness census + share_gate (build host, packager, cookie, changelog authors, scriptlet home paths/fetches, file owners, header/cpio/digest divergence, presence-only)
PYTHONPATH=src python3 -m siraj_senses.cli share-check --brief dist/*  # one gate, any file: sniff magic, route to the right census, one verdict; exit 1 if anything is not clean
PYTHONPATH=src python3 -m siraj_senses.cli document contract.pdf  # container facts + parse-ready verdict before any parser
PYTHONPATH=src python3 -m siraj_senses.cli vad call.wav       # voice windows (Silero ONNX, else stdlib energy VAD)
PYTHONPATH=src python3 -m siraj_senses.cli stream call.wav --transcribe  # live ears: utterances print as they close, Whisper per utterance
PYTHONPATH=src python3 -m siraj_senses.cli turn "that is all" --silence-ms 800  # semantic turn-taking: commit or wait
PYTHONPATH=src python3 -m siraj_senses.cli readback claim.json  # digit-by-digit read-back plan for a numeric claim
PYTHONPATH=src python3 -m siraj_senses.cli check-id luhn 79927398713  # check-digit verdict (well-formed only, never proof)
PYTHONPATH=src python3 -m siraj_senses.cli reconcile invoice.json  # invoice arithmetic self-check
PYTHONPATH=src python3 -m siraj_senses.cli fuse events.json   # fuse a JSON list of sense events
PYTHONPATH=src python3 -m siraj_senses.cli tool senses_doctor  # run one agent tool by name
PYTHONPATH=src python3 -m siraj_senses.cli voices ~/piper-voices  # per-voice license verdicts
PYTHONPATH=src python3 -m siraj_senses.cli journal record examples/demo_events.json --session first
PYTHONPATH=src python3 -m siraj_senses.cli journal replay first   # re-fuse stored senses
PYTHONPATH=src python3 -m siraj_senses.cli serve              # localhost-only HTTP API (POST /fuse)
```

## Examples (all verified runnable)

- [examples/01_fusion.py](examples/01_fusion.py) — grounding, zero dependencies
- [examples/02_read_and_replay.py](examples/02_read_and_replay.py) — read a DOCX, journal, replay (`[documents]` extra)
- [examples/03_mcp_client.py](examples/03_mcp_client.py) — MCP handshake + `senses_vad` over stdio, zero dependencies
- [examples/04_streaming_ears.py](examples/04_streaming_ears.py) — streaming VAD: utterances close live, chunk-size independent, zero dependencies
- [examples/05_turn_taking.py](examples/05_turn_taking.py) — semantic turn-taking: commit fast when finished, wait through thinking pauses
- [examples/06_numeric_conflicts.py](examples/06_numeric_conflicts.py) — numeric slot conflicts: senses reading different numbers, separators never guessed
- [examples/07_credibility.py](examples/07_credibility.py) — journal-driven credibility: a repeat-offender sense gets discounted, history never boosts
- [examples/08_reconcile.py](examples/08_reconcile.py) — arithmetic reconciliation: the invoice checks itself, residual names the likely fault
- [examples/09_spoken_numbers.py](examples/09_spoken_numbers.py) — spoken numbers: ears write "fifty", eyes write "15", fusion names the teen/tens confusion
- [examples/10_numeric_agreement.py](examples/10_numeric_agreement.py) — numeric agreement: shared ambiguity is not agreement, correlated witnesses earn nothing
- [examples/11_readback.py](examples/11_readback.py) — read-back confirmation: verify digit-by-digit in a different encoding, yes/roger confirm nothing
- [examples/12_checkdigit_readback.py](examples/12_checkdigit_readback.py) — checksum tie-break eliminates, never confirms; read-back verdicts journal per source so credibility learns
- [examples/13_identifier_repair.py](examples/13_identifier_repair.py) — identifier repair suspects (erasure fill reconstructed-not-read, transposition/glyph suspects, ambiguity counted), Verhoeff/Damm catch the 09/90 swap Luhn misses
- [examples/14_identifier_fusion.py](examples/14_identifier_fusion.py) — identifier slots in fusion: checksum as a third sense (agree-valid accepts, agree-impossible conflicts, tie-break eliminates never confirms)
- [examples/15_identifier_readback.py](examples/15_identifier_readback.py) — identifier outcome loop: NATO-word read-back, eliminated readings never offered, verdicts journal per source
- [examples/16_chunked_identifier_readback.py](examples/16_chunked_identifier_readback.py) — chunked IBAN read-back: printed groups of four, boundary echo, slip localised to one group, splice re-production checksum-gated
- [examples/17_readback_budget.py](examples/17_readback_budget.py) — read-back budget + E-set targeted re-ask: one changed-strategy retry, then switch channel (type/show/keypad) instead of looping the voice prompt; E-set-only slips re-produce just those positions
- [examples/18_escalation_packet.py](examples/18_escalation_packet.py) — escalation context packet: warm handoff so the caller repeats nothing (attempts, localisation, no-input vs no-match diagnosis, do-not-reask; eliminated/suspect contents never travel, counts only)
- [examples/19_escalation_outcome.py](examples/19_escalation_outcome.py) — escalation outcome loop: journal which channel/human picked the packet up and resolved the slot, count only avoidable re-asks against handoff quality, and let two acknowledged wins outrank the failure-kind channel guess
- [examples/20_reescalation.py](examples/20_reescalation.py) — re-escalation + learned starting budget: an unacknowledged packet waits a stakes-scaled window, ack stops the chain even late, then ownership moves to the next untried channel/human/terminal (never re-send to an owner who ignored it); a slot that exhausted voice twice and resolved on one channel starts there next session
- [examples/21_repeat_ask_ranking.py](examples/21_repeat_ask_ranking.py) — repeat-ask field ranking + channel decay: the field receivers re-ask avoidably most becomes the next packet's check-first whisper (one field only; policy re-verification never counts, evidence decays)
- [examples/22_hop_journal.py](examples/22_hop_journal.py) — hop journal + total-wait cap + half-open voice probe: ack windows become the p90 of measured hop latencies, per-hop waits shrink to fit total patience, a learned voice-skip earns one probe back
- [examples/23_promotion_hysteresis.py](examples/23_promotion_hysteresis.py) — promotion hysteresis + asymmetric decay + per-receiver slicing: the check-first whisper holds through a deadband instead of flip-flopping, layout evidence decays slower than channel evidence, one receiver's screen is not blamed on the packet
- [examples/24_promotion_debounce.py](examples/24_promotion_debounce.py) — debounce + receiver-targeted whisper + decaying clean veto: two re-asks in one bad shift are one incident, a receiver-specific field whispers only to the culprit screen, stale clean handoffs stop vetoing forever
- [examples/25_probe_ramp_censored.py](examples/25_probe_ramp_censored.py) — probe ramp + decay-weighted ack p90 + censored bound: voice budget returns one try per clean pair, last quarter's fast acks cannot shrink today's window, and >=10% never-acknowledged hops name the window too short instead of hiding the tail
- [examples/26_image_facts.py](examples/26_image_facts.py) — zero-model eyes: header facts (EXIF display size, animation frames, progressive JPEG) and look() that degrades honestly instead of failing all-or-nothing
- [examples/27_audio_facts.py](examples/27_audio_facts.py) — zero-model ears: WAV signal facts (peak/RMS dBFS, clipping, silence, dead/split channel) and an ASR-readiness verdict before any model runs
- [examples/28_document_facts.py](examples/28_document_facts.py) — zero-model documents: container facts before any parser (lying extension, PDF encryption/active content, macro parts, zip-bomb shape) and a parse-ready verdict
- [examples/29_degradation_gates.py](examples/29_degradation_gates.py) — degradation mirrors + gates: listen()/read_document() honest without models like look(), digital silence gated before Whisper, parse_ready=false refused before the parser, crest-aware gain (never fake LUFS)
- [examples/30_gate_extensions.py](examples/30_gate_extensions.py) — gate extensions: speak() degradation mirror + sayability audit (Piper does no text normalization), stream pre-ASR silence gate, two-signal scanned-PDF census + OCR route on empty extraction
- [examples/31_external_relationships.py](examples/31_external_relationships.py) — external relationships: a macro-free DOCX can still phone home (remote template fetched on open, tracking-pixel image, UNC credential leak) ranked by what happens without a click, targets redacted, never fetched
- [examples/32_pdf_action_ladder.py](examples/32_pdf_action_ladder.py) — PDF action ladder: the same /URI is a hyperlink on click and a no-click phish under /OpenAction; type x trigger ranking, hex-obfuscated names (/J#61vaScript) deobfuscated, URI targets redacted
- [examples/33_pdf_embedded_files.py](examples/33_pdf_embedded_files.py) — PDF embedded files: attachments text extraction never reads, ranked extension x disguise x opener (PDF/A-3 XML low, .SettingContent-ms bypass and invoice.pdf.exe top, payload + JavaScript opener = self-contained dropper)
- [examples/34_ooxml_embedded_objects.py](examples/34_ooxml_embedded_objects.py) — OOXML embedded objects: altChunk imports an RTF on open, OLE Package hides a program behind an icon, declared content types lie (.xml as application/rtf); ranked part x magic x import-trigger x size-share
- [examples/35_image_container.py](examples/35_image_container.py) — a picture is a container: bytes after the logical end (JPEG EOI/PNG IEND/GIF trailer) ranked magic x size-share, EXIF GPS/serial/PNG-text leak census presence-only, one share_gate verdict
- [examples/36_image_strip.py](examples/36_image_strip.py) — selective lossless strip: leaks + trailing bytes removed at container level, pixel payload SHA-256 proven identical, orientation/ICC/C2PA provenance kept by default (opt-outs warned), receipt verdict
- [examples/37_audio_container.py](examples/37_audio_container.py) — audio container ladder + strip: WAV LIST INFO/bext/iXML/unknown-chunk census and trailing payload after the RIFF end, MP3 ID3v2 cover-art/GEOB + ID3v1/APE census, share_gate, lossless strip with payload-hash proof and C2PA kept by default
- [examples/38_flac_ogg_container.py](examples/38_flac_ogg_container.py) — FLAC/Ogg container mirror: metadata-block census (Vorbis-comment keys presence-only, sensitive LOCATION/CONTACT keys, nonzero padding, picture/application/cuesheet blocks), Ogg page walk (codec, chained links, sequence gaps, CRC mismatches, trailing bytes), lossless strip — FLAC frames verbatim, Ogg comment packets emptied and re-paged with CRC recomputed, payload-hash proof
- [examples/39_video_container.py](examples/39_video_container.py) — video container mirror: MP4/MOV box census (GPS atom/Apple location key, device/encoder, unknown uuid, nonzero free padding, trailing payload) + WebM/MKV EBML census (embedded-file attachments, hidden chapters, LOCATION tag, nonzero Void), lossless MP4 strip with stco/co64 chunk-offset rewrite and mdat payload-hash proof
- [examples/40_timed_telemetry_tracks.py](examples/40_timed_telemetry_tracks.py) — timed telemetry tracks: GoPro gpmd/GPMF, DJI djmd/dbgi and Google camm GPS tracks censused per handler+codec (rank 4, handler names classified never echoed), Matroska subtitle tracks named, strip warns RETAINED instead of calling telemetry output clean
- [examples/41_sidecar_join.py](examples/41_sidecar_join.py) — sidecar join: same-stem DJI .SRT GPS flight log (rank 4, keywords only never coordinates), GPX/KML tracks, .THM/.LRV/.LRF/.M4A siblings censused in the share gate; strip warns the sidecar beside the original is untouched
- [examples/42_archive_mirror.py](examples/42_archive_mirror.py) — archive mirror: the ZIP re-leaks what strippers removed (central directory readable even when encrypted, uid/gid + NTFS/UT extras, DOS-vs-UTC timezone inference, comments, __MACOSX AppleDouble, SFX stub/appended bytes); rebuild strip drops junk/extras/comments, payloads SHA-256 proven
- [examples/43_tar_mirror.py](examples/43_tar_mirror.py) — TAR mirror: the tarball names its creator outright (uname/gname plain text, uid/gid, pax atime/ctime/comment/SCHILY.xattr keys, GNU longname/sparse/volume, symlink/device nodes, appended bytes, gzip filename/mtime); rebuild strip to plain ustar, payloads SHA-256 proven
- [examples/44_wrapper_mirror.py](examples/44_wrapper_mirror.py) — wrapper mirror: xz check type (none = no integrity check) + BCJ executable filter, concatenated xz/bzip2 streams, wrapper trailing bytes, zstd skippable user-data frames + dictionary ID (inner honestly not censused); xz/bzip2 inner TAR censused under cap, strip accepts xz/bzip2 and refuses zstd
- [examples/45_sqlite_mirror.py](examples/45_sqlite_mirror.py) — SQLite mirror: DELETE is not erasure (freelist/freeblock/unallocated deleted remnants measured as nonzero bytes, application_id fingerprint, change-counter write history, WAL sidecars); VACUUM INTO rebuild strip, schema + row counts proven identical
- [examples/46_font_mirror.py](examples/46_font_mirror.py) — font mirror: the name table names people (designer/manufacturer/unique-ID/URLs, email/local-path records, head timestamps, OS/2 vendor code + embedding-restriction bits, DSIG signer, FontForge stamp, glyph names/subset count, gap/trailing bytes; WOFF metadata-XML licensee + private block, WOFF2 inner honestly not censused); rebuild strip, glyph tables SHA-256 proven identical
- [examples/47_sevenzip_mirror.py](examples/47_sevenzip_mirror.py) — 7z mirror: the password hides contents, not inventory (end header usually compressed but not encrypted, so names/FILETIMEs/attributes/anti-item deleted names list without the password; only header encryption hides them); encoded header decoded with stdlib LZMA, strip drops times/attributes/dummy padding, packed payload SHA-256 proven
- [examples/48_rar_mirror.py](examples/48_rar_mirror.py) — RAR mirror: -p hides contents, not inventory (RAR5+RAR4 header walk: original archive name/creation time, comment, Unix owner names, creation/access/nanosecond times, BLAKE2sp content hash, old versions, NTFS ACL/alternate streams, quick-open/recovery, SFX prefix; only -hp header encryption hides names); rebuild strip drops those records, file data SHA-256 proven
- [examples/49_iso_mirror.py](examples/49_iso_mirror.py) — ISO mirror: one disc, three inventories (plain 8.3 tree vs Joliet real names vs Rock Ridge NM/PX uid-gid/SL/TF timestamps; sensitive names hidden in the other trees outrank plain-tree ones; publisher/data-preparer/application identifiers, volume dates + GMT offsets, El Torito boot catalog, isohybrid system area, UDF bridge named not-censused); blank-in-place strip, file-data extents SHA-256 proven
- [examples/50_elf_mirror.py](examples/50_elf_mirror.py) — ELF mirror: the binary names its builder (DWARF home-directory paths, .comment compiler stamp, .GCC.command.line recorded build command, local symtab, debuglink + build-id join key to the unstripped twin, DT_RPATH/RUNPATH builder dirs, Go buildinfo modules/VCS, executable stack/W+X, setuid bit, ET_CORE memory dump, overlay bytes); blank-in-place strip, executable sections SHA-256 proven, core dumps refused
- [examples/51_pe_mirror.py](examples/51_pe_mirror.py) — PE mirror: the release build names its builder (CodeView PDB path classified home-user/CI/absolute, never echoed, GUID correlation, embedded Portable PDB, PDB checksum, COFF-vs-debug timestamp witness divergence, Rich toolchain header, version-resource identity keys, Authenticode certificate, COFF symbol table, home-path assert strings, overlay bytes); blank-in-place strip, masked SHA-256 proof, signed binaries refused
- [examples/52_macho_mirror.py](examples/52_macho_mirror.py) — Mach-O mirror: the third executable sibling (LC_UUID dSYM join key, rpath/install-name path classes never echoed, symbol/stab/local names, __DWARF segment, build/source versions, code-signature identity/team/entitlements/CMS with signature-story divergence, fat-slice divergence, core/dSYM kinds, home-path strings, overlay bytes); blank-in-place strip, masked SHA-256 proof, code-signed (ad-hoc included) and core dumps refused
- [examples/53_context_carry.py](examples/53_context_carry.py) — context-reset guard: trust-gated ASR context carry (long pause / looped or untrusted previous / empty previous reset hard so a hallucination loop never seeds the next decode; continued utterance always carries; tail-capped prompt), wired live into listen_stream initial_prompt
- [examples/54_speaker_carry.py](examples/54_speaker_carry.py) — speaker-scoped carry bank: diarization speaker change resets (another person's words never prime this speaker), A-B-A return restores the speaker's own last trusted banked tail within 30s, stale/unknown resets, looped/untrusted turn evicts the bank
- [examples/55_prompt_digit_masking.py](examples/55_prompt_digit_masking.py) — prompt digit-masking: carried ASR prompts keep names/style, not values (standalone numbers/amounts/identifiers and spelled digit-word readback runs masked out, Q3-style vocabulary stays, continued utterances exempt) so a wrong digit never primes the next decode
- [examples/56_overlap_guard.py](examples/56_overlap_guard.py) — overlap guard: an overlapped turn (two voices blended into one transcript) never seeds the next decode, is never primed itself, and never enters the speaker carry bank; backchannel overlap_ratio tolerated, clean bank restore not blocked by another speaker's overlap
- [examples/57_reanchor_guard.py](examples/57_reanchor_guard.py) — post-overlap re-anchor guard: a short clean turn right after overlap has a fragile speaker label, so bank restore and banking stay off, with a halved seed cap; a long turn re-anchors itself
- [examples/58_boundary_fragility.py](examples/58_boundary_fragility.py) — boundary-fragility guard: caller-measured flip distance |boundary − midpoint| ≤0.1s means the speaker label flips on a tiny shift, so restore, priming and banking stay off, with a halved seed cap; solid labels restore normally
- [examples/59_fragility_weighted_cap.py](examples/59_fragility_weighted_cap.py) — fragility-weighted cap: flip distance is a distance, not a switch, so the soft band 0.1–0.5s primes/seeds at a prompt cap scaled linearly with flip distance and never banks; fragile stays blocked, solid stays full
- [examples/60_soft_bank_ratio_memory.py](examples/60_soft_bank_ratio_memory.py) — soft-bank ratio memory: a soft turn banks in a separate slot with its fragility ratio, so a later return restores it at the scaled cap — uncertainty survives the bank, never laundered to full; solid bank outranks, soft slot proof-monotone
- [examples/61_soft_bank_ageing.py](examples/61_soft_bank_ageing.py) — soft-bank ageing: a banked soft ratio decays linearly toward the re-anchor floor across the return window, so proof and freshness are both priced; solid bank does not decay, no cliff inside the window
- [examples/62_aged_soft_slot_admission.py](examples/62_aged_soft_slot_admission.py) — aged soft-slot admission: a newcomer must beat the incumbent's aged ratio, not its stored one, so a fresher softer tail displaces an older stronger one past the crossover (TinyLFU-style admission); ties admit the fresher tail
- [examples/63_fading_schmitt_admission.py](examples/63_fading_schmitt_admission.py) — fading Schmitt admission: an optional hysteresis margin stops soft-slot thrash near the crossover, and the margin itself fades with incumbent age so a stale tail never blocks freshness forever; margin 0 is aged admission exactly
- [examples/64_flap_penalty_margin.py](examples/64_flap_penalty_margin.py) — flap-penalty margin: BGP route-flap damping for the soft slot — each displacement raises the next admission bar, the score decays with half-life = return window/2 and is capped so suppression is never permanent; penalty 0 is fading Schmitt exactly
- [examples/65_tenure_hangover.py](examples/65_tenure_hangover.py) — tenure hangover: VAD min-speech-duration for the soft slot — a newborn incumbent demands a clear win (aged + 2×margin), the extra bar fading as tenure is served; hangover 0 is flap-penalty exactly
- [examples/66_reuse_threshold_split.py](examples/66_reuse_threshold_split.py) — reuse-threshold split: BGP suppress/reuse differ, so a churned soft slot must clear aged ≥ floor + flap score/2 to seed a return above the floor cap; split off is tenure hangover exactly
- [examples/67_challenger_probation.py](examples/67_challenger_probation.py) — challenger probation: cache-on-second-hit for the tenure bar — a challenger turned away only by the tenure extra earns a ticket, and the same speaker's next soft turn clearing the plain bar promotes past the hangover; probation off is reuse split exactly
- [examples/68_half_open_probe_credit.py](examples/68_half_open_probe_credit.py) — half-open probe credit: a reuse-demoted restore is a circuit-breaker probe — a solid turn halves the flap score (kept, not amnesty), a soft flip re-opens to the cap and the next restore demotes regardless; probe off is reuse split exactly
- [examples/69_ticket_decay.py](examples/69_ticket_decay.py) — ticket decay: the probation waiver is not binary, its strength decays half-life hangover/2 from the earning turn so a late second turn must win almost outright; decay off is probation exactly
- [examples/70_one_cut_per_round_flap.py](examples/70_one_cut_per_round_flap.py) — one-cut-per-round flap: the flap penalty charges at most once per speaker-return round, so a burst of soft flips in one breath cannot stack the score to the cap; churn across separate returns still compounds; one-cut off stacks exactly as before
- [examples/71_single_clock_waiver.py](examples/71_single_clock_waiver.py) — single-clock waiver budget: tenure fade and ticket decay no longer both buy relief for the same elapsed second; the promotion bar is plain + min(extra now, extra at issue × (1−strength)), so one age is charged once; budget off is ticket decay exactly
- [examples/72_deb_mirror.py](examples/72_deb_mirror.py) — Debian package mirror: three nested witnesses (ar member build stamps/uid/gid, control Maintainer/Uploaders identity, maintainer-script home paths and network fetches, data-tar owner names, home-pointing symlinks, changelog author emails, debsigs signer members, sensitive payload names) plus the three-inventory divergence census — md5sums vs conffiles vs data tar, a mismatch means the package was edited after building; rebuild strip zeroes stamps/owners, placeholders identity, blanks script strings, recomputes md5sums so inventories agree again, payload SHA-256 proof, signed/zstd/unknown members refused
- [examples/73_two_flap_arming.py](examples/73_two_flap_arming.py) — two-flap arming: the first soft-slot flip in a round is free and only arms a pending mark (RFC 7196 suppress-threshold raise + Prometheus pending state), the flap penalty charges on the second flip inside the return window, so a lone flip followed by quiet never prices the slot; combined with one-cut the charged round caps further stacking; arming off charges every flip exactly
- [examples/74_missing_sense_ignorance.py](examples/74_missing_sense_ignorance.py) — missing-sense ignorance mass: declare expected senses with weights and an absent one's share becomes explicit ignorance (Dempster-Shafer) capping corroboration at 1-ignorance, instead of survivors renormalising to full confidence precisely because contradicting evidence was removed; output names what it did not see
- [examples/75_keep_priced_for.py](examples/75_keep_priced_for.py) — keep-priced-for: a charged flap score is held at full price for a quarter of the return window before the half-life decay clock starts (Prometheus keep_firing_for + BGP hold-down), so a brief quiet spell cannot launder churn; after the dwell decay proceeds exactly as before, never a permanent floor; keep-priced off decays from the charge moment exactly
- [examples/76_per_claim_vacuity.py](examples/76_per_claim_vacuity.py) — per-claim vacuity attribution: ignorance priced per claim kind (MCCF vacuity vector) — a missing speech sense caps seen-and-heard harder than text-on-object, which never needed ears; each claim carries its vacuity vector and cap_lift_sense, the one sense whose return lifts its cap most; off is session-global ignorance exactly
- [examples/77_two_half_life_decay.py](examples/77_two_half_life_decay.py) — two-half-life decay: BGP reachable/unreachable half-lives mapped to the slot — the quarter-window after a soft restore that seeds a return decays at half-life window/2, idle stretches at half-life window, so forgiveness is earned by use, not by absence; overlapping active stretches merge, never double-count; off decays uniformly exactly
- [examples/78_shapley_sense_credit.py](examples/78_shapley_sense_credit.py) — Shapley sense credit: exact Shapley values over a claim's modality coalitions (SHAPE) sum to the uncapped score, so a sense riding along at near-zero marginal credit is named instead of looking like corroboration; credit shares, dominant sense and pairwise cooperation (redundancy priced, cooperation gain never invented); off is the plain score exactly
- [examples/79_cause_tagged_flap.py](examples/79_cause_tagged_flap.py) — cause-tagged flap components: ordinary flips decay at half-life window/2, the probe-reopen component (a verified offence, not label noise) at half-life window; probe-success halving cuts ordinary first, sum capped at 0.25 with the cause mix preserved; off is the old score exactly
- [examples/80_unique_credit_ledger.py](examples/80_unique_credit_ledger.py) — unique-credit / shared-pool ledger: Shapley splits the score fairly but hides unique proof, so sense_credit also carries leave-one-sense-out unique_credit per sense and the shared_pool of redundant overlap no single sense owns (pool-dominant flagged: robustness if senses are independent, echo if not); score and routing unchanged
- [examples/81_probe_workload_credit.py](examples/81_probe_workload_credit.py) — workload-validated probe credit: probe-success halving scales with exercised probe-turn duration (request-volume floor), a trivial turn below quarter workload earns no credit and stays on probe, full workload is the old halving exactly; partial credit cuts the ordinary cause-tagged component only
- [examples/82_cumulative_probe_receipts.py](examples/82_cumulative_probe_receipts.py) — cumulative probe receipts: below-floor workload fractions sum in a decayed per-speaker ledger (CUSUM-style), credit paid once the sum crosses the quarter floor, stale receipts decay away, a re-open voids the ledger
- [examples/83_unique_proof_reputation.py](examples/83_unique_proof_reputation.py) — no reputation without unique proof: agreement credit paid only in leave-one-sense-out unique credit (shared pool earns nothing), conflict debit split by Shapley share, echo pairs cannot farm trust
- [examples/84_executable_proof_table.py](examples/84_executable_proof_table.py) — executable proof table: the README proof-row commands are extracted, allowlisted and actually run in CI (demo/doctor/tools exit 0, tools count matches its row, the suite command reported as suite-verified, shell smuggling rejected)
- [examples/85_registry_handshake.py](examples/85_registry_handshake.py) — registry handshake rehearsal: draft server.json locked to the package, indexer initialize+tools/list proven, published: false
- [examples/86_allowance_discounted_receipts.py](examples/86_allowance_discounted_receipts.py) — allowance-discounted receipts: CUSUM reference value k on cumulative probe receipts, turns at or below k add exactly zero so slicing cannot farm the quarter floor, genuine turns still accumulate, a full turn stays worth exactly 1.0
- [examples/87_whitewash_guard.py](examples/87_whitewash_guard.py) — whitewashing fingerprint: a discounted source relabelled under a new name inherits half its penalty when the journal fingerprint matches (modality + confidence/labels/conflict partners), reported as inherited_discount_from; a different model, concurrent label or verified ground truth starts clean
- [examples/88_draining_allowance.py](examples/88_draining_allowance.py) — draining allowance: true CUSUM recursion on probe receipts, sub-allowance turns drain banked receipts (signed increment, ledger floored at 0) so padding genuine turns with trivial ones costs receipts, not just time; one trivial turn can never void a near-full ledger
- [examples/89_inheritance_forgiveness.py](examples/89_inheritance_forgiveness.py) — inheritance forgiveness: a relabelled source that inherited half its predecessor's penalty earns its way out with banked leave-one-sense-out unique proof (1.0 banked clears it linearly); echo agreement beside a near-certain partner forgives ~nothing, so probation is paid in proof, not volume
- [examples/90_escrowed_drain.py](examples/90_escrowed_drain.py) — escrowed drain: a trivial turn's drained probe receipts are held for exactly one evaluated turn; a genuine next turn (backchannel forgiven) gets them back decayed, a trivial next turn forfeits them, so alternating genuine/trivial costs only decay while sustained padding still eats the ledger
- [examples/91_partner_diversity.py](examples/91_partner_diversity.py) — partner-diversity forgiveness: banked unique proof weighted by corroborating-partner history (repeats decay x0.5, a new partner pays full, one partner caps at half), so a relabel + one weak accomplice stalls at half forgiveness however many sessions it farms, while varied genuine probation clears it
- [examples/92_escrow_content_gate.py](examples/92_escrow_content_gate.py) — escrow content gate: the trivial turn's own text prices its escrow by lookup only — pure continuers (mm-hmm, uh-huh) escrow in full and cross at 0.252, corrections (uh-uh, nuh-uh, mm-mm, no) drain permanently and stall at 0.216, hesitation fillers (uh, um) escrow at half, ambiguous yeah/okay/right and anything unrecognised escrow in full as unknown; gate reported per draining turn, off is escrow exactly
- [examples/93_partner_standing.py](examples/93_partner_standing.py) — partner standing: novelty is not independence — rotating fresh sockpuppet partners each corroborate at 1/3 rate (bank 0.4105 vs diversity 1.2314, stalls), established partners with independent prior journal history approach full rate and clear it (1.1244); standing is read as-of the session, co-presence beside the candidate and future history earn none, off is diversity exactly
- [examples/94_correction_charge.py](examples/94_correction_charge.py) — correction charge: a correction (uh-uh) during an open probe is other-initiated repair, positive evidence the probed tail is wrong, not silence — it adds 0.0625 (a quarter of the 0.25 cap) to the probe component of the flap score on top of losing its escrow, repeated corrections stack to the cap (actual added reported per turn), continuers/fillers/unknown and corrections outside an open probe charge nothing, genuine turns after a correction still earn credit; off is the escrow content gate exactly
- [examples/95_share_check.py](examples/95_share_check.py) — share check: one gate for any file — magic bytes route to the matching census (image/audio/video/ZIP/TAR/SQLite/font/7z/RAR/ISO/ELF/PE/Mach-O/Debian/RPM/document), every share_gate normalised to one verdict, a lying extension (ELF named .jpg) escalates, unknown is never clean, text is share-with-note; `share-check --brief dist/*` exits 1 when anything is not clean
- [examples/96_seeded_standing.py](examples/96_seeded_standing.py) — seeded standing: presence is not substance — a partner pre-seeded with 20 solo appearances reads "established" (0.913) under partner standing and clears probation (1.0987); substance-weighted (distinct-modality corroboration 1.0, contradicted 0.5, solo/untested 0.25) it weighs 0.75, banks 0.9025 and stalls, seeding the same weight costs 4x the sessions, corroborated history pays in full, the 1/3 floor stays; off is partner standing exactly
- [examples/97_repair_grading.py](examples/97_repair_grading.py) — repair grading: huh? is not who? is not uh-uh — repair initiators graded by specificity (Dingemanse et al. open/restricted/correction, ~92% of initiations cross-linguistically); during an open probe open-class charges a third of the correction charge (0.021, escrow half, stalls 0.234), category-specific two thirds (0.042), correction full (0.062, stalls 0.216), continuers and ambiguous yeah/okay charge nothing and cross at 0.252; lookup only, off is the correction charge exactly
- [examples/98_witness_diversity.py](examples/98_witness_diversity.py) — witness diversity: one witness repeated is not many — corroborated substance split across distinct-modality witnesses and decayed by witness repeat (first x1, second x0.5, floored at the solo rate x0.25 so a genuine two-sense rig still progresses); a sockpuppet pair corroborating each other 20x weighs 0.7778, banks 0.9359 and stalls instead of clearing at 1.0987, varied witnesses pay full (0.913), 20 same-witness sessions buy the weight of 6 varied ones; off is seeded standing exactly
- [examples/99_repair_escalation.py](examples/99_repair_escalation.py) — repair escalation: huh? huh? huh? is not huh? — consecutive graded repair initiators inside one open probe charge grade x min(2, 1 + 0.5*(n-1)) (multiple-repair sequences escalate in specificity, Griffiths et al. 2015): huh? pays 0.021 then 0.031 then 0.042 and holds, who? reaches the full correction rate on its second, uh-uh stacks into the 0.25 flap cap with actual added reported; a continuer neither resets nor escalates, a genuine workload-bearing turn resets; off is repair grading exactly
- [examples/100_correlation_ceiling.py](examples/100_correlation_ceiling.py) — correlation ceiling: many labels, one witness — witness-pair correlation estimated from the journal (Jaccard overlap of witnessed corroborated sessions, shrunk toward 0 on thin evidence), corroborated substance scaled by n_eff/n with n_eff = n/(1+(n-1)rho) (Kish's design effect, ceiling 1/rho), floored at the solo rate; a bloc always agreeing together x4 weighs 0.5238 (rho 0.6667, n_eff 1.2 of 2 labels), x20 hits the ceiling (rho 0.9091, n_eff 1.0476, floored 0.75), varied/alternating witnesses price at rho 0 and pay full; off is witness diversity exactly
- [examples/101_repair_trajectory.py](examples/101_repair_trajectory.py) — repair trajectory slope: who? -> huh? is not huh? -> who? — a repair streak has a direction, not just a length: rising specificity (huh? -> who?, cooperative narrowing) keeps the escalation multiplier (0.062 at x1.5), falling (who? -> huh?, trouble widening past the located slot) jumps one step to x2 (0.042 vs 0.031 escalation-only), flat unchanged, a correction on either side pins x2; slope is grade-rank lookup only, never below the escalation price, continuer preserves the last grade, genuine turn clears it; off is repair escalation exactly

- [examples/102_dissent_proven.py](examples/102_dissent_proven.py) — dissent-proven independence: a bloc that sometimes splits has proven it can err differently — correlation_ceiling read only agreement co-presence, but disagreement (Kuncheva & Whitaker 2003) is the diversity evidence; each witness pair's rho is discounted by agree/(agree+dissent) from journaled conflicts between the witnesses: bloc x4 never splitting keeps rho 0.6667 / weight 0.5238 exactly, 4 splits earn rho 0.3333, n_eff 1.5, weight 0.5556, 12 splits rho 0.1667 / 0.5758, never above witness-diversity 0.6, relief never retroactive, staged splits debit both sides; off is the correlation ceiling exactly
- [examples/103_repair_offer.py](examples/103_repair_offer.py) — restricted-offer confirmation ledger: "you mean X?" risks a candidate understanding, so it charges the open rate (0.021) and holds the category difference in escrow; a genuine turn sharing an exact candidate token confirms it (escrow forfeited, never charged), a following huh? collects it at the falling-slope x2 (0.083 total), a continuer is no evidence either way, no uptake expires it uncharged — silence is never billed; prefix lookup only, off is repair trajectory exactly
- [examples/104_double_fault.py](examples/104_double_fault.py) — double-fault clawback: dissent relief is escrowed against shared failure — each journaled double fault (both witnesses refuted by verified outcomes at the same timestamp; Knight & Leveson 1986: independent versions fail together far more than independence predicts) claws back one dissent credit before the rho discount, so theatrical splits that still fail together earn nothing: bloc x4 + 4 splits keep rho 0.3333 / weight 0.5556 with 0 faults, 2 faults rho 0.4444 / 0.5439, 4 faults restore the ceiling 0.6667 / 0.5238 exactly, never above it, as-of only; off is dissent-proven exactly
- [examples/105_offer_overlap.py](examples/105_offer_overlap.py) — candidate-overlap weighted settlement: acceptance is graded, not binary (Roque & Traum 2008, degrees of grounding) — a genuine uptake turn repeating 1 of 2 candidate tokens forfeits half the offer escrow and collects the unconfirmed half (0.01) on that turn, 1 of 3 collects 0.014, 2 of 3 collects 0.007; full overlap confirms and zero overlap expires uncharged exactly as the binary ledger (no evidence is not failed evidence), next-initiator collection unchanged; exact tokens, stopwords excluded, off is the offer ledger exactly
- [examples/106_expected_coincidence.py](examples/106_expected_coincidence.py) — expected-coincidence baseline: only excess shared failure proves correlation — clawback charged every double fault, but coincidence is expected under independence at the pair's own base rates (Eckhardt & Lee 1985: coincident errors from input-difficulty variation); `expected_coincidence_baseline=True` charges only faults above expected = refuted_a x refuted_b / exposed over shared verified events, shrunk exposed/(exposed+2): bloc x4 + 4 splits + 2 double faults in 8 shared events, a flaky pair (each refuted 4/8, expected 1.6) keeps rho 0.3509 near full relief, a reliable pair (expected 0.4) pays rho 0.4167, clawback charged both 0.4444, thin exposure shrinks expected toward 0, as-of only; off is clawback exactly
- [examples/107_offer_overlap_rarity.py](examples/107_offer_overlap_rarity.py) — rarity-weighted overlap: a rare repeat proves more — repeating a common candidate token could be chance, repeating a rare one cannot (IDF insight); `soft_probe_repair_offer_overlap_rarity=True` weights candidate tokens w = 1/(1+count in prior turns), capped at half the candidate weight, settlement splits by f_w: car common in prior turns and repeated collects 0.019 (f_w 0.091 vs f 1/3), rare red repeated collects 0.011 (f_w 0.455), young history f_w = f exactly, full confirms and zero expires uncharged; off is plain overlap exactly
- [examples/108_difficulty_stratified.py](examples/108_difficulty_stratified.py) — difficulty-stratified baseline: stratify before forgiving — pooled base rates mix easy and hard shared events (Simpson's paradox: pooled rates are weighted averages over case mix), so hard-event refutations forgave easy-event double faults; `difficulty_stratified_baseline=True` sums expected coincidence per difficulty band (fraction of other exposed sources refuted, leave-pair-out so a pair cannot label its own fault hard; easy <1/3, hard >=1/3, per-band shrink, thin bands at the pooled rate): double faults on easy events expect 1.3333 vs 1.6 pooled (rho 0.3636 vs 0.3509, taxed harder), every refutation on hard events expects 1.5 vs 0.9 pooled (rho 0.3556 vs 0.3865), flaky pair full relief within bands, thin bands fall back to pooled exactly; off is the pooled baseline exactly
- [examples/109_offer_overlap_priming.py](examples/109_offer_overlap_priming.py) — priming-echo discount: an echo is not acceptance — a candidate token in the turn immediately before the offer was just primed, and speakers re-use a partner's recent words largely automatically (Pickering & Garrod 2004; Branigan et al. 2011, stronger toward a computer); `soft_probe_repair_offer_overlap_priming=True` halves such tokens' rarity weight before the cap (one turn back, lookup only, never zero): car primed and repeated collects 0.018 (f_w 0.143 vs rarity-only 0.25), unprimed red under the same prime collects 0.012 (f_w 0.429), uniformly primed candidate cancels (f_w = f), no prime is rarity exactly, full confirms and zero expires uncharged; off is rarity exactly
- [examples/110_soft_band.py](examples/110_soft_band.py) — soft band membership: no cliff at the difficulty edge — the stratified 1/3 edge let one bystander verdict flip an event easy/hard and reprice discontinuously; crisp bins are discontinuous estimators, fuzzy membership (Zadeh 1965) replaces the binary partition with degrees summing to 1; `soft_band_membership=True` (needs stratified) sets easy membership 1 at d<=1/6 falling linearly to 0 at d>=1/2 (50/50 at the old edge), fractional band counts, thin fractional bands at the pooled rate, unknown unchanged, mean membership entropy reported: far from the edge it is stratified exactly (easy faults 1.3333, hard faults 1.5, entropy 0), borderline double faults at d=1/3 expect 0.375 vs crisp-hard 0.6667 (rho 0.4183 vs 0.4, entropy 0.5) — splitting dilutes both bands' base rates, so a label flip never forgives; off is stratified exactly
- [examples/111_prime_recency.py](examples/111_prime_recency.py) — prime-recency gradient: priming decays, it does not switch off — priming was binary one-turn-back, but the lexical boost decays with lag while abstract priming persists (Branigan et al. 2008; Rodd et al. 2016, word-meaning priming decays very rapidly); `soft_probe_repair_offer_overlap_prime_recency=True` (needs priming) weights a candidate token last seen d turns before the offer by 1 - 0.5**d over a 4-turn lookback, nearest occurrence only, distances reported: d=1 is priming exactly (f_w 0.143), d=2 f_w 0.2, d=3 0.226, past the window rarity alone (0.25), uniform distance cancels, no prime is rarity exactly; off is priming exactly
- [examples/112_split_dilution.py](examples/112_split_dilution.py) — split-dilution correction: interpolation stays in bounds — soft band splitting dilutes both bands' product terms, so soft expected dips below both crisp endpoints at the borderline (0.375 < easy 0.4 < hard 0.6667); the same evidence in two bands is perfectly correlated, not independent, so `split_dilution_correction=True` (needs soft) adds the co-membership covariance sum of w(1-w) x pooled per-event rate over known-difficulty events, capped at the stratified expected: borderline +0.05 -> 0.425 between the endpoints (rho 0.415), edge crossing monotone 0.4 -> 0.425 -> 0.6667, all-borderline lands exactly on stratified, far from the edge and unknown difficulty are soft exactly; off is soft exactly
- [examples/113_prime_interference.py](examples/113_prime_interference.py) — interference-weighted recency: lag is material, not turns — an unrelated intervening item disrupts priming semantically, not by passage of time (Deacon et al. 2004; Masson 1988), so a two-word continuer and a forty-word turn between prime and offer decay the prime differently yet both priced d=2; `soft_probe_repair_offer_overlap_prime_interference=True` (needs prime-recency) prices d_eff = d + intervening_words/20 capped at d+1, multiplier 1 - 0.5**d_eff, intervening words reported beside distances: d=1 is recency exactly (f_w 0.143, interference 0), d=2 with 1 intervening word f_w 0.202, with 20 words the cap f_w 0.226 (the d=3 price, distance still 2), 100 words capped the same, uniform cancels, no prime is rarity exactly; off is recency exactly
- [examples/114_kish_deflated.py](examples/114_kish_deflated.py) — Kish-deflated band shrink: halves are weaker evidence — soft bands shrink on fractional exposed, but eight half-events are weaker than four wholes at the same exposed 4; `kish_deflated_band_shrink=True` (needs split) deflates per-band n_eff = exposed − Σshare(1−share) (eight halves → 2, four wholes → 4, crisp untouched) driving the thin-band pooled fallback and shrink n_eff/(n_eff+2), dilution correction on top capped at stratified, floored at split expected: borderline hard band n_eff 1 thin → pooled 0.1 vs soft 0.25, raw kish 0.269 floored to split 0.425, all-borderline both bands thin → pooled exactly stratified; off is split exactly
- [examples/115_band_overlap.py](examples/115_band_overlap.py) — Band-overlap blend: near-copy bands earn nothing over pooled — when most events sit near the easy/hard edge the bands are near-copies and stratification carries little information; `band_overlap_blend=True` (needs kish) blends kish expected toward pooled by overlap o = 2×mean(min(w,1−w)) over known-difficulty events (0 crisp, 1 all-borderline), floored at split, capped at stratified: borderline o 0.5 raw 0.4125 floored to split 0.425, spread faults o 0.25 kish 1.5857 → 1.5893 toward pooled 1.6, crisp untouched, all-borderline raw is pooled exactly; off is kish exactly
- [examples/116_separation_overlap.py](examples/116_separation_overlap.py) — Separation-weighted overlap: identical crisp bands are theatre — `separation_weighted_overlap=True` (needs overlap) blends with w = 1−(1−o)×sep, sep = |r_easy−r_hard|/(r_easy+r_hard) on kish band rates, floored at split, capped at stratified: identical crisp sep 0 w 1 raw pooled 1.6 exactly, separated crisp sep 1 w 0 kish 1.5 stands, spread sep 0.603 w 0.5478 expected 1.5935 toward pooled 1.6; off is overlap exactly
- [examples/117_evidence_separation.py](examples/117_evidence_separation.py) — Evidence-weighted separation: thin bands cannot fake full separation — `evidence_weighted_separation=True` (needs separation) shrinks sep by n_h/(n_h+2), n_h the harmonic mean of kish band n_eff (thinner band dominates), floored at split, capped at stratified: separated crisp sep 1 n_eff 4/4 → sep_eff 0.6667 w 0.3333 raw 1.3, borderline n_eff 5/1 → n_h 1.6667 sep_eff 0.1963, spread sep 0.603 → 0.3717 expected 1.596 toward pooled 1.6; off is separation exactly
- [examples/118_rate_variance_separation.py](examples/118_rate_variance_separation.py) — Rate-variance-priced separation: sep=1 on near-zero rates is weak evidence — `rate_variance_priced_separation=True` (needs evidence) scales n_h by rate mass m/(m+0.1) into n_info (Fisher 1/(p(1-p)): relative error explodes as p→0), floored at split, capped at stratified: separated crisp rates 0 vs 0.375 → n_info 3.1579 sep_eff 0.6122 w 0.3878 raw 1.2673, borderline n_info 0.6854 sep_eff 0.1102, spread sep 0.603 → 0.3309 expected 1.5965 toward pooled 1.6; off is evidence exactly
- [examples/119_pooled_relative_mass.py](examples/119_pooled_relative_mass.py) — Pooled-relative mass threshold: a low-fault journal is not priced weak forever — `pooled_relative_mass_threshold=True` (needs rate-variance) adapts the 0.1 mass threshold to the pair's pooled rate, t = min(0.1, max(0.02, pooled_rate)) (adaptive empirical-Bayes thresholding: the threshold adapts to the sparsity it judges), floored at split, capped at stratified: low-fault pooled 0.0159 → t 0.02 floor n_info 2.3166 sep_eff 0.5367 (absolute gave 1.0084/0.3352), borderline pooled 0.05 → t 0.05 n_info 0.9713, normal journals cap at 0.1 exactly (hard/spread unchanged); off is rate-variance exactly
- [examples/120_shrunk_pooled.py](examples/120_shrunk_pooled.py) — Shrunk-pooled threshold: thin lucky-quiet journals earn low-fault relief gradually — `shrunk_pooled_threshold=True` (needs pooled-relative) shrinks pooled toward the 0.1 prior by exposure, pooled_shrunk = (exposed×pooled + 2×0.1)/(exposed+2) (beta-binomial pseudo-trials), t = min(0.1, max(0.02, pooled_shrunk)), floored at split, capped at stratified: thin low-fault pooled 0.0159/7 exposed → shrunk 0.0346 n_info 1.8739 sep_eff 0.4837 (face value 0.02/2.3166/0.5367, absolute 1.0084/0.3352), borderline pooled 0.05 → shrunk 0.06, normal shrunk ≥0.1 capped unchanged; off is pooled-relative exactly
- [examples/121_known_exposure.py](examples/121_known_exposure.py) — known-exposure shrink weight: unknown-difficulty padding cannot buy relief — `known_exposure_shrink_weight=True` (needs shrunk) weights the shrink by known-difficulty exposure only, pooled_shrunk = (ov_n×pooled + 2×0.1)/(ov_n+2), floored at split, capped at stratified: low-fault + 63 pair-only clean events, exposure-weighted shrunk collapses to the 0.02 floor (n_info 2.3166) while known-weighted stays 0.0224 (ov_n 7, n_info 2.2305, sep_eff 0.5272), all-known fixtures match shrunk-pooled exactly, identical/no-known unchanged; off is shrunk-pooled exactly
- [examples/122_known_only_pooled.py](examples/122_known_only_pooled.py) — known-only pooled rate: unknown padding cannot dilute the shrink's rate — `known_only_pooled_rate=True` (needs known-exposure) prices pooled_shrunk from pooled_known, the same expected-coincidence shrink over known-difficulty events only (unknown in neither numerator nor denominator), floored at split, capped at stratified: low-fault + 63 pair-only clean events, known-weighted shrunk still fell 0.0346→0.0224 on dilution while known-only stays 0.0346 exactly (pooled_known 0.0159, n_info 1.8739, sep_eff 0.4837), all-known fixtures match known-exposure exactly, identical/no-known unchanged; off is known-exposure exactly
- [examples/123_missingness_share.py](examples/123_missingness_share.py) — missingness-share priced prior: unknown padding costs relief instead of being excluded free — `missingness_share_priced_prior=True` (needs known-only) is pattern-mixture pricing, priced = (1−s)×pooled_known + s×0.1 prior with s the unknown share, floored at split, capped at stratified: low-fault + 63 unknown events s 0.8986 → priced 0.0915, shrunk/t 0.0934 (known-only stayed 0.0346), n_info 1.058, sep_eff 0.346, monotone in pad size, all-known s=0 is known-only exactly, identical/no-known unchanged; off is known-only exactly
- [examples/124_unknown_pattern_delta.py](examples/124_unknown_pattern_delta.py) — unknown-pattern fault delta: joint faults with no bystanders price above the flat prior — `unknown_pattern_fault_delta=True` (needs missingness-share) prices the unknown pattern at max(0.1, u_a×u_b/u_exp/(u_exp+2)) since its verdicts are observed (shadow variable), floored at split, capped at stratified: low-fault + 7 unknown joint faults unknown_rate 0.7778 → priced 0.3968, shrunk 0.3309, t capped 0.1, n_info 1.0084, sep_eff 0.3352 (missingness-share alone priced 0.0579), clean +63 padding keeps the floor exactly (priced 0.0915), monotone in fault pad, all-known exact, identical/no-known unchanged; off is missingness-share exactly
- [examples/125_one_sided_shadow.py](examples/125_one_sided_shadow.py) — one-sided unknown shadow: solo faulting with a clean partner prices above the flat prior — `one_sided_unknown_shadow=True` (needs unknown-pattern) prices priced_unknown = max(0.1, unknown_rate, 0.5×solo_shadow), solo_shadow = max(u_a,u_b)/(u_exp+2) × partner-clean share (discordant-pair evidence, McNemar), floored at split, capped at stratified: low-fault + 7 unknown solo faults solo_shadow 0.7778 → priced 0.2024, shrunk 0.1796, t capped 0.1, n_info 1.0084, sep_eff 0.3352 (unknown-pattern alone priced 0.0579; joint equivalent 0.3968, solo half-weight never joint), joint faults unchanged (clean share zero), clean +63 padding keeps the floor exactly (priced 0.0915), monotone in solo pad, all-known exact, identical/no-known unchanged; off is unknown-pattern exactly
- [examples/127_discordant_asymmetry.py](examples/127_discordant_asymmetry.py) — discordant asymmetry shadow: alternating solo faults are not one-sided evidence — `discordant_asymmetry_shadow=True` (needs one-sided) tracks the exact unknown 2×2 and scales solo_shadow = max(b,c)/(u_exp+2) × |b−c|/(b+c) (McNemar fair-coin split), floored at split, capped at stratified: pure b=7,c=0 priced 0.2024 exactly, alternating b=c=4 asymmetry/shadow 0 priced 0.1141 = unknown-pattern exactly, mixed b=6,c=1 asymmetry 0.7143 shadow 0.4762 priced 0.127 (one-sided 0.1508), joint/clean/all-known exact, monotone in b holding c; off is one-sided exactly
- [examples/128_exact_sign_evidence.py](examples/128_exact_sign_evidence.py) — exact sign-evidence shadow: one discordant pair proves nothing — `exact_sign_evidence_shadow=True` (needs discordant-asymmetry) scales the solo term by w = 1 − exact two-sided sign p over discordant pairs (McNemar), floored at split, capped at stratified: b=1,c=0 asymmetry 1 but w 0 priced 0.0264, b=7,c=0 w 0.9844 shadow 0.7656 priced 0.1993, b=2,c=1 vs b=20,c=10 same asymmetry 1/3 but w 0 vs 0.9013, alternating/joint/clean/all-known exact, monotone in b holding c; off is discordant-asymmetry exactly
- [examples/129_mid_p_sign_evidence.py](examples/129_mid_p_sign_evidence.py) — mid-p sign-evidence shadow: half the observed mass — `mid_p_sign_evidence_shadow=True` (needs exact-sign) charges half the observed split mass (Lancaster mid-p) with an m≥3 floor, floored at split, capped at stratified: b=1,c=0 still w 0 priced 0.0264 (unguarded mid-p 0.5), b=3,c=0 w 0.875 vs exact 0.75 priced 0.0899, b=7,c=0 w 0.9922 priced 0.2009, b=2,c=1 w 0.375 vs exact 0, alternating/joint/clean/all-known exact, monotone in b holding c; off is exact-sign exactly
- [examples/130_prior_sensitivity_sign.py](examples/130_prior_sensitivity_sign.py) — prior-sensitivity sign shadow: price by the sceptical prior, report the gap — `prior_sensitivity_sign_shadow=True` (needs mid-p) prices by the min over symmetric Beta(a,a) priors a∈{0.5, 1, 2} (robust Bayes prior class; mid-p is the uniform-prior member), m≥3 floor, floored at split, capped at stratified: b=1,c=0 still w 0 priced 0.0264, b=3,c=0 w 0.7812 vs mid-p 0.875 gap 0.1525 priced 0.0814, b=7,c=0 w 0.9785 priced 0.1982, b=2,c=1 w 0.3125, alternating/joint/clean/all-known exact, monotone in b holding c; off is mid-p exactly
- [examples/131_epsilon_contamination_sign.py](examples/131_epsilon_contamination_sign.py) — epsilon-contamination sign shadow: price past the polite prior class, report the contamination gap — `epsilon_contamination_sign_shadow=True` (needs prior-sensitivity) prices by min(robust w, eps=0.1 Berger-Berliner contamination w, worst q a point mass at theta=1/2), m≥3 floor: b=1,c=0 still w 0 priced 0.0264, b=3,c=0 w 0.7763 gap 0.0049 priced 0.081, b=7,c=0 w 0.9784 priced 0.1982, b=2,c=1 w 0.1786, b=20,c=10 w 0.7596 vs robust 0.9199 gap 0.1602, alternating/joint/clean/all-known exact, monotone in b holding c; off is prior-sensitivity exactly
- [examples/132_contamination_breakdown.py](examples/132_contamination_breakdown.py) — contamination breakdown certificate: how much prior distrust the evidence survives — `contamination_breakdown_certificate=True` (needs epsilon-contamination) reports eps*, the smallest Berger-Berliner contamination pushing w to 0.5, closed form, pricing unchanged, m≥3 floor: b=3,c=0 eps* 0.3333, b=7,c=0 eps* 0.84 (no 1/2 ceiling — prior contamination is not data replacement), b=6,c=1 eps* 0.3957 vs b=20,c=10 eps* 0.2481 at ~the same posterior (large-m fragility), b=2,c=1 eps* 0, alternating/joint/clean/all-known exact, monotone in b holding c; off is epsilon-contamination exactly
- [examples/133_maximum_bias_area.py](examples/133_maximum_bias_area.py) — maximum-bias area shadow: price by the whole maximum-bias curve — `maximum_bias_area_shadow=True` (needs breakdown certificate) prices by the mean of w(eps) over eps∈[0, 1/2] (Huber 1964 maximum-bias curve), closed form, m≥3 floor, gap reported: b=3,c=0 mean w 0.5924 vs eps=0.1 w 0.7763 priced 0.0644, b=7,c=0 0.9458 priced 0.1918, b=6,c=1 0.6682, b=20,c=10 0.4914 vs 0.7596 (large-m discount stronger than fixed-eps or eps* alone), alternating/joint/clean/all-known exact, monotone in b holding c; off is breakdown exactly
- [examples/134_gross_error_sensitivity.py](examples/134_gross_error_sensitivity.py) — gross-error sensitivity certificate: local slope of the maximum-bias curve — `gross_error_sensitivity_certificate=True` (needs maximum-bias area) reports γ=-w'(0)=2·P_U·K (Hampel) beside area + eps*, pricing unchanged, m≥3 floor: b=3,c=0 γ 0.9375 priced 0.0644, b=7,c=0 0.1245, b=6,c=1 0.8442, b=20,c=10 1.6735 (locally fragile despite middling area), b=2,c=1 2.0625 peak at small m, alternating/joint/clean/all-known exact; off is area exactly
- [examples/135_evidence_half_life.py](examples/135_evidence_half_life.py) — evidence half-life certificate: how much prior distrust before the evidence halves — `evidence_half_life_certificate=True` (needs gross-error sensitivity) reports eps_half=p/(2q+p·r), the contamination at which w(eps) falls to half its uncontaminated value, beside the Huber trio, pricing unchanged, m≥3 floor: b=3,c=0 0.3784 priced 0.0644, b=7,c=0 0.8414 (even a half-distrusted prior does not halve it), b=6,c=1 0.4204, b=20,c=10 0.2678, b=2,c=1 0.0952 (halves inside the eps=0.1 slice), alternating/joint/clean/all-known exact; off is gross-error exactly
- [examples/136_distrust_elasticity.py](examples/136_distrust_elasticity.py) — distrust elasticity certificate: relative fragility at the priced slice — `distrust_elasticity_certificate=True` (needs evidence half-life) reports eta=-eps·w'(eps)/w(eps) at eps=0.1, % of remaining evidence lost per 1% more prior distrust, beside half-life, pricing unchanged, m≥3 floor: b=3,c=0 0.1338 priced 0.0644, b=7,c=0 0.0155, b=6,c=1 0.1128, b=20,c=10 0.2263, b=2,c=1 1.0476 (elastic), alternating/joint/clean/all-known exact; off is half-life exactly
- [examples/137_unit_elastic_point.py](examples/137_unit_elastic_point.py) — unit-elastic point certificate: where evidence turns elastic — `unit_elastic_point_certificate=True` (needs distrust elasticity) reports eps_1=p/(q+√(q·γ)), smallest prior contamination with eta(eps_1)=1, past which every extra 1% distrust costs >1% of what is left, beside elasticity, pricing unchanged, m≥3 floor: b=3,c=0 0.3486 priced 0.0644, b=7,c=0 0.7002, b=6,c=1 0.3808, b=20,c=10 0.2632, b=2,c=1 0.0976 (just under the slice), alternating/joint/clean/all-known exact; off is elasticity exactly
- [examples/138_elasticity_curvature.py](examples/138_elasticity_curvature.py) — elasticity curvature certificate: how fast fragility accelerates — `elasticity_curvature_certificate=True` (needs unit-elastic point) reports kappa=d ln eta/d ln eps at eps=0.1, kappa>1 means eta convex in log-log so slice eta understates nearby growth, beside eps_1, pricing unchanged, m≥3 floor: b=3,c=0 1.2391 priced 0.0644, b=7,c=0 1.2224, b=6,c=1 1.232, b=20,c=10 1.2531, b=2,c=1 1.9524, alternating/joint/clean/all-known exact; off is unit-elastic exactly
- [examples/139_turning_point_curvature.py](examples/139_turning_point_curvature.py) — turning-point curvature certificate: how violently evidence turns elastic once it turns — `turning_point_curvature_certificate=True` (needs elasticity curvature) reports kappa(eps_1), curvature at the turning point not the priced slice; strong evidence looks calm at the slice yet turns sharply, beside slice kappa, pricing unchanged, m≥3 floor: b=3,c=0 2.4221 priced 0.0644, b=7,c=0 5.8209 (slice kappa only 1.2224), b=6,c=1 2.5451, b=20,c=10 2.0723, b=2,c=1 1.9069, alternating/joint/clean/all-known exact; off is elasticity curvature exactly
- [examples/140_transition_width.py](examples/140_transition_width.py) — transition-width certificate: sharp cliff or coarse fade as a finite window — `transition_width_certificate=True` (needs turning-point curvature) reports W=ln(eps_{eta=2}/eps_{eta=0.5}), the 10-90 rise-time idea in log-eps; small W sharp, large W coarse, beside turning kappa, pricing unchanged, m≥3 floor: b=3,c=0 0.5759 priced 0.0644, b=7,c=0 0.2424 (sharp), b=6,c=1 0.5487, b=20,c=10 0.6698, b=2,c=1 0.7256 (coarsest probed), alternating/joint/clean/all-known exact; off is turning-point curvature exactly
- [examples/141_transition_skew.py](examples/141_transition_skew.py) — transition-skew certificate: is the window lopsided — `transition_skew_certificate=True` (needs transition width) reports S=ln(eps_{eta=2}/eps_1)/ln(eps_1/eps_{eta=0.5}), upper vs lower half-width in log-eps, the Bowley quantile-skew idea on the elasticity crossing; S=1 log-symmetric, S<1 upper half narrower, beside W, pricing unchanged, m≥3 floor: b=3,c=0 0.7088 priced 0.0644, b=7,c=0 0.7074, b=6,c=1 0.7086, b=20,c=10 0.7094, b=2,c=1 0.7097, alternating/joint/clean/all-known exact; off is transition width exactly
- [examples/142_wide_window_skew.py](examples/142_wide_window_skew.py) — wide-window skew certificate: does asymmetry grow into the tails — `wide_window_skew_certificate=True` (needs transition skew) reports S4=ln(eps_{eta=4}/eps_1)/ln(eps_1/eps_{eta=0.25}), the Hinkley/Kelly widening of Bowley skew; S4<S means the far upper tail compresses faster in log-eps, beside S, pricing unchanged, m≥3 floor: b=3,c=0 0.5093 priced 0.0644 (S 0.7088), b=7,c=0 0.5018, b=6,c=1 0.5085, b=20,c=10 0.5122, b=2,c=1 0.5140, alternating/joint/clean/all-known exact; off is transition skew exactly
- [examples/143_transition_kurtosis.py](examples/143_transition_kurtosis.py) — transition-kurtosis certificate: how much spread lives in the outer layers — `transition_kurtosis_certificate=True` (needs wide-window skew) reports K=[ln(eps_{eta=4}/eps_{eta=2})+ln(eps_{eta=0.5}/eps_{eta=0.25})]/W, Moors octile kurtosis in log-eps; K separates strong/sharp from weak/coarse where S/S4 stay near-constant, beside S4, pricing unchanged, m≥3 floor: b=3,c=0 1.0327 priced 0.0644, b=7,c=0 1.1037, b=6,c=1 1.0399, b=20,c=10 1.0067, b=2,c=1 0.9906, alternating/joint/clean/all-known exact; off is wide-window skew exactly
- [examples/144_transition_l_kurtosis.py](examples/144_transition_l_kurtosis.py) — transition L-kurtosis certificate: shape from linear combinations — `transition_l_kurtosis_certificate=True` (needs transition kurtosis) reports tau4=lambda4/lambda2, Hosking L-kurtosis of the four log-eps crossings as order statistics; tau4 rises with sharpness mirroring K from the linear side, beside K, pricing unchanged, m≥3 floor: b=3,c=0 -0.4088 priced 0.0644, b=7,c=0 -0.3678, b=6,c=1 -0.4046, b=20,c=10 -0.4245, b=2,c=1 -0.4344, alternating/joint/clean/all-known exact; off is transition kurtosis exactly
- [examples/145_transition_l_skewness.py](examples/145_transition_l_skewness.py) — transition L-skewness certificate: does the linear side agree the window leans left — `transition_l_skewness_certificate=True` (needs transition L-kurtosis) reports tau3=lambda3/lambda2, Hosking L-skewness of the four log-eps crossings as order statistics; tau3<0 echoing S<1 and falls with sharpness as tau4 rises, beside tau4, pricing unchanged, m≥3 floor: b=3,c=0 -0.2073 priced 0.0644, b=7,c=0 -0.2160, b=6,c=1 -0.2082, b=20,c=10 -0.2040, b=2,c=1 -0.2019, alternating/joint/clean/all-known exact; off is transition L-kurtosis exactly
- [examples/146_transition_trimmed_l_skewness.py](examples/146_transition_trimmed_l_skewness.py) — transition trimmed L-skewness certificate: where does the lean live — `transition_trimmed_l_skewness_certificate=True` (needs transition L-skewness) reports inner-three (eta .5/1/2) L-skewness of the five log-eps crossings, extremes zero-weighted (Elamir & Seheult); trimming moves skew -0.21 → -0.17 near-constant, asymmetry lives in the outer layers, beside tau3, pricing unchanged, m≥3 floor: b=3,c=0 -0.1704 priced 0.0644, b=7,c=0 -0.1714, b=2,c=1 -0.1698, alternating/joint/clean/all-known exact; off is transition L-skewness exactly
- [examples/147_transition_l_ratio_diagram_gap.py](examples/147_transition_l_ratio_diagram_gap.py) — transition L-ratio-diagram gap certificate: how close is sharp evidence to a real distribution — `transition_l_ratio_diagram_gap_certificate=True` (needs transition trimmed L-skewness) reports G=tau4-(5*tau3^2-1)/4, signed gap of the (tau3,tau4) point below the Hosking-Wallis feasible-region floor, beside trimmed tau3, pricing unchanged, m≥3 floor: b=3,c=0 -0.2125 priced 0.0644, b=7,c=0 -0.1761, b=2,c=1 -0.2353, always negative and rising toward 0 with sharpness, alternating/joint/clean/all-known exact; off is transition trimmed L-skewness exactly
- [examples/148_transition_asymmetric_trim_split.py](examples/148_transition_asymmetric_trim_split.py) — transition asymmetric-trim split certificate: do the two tails lean differently — `transition_asymmetric_trim_split_certificate=True` (needs transition L-ratio-diagram gap) reports D=tau3_TL(1,0)-tau3_TL(0,1), upper-four minus lower-four L-skew of the five log-eps crossings, beside G, pricing unchanged, m≥3 floor: b=3,c=0 -0.0456 priced 0.0644, b=7,c=0 -0.0089, b=2,c=1 -0.0682, b=15,c=1 -0.0006, D collapses to 0 with sharpness, alternating/joint/clean/all-known exact; off is transition L-ratio-diagram gap exactly
- [examples/149_transition_l_cv.py](examples/149_transition_l_cv.py) — transition L-CV certificate: how wide do the crossings spread relative to their mean — `transition_l_cv_certificate=True` (needs transition asymmetric-trim split) reports tau=lambda2/lambda1, Hosking L-CV of the five eps crossings (positive, tau in (0,1)), beside D, pricing unchanged, m≥3 floor: b=3,c=0 0.2642 priced 0.0644, b=7,c=0 0.1217, b=2,c=1 0.3178, b=15,c=1 0.0334, tau collapses toward 0 with sharpness, alternating/joint/clean/all-known exact; off is transition asymmetric-trim split exactly
- [examples/150_transition_tau5.py](examples/150_transition_tau5.py) — transition tau5 certificate: does the fifth L-ratio flip sign with sharpness — `transition_tau5_certificate=True` (needs transition L-CV) reports tau5=lambda5/lambda2, fifth L-moment ratio of the five log-eps crossings (n=5 PWM, minimum sample), beside tau, pricing unchanged, m≥3 floor: b=3,c=0 0.0082 priced 0.0644, b=7,c=0 -0.0048, b=2,c=1 0.0161, b=15,c=1 -0.0077, tau5 flips sign with sharpness, alternating/joint/clean/all-known exact; off is transition L-CV exactly
- [examples/151_transition_filliben_ppcc.py](examples/151_transition_filliben_ppcc.py) — transition Filliben PPCC certificate: are the crossings normal-shaped — `transition_filliben_ppcc_certificate=True` (needs transition tau5) reports r, Filliben probability plot correlation of the five log-eps crossings vs normal medians, beside tau5, pricing unchanged, m≥3 floor: b=3,c=0 0.9808 priced 0.0644, b=7,c=0 0.9801, b=2,c=1 0.9810, b=15,c=1 0.9800, always near-normal and 1-r rises slightly with sharpness, alternating/joint/clean/all-known exact; off is transition tau5 exactly
- [examples/152_transition_shapiro_wilk.py](examples/152_transition_shapiro_wilk.py) — transition Shapiro-Wilk certificate: do the two normality lenses disagree — `transition_shapiro_wilk_certificate=True` (needs transition Filliben PPCC) reports W, Shapiro-Wilk statistic of the five log-eps crossings with n=5 coefficients, beside r, pricing unchanged, m≥3 floor: b=3,c=0 0.9529 priced 0.0644, b=7,c=0 0.9531, b=2,c=1 0.9525, b=15,c=1 0.9531, W near-constant and 1-W falls slightly with sharpness, opposite sign to PPCC's 1-r, alternating/joint/clean/all-known exact; off is transition Filliben PPCC exactly
- [examples/153_transition_shapiro_francia.py](examples/153_transition_shapiro_francia.py) — transition Shapiro-Francia certificate: do the correlation lenses agree against Wilk — `transition_shapiro_francia_certificate=True` (needs transition Shapiro-Wilk) reports W', Shapiro-Francia statistic of the five log-eps crossings with Blom scores, beside W, pricing unchanged, m≥3 floor: b=3,c=0 0.9611 priced 0.0644, b=7,c=0 0.9601, b=2,c=1 0.9616, b=15,c=1 0.9598, W' between r^2 and W and 1-W' rises with sharpness like PPCC, alternating/joint/clean/all-known exact; off is transition Shapiro-Wilk exactly
- [examples/154_transition_anderson_darling.py](examples/154_transition_anderson_darling.py) — transition Anderson-Darling certificate: does the tail-weighted lens side with correlation or Wilk — `transition_anderson_darling_certificate=True` (needs transition Shapiro-Francia) reports A^2, Anderson-Darling statistic of the five log-eps crossings standardized by mean/sample sd, beside W', pricing unchanged, m≥3 floor: b=3,c=0 0.2059 priced 0.0644, b=7,c=0 0.2066, b=2,c=1 0.2060, b=15,c=1 0.2069, A^2 rises with sharpness like correlation lenses, alternating/joint/clean/all-known exact; off is transition Shapiro-Francia exactly
- [examples/155_rpm_mirror.py](examples/155_rpm_mirror.py) — RPM package mirror: three nested witnesses (signature-header signer tags, main-header build host/packager/cookie/changelog authors, scriptlet home paths and network fetches, file owner names, cpio uid/gid/mtimes) plus the header-vs-payload divergence census — header inventory vs cpio entries vs FILEDIGESTS, a mismatch means the package was edited after building; rebuild strip placeholders identity, zeroes times/owners, blanks scriptlet strings, recomputes signature-header hashes so inventories agree again, payload SHA-256 proof, signed/zstd refused; share-check routes RPM by magic
- [examples/126_share_check_tree.py](examples/126_share_check_tree.py) — share-check a whole folder: one verdict for a directory tree, every file magic-sniffed, symlinks named never followed, hidden files included and flagged, `max_files` truncation escalates and never leaves the folder clean; `senses_share_check` with `recursive=true`

CPU latency, measured on real fixtures: [docs/BENCHMARKS.md](docs/BENCHMARKS.md)
(fusion of 300 events ≈ 4.6 ms median; local DOCX read ≈ 22 ms).

## The senses

| Sense | Project | License | Audit |
|---|---|---|---|
| Eyes | [YOLO / Ultralytics](https://github.com/ultralytics/ultralytics) | AGPL-3.0 | SAFE-WITH-CAUTION (telemetry forced off) |
| Eyes | [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 | SAFE-WITH-CAUTION (local only) |
| Ears | [Whisper](https://github.com/openai/whisper) | MIT | SAFE |
| Ears | [Silero VAD](https://github.com/snakers4/silero-vad) | MIT | SAFE-WITH-CAUTION (ONNX path) |
| Mouth | [CosyVoice](https://github.com/QwenAudio/CosyVoice) | Apache-2.0 | SAFE-WITH-CAUTION (consent gate) |
| Mouth | [Piper](https://github.com/OHF-Voice/piper1-gpl) | GPL-3.0 engine, per-voice varies | SAFE-WITH-CAUTION (localhost only) |
| Read | [MarkItDown](https://github.com/microsoft/markitdown) | MIT | SAFE-WITH-CAUTION (local files only, cloud off) |

Full audit method and findings: [docs/AUDIT.md](docs/AUDIT.md).
Upstream licenses stay with their projects; this repo's own code is MIT.
Installing an adapter means accepting its license (note YOLO AGPL and
Piper GPL obligations before commercial redistribution).

## Why this is more than the sum

- Streaming ears feed PCM chunks (mic, socket, file replay) and
  each utterance surfaces the moment the speaker pauses — adaptive
  noise floor, pre-roll so Whisper hears the first syllable, hangover
  so a breath does not split a sentence, monologue cut at a cap.
  `senses_stream_listen` over MCP, `stream` on the CLI, results
  identical whatever chunk size the audio arrives in. Each closed
  utterance carries a **live trust guard**: accept/verify/abstain
  at your stakes, from VAD corroboration + conflicts + a
  repetition-loop veto (the Whisper-on-silence hallucination shape)
  with VAD's lift capped -- it confirms someone spoke, not the
  wording -- so a voice agent can ask "say that again?" the moment
  an utterance closes instead of acting on a loop. And **semantic
  turn-taking** (`assess_turn()`, tool `senses_turn_check`, CLI
  `turn`): a fixed silence threshold either cuts off thinking
  pauses or makes every turn sluggish, so the partial transcript
  sets the silence bar — finished commits at 250 ms, dangling /
  filler / backchannel ("uh-huh" does not steal the turn) waits
  1600 ms, uncertain takes 800 ms, `eagerness` scales the ladder.
  Deterministic stdlib cues with named reasons, no model; English
  cues only, and non-Latin text returns `uncertain` instead of
  guessing — the language-bias failure of semantic VAD, refused.
- Cross-modal grounding and corroboration link OCR text linked to the
  detected object it sits on; speech confirmed against voice-activity
  windows; text seen/heard matched against read documents. Where
  independent senses agree, fusion emits a corroboration claim scored
  by discounted noisy-OR over modalities — the same sense repeated
  never inflates a claim, so an agent can route on *agreement*, not
  just raw confidence. Where senses *disagree*, conflict claims flag
  it (severity capped by the weaker side) — including **numeric
  slot conflicts**: OCR reads "Total 4,900", the document says
  "Total 490", fusion flags a decimal-shift suspect instead of
  letting a misread digit flow into action. Number parsing never
  guesses a separator ("1,234" keeps both readings {1234, 1.234}),
  so US/EU formats agree rather than false-conflict; identifiers
  and dates are skipped, causes are named (sign flip, transposition,
  glyph confusion), nothing is silently corrected. Spoken number
  words join the same slots ("the total is fifty" vs OCR "Total 15"
  flags a teen/tens confusion suspect; "one fifty" keeps {150, 1.5}
  rather than guessing the grouping; "five five five" is an
  identifier, not arithmetic). Agreement mirrors it: independent
  senses agreeing on a labelled slot emit a numeric-agreement claim
  routing can accept — but shared ambiguity is not agreement
  ("1,234" seen and read, both unsure, verifies and claims no
  value), same-source witnesses earn nothing, and near agreement
  (1000 vs 1001) claims a range, never a picked value. And
  **trust routing**
  turns both into a decision per claim — `accept` / `verify` /
  `abstain` (selective prediction): acceptance needs independent
  corroboration clearing a cost-derived bar scaled by stakes
  (`low`/`normal`/`high`/`critical`), a severe touching conflict
  blocks it, the middle band verifies instead of guessing. One
  timeline, journaled in SQLite, replayable. And the journal
  **learns credibility**: replaying history, corroboration credits a
  source, conflicts debit it, verified/refuted outcomes count as
  ground truth (refuted costs 2x) — discount-only Beta with
  shrinkage, 30-day decay, a per-session anti-farming cap and a
  self-agreement guard, so a sense that keeps misreading totals is
  muted toward 0.4 and its next claim verifies instead of
  accepting, while a perfect record never boosts anyone above
  their own claimed confidence and a new source starts neutral
  (`journal.credibility()` -> `fuse(credibility=...)`, tools
  `senses_credibility` / `senses_record_outcome`, CLI
  `journal credibility|outcome`).
- The document checks itself (`reconcile_invoice()`, tool
  `senses_reconcile`, CLI `reconcile`): an invoice carries its own
  checksum — lines sum to subtotal, subtotal − discount + tax +
  shipping = total, tax vs stated rate, total − payments = amount
  due, in integer cents with separator ambiguity refused. A failing
  residual names a likely cause (dropped/duplicated line, subtotal
  taken as total, discount not applied, tax-inclusive lines) and
  every touched field must verify; passing is printed redundancy,
  explicitly not independent corroboration.
- Safety the upstreams lack: a voice-cloning consent gate (CosyVoice
  has none), localhost-only serving (Piper upstream binds 0.0.0.0
  unauthenticated), per-voice MODEL_CARD license enforcement before
  speaking, document reading that refuses URLs and never enables
  cloud/LLM conversion, tar path-traversal guard, ONNX-only VAD.
- Audit-first: every upstream source-scanned for malicious links,
  telemetry, exfiltration, miners and install hooks before listing —
  see [docs/AUDIT.md](docs/AUDIT.md).
- Local-first, zero core dependencies: the fusion core is pure
  stdlib; heavy models are lazy optional adapters.
- Agent-native: MCP tool schema + dispatcher + stdio server
  (`senses_look/listen/stream_listen/turn_check/speak/voices/read_document/vad/fuse/doctor/credibility/record_outcome/reconcile/replay`).
- It evolves daily: a scheduled task noticeably develops, enhances and
  upgrades this repo every day, with maintenance every 6 hours — see
  [docs/DAILY-EVOLUTION.md](docs/DAILY-EVOLUTION.md),
  [CHANGELOG.md](CHANGELOG.md) and [ROADMAP.md](ROADMAP.md).

```mermaid
flowchart LR
  CAM[Camera / image] --> YOLO[YOLO detection]
  CAM --> OCR[PaddleOCR]
  MIC[Microphone / audio] --> VAD[Silero VAD - ONNX]
  MIC --> WH[Whisper]
  DOC[Local document] --> MID[MarkItDown - local only]
  YOLO --> FUSION[Fusion brain<br/>grounding + timeline]
  OCR --> FUSION
  VAD --> FUSION
  WH --> FUSION
  MID --> FUSION
  FUSION --> AGENT[AI agent]
  AGENT --> PIPER[Piper TTS offline]
  AGENT --> COSY[CosyVoice - consent-gated]
```

## Status

v0.14.0 — RPM package mirror (header-vs-payload-vs-digest divergence census + rebuild strip, the .deb sibling for Fedora/RHEL; share-check routes RPM by magic) on top of v0.13.0's credibility-certificate line (transition width/skew/kurtosis + Hosking L-kurtosis/L-skewness of the elasticity crossing, report-only beside priced evidence) on top of v0.12.0's one share gate for any file (`share-check`: magic-byte routing to every container census, lying extensions escalate, unknown is never clean), plus zero-model eyes, ears and documents: image/audio/document facts before any model runs, honest degradation on every sense (stdlib image facts: EXIF display dimensions, animation frames, progressive JPEG; look() degrades per-sense with named install hints), and streaming ears (live PCM -> utterances as they close,
Whisper per utterance, chunk-size independent), corroboration + conflict
fusion, fusion core, registry, safety gates, CLI, localhost API,
SQLite event journal + replay, MCP tool schema/dispatch served over a
real MCP stdio server, Piper voice manager that refuses commercial
synthesis with non-commercial or unknown-license voices, MarkItDown
document reading proven end-to-end on committed HTML/DOCX/PDF fixtures
(local files only, cloud/LLM off, size-capped) and wired into
journal/fusion/replay, stdlib energy-VAD fallback, measured CPU
benchmarks, runnable examples, CI (incl. a documents job
where the real conversion tests run, not skip), plus:
trust routing, live trust guard, semantic turn-taking, numeric
slot conflicts (incl. spoken number words), journal-driven
credibility, arithmetic reconciliation and numeric slot
agreement, read-back confirmation (outcomes auto-journaled per
source) and check-digit identifier validation (incl. Verhoeff/Damm) and
identifier repair suspects, identifier slots in fusion and the
NATO identifier read-back outcome loop and chunked long-identifier
read-back (group localisation + splice) and read-back budget
with E-set targeted re-ask and the warm-handoff escalation
context packet, escalation outcome loop and re-escalation with
learned starting budget, repeat-ask field ranking (60-day
layout decay vs 30-day channel decay, per-receiver slicing so
one receiver's screen is never blamed on packet layout, and
promotion hysteresis so the check-first whisper does not
flip-flop, distinct-day debounce so one bad shift cannot
rewrite layout, receiver-targeted whisper for the culprit
screen only, and decaying clean counter-evidence), hop journal with p90-learned ack windows,
total-wait cap, half-open voice probe, probe ramp with
decay-weighted ack p90 and censored bound, degradation mirrors
and gates on every sense, sayability audit and scanned-PDF OCR
routing, external-relationship fetch-on-open ladder, PDF action
ladder with hex-name deobfuscation, embedded-file payload
ladder, OOXML embedded-object ladder, image container ladder
(trailing-payload + metadata-leak census, share gate) and the
selective lossless image stripper (payload-hash proof receipt,
orientation/ICC/C2PA kept by default) and the audio container
ladder + stripper (WAV/MP3 census, share gate, payload-hash
proof, C2PA kept by default), the FLAC/Ogg container mirror
(block/page census, chained-link detection, re-page strip) and
the video container mirror (MP4/MOV + WebM/MKV census, MP4 strip
with chunk-offset rewrite) and the timed-telemetry-track census (gpmd/djmd/camm GPS tracks that tag/box stripping leaves behind) —
1435 tests, 50 MCP tools, 155 examples.

If this is useful to your agent, a star helps other builders find it.

<!-- mcp-name: io.github.badrafinds/siraj-senses -->

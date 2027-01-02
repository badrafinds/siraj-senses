"""Agent tool schema (MCP-shaped) + dispatcher.

Any MCP client can list these tools verbatim; dispatch() runs them
in-process. Honest by construction: a missing model returns an
install hint, never a fabricated sense result. Speaking requires
the caller to confirm the Piper voice's MODEL_CARD license was
checked (per-voice licenses vary — see docs/AUDIT.md).
"""
import importlib.util
from .adapters import InstallHint
from .events import SenseEvent
from .fusion import fuse
from .registry import ADAPTERS

_MODULES = {"yolo": "ultralytics", "paddleocr": "paddleocr",
            "whisper": "whisper", "silero-vad": "silero_vad",
            "piper": "piper", "cosyvoice": "cosyvoice",
            "markitdown": "markitdown"}

def tool_schemas():
    return [
        {"name": "senses_look", "description":
         "See an image: stdlib header facts always (format, stored + "
         "EXIF display dimensions, animation), plus YOLO detection + "
         "PaddleOCR text fused so each text is grounded on the object "
         "it sits on when installed; a missing model is a named "
         "install hint, never a fabricated detection.",
         "inputSchema": {"type": "object", "required": ["image_path"],
          "properties": {"image_path": {"type": "string"}}}},
        {"name": "senses_image_facts", "description":
         "Image header facts with zero models: format, dimensions "
         "(stored + EXIF-orientation display size), aspect, "
         "megapixels, bit depth/color type, animation frames, "
         "progressive JPEG, alpha, plus container walk: bytes after "
         "the logical end ranked magic x size-share, metadata-leak "
         "census presence-only (GPS/serial/text keys, values never "
         "echoed), share_gate verdict. Unknown/truncated say so.",
         "inputSchema": {"type": "object", "required": ["image_path"],
          "properties": {"image_path": {"type": "string"}}}},
        {"name": "senses_strip_image", "description":
         "Losslessly strip image metadata leaks + trailing bytes "
         "before sharing: container-level segment/chunk filter, "
         "pixel payload copied verbatim and SHA-256 proven, "
         "orientation/ICC/C2PA provenance kept by default "
         "(opt-outs named in receipt warnings), image_facts "
         "re-run on output. Pixel-hidden data (LSB/watermark) "
         "is NOT removed and the receipt says so.",
         "inputSchema": {"type": "object",
          "required": ["image_path", "output_path"],
          "properties": {"image_path": {"type": "string"},
                         "output_path": {"type": "string"},
                         "keep_provenance": {"type": "boolean"},
                         "keep_orientation": {"type": "boolean"},
                         "keep_icc": {"type": "boolean"}}}},
        {"name": "senses_audio_facts", "description":
         "Audio signal facts with zero models: WAV format/rate/"
         "channels/duration, peak+RMS dBFS, clipped fraction, DC "
         "offset, low-energy silence fraction + longest run, "
         "per-channel dead/split-channel detection, and an "
         "ASR-readiness verdict naming each fix (resample to "
         "16kHz, downmix-or-split, too quiet, clipped at capture, "
         "narrowband). Energy is not speech; compressed formats "
         "are named, not decoded by guessing. Plus container "
         "walk: WAV chunk census (LIST INFO/bext/iXML/_PMX/id3/"
         "unknown, presence-only) + bytes after the RIFF logical "
         "end ranked magic x size-share, MP3 ID3v2 frame census "
         "(cover art/GEOB/PRIV) + ID3v1/APE tails, FLAC block "
         "census (Vorbis keys, nonzero padding) and Ogg page "
         "walk (chained links, CRC/sequence defects), share_gate.",
         "inputSchema": {"type": "object", "required": ["audio_path"],
          "properties": {"audio_path": {"type": "string"}}}},
        {"name": "senses_strip_audio", "description":
         "Losslessly strip audio metadata leaks + trailing bytes "
         "before sharing: WAV chunk filter (fmt/fact/data verbatim, "
         "C2PA provenance kept by default), MP3 ID3v2/ID3v1/APE "
         "tag removal, FLAC block filter, or Ogg comment-packet "
         "emptying with re-page (CRC recomputed, chain links "
         "kept), sample/frame/packet payload SHA-256 proven, "
         "audio_facts re-run on output. Sample-hidden data (LSB "
         "stego, watermark) is NOT removed; receipt says so.",
         "inputSchema": {"type": "object",
          "required": ["audio_path", "output_path"],
          "properties": {"audio_path": {"type": "string"},
                         "output_path": {"type": "string"},
                         "keep_provenance": {"type": "boolean"}}}},
        {"name": "senses_video_facts", "description":
         "Video container facts with zero models: MP4/MOV box walk "
         "(brands, faststart, duration, tracks/codecs/dimensions) "
         "and WebM/Matroska EBML walk (DocType, codecs, tracks), "
         "presence-only metadata-leak census (GPS atom/key/tag, "
         "device make/model, content identifier, encoder, unknown "
         "uuid, nonzero free/Void padding, embedded-file "
         "attachments, hidden chapters; values/names/titles never "
         "echoed), trailing bytes after the logical end ranked "
         "magic x size-share, share_gate verdict. Nothing decoded.",
         "inputSchema": {"type": "object", "required": ["video_path"],
          "properties": {"video_path": {"type": "string"}}}},
        {"name": "senses_strip_video", "description":
         "Losslessly strip MP4/MOV metadata leaks + trailing bytes "
         "before sharing: drops udta/meta/uuid/free/skip (C2PA "
         "provenance kept by default), zeroes structural creation "
         "times, rewrites stco/co64 chunk offsets for removed "
         "bytes, mdat payload verbatim and SHA-256 proven, "
         "video_facts re-run on output. Fragmented MP4 and EBML "
         "are refused honestly. Frame-hidden data is NOT removed; "
         "receipt says so.",
         "inputSchema": {"type": "object",
          "required": ["video_path", "output_path"],
          "properties": {"video_path": {"type": "string"},
                         "output_path": {"type": "string"},
                         "keep_provenance": {"type": "boolean"}}}},
        {"name": "senses_archive_facts", "description":
         "ZIP archive container facts with zero models, nothing "
         "extracted: central-directory census (never compressed "
         "or encrypted, so names/sizes/times show even for "
         "password entries), presence-only leak census (uid/gid "
         "and NTFS/UT extra fields, DOS-vs-UTC timezone "
         "inference, archive/entry comments, __MACOSX "
         "AppleDouble + OS junk, symlink/setuid, sensitive/"
         "traversal/duplicate names, prepended SFX stub, "
         "appended bytes; names/values never echoed), "
         "share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["archive_path"],
          "properties": {"archive_path": {"type": "string"}}}},
        {"name": "senses_strip_archive", "description":
         "Rebuild a ZIP without archive-level leaks before "
         "sharing: drops __MACOSX/AppleDouble + OS junk entries, "
         "removes comments and extra fields (uid/gid, times), "
         "normalises timestamps/permissions, drops prepended/"
         "appended bytes, kept payloads SHA-256 proven "
         "decompressed-identical, archive_facts re-run on "
         "output. Encrypted/symlink/duplicate/bomb-shaped "
         "refused; entry names kept, sensitive names warned. "
         "Entry contents are identical, not cleaned.",
         "inputSchema": {"type": "object",
          "required": ["archive_path", "output_path"],
          "properties": {"archive_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_tar_facts", "description":
         "TAR archive container facts with zero models, nothing "
         "extracted: manual 512-byte header walk (gzip/xz/bzip2 "
         "inner censused under a cap -- xz check type/BCJ "
         "filter, concatenated streams, wrapper trailing "
         "bytes; zstd frame census only, skippable user-data "
         "frames + dictionary ID named, inner not censused), "
         "presence-only leak census (uname/gname owner names in "
         "plain text, uid/gid, pax atime/ctime/comment/"
         "SCHILY.xattr/security keys -- keys only, values never "
         "echoed, PaxHeaders pid path, GNU longname/sparse/"
         "volume/dumpdir, symlink/hardlink/device nodes, "
         "setuid, sensitive/traversal/duplicate names, junk, "
         "appended bytes after end blocks), share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["archive_path"],
          "properties": {"archive_path": {"type": "string"}}}},
        {"name": "senses_strip_tar", "description":
         "Rebuild plain ustar without creator leaks before "
         "sharing: drops pax/GNU/junk entries, blanks uname/"
         "gname, zeroes uid/gid/mtime, normalises modes, drops "
         "appended bytes and any gzip/xz/bzip2 wrapper (zstd "
         "refused: decompress first), kept payloads "
         "SHA-256 proven identical, tar_facts re-run on output. "
         "Symlink/hardlink/device/sparse/duplicate/traversal "
         "refused; entry names kept, sensitive names warned. "
         "Entry contents are identical, not cleaned.",
         "inputSchema": {"type": "object",
          "required": ["archive_path", "output_path"],
          "properties": {"archive_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_sqlite_facts", "description":
         "SQLite database container facts with zero models, database "
         "never opened and no query run: manual 100-byte header + "
         "page walk, presence-only census (freelist/freeblock/"
         "unallocated deleted-content remnants measured as nonzero "
         "bytes -- DELETE is not erasure unless secure_delete was on, "
         "which the file does not record; application_id/user_version "
         "fingerprint, change-counter write history, WAL/journal "
         "sidecars, reserved bytes, appended bytes), share_gate "
         "verdict. Cell content never echoed.",
         "inputSchema": {"type": "object", "required": ["db_path"],
          "properties": {"db_path": {"type": "string"}}}},
        {"name": "senses_strip_sqlite", "description":
         "Rebuild a SQLite database with VACUUM INTO before sharing: "
         "live rows only (freelist/freeblock/unallocated deleted "
         "remnants dropped), application_id/user_version zeroed, "
         "schema shape + per-table row counts proven identical, "
         "sqlite_facts re-run on output. WAL/journal sidecar or "
         "reserved-byte databases refused. Live data and schema "
         "names kept -- not cleaned.",
         "inputSchema": {"type": "object",
          "required": ["db_path", "output_path"],
          "properties": {"db_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_font_facts", "description":
         "Font container facts with zero models, presence-only: "
         "sfnt (TTF/OTF/TTC) and WOFF/WOFF2 directory walk -- "
         "name-table designer/manufacturer/unique-ID/URLs/"
         "description/sample-text kinds, email or local build "
         "path in any name record, head build timestamps, OS/2 "
         "vendor code + embedding-restriction licence bits, DSIG "
         "signer, FontForge stamp, glyph names/subset count, "
         "unknown tables, gap/trailing bytes, WOFF extended-"
         "metadata XML element kinds (licensee named = the exact "
         "customer the font was sold to) + private data block; "
         "WOFF2 inner honestly not censused. Values never echoed. "
         "share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["font_path"],
          "properties": {"font_path": {"type": "string"}}}},
        {"name": "senses_strip_font", "description":
         "Rebuild a font before sharing: DSIG/FontForge/meta "
         "tables dropped, name records reduced to family/style/"
         "full/PostScript + copyright/licence, head timestamps "
         "zeroed, vendor code blanked, glyph names dropped "
         "(post format 3), WOFF metadata/private blocks dropped, "
         "gap/trailing bytes gone, checksums recomputed, "
         "untouched tables (glyphs included) SHA-256 proven "
         "identical, font_facts re-run on output. WOFF2/TTC "
         "refused honestly. Family names kept -- not anonymised.",
         "inputSchema": {"type": "object",
          "required": ["font_path", "output_path"],
          "properties": {"font_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_sevenzip_facts", "description":
         "7z container facts with zero models, presence-only: "
         "signature + end-header walk, encoded header decoded "
         "only with stdlib Copy/LZMA1/LZMA2 under a cap -- "
         "header-encrypted (names hidden) vs content-encrypted "
         "but names still visible without the password, "
         "creation/access/modification FILETIMEs, Windows "
         "attributes + Unix mode in high bits (hidden/system/"
         "symlink/setuid/world-writable), anti-items (deleted "
         "names kept), dummy padding, coder chain (AES/BCJ), "
         "solid folders, appended bytes. Names/times/values "
         "never echoed. share_gate verdict.",
         "inputSchema": {"type": "object",
          "required": ["archive_path"],
          "properties": {"archive_path": {"type": "string"}}}},
        {"name": "senses_strip_sevenzip", "description":
         "Rebuild a 7z before sharing: creation/access/"
         "modification times, Windows/Unix attributes and "
         "dummy padding dropped from FilesInfo, plain header "
         "written (old encoded-header bytes not carried over), "
         "appended bytes dropped, packed payload SHA-256 "
         "proven identical, sevenzip_facts re-run on output. "
         "Encrypted/undecodable headers refused; names and "
         "anti-items kept as named warnings.",
         "inputSchema": {"type": "object",
          "required": ["archive_path", "output_path"],
          "properties": {"archive_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_rar_facts", "description":
         "RAR container facts with zero models, presence-only: "
         "RAR5 + RAR4 header walk -- header-encrypted (-hp, names "
         "hidden) vs content-encrypted (-p) but names still "
         "visible without the password, original archive name + "
         "creation time, archive comment, Unix owner names/ids, "
         "creation/access/nanosecond times, BLAKE2sp content "
         "hash (untweaked under encryption fingerprints the "
         "plaintext), old file versions kept, redirection "
         "targets, NTFS ACL SIDs + alternate data streams "
         "(Zone.Identifier), quick-open cached headers, "
         "recovery record, SFX prefix, appended bytes. Names/"
         "owner/comment/times never echoed. share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["archive_path"],
          "properties": {"archive_path": {"type": "string"}}}},
        {"name": "senses_strip_rar", "description":
         "Rebuild a RAR before sharing: original-name/creation "
         "metadata, comment, quick-open, recovery, ACL and "
         "alternate-stream service headers, Unix owner/time/hash "
         "extra records, mtimes, SFX prefix and appended bytes "
         "dropped, header CRCs recomputed, file data areas "
         "SHA-256 proven identical, rar_facts re-run on output. "
         "Header-encrypted/unknown records refused; names, "
         "redirections, old-version entries and encryption "
         "records kept as named warnings.",
         "inputSchema": {"type": "object",
          "required": ["archive_path", "output_path"],
          "properties": {"archive_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_iso_facts", "description":
         "ISO 9660 disc image facts with zero models, "
         "presence-only: three inventories censused -- plain "
         "ISO tree (8.3 mangled names), Joliet tree (real UCS-2 "
         "names), Rock Ridge (NM real names, PX uid/gid, SL "
         "symlink targets, TF creation/access timestamps) -- "
         "sensitive names hidden in the Joliet/Rock Ridge tree "
         "ranked above plain-tree ones, publisher/data-preparer/"
         "application identifiers, volume dates + GMT offsets, "
         "application-used area, El Torito boot catalog + "
         "manufacturer ID, isohybrid MBR/GPT system area, UDF "
         "bridge named not-censused, appended bytes. Names/"
         "identifier text/dates/ids never echoed. share_gate "
         "verdict.",
         "inputSchema": {"type": "object", "required": ["image_path"],
          "properties": {"image_path": {"type": "string"}}}},
        {"name": "senses_strip_iso", "description":
         "Blank an ISO 9660 image before sharing: publisher/"
         "preparer/application/volume-set and copyright/"
         "abstract/bibliographic identifiers, volume dates, "
         "application-used/reserved areas, directory recording "
         "dates, Rock Ridge TF timestamps + PX uid/gid and the "
         "boot-catalog ID string blanked in place "
         "(size-preserving, extents stay valid), file-data "
         "extents SHA-256 proven identical, iso_facts re-run on "
         "output. Names in all three trees, symlink targets, "
         "boot image, volume label and system area kept as "
         "named warnings.",
         "inputSchema": {"type": "object",
          "required": ["image_path", "output_path"],
          "properties": {"image_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_elf_facts", "description":
         "ELF binary facts with zero models, presence-only: "
         "builder-identity census -- DWARF debug sections with "
         "home-directory path hits (the builder's username), "
         ".comment compiler stamp, .GCC.command.line recorded "
         "build command, local symtab, .gnu_debuglink/"
         "debugaltlink debug-file names, GNU build-id join key, "
         "DT_RPATH/DT_RUNPATH builder directories, Go buildinfo "
         "(module versions + VCS revision), executable stack / "
         "W+X segment, setuid bit, ET_CORE memory dump, overlay "
         "bytes past the declared ELF. Paths/usernames/symbol "
         "names/ids never echoed, nothing executed. share_gate "
         "verdict.",
         "inputSchema": {"type": "object",
          "required": ["binary_path"],
          "properties": {"binary_path": {"type": "string"}}}},
        {"name": "senses_strip_elf", "description":
         "Blank an ELF binary before sharing: .comment, "
         ".GCC.command.line, DWARF debug sections, .symtab/"
         ".strtab, build-id descriptor and debuglink names "
         "blanked in place (size-preserving, offsets stay "
         "valid), allocated executable sections SHA-256 proven "
         "identical, elf_facts re-run on output. RPATH/RUNPATH, "
         "interpreter, dynamic symbols, Go buildinfo and "
         "overlay bytes kept as named warnings; ET_CORE "
         "memory dumps refused.",
         "inputSchema": {"type": "object",
          "required": ["binary_path", "output_path"],
          "properties": {"binary_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_pe_facts", "description":
         "PE executable (.exe/.dll) facts with zero models, "
         "presence-only, nothing executed: build-machine "
         "witness census -- CodeView PDB path classified "
         "(home-user/CI/absolute/relative/filename, never "
         "echoed) + GUID correlation, embedded Portable PDB, "
         "PDB checksum, COFF vs debug timestamp divergence, "
         "Rich toolchain header, version-resource identity "
         "keys, Authenticode certificate, COFF symbol table, "
         "home-path strings, overlay bytes. share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["binary_path"],
          "properties": {"binary_path": {"type": "string"}}}},
        {"name": "senses_strip_pe", "description":
         "Blank a PE executable before sharing: COFF/debug "
         "timestamps, linker version, checksum, CodeView "
         "GUID/age/PDB path, PDB-checksum and embedded-PDB "
         "payloads, Rich header, COFF symbol table and "
         "home-path strings blanked in place (size-preserving), "
         "masked SHA-256 proving only blanked ranges changed, "
         "pe_facts re-run on output. Signed binaries refused "
         "(blanking invalidates Authenticode); version values, "
         "import/export names and overlay kept as warnings.",
         "inputSchema": {"type": "object",
          "required": ["binary_path", "output_path"],
          "properties": {"binary_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_macho_facts", "description":
         "Mach-O executable (macOS/iOS, thin or fat) facts "
         "with zero models, presence-only, nothing executed: "
         "load-command witness census -- LC_UUID dSYM join "
         "key, rpath/install-name path classes (home-user/CI/"
         "absolute/loader-relative/system, never echoed), "
         "symbol/stab/local names, __DWARF segment, build/"
         "source versions, code-signature identity/team/"
         "entitlements/CMS with signature-story divergence, "
         "fat-slice divergence, core/dSYM kinds, home-path "
         "strings, overlay bytes. share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["binary_path"],
          "properties": {"binary_path": {"type": "string"}}}},
        {"name": "senses_strip_macho", "description":
         "Blank a Mach-O executable before sharing: LC_UUID, "
         "rpath strings, symbol/string tables, note/ident/"
         "linker-option/dyld-environment strings and home-path "
         "strings blanked in place (size-preserving), masked "
         "SHA-256 proving only blanked ranges changed, "
         "macho_facts re-run on output. Code-signed binaries "
         "(ad-hoc included) and core dumps refused; install "
         "names, build/source versions and overlay kept as "
         "warnings.",
         "inputSchema": {"type": "object",
          "required": ["binary_path", "output_path"],
          "properties": {"binary_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_deb_facts", "description":
         "Debian package (.deb) facts with zero models, "
         "presence-only, nothing installed or executed: "
         "three nested witnesses -- ar member build stamps/"
         "uid/gid, control Maintainer/Uploaders identity, "
         "maintainer-script home paths and network fetches, "
         "data-tar owner names, setuid/device nodes, "
         "home-pointing symlinks, changelog author emails, "
         "debsigs signer members, sensitive payload names. "
         "Three-inventory divergence census: md5sums vs "
         "conffiles vs data tar -- a mismatch means the "
         "package was edited after building. zstd members "
         "named not-censused. share_gate verdict.",
         "inputSchema": {"type": "object", "required": ["package_path"],
          "properties": {"package_path": {"type": "string"}}}},
        {"name": "senses_strip_deb", "description":
         "Rebuild a .deb before sharing: ar stamps zeroed, "
         "control identity fields placeholdered, script "
         "home-path/email strings blanked same-length, "
         "data-tar owners/mtimes zeroed, changelog author "
         "emails blanked, md5sums recomputed so the three "
         "inventories agree again; payload contents "
         "SHA-256 proven identical (changelog excepted), "
         "deb_facts re-run on output. Signed packages, "
         "zstd members and unknown members refused; "
         "sensitive payload, setuid bits and script "
         "network fetches kept as warnings.",
         "inputSchema": {"type": "object",
          "required": ["package_path", "output_path"],
          "properties": {"package_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_rpm_facts", "description":
         "RPM package (.rpm) facts with zero models, "
         "presence-only, nothing installed or executed: "
         "three nested witnesses -- signature-header signer "
         "tags, main-header build host / packager identity / "
         "build cookie / changelog authors, scriptlet home "
         "paths and network fetches, file owner names, "
         "setuid/device nodes, home-pointing symlinks, and "
         "the cpio payload's uid/gid/mtimes. Header-vs-"
         "payload divergence census: header file inventory "
         "vs cpio entries vs FILEDIGESTS -- a mismatch "
         "means the package was edited after building. "
         "zstd payloads named not-censused. share_gate "
         "verdict.",
         "inputSchema": {"type": "object", "required": ["package_path"],
          "properties": {"package_path": {"type": "string"}}}},
        {"name": "senses_strip_rpm", "description":
         "Rebuild an .rpm before sharing: build host / "
         "packager / cookie / changelog authors "
         "placeholdered, build time and file mtimes zeroed, "
         "file owners reset to root, scriptlet home-path/"
         "email strings blanked same-length, cpio uid/gid/"
         "mtimes zeroed, signature-header size/MD5/SHA-256 "
         "recomputed for the rebuilt bytes; payload "
         "contents SHA-256 proven identical, rpm_facts "
         "re-run on output. Signed packages and zstd "
         "payloads refused; sensitive payload, setuid bits "
         "and scriptlet network fetches kept as warnings.",
         "inputSchema": {"type": "object",
          "required": ["package_path", "output_path"],
          "properties": {"package_path": {"type": "string"},
                         "output_path": {"type": "string"}}}},
        {"name": "senses_share_check", "description":
         "One share gate for ANY file: sniff the magic bytes "
         "(never the extension), route to the matching zero-model "
         "census (image/audio/video/ZIP/TAR/SQLite/font/7z/RAR/"
         "ISO/ELF/PE/Mach-O/Debian/RPM/document), and normalise its "
         "share_gate into one verdict: clean_to_share, "
         "share_with_note, inspect_before_sharing, "
         "do_not_share_as_is, or unknown_inspect_first (unknown "
         "is never clean). A lying extension (photo.jpg that is "
         "really an ELF) escalates and is named. Reasons are "
         "presence-only leak kinds; full census nested in facts. "
         "Nothing extracted, executed or decoded. With "
         "recursive=true and a directory file_path, scans the "
         "whole tree (symlinks named, never followed; hidden "
         "files included; max_files truncation escalates, never "
         "clean) and returns one folder verdict with brief "
         "per-file entries.",
         "inputSchema": {"type": "object", "required": ["file_path"],
          "properties": {"file_path": {"type": "string"},
                         "recursive": {"type": "boolean"},
                         "max_files": {"type": "integer"}}}},
        {"name": "senses_context_carry", "description":
         "Trust-gated ASR context carry plan, zero models: given "
         "ordered past utterances (start/end/text, optional "
         "continued/decision/loop/speaker), decide what prompt each "
         "segment should have received from its predecessor. "
         "Long pause (>1.5s), looped or untrusted previous, and "
         "empty previous reset hard -- a hallucination loop "
         "must never seed the next decode; a continued "
         "(max-length-cut) utterance always carries; otherwise "
         "a tail-capped prompt carries. With diarization "
         "speaker labels, a speaker change resets and a "
         "returning speaker (A-B-A) is restored from their own "
         "last trusted banked tail within 30s -- never seeded "
         "with the other speaker's words; looped/untrusted "
         "turns evict the bank entry. Carried prompts are "
         "digit-masked by default (names/style carry, values "
         "do not -- a wrong digit must not prime the next "
         "decode; continued utterances exempt). Overlapped "
         "turns (overlap/speakers/overlap_ratio from "
         "diarization) never seed, never get primed and never "
         "enter the bank -- two voices blended into one "
         "transcript must not prime the next decode; a small "
         "overlap_ratio (backchannel) is tolerated. A short "
         "clean turn within 0.8s after overlap is re-anchoring "
         "(fragile speaker label): no bank restore, no "
         "banking, halved seed cap; a long turn restores "
         "normally. Prevents "
         "Whisper condition_on_previous_text poisoning across "
         "pauses and speakers.",
         "inputSchema": {"type": "object", "required": ["history"],
          "properties": {"history": {"type": "array"},
                         "max_gap_s": {"type": "number"},
                         "max_prompt_chars": {"type": "integer"},
                         "speaker_return_max_gap_s":
                             {"type": "number"},
                         "mask_prompt_digits":
                             {"type": "boolean"},
                         "overlap_tolerance":
                             {"type": "number"},
                         "soft_admission_margin":
                             {"type": "number"},
                         "soft_flap_penalty":
                             {"type": "number"},
                         "soft_tenure_hangover_s":
                             {"type": "number"},
                         "soft_reuse_split":
                             {"type": "boolean"},
                         "soft_challenger_probation":
                             {"type": "boolean"},
                         "soft_probe_credit":
                             {"type": "boolean"},
                         "soft_ticket_decay":
                             {"type": "boolean"},
                         "soft_flap_one_cut":
                             {"type": "boolean"},
                         "soft_single_clock_waiver":
                             {"type": "boolean"},
                         "soft_flap_two_arming":
                             {"type": "boolean"},
                         "soft_flap_keep_priced":
                             {"type": "boolean"},
                         "soft_flap_two_half_life":
                             {"type": "boolean"},
                         "soft_flap_cause_tagged":
                             {"type": "boolean"},
                         "soft_probe_workload":
                             {"type": "boolean"},
                         "soft_probe_cumulative":
                             {"type": "boolean"},
                         "soft_probe_allowance":
                             {"type": "number",
                              "minimum": 0,
                              "exclusiveMaximum": 0.25},
                         "soft_probe_drain":
                             {"type": "boolean"},
                         "soft_probe_escrow":
                             {"type": "boolean"},
                         "soft_probe_escrow_content_gate":
                             {"type": "boolean"},
                         "soft_probe_correction_charge":
                             {"type": "boolean"},
                         "soft_probe_repair_grading":
                             {"type": "boolean"},
                         "soft_probe_repair_escalation":
                             {"type": "boolean"},
                         "soft_probe_repair_trajectory":
                             {"type": "boolean"},
                         "soft_probe_repair_offer":
                             {"type": "boolean",
                         "soft_probe_repair_offer_overlap":
                             {"type": "boolean"},
                         "soft_probe_repair_offer_overlap_rarity":
                             {"type": "boolean"},
                         "soft_probe_repair_offer_overlap_priming":
                             {"type": "boolean"},
                         "soft_probe_repair_offer_overlap_prime_recency":
                             {"type": "boolean"},
                         "soft_probe_repair_offer_overlap_prime_interference":
                             {"type": "boolean"}}}}},
        {"name": "senses_document_facts", "description":
         "Document container facts with zero models, before any "
         "parser runs: format from magic/container (never the "
         "extension; a lying name is flagged), PDF version/"
         "revisions/encryption/page-count-with-basis/raw "
         "active-content names, ZIP/OOXML/EPUB central-directory "
         "claims (compression ratio, zip-bomb shape, macro parts, "
         "traversal/duplicate/encrypted entries -- nothing "
         "extracted), capped core properties, external-relationship "
         "fetch-on-open ladder (remote template / tracking image / "
         "UNC leak ranked, targets redacted, never fetched), "
         "OOXML embedded-object ladder (altChunk RTF import on "
         "open / OLE Package / ActiveX / packaged-program magic, "
         "declared content-type lies), "
         "text encoding/lines, "
         "and a parse_ready verdict. Absence of flags is not proof "
         "of safety; the scan basis is named.",
         "inputSchema": {"type": "object", "required": ["document_path"],
          "properties": {"document_path": {"type": "string"}}}},
        {"name": "senses_listen", "description":
         "Hear audio, degrading honestly: stdlib audio facts "
         "always (peak/RMS, crest-aware gain suggestion, ASR "
         "verdict), Silero VAD when installed else stdlib energy "
         "VAD, Whisper transcript when installed, named pip hint "
         "per missing sense. Digital silence is gated before "
         "Whisper -- never a fabricated transcript.",
         "inputSchema": {"type": "object", "required": ["audio_path"],
          "properties": {"audio_path": {"type": "string"},
                         "language": {"type": "string"}}}},
        {"name": "senses_speak", "description":
         "Speak text offline with a local Piper voice to a WAV file, "
         "degrading honestly: voice facts, license verdict and a "
         "sayability audit always (Piper does no text normalization; "
         "prices/percents/abbreviations/URLs that may be misread are "
         "named with spans, never silently rewritten), named pip "
         "hint when Piper is missing, never a fabricated WAV. "
         "license_checked must be true: you read the voice MODEL_CARD.",
         "inputSchema": {"type": "object",
          "required": ["text", "voice_path", "out_wav", "license_checked"],
          "properties": {"text": {"type": "string"},
                         "voice_path": {"type": "string"},
                         "out_wav": {"type": "string"},
                         "license_checked": {"type": "boolean"},
                         "commercial": {"type": "boolean"}}}},
        {"name": "senses_voices", "description":
         "Discover local Piper voices under dirs: language, sample rate, "
         "and each voice's MODEL_CARD license verdict (commercial "
         "allowed / excluded / unknown). No models needed.",
         "inputSchema": {"type": "object", "required": ["dirs"],
          "properties": {"dirs": {"type": "array",
                                  "items": {"type": "string"}}}}},
        {"name": "senses_read_document", "description":
         "Read a local document (PDF/Word/PowerPoint/Excel/HTML/CSV/"
         "EPUB/...) as Markdown for the fusion brain, via MarkItDown, "
         "degrading honestly: container facts always, named pip "
         "hint when MarkItDown is missing, and parse_ready=false "
         "(encrypted, zip-bomb shape) refuses before the parser "
         "runs. Scanned-PDF census (font/image counts) plus "
         "near-empty extraction names the OCR route instead of "
         "returning silent empty markdown. Local files only: URLs "
         "refused, cloud/LLM "
         "conversion never enabled, audio/images refused, "
         "size-capped.",
         "inputSchema": {"type": "object", "required": ["document_path"],
          "properties": {"document_path": {"type": "string"},
                         "max_bytes": {"type": "integer"},
                         "journal_path": {"type": "string"},
                         "session": {"type": "string"}}}},
        {"name": "senses_vad", "description":
         "Voice-activity windows in a WAV file: Silero VAD (ONNX) when "
         "installed, otherwise an honest stdlib energy VAD fallback "
         "(event source says which ran). No transcript.",
         "inputSchema": {"type": "object", "required": ["audio_path"],
          "properties": {"audio_path": {"type": "string"},
                         "journal_path": {"type": "string"},
                         "session": {"type": "string"}}}},
        {"name": "senses_stream_listen", "description":
         "Streaming ears: replay a 16-bit WAV as a live PCM stream; "
         "utterances close as the speaker pauses (adaptive noise "
         "floor, pre-roll, hangover). transcribe=true runs Whisper "
         "per closed segment, each with a live trust guard "
         "(accept/verify/abstain at stakes; VAD corroboration + "
         "conflicts + ASR repetition-loop veto); missing Whisper "
         "returns the real segments plus an install hint, never a "
         "fake transcript. Digital-silence streams/segments are "
         "gated before the transcriber (pre-ASR gate parity).",
         "inputSchema": {"type": "object", "required": ["audio_path"],
          "properties": {"audio_path": {"type": "string"},
                         "chunk_ms": {"type": "integer"},
                         "transcribe": {"type": "boolean"},
                         "language": {"type": "string"},
                         "stakes": {"type": "string"},
                         "journal_path": {"type": "string"},
                         "session": {"type": "string"}}}},
        {"name": "senses_fuse", "description":
         "Fuse raw sense events (vision/ocr/speech/voice_activity/text) "
         "into a grounded timeline with corroboration claims: where "
         "independent senses agree (incl. numeric slot agreement: "
         "shared ambiguity verifies, claims no value; identifier slots: "
         "labelled ISBN/IBAN/barcode readings checksum-checked, "
         "agreement on an impossible identifier conflicts, "
         "tie-break eliminates never confirms), scored by "
         "discounted noisy-OR (same sense repeated never inflates), "
         "plus conflicts where "
         "they disagree and trust routing per claim (accept/verify/"
         "abstain, bar scaled by stakes: low/normal/high/critical). "
         "Declare expected_modalities (modality->weight) and an "
         "absent sense becomes ignorance mass capping scores at "
         "1-ignorance instead of survivors renormalising to full "
         "confidence; per_claim_vacuity attributes that ignorance "
         "per claim kind (a missing sense caps only claims it "
         "could have contradicted, vacuity vector + cap_lift_sense "
         "named). sense_credit adds exact Shapley credit per "
         "present modality (sums to the uncapped score), shares, "
         "dominant/riding-along senses, pairwise cooperation "
         "(redundancy priced, synergy never invented) and the "
         "unique-credit/shared-pool ledger (leave-one-sense-out "
         "proof vs overlap no single sense owns). No models "
         "needed.",
         "inputSchema": {"type": "object", "required": ["events"],
          "properties": {"events": {"type": "array", "items": {"type": "object"}},
                         "min_confidence": {"type": "number"},
                         "stakes": {"type": "string"},
                         "credibility": {"type": "object"},
                         "expected_modalities": {"type": "object"},
                         "per_claim_vacuity": {"type": "boolean"},
                         "sense_credit": {"type": "boolean"}}}},
        {"name": "senses_turn_check", "description":
         "Semantic turn-taking: given a partial transcript and how "
         "long the speaker has been silent (ms), decide commit vs "
         "wait. Finished transcript commits after 250 ms silence, "
         "dangling/filler/backchannel waits 1600 ms, uncertain "
         "800 ms; eagerness low/normal/high scales the ladder. "
         "English cues, stdlib, no model; non-Latin text returns "
         "uncertain instead of guessing.",
         "inputSchema": {"type": "object", "required": ["text"],
          "properties": {"text": {"type": "string"},
                         "silence_ms": {"type": "integer"},
                         "eagerness": {"type": "string"}}}},
        {"name": "senses_doctor", "description":
         "Audited adapter registry: audit verdict, license, install "
         "state and caution for every upstream sense.",
         "inputSchema": {"type": "object", "properties": {}}},
        {"name": "senses_credibility", "description":
         "Per-source credibility learned from the journal: replaying "
         "every session, corroboration credits a source, conflicts "
         "debit it, verified/refuted outcomes count as ground truth "
         "(refuted 2x). Discount-only Beta with shrinkage, decay "
         "(half_life_days) and a self-agreement guard: history can "
         "mute a repeat offender toward 0.4, never boost anyone. "
         "unique_proof=true pays agreement credit only for "
         "leave-one-sense-out unique proof (shared pool earns "
         "nothing) and debits conflicts by Shapley share. "
         "whitewash_guard=true fingerprints sources so a "
         "relabelled discounted source inherits half its "
         "penalty instead of a clean 1.0; "
         "inheritance_forgiveness=true (needs the guard) "
         "lets banked unique-proof credit forgive that "
         "penalty linearly, echo forgives nothing; "
         "partner_diversity=true (needs forgiveness) weights "
         "banked credit by corroborating-partner history so "
         "one accomplice cannot farm it (repeats x0.5, one "
         "partner caps at half); "
         "partner_standing=true (needs diversity) also "
         "prices each partner by its own independent prior "
         "journal history (fresh label 1/3, established "
         "approaches full), so rotating sockpuppets cannot "
         "farm the diversity rate; "
         "seeded_standing=true (needs standing) weights "
         "that history by substance (distinct-modality "
         "corroboration 1.0, contradicted 0.5, solo/untested "
         "0.25) so pre-seeding a sockpuppet with solo "
         "appearances costs 4x; "
         "witness_diversity=true (needs seeded) decays "
         "corroborated substance by witness repeat (first "
         "beside a witness full, repeats x0.5 floored at "
         "the solo rate, split across witnesses) so a "
         "sockpuppet pair corroborating each other cannot "
         "manufacture full substance; "
         "correlation_ceiling=true (needs witness) caps a "
         "partner's corroborated substance by its witnesses' "
         "effective count n/(1+(n-1)rho), rho from witness "
         "co-presence in the journal, so a bloc that always "
         "agrees together is one witness however many labels "
         "it splits into; "
         "dissent_proven_independence=true (needs ceiling) "
         "discounts each witness pair's rho by "
         "agree/(agree+dissent) from journaled conflicts "
         "between the witnesses, so a bloc that sometimes "
         "splits earns back effective witnesses while a bloc "
         "that never splits keeps the ceiling exactly; "
         "double_fault_clawback=true (needs dissent) "
         "escrows that relief against shared failure: "
         "each journaled double fault (both witnesses "
         "refuted by verified outcomes at the same "
         "timestamp) claws back one dissent credit, so "
         "theatrical splits that still fail together "
         "earn nothing; "
         "expected_coincidence_baseline=true (needs "
         "clawback) charges only double faults above "
         "the pair's base-rate expected coincidence "
         "over shared verified events, so flaky "
         "independence is not taxed for arithmetic. "
         "difficulty_stratified_baseline=true (needs "
         "baseline) sums expected coincidence per "
         "difficulty band (fraction of other exposed "
         "sources refuted, leave-pair-out), so hard-"
         "event base rates cannot forgive easy-event "
         "double faults. "
         "soft_band_membership=true (needs stratified) "
         "replaces the 1/3 difficulty cliff with fuzzy "
         "membership (easy 1 at d<=1/6 to 0 at d>=1/2), "
         "fractional band counts, entropy reported, so "
         "one bystander verdict reprices continuously. "
         "split_dilution_correction=true (needs soft) "
         "adds the co-membership covariance w(1-w) x "
         "pooled rate so soft expected cannot dip below "
         "both crisp endpoints, capped at stratified. "
         "kish_deflated_band_shrink=true (needs split) "
         "deflates each soft band's exposed by its "
         "co-membership mass for the thin-band fallback "
         "and shrink, floored at split expected. "
         "band_overlap_blend=true (needs kish) blends "
         "kish expected toward pooled by band overlap "
         "o=2xmean(min(w,1-w)), floored at split, "
         "capped at stratified. "
         "separation_weighted_overlap=true (needs "
         "overlap) replaces o with w=1-(1-o)xsep, sep "
         "the relative kish band-rate gap, so identical "
         "crisp bands blend to pooled and separated "
         "bands keep kish. "
         "evidence_weighted_separation=true (needs "
         "separation) shrinks sep by n_h/(n_h+2), n_h "
         "the harmonic mean of kish band n_eff, so thin "
         "bands cannot fake full separation on luck. "
         "rate_variance_priced_separation=true (needs "
         "evidence) scales n_h by rate mass m/(m+0.1) "
         "so sep=1 on near-zero rates collapses toward "
         "pooled. pooled_relative_mass_threshold=true "
         "(needs rate-variance) adapts that 0.1 to the "
         "pair's pooled rate, capped/floored, so low-"
         "fault journals are not priced weak forever. "
         "shrunk_pooled_threshold=true (needs pooled-"
         "relative) shrinks pooled toward the 0.1 prior "
         "by exposure (k=2 pseudo-exposures) so thin "
         "lucky-quiet journals earn relief gradually. "
         "known_exposure_shrink_weight=true (needs "
         "shrunk) weights that shrink by known-"
         "difficulty exposure only, so unknown-"
         "difficulty padding cannot buy relief. "
         "known_only_pooled_rate=true (needs "
         "known_exposure) prices that shrink from a "
         "pooled rate over known-difficulty events "
         "only, so unknown padding cannot dilute it. "
         "missingness_share_priced_prior=true (needs "
         "known_only) prices the unknown share at "
         "the 0.1 prior instead of excluding it "
         "free, so padding costs relief. "
         "unknown_pattern_fault_delta=true (needs "
         "missingness_share) prices the unknown "
         "pattern at max(0.1, its own observed "
         "joint-fault rate), so faulting with no "
         "bystanders costs more than the prior. "
         "one_sided_unknown_shadow=true (needs "
         "unknown_pattern) also prices solo faulting "
         "in the unknown band at half weight, so a "
         "sense faulting alone with a clean partner "
         "costs above the prior too. "
         "discordant_asymmetry_shadow=true (needs "
         "one_sided) scales that solo term by the "
         "exact discordant split |b-c|/(b+c), so "
         "alternating solo faults price as "
         "unknown-pattern, not one-sided. "
         "exact_sign_evidence_shadow=true (needs "
         "discordant_asymmetry) further scales that "
         "solo term by 1 minus the exact two-sided "
         "sign p over discordant pairs, so one "
         "discordant pair proves nothing. "
         "mid_p_sign_evidence_shadow=true (needs "
         "exact_sign_evidence) charges half the "
         "observed split mass (Lancaster mid-p, "
         "m>=3 floor), so small discordant counts "
         "are less conservative but one pair still "
         "proves nothing. "
         "prior_sensitivity_sign_shadow=true (needs "
         "mid_p_sign_evidence) prices that evidence "
         "by the min over symmetric Beta(a,a) priors "
         "a in {0.5, 1, 2} (robust Bayes prior class), "
         "so small-count evidence that only exists "
         "under a friendly prior is discounted and "
         "the prior gap is reported beside it. "
         "epsilon_contamination_sign_shadow=true "
         "(needs prior_sensitivity_sign_shadow) "
         "further prices by min(robust w, eps=0.1 "
         "Berger-Berliner contamination w, worst q a "
         "point mass at theta=1/2), so evidence that "
         "only survives a polite prior class is "
         "discounted and the contamination gap is "
         "reported beside it. "
         "contamination_breakdown_certificate=true "
         "(needs epsilon_contamination_sign_shadow) "
         "also reports eps*, the smallest prior "
         "contamination that would push the "
         "contamination w to 0.5 (breakdown point); "
         "pricing unchanged. "
         "maximum_bias_area_shadow=true (needs "
         "contamination_breakdown_certificate) prices "
         "by the mean of the maximum-bias curve w(eps) "
         "over eps in [0, 1/2] instead of the eps=0.1 "
         "slice, gap reported beside it. "
         "gross_error_sensitivity_certificate=true "
         "(needs maximum_bias_area_shadow) also reports "
         "gamma=-w'(0)=2*P_U*K, how fast the first drop "
         "of prior distrust eats the evidence; pricing "
         "unchanged. "
         "evidence_half_life_certificate=true (needs "
         "gross_error_sensitivity_certificate) also "
         "reports eps_half=p/(2q+p*r), the prior "
         "contamination at which the evidence halves; "
         "pricing unchanged. "
         "distrust_elasticity_certificate=true (needs "
         "evidence_half_life_certificate) also reports "
         "eta=-eps*w'(eps)/w(eps) at eps=0.1, relative "
         "fragility at the priced slice; pricing "
         "unchanged. "
         "unit_elastic_point_certificate=true (needs "
         "distrust_elasticity_certificate) also reports "
         "eps_1=p/(q+sqrt(q*gamma)), where eta turns "
         "elastic; pricing unchanged. "
         "elasticity_curvature_certificate=true (needs "
         "unit_elastic_point_certificate) also reports "
         "kappa=d ln eta/d ln eps at eps=0.1, how fast "
         "fragility accelerates; pricing unchanged. "
         "turning_point_curvature_certificate=true "
         "(needs elasticity_curvature_certificate) also "
         "reports kappa(eps_1), how violently evidence "
         "turns elastic once it turns; pricing "
         "unchanged. "
         "transition_width_certificate=true "
         "(needs turning_point_curvature_certificate) "
         "also reports W=ln(eps_eta2/eps_eta0.5), the "
         "finite sharp-vs-coarse window; pricing "
         "unchanged. "
         "transition_skew_certificate=true "
         "(needs transition_width_certificate) also "
         "reports S=ln(eps_eta2/eps_1)/"
         "ln(eps_1/eps_eta0.5), upper vs lower "
         "half-width; pricing unchanged. "
         "wide_window_skew_certificate=true "
         "(needs transition_skew_certificate) also "
         "reports S4=ln(eps_eta4/eps_1)/"
         "ln(eps_1/eps_eta0.25), skew over the wider "
         "window; pricing unchanged. "
         "transition_kurtosis_certificate=true "
         "(needs wide_window_skew_certificate) also "
         "reports K=[ln(eps_eta4/eps_eta2)+"
         "ln(eps_eta0.5/eps_eta0.25)]/W, Moors octile "
         "kurtosis; pricing unchanged. "
         "transition_l_kurtosis_certificate=true "
         "(needs transition_kurtosis_certificate) also "
         "reports tau4=lambda4/lambda2, Hosking "
         "L-kurtosis of the log-eps crossings; pricing "
         "unchanged. "
         "transition_l_skewness_certificate=true "
         "(needs transition_l_kurtosis_certificate) also "
         "reports tau3=lambda3/lambda2, Hosking "
         "L-skewness of the log-eps crossings; pricing "
         "unchanged. "
         "transition_trimmed_l_skewness_certificate=true "
         "(needs transition_l_skewness_certificate) also "
         "reports trimmed tau3 of the inner three "
         "crossings (eta .5/1/2), extremes zero-weighted; "
         "pricing unchanged. "
         "transition_l_ratio_diagram_gap_certificate=true "
         "(needs transition_trimmed_l_skewness_certificate) "
         "also reports G=tau4-(5*tau3^2-1)/4, signed gap "
         "below the Hosking-Wallis feasible-region floor; "
         "pricing unchanged. "
         "transition_asymmetric_trim_split_certificate=true "
         "(needs transition_l_ratio_diagram_gap_certificate) "
         "also reports D=tau3_TL(1,0)-tau3_TL(0,1), upper-four "
         "minus lower-four L-skew of the five crossings; "
         "pricing unchanged. "
         "transition_l_cv_certificate=true "
         "(needs transition_asymmetric_trim_split_certificate) "
         "also reports tau=lambda2/lambda1, Hosking L-CV "
         "of the five eps crossings; pricing unchanged. "
         "transition_tau5_certificate=true "
         "(needs transition_l_cv_certificate) "
         "also reports tau5=lambda5/lambda2, fifth "
         "L-moment ratio of the five log-eps crossings; "
         "pricing unchanged. "
         "transition_filliben_ppcc_certificate=true "
         "(needs transition_tau5_certificate) "
         "also reports r, Filliben PPCC of the five "
         "log-eps crossings vs normal medians; "
         "pricing unchanged. "
         "transition_shapiro_wilk_certificate=true "
         "(needs transition_filliben_ppcc_certificate) "
         "also reports W, Shapiro-Wilk statistic of "
         "the five log-eps crossings; pricing "
         "unchanged. "
         "transition_shapiro_francia_certificate=true "
         "(needs transition_shapiro_wilk_certificate) "
         "also reports W', Shapiro-Francia statistic "
         "of the five log-eps crossings; pricing "
         "unchanged. "
         "transition_anderson_darling_certificate=true "
         "(needs transition_shapiro_francia_certificate) "
         "also reports A^2, Anderson-Darling statistic "
         "of the five log-eps crossings; pricing "
         "unchanged. "
         "Pass discounts to senses_fuse credibility.",
         "inputSchema": {"type": "object",
          "properties": {"journal_path": {"type": "string"},
                         "half_life_days": {"type": "number"}}}},
        {"name": "senses_record_outcome", "description":
         "Record explicit verification of a source's claim in the "
         "journal (verified=true/false, optional weight/note) so "
         "credibility learning gets ground truth, not just agreement.",
         "inputSchema": {"type": "object",
          "required": ["source", "verified"],
          "properties": {"source": {"type": "string"},
                         "verified": {"type": "boolean"},
                         "weight": {"type": "number"},
                         "note": {"type": "string"},
                         "journal_path": {"type": "string"}}}},
        {"name": "senses_reconcile", "description":
         "Arithmetic reconciliation: an invoice checks itself. "
         "lines qty x unit_price, lines sum to subtotal, subtotal "
         "- discount + tax + shipping = total, tax vs stated rate, "
         "total - payments = amount due -- integer cents, ambiguity "
         "refused. A failing residual names a likely cause "
         "(missing/duplicated line, subtotal taken as total, "
         "discount not applied, tax-inclusive lines) and every "
         "touched field must verify; passing is printed redundancy, "
         "not independent corroboration.",
         "inputSchema": {"type": "object",
          "properties": {"lines": {"type": "array",
                                   "items": {"type": "object"}},
                         "subtotal": {"type": "string"},
                         "discount": {"type": "string"},
                         "tax": {"type": "string"},
                         "shipping": {"type": "string"},
                         "other_charges": {"type": "string"},
                         "total": {"type": "string"},
                         "payments": {"type": "string"},
                         "amount_due": {"type": "string"},
                         "tax_rate_percent": {"type": "number"}}}},
        {"name": "senses_readback", "description":
         "Read-back confirmation for a numeric claim/conflict from "
         "senses_fuse: encoding-switch protocol -- candidate "
         "readings spoken digit-by-digit (five zero, never fifty), "
         "human must produce the digits; yes/roger/a bare cardinal "
         "confirm nothing, a correction is the full digit sequence "
         "and refutes the replaced reading for credibility. Pass "
         "claim (+stakes) to plan, or plan+reply to judge. Exact "
         "pinned agreement at low/normal stakes is implicit.",
         "inputSchema": {"type": "object",
          "properties": {"claim": {"type": "object"},
                         "stakes": {"type": "string"},
                         "plan": {"type": "object"},
                         "reply": {"type": "string"},
                         "sources": {"type": "object"},
                         "journal_path": {"type": "string"}}}},
        {"name": "senses_identifier_readback", "description":
         "Identifier outcome loop for an identifier claim/conflict "
         "from senses_fuse: NATO encoding-switch read-back -- "
         "letters as NATO words (delta echo), digits as digit "
         "words, human produces the whole identifier; eliminated "
         "readings and repair suspects are never spoken in the "
         "prompt (offering an impossible value invites yes-bias). "
         "A produced value failing its own checksum is "
         "impossible_produced and journals nothing. Pass item "
         "(+stakes) to plan, or plan+reply to judge; "
         "sources+journal_path journals the verdict per source "
         "so credibility learns. Long identifiers (IBAN) are "
         "chunked in printed groups of four with 'next' boundary "
         "echo: a wrong-length or checksum-failing group is "
         "localised (reask_groups, contents never spoken) and "
         "plan+prior_produced+group_index+reply splices one "
         "re-produced group into the prior production, checksum-"
         "gated. An impossible production differing only at "
         "E-set letters (B C D E G P T V Z) localises to "
         "reask_positions; plan+prior_produced+positions+reply "
         "splices only those NATO re-productions into the prior "
         "production. Pass history (verdicts for this slot) for "
         "the read-back budget: one changed-strategy retry, "
         "then escalate channel (type/show/keypad), never loop "
         "the voice prompt. plan+history returns the warm-"
         "handoff escalation packet (attempts, localisation, "
         "no-input vs no-match diagnosis, do_not_reask; "
         "eliminated/suspect contents never travel, counts "
         "only; trigger caller_requested/risk escalates "
         "immediately; pass outcomes to let journaled "
         "resolutions outrank the failure-kind channel guess). "
         "packet+outcome_channel+resolved judges the handoff "
         "(acknowledged flag, repeat_asked fields with reasons; "
         "only avoidable re-asks count against it, "
         "unacknowledged credits nobody) and journals it with "
         "journal_path; outcomes+slot ranks channels learned "
         "from real resolutions (>=2 acknowledged wins needed). "
         "packet+elapsed_seconds+tried_channels checks "
         "re-escalation: wait inside the ack window, ack stops "
         "the chain even late, past the window ownership moves "
         "to the next untried channel then human then a defined "
         "terminal state (never re-send to an owner who ignored "
         "it, never back to voice). outcomes+starting_budget "
         "learns the voice budget a slot starts with: exhausted "
         "twice + >=2 acknowledged wins on one channel starts "
         "there (budget 0), exhausted twice without channel "
         "evidence keeps one voice try. Learned evidence decays "
         "with a 30-day half-life (pass now=<epoch> with dated "
         "outcomes; stale wins stop rewiring routing, undated "
         "outcomes are counted). outcomes+field_ranking ranks "
         "packet fields re-asked avoidably; at most one field "
         "(>=2 re-asks, >=1.0 decayed weight at a 60-day "
         "half-life -- layout bugs age slower than channel "
         "quality) is promoted into the next packet whisper as "
         "check-first, menu-risk contents never spoken; a field "
         "re-asked by one receiver while another took >=2 "
         "handoffs clean is that receiver's UI, not layout; "
         "currently_promoted holds through the [0.5, 1.0) "
         "hysteresis deadband; fresh promotion is debounced "
         "across distinct UTC days (one bad shift is one "
         "incident); a receiver_specific field promotes only "
         "for target_receiver=the culprit; clean "
         "counter-evidence decays at the field half-life. "
         "Agreement at low/normal stakes is implicit.",
         "inputSchema": {"type": "object",
          "properties": {"item": {"type": "object"},
                         "stakes": {"type": "string"},
                         "plan": {"type": "object"},
                         "reply": {"type": "string"},
                         "sources": {"type": "object"},
                         "journal_path": {"type": "string"},
                         "prior_produced": {"type": "string"},
                         "group_index": {"type": "integer"},
                         "positions": {"type": "array"},
                         "history": {"type": "array"},
                         "channels": {"type": "array"},
                         "trigger": {"type": "string"},
                         "packet": {"type": "object"},
                         "outcome_channel": {"type": "string"},
                         "resolved": {"type": "boolean"},
                         "acknowledged": {"type": "boolean"},
                         "repeat_asked": {"type": "array"},
                         "outcomes": {"type": "array"},
                         "slot": {"type": "string"},
                         "scheme": {"type": "string"},
                         "elapsed_seconds": {"type": "number"},
                         "tried_channels": {"type": "array"},
                         "ack_timeout_seconds": {"type": "number"},
                         "starting_budget": {"type": "boolean"},
                         "field_ranking": {"type": "boolean"},
                         "now": {"type": "number"},
                         "ts": {"type": "number"},
                         "currently_promoted": {"type": "string"},
                         "target_receiver": {"type": "string"},
                         "field_half_life_days": {"type": "number"},
                         "half_life_days": {"type": "number"}}}},
        {"name": "senses_identifier_check", "description":
         "Check-digit validation for an identifier a sense read "
         "(scheme luhn/gs1/isbn10/isbn13/iban/verhoeff/damm): a "
         "failing reading "
         "cannot be the issued identifier, a passing one is only "
         "well-formed (false pass ~1/10, IBAN ~1/97), never real "
         "or corroboration. Pass candidates instead of value for "
         "a checksum tie-break that eliminates failing readings "
         "but confirms nothing -- read-back still decides. "
         "repair=true instead names repair suspects for a failing "
         "reading (single '?' erasure fill = reconstructed not "
         "read, check-position erasure refused; adjacent-"
         "transposition and OCR glyph-confusion suspects; "
         "unrestricted_substitutions shows when the checksum "
         "cannot localise the error) -- never auto-applied.",
         "inputSchema": {"type": "object", "required": ["scheme"],
          "properties": {"value": {"type": "string"},
                         "candidates": {"type": "array",
                                        "items": {"type": "string"}},
                         "repair": {"type": "boolean"},
                         "scheme": {"type": "string"}}}},
        {"name": "senses_replay", "description":
         "Replay a journaled session through the fusion brain.",
         "inputSchema": {"type": "object", "required": ["session"],
          "properties": {"session": {"type": "string"},
                         "journal_path": {"type": "string"}}}},
    ]

def _doctor():
    return {"adapters": [
        {"name": a.name, "sense": a.sense, "repo": a.repo,
         "license": a.license, "audit": a.audit, "install": a.install,
         "caution": a.caution,
         "installed": importlib.util.find_spec(_MODULES[a.name]) is not None}
        for a in ADAPTERS]}

def dispatch(name, args=None, senses=None):
    """Run one tool. Returns a JSON-able dict; errors are data, not fakes."""
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return {"error": "bad_request",
                "hint": f"{name} args must be a JSON object, "
                        f"got {type(args).__name__}"}
    # Missing required args are named up front (from the published
    # schema) instead of surfacing as a bare KeyError hint like
    # "'text'". license_checked is exempt: the speak gate owns it
    # and answers license_not_checked, which says more.
    for schema in tool_schemas():
        if schema["name"] == name:
            missing = [k for k in
                       schema["inputSchema"].get("required", [])
                       if k not in args and k != "license_checked"]
            if missing:
                return {"error": "bad_request",
                        "hint": f"{name} missing required argument(s): "
                                + ", ".join(missing)}
            break
    try:
        if name == "senses_turn_check":
            from .turntaking import assess_turn
            try:
                return assess_turn(args["text"],
                                   int(args.get("silence_ms", 0)),
                                   args.get("eagerness", "normal"))
            except ValueError as e:
                return {"error": "bad_eagerness", "hint": str(e)}
        if name == "senses_reconcile":
            from .reconcile import reconcile_invoice
            try:
                return reconcile_invoice(**args)
            except (ValueError, TypeError) as e:
                return {"error": "bad_invoice", "hint": str(e)}
        if name == "senses_identifier_check":
            from .checkdigit import (checksum_tiebreak,
                                     identifier_check,
                                     identifier_repair)
            try:
                if args.get("repair"):
                    return identifier_repair(args["value"],
                                             args["scheme"])
                if "candidates" in args:
                    return checksum_tiebreak(args["candidates"],
                                             args["scheme"])
                return identifier_check(args["value"], args["scheme"])
            except (ValueError, TypeError, KeyError) as e:
                return {"error": "bad_identifier", "hint": str(e)}
        if name == "senses_readback":
            from .readback import (apply_readback,
                                   parse_readback_reply, plan_readback)
            try:
                if "reply" in args and "sources" in args:
                    if not args.get("journal_path"):
                        return {"error": "bad_readback", "hint":
                                "sources given but no journal_path: "
                                "outcomes would be recorded nowhere"}
                    from .journal import EventJournal
                    journal = EventJournal(args["journal_path"])
                    try:
                        return apply_readback(
                            journal, args["plan"], args["reply"],
                            args["sources"])
                    finally:
                        journal.close()
                if "reply" in args:
                    return parse_readback_reply(args["plan"],
                                                args["reply"])
                return plan_readback(args["claim"],
                                     args.get("stakes", "normal"))
            except (ValueError, TypeError, KeyError) as e:
                return {"error": "bad_readback", "hint": str(e)}
        if name == "senses_identifier_readback":
            from .readback import (apply_identifier_readback,
                                   escalation_outcome,
                                   escalation_packet,
                                   learned_channel_order,
                                   repeat_ask_field_ranking,
                                   learned_starting_budget,
                                   learned_ack_window,
                                   escalation_wait_plan,
                                   reescalation_check,
                                   parse_identifier_reply,
                                   plan_identifier_readback,
                                   readback_next_action,
                                   splice_identifier_group,
                                   splice_identifier_positions)
            try:
                if "reply" in args and "sources" in args:
                    if not args.get("journal_path"):
                        return {"error": "bad_readback", "hint":
                                "sources given but no journal_path: "
                                "outcomes would be recorded nowhere"}
                    from .journal import EventJournal
                    journal = EventJournal(args["journal_path"])
                    try:
                        return apply_identifier_readback(
                            journal, args["plan"], args["reply"],
                            args["sources"])
                    finally:
                        journal.close()
                if "packet" in args and \
                        "elapsed_seconds" in args:
                    return reescalation_check(
                        args["packet"], args["elapsed_seconds"],
                        args.get("acknowledged", False),
                        args.get("tried_channels", ()),
                        args.get("ack_timeout_seconds"),
                        outcomes=args.get("outcomes"),
                        total_elapsed_seconds=args.get(
                            "total_elapsed_seconds"),
                        total_wait_seconds=args.get(
                            "total_wait_seconds"))
                if "packet" in args and "outcome_channel" in args:
                    outcome = escalation_outcome(
                        args["packet"], args["outcome_channel"],
                        args["resolved"],
                        args.get("acknowledged", True),
                        args.get("repeat_asked", ()),
                        ts=args.get("ts"),
                        ack_latency_seconds=args.get(
                            "ack_latency_seconds"),
                        hop=args.get("hop", 1))
                    if args.get("journal_path"):
                        from .journal import EventJournal
                        journal = EventJournal(
                            args["journal_path"])
                        try:
                            journal.record_escalation(outcome)
                        finally:
                            journal.close()
                        outcome["journaled"] = True
                    return outcome
                if "packet" in args and args.get("wait_plan"):
                    return escalation_wait_plan(
                        args["packet"],
                        outcomes=args.get("outcomes"),
                        total_wait_seconds=args.get(
                            "total_wait_seconds"))
                if "outcomes" in args and \
                        args.get("ack_window"):
                    return learned_ack_window(
                        args["outcomes"],
                        channel=args.get("channel"),
                        slot=args.get("slot"),
                        scheme=args.get("scheme"),
                        stakes=args.get("stakes", "normal"),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "half_life_days", 30.0))
                if "outcomes" in args and \
                        args.get("field_ranking"):
                    return repeat_ask_field_ranking(
                        args["outcomes"],
                        slot=args.get("slot"),
                        scheme=args.get("scheme"),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "field_half_life_days",
                            args.get("half_life_days", 60.0)),
                        currently_promoted=args.get(
                            "currently_promoted"),
                        target_receiver=args.get(
                            "target_receiver"))
                if "outcomes" in args and \
                        args.get("starting_budget"):
                    return learned_starting_budget(
                        args["outcomes"],
                        slot=args.get("slot"),
                        scheme=args.get("scheme"),
                        channels=args.get(
                            "channels",
                            ("type", "show", "keypad")),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "half_life_days", 30.0))
                if "outcomes" in args and "plan" not in args:
                    return learned_channel_order(
                        args["outcomes"],
                        slot=args.get("slot"),
                        scheme=args.get("scheme"),
                        channels=args.get(
                            "channels",
                            ("type", "show", "keypad")),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "half_life_days", 30.0))
                if "history" in args and "plan" in args:
                    return escalation_packet(
                        args["plan"], args["history"],
                        args.get("channels",
                                 ("type", "show", "keypad")),
                        trigger=args.get(
                            "trigger", "budget_exhausted"),
                        outcomes=args.get("outcomes"),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "half_life_days", 30.0),
                        field_half_life_days=args.get(
                            "field_half_life_days", 60.0),
                        currently_promoted=args.get(
                            "currently_promoted"),
                        target_receiver=args.get(
                            "target_receiver"))
                if "history" in args:
                    return readback_next_action(
                        args["history"],
                        args.get("channels",
                                 ("type", "show", "keypad")),
                        outcomes=args.get("outcomes"),
                        slot=args.get("slot"),
                        scheme=args.get("scheme"),
                        now=args.get("now"),
                        half_life_days=args.get(
                            "half_life_days", 30.0))
                if "positions" in args:
                    return splice_identifier_positions(
                        args["plan"], args["prior_produced"],
                        args["positions"], args["reply"])
                if "group_index" in args:
                    return splice_identifier_group(
                        args["plan"], args["prior_produced"],
                        args["group_index"], args["reply"])
                if "reply" in args:
                    return parse_identifier_reply(args["plan"],
                                                  args["reply"])
                return plan_identifier_readback(
                    args["item"], args.get("stakes", "normal"))
            except (ValueError, TypeError, KeyError) as e:
                return {"error": "bad_readback", "hint": str(e)}
        if name == "senses_doctor":
            return _doctor()
        if name == "senses_vad":
            from .pipeline import Senses
            journal = None
            if args.get("journal_path"):
                from .journal import EventJournal
                journal = EventJournal(args["journal_path"])
            try:
                return (senses or Senses(journal=journal)).vad_segments(
                    args["audio_path"], session=args.get("session"))
            except FileNotFoundError:
                return {"error": "audio_not_found",
                        "hint": f"no such audio file: {args['audio_path']}"}
            except (ValueError, EOFError) as e:
                # not a WAV / wrong PCM width (adapter raises ValueError)
                return {"error": "audio_unreadable", "hint": str(e)}
            finally:
                if journal is not None:
                    journal.close()
        if name == "senses_stream_listen":
            from .pipeline import Senses
            journal = None
            if args.get("journal_path"):
                from .journal import EventJournal
                journal = EventJournal(args["journal_path"])
            try:
                return (senses or Senses(journal=journal)).listen_stream_file(
                    args["audio_path"],
                    chunk_ms=int(args.get("chunk_ms", 100)),
                    transcribe=args.get("transcribe") is True,
                    language=args.get("language"),
                    session=args.get("session"),
                    stakes=args.get("stakes", "normal"))
            except FileNotFoundError:
                return {"error": "audio_not_found",
                        "hint": f"no such audio file: {args['audio_path']}"}
            except ValueError as e:
                if "stakes" in str(e):
                    return {"error": "bad_stakes", "hint": str(e)}
                return {"error": "audio_unreadable", "hint": str(e)}
            except EOFError as e:
                return {"error": "audio_unreadable", "hint": str(e)}
            finally:
                if journal is not None:
                    journal.close()
        if name == "senses_read_document":
            from .adapters.documents import DocumentRefused
            from .pipeline import Senses
            journal = None
            if args.get("journal_path"):
                from .journal import EventJournal
                journal = EventJournal(args["journal_path"])
            try:
                reader = senses or Senses(journal=journal)
                if journal is not None and senses is not None:
                    reader.journal = journal
                return reader.read_document(
                    args["document_path"], session=args.get("session"),
                    max_bytes=int(args.get("max_bytes",
                                           25 * 1024 * 1024)))
            except DocumentRefused as e:
                return {"error": "document_refused", "hint": str(e)}
            except FileNotFoundError as e:
                return {"error": "document_not_found", "hint": str(e)}
            finally:
                if journal is not None:
                    journal.close()
        if name == "senses_fuse":
            if not isinstance(args["events"], list) or not all(
                    isinstance(d, dict) for d in args["events"]):
                return {"error": "bad_request",
                        "hint": "senses_fuse events must be a list of "
                                "event objects"}
            events = [SenseEvent.from_dict(d) for d in args["events"]]
            try:
                return fuse(events, float(args.get("min_confidence", 0.25)),
                            args.get("stakes", "normal"),
                            credibility=args.get("credibility"),
                            expected_modalities=args.get(
                                "expected_modalities"),
                            per_claim_vacuity=args.get(
                                "per_claim_vacuity", False),
                            sense_credit=args.get(
                                "sense_credit", False))
            except ValueError as e:
                kind = ("bad_credibility" if "credibility" in str(e)
                        else "bad_expected_modalities"
                        if "expected" in str(e)
                        or "per_claim_vacuity" in str(e)
                        or "sense_credit" in str(e)
                        else "bad_stakes")
                return {"error": kind, "hint": str(e)}
        if name == "senses_look":
            from .pipeline import Senses
            try:
                return (senses or Senses()).look(args["image_path"])
            except FileNotFoundError as e:
                return {"error": "image_not_found", "hint": str(e)}
        if name == "senses_image_facts":
            from .imaging import image_facts
            try:
                return image_facts(args["image_path"])
            except FileNotFoundError as e:
                return {"error": "image_not_found", "hint": str(e)}
        if name == "senses_strip_image":
            from .imaging import strip_image_metadata
            try:
                return strip_image_metadata(
                    args["image_path"], args["output_path"],
                    keep_provenance=args.get("keep_provenance", True),
                    keep_orientation=args.get("keep_orientation", True),
                    keep_icc=args.get("keep_icc", True))
            except FileNotFoundError as e:
                return {"error": "image_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_audio_facts":
            from .audio import audio_facts
            try:
                return audio_facts(args["audio_path"])
            except FileNotFoundError as e:
                return {"error": "audio_not_found", "hint": str(e)}
        if name == "senses_strip_audio":
            from .audio import strip_audio_metadata
            try:
                return strip_audio_metadata(
                    args["audio_path"], args["output_path"],
                    keep_provenance=args.get("keep_provenance", True))
            except FileNotFoundError as e:
                return {"error": "audio_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_video_facts":
            from .video import video_facts
            try:
                return video_facts(args["video_path"])
            except FileNotFoundError as e:
                return {"error": "video_not_found", "hint": str(e)}
        if name == "senses_strip_video":
            from .video import strip_video_metadata
            try:
                return strip_video_metadata(
                    args["video_path"], args["output_path"],
                    keep_provenance=args.get("keep_provenance", True))
            except FileNotFoundError as e:
                return {"error": "video_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_archive_facts":
            from .archive import archive_facts
            try:
                return archive_facts(args["archive_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
        if name == "senses_strip_archive":
            from .archive import strip_archive_metadata
            try:
                return strip_archive_metadata(
                    args["archive_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_tar_facts":
            from .tarball import tar_facts
            try:
                return tar_facts(args["archive_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
        if name == "senses_strip_tar":
            from .tarball import strip_tar_metadata
            try:
                return strip_tar_metadata(
                    args["archive_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_sqlite_facts":
            from .sqlitedb import sqlite_facts
            try:
                return sqlite_facts(args["db_path"])
            except FileNotFoundError as e:
                return {"error": "db_not_found", "hint": str(e)}
        if name == "senses_strip_sqlite":
            from .sqlitedb import strip_sqlite_metadata
            try:
                return strip_sqlite_metadata(
                    args["db_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "db_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_font_facts":
            from .font import font_facts
            try:
                return font_facts(args["font_path"])
            except FileNotFoundError as e:
                return {"error": "font_not_found", "hint": str(e)}
        if name == "senses_strip_font":
            from .font import strip_font_metadata
            try:
                return strip_font_metadata(
                    args["font_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "font_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_sevenzip_facts":
            from .sevenzip import sevenzip_facts
            try:
                return sevenzip_facts(args["archive_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
        if name == "senses_strip_sevenzip":
            from .sevenzip import strip_sevenzip_metadata
            try:
                return strip_sevenzip_metadata(
                    args["archive_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_rar_facts":
            from .rar import rar_facts
            try:
                return rar_facts(args["archive_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
        if name == "senses_strip_rar":
            from .rar import strip_rar_metadata
            try:
                return strip_rar_metadata(
                    args["archive_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "archive_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_iso_facts":
            from .iso9660 import iso_facts
            try:
                return iso_facts(args["image_path"])
            except FileNotFoundError as e:
                return {"error": "image_not_found", "hint": str(e)}
        if name == "senses_strip_iso":
            from .iso9660 import strip_iso_metadata
            try:
                return strip_iso_metadata(
                    args["image_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "image_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_elf_facts":
            from .elf import elf_facts
            try:
                return elf_facts(args["binary_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
        if name == "senses_strip_elf":
            from .elf import strip_elf_metadata
            try:
                return strip_elf_metadata(
                    args["binary_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_pe_facts":
            from .pe import pe_facts
            try:
                return pe_facts(args["binary_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
        if name == "senses_strip_pe":
            from .pe import strip_pe_metadata
            try:
                return strip_pe_metadata(
                    args["binary_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_macho_facts":
            from .macho import macho_facts
            try:
                return macho_facts(args["binary_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
        if name == "senses_strip_macho":
            from .macho import strip_macho_metadata
            try:
                return strip_macho_metadata(
                    args["binary_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "binary_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_deb_facts":
            from .deb import deb_facts
            try:
                return deb_facts(args["package_path"])
            except FileNotFoundError as e:
                return {"error": "package_not_found", "hint": str(e)}
        if name == "senses_strip_deb":
            from .deb import strip_deb_metadata
            try:
                return strip_deb_metadata(
                    args["package_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "package_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_rpm_facts":
            from .rpm import rpm_facts
            try:
                return rpm_facts(args["package_path"])
            except FileNotFoundError as e:
                return {"error": "package_not_found", "hint": str(e)}
        if name == "senses_strip_rpm":
            from .rpm import strip_rpm_metadata
            try:
                return strip_rpm_metadata(
                    args["package_path"], args["output_path"])
            except FileNotFoundError as e:
                return {"error": "package_not_found", "hint": str(e)}
            except ValueError as e:
                return {"error": "cannot_strip", "hint": str(e)}
        if name == "senses_share_check":
            from .sharecheck import share_check, share_check_tree
            try:
                if args.get("recursive"):
                    return share_check_tree(
                        args["file_path"],
                        max_files=int(args.get("max_files", 1000)))
                return share_check(args["file_path"])
            except FileNotFoundError as e:
                return {"error": "file_not_found", "hint": str(e)}
            except (NotADirectoryError, ValueError) as e:
                return {"error": "cannot_share_check_tree",
                        "hint": str(e)}
        if name == "senses_context_carry":
            from .streaming import context_carry_plan
            try:
                return {"plan": context_carry_plan(
                    args["history"],
                    max_gap_s=float(args.get("max_gap_s", 1.5)),
                    max_prompt_chars=int(
                        args.get("max_prompt_chars", 200)),
                    speaker_return_max_gap_s=float(args.get(
                        "speaker_return_max_gap_s", 30.0)),
                    mask_prompt_digits=bool(args.get(
                        "mask_prompt_digits", True)),
                    overlap_tolerance=float(args.get(
                        "overlap_tolerance", 0.1)),
                    reanchor_window_s=float(args.get(
                        "reanchor_window_s", 0.8)),
                    reanchor_max_duration_s=float(args.get(
                        "reanchor_max_duration_s", 1.0)),
                    reanchor_prompt_ratio=float(args.get(
                        "reanchor_prompt_ratio", 0.5)),
                    boundary_fragility_s=float(args.get(
                        "boundary_fragility_s", 0.1)),
                    boundary_solid_s=float(args.get(
                        "boundary_solid_s", 0.5)),
                    soft_bank_decay=bool(args.get(
                        "soft_bank_decay", True)),
                    soft_admission_margin=float(args.get(
                        "soft_admission_margin", 0.0)),
                    soft_flap_penalty=float(args.get(
                        "soft_flap_penalty", 0.0)),
                    soft_tenure_hangover_s=float(args.get(
                        "soft_tenure_hangover_s", 0.0)),
                    soft_reuse_split=bool(args.get(
                        "soft_reuse_split", False)),
                    soft_challenger_probation=bool(
                        args.get(
                            "soft_challenger_probation",
                            False)),
                    soft_probe_credit=bool(args.get(
                        "soft_probe_credit", False)),
                    soft_ticket_decay=bool(args.get(
                        "soft_ticket_decay", False)),
                    soft_flap_one_cut=bool(args.get(
                        "soft_flap_one_cut", False)),
                    soft_single_clock_waiver=bool(
                        args.get(
                            "soft_single_clock_waiver",
                            False)),
                    soft_flap_two_arming=bool(args.get(
                        "soft_flap_two_arming", False)),
                    soft_flap_keep_priced=bool(args.get(
                        "soft_flap_keep_priced",
                        False)),
                    soft_flap_two_half_life=bool(args.get(
                        "soft_flap_two_half_life",
                        False)),
                    soft_flap_cause_tagged=bool(args.get(
                        "soft_flap_cause_tagged",
                        False)),
                    soft_probe_workload=bool(args.get(
                        "soft_probe_workload",
                        False)),
                    soft_probe_cumulative=bool(args.get(
                        "soft_probe_cumulative",
                        False)),
                    soft_probe_allowance=float(args.get(
                        "soft_probe_allowance",
                        0.0)),
                    soft_probe_drain=bool(args.get(
                        "soft_probe_drain", False)),
                    soft_probe_escrow=bool(args.get(
                        "soft_probe_escrow", False)),
                    soft_probe_escrow_content_gate=bool(
                        args.get(
                            "soft_probe_escrow_content_gate",
                            False)),
                    soft_probe_correction_charge=bool(
                        args.get(
                            "soft_probe_correction_charge",
                            False)),
                    soft_probe_repair_grading=bool(
                        args.get(
                            "soft_probe_repair_grading",
                            False)),
                    soft_probe_repair_escalation=bool(
                        args.get(
                            "soft_probe_repair_escalation",
                            False)),
                    soft_probe_repair_trajectory=bool(
                        args.get(
                            "soft_probe_repair_trajectory",
                            False)),
                    soft_probe_repair_offer=bool(
                        args.get(
                            "soft_probe_repair_offer",
                            False)),
                    soft_probe_repair_offer_overlap=bool(
                        args.get(
                            "soft_probe_repair_offer_overlap",
                            False)),
                    soft_probe_repair_offer_overlap_rarity=bool(
                        args.get(
                            "soft_probe_repair_offer_overlap_rarity",
                            False)),
                    soft_probe_repair_offer_overlap_priming=bool(
                        args.get(
                            "soft_probe_repair_offer_overlap_priming",
                            False)),
                    soft_probe_repair_offer_overlap_prime_recency=bool(
                        args.get(
                            "soft_probe_repair_offer_overlap_prime_recency",
                            False)),
                    soft_probe_repair_offer_overlap_prime_interference=bool(
                        args.get(
                            "soft_probe_repair_offer_overlap_prime_interference",
                            False)))}
            except (ValueError, KeyError, TypeError) as e:
                return {"error": "bad_history", "hint": str(e)}
        if name == "senses_document_facts":
            from .docfacts import document_facts
            try:
                return document_facts(args["document_path"])
            except FileNotFoundError as e:
                return {"error": "document_not_found", "hint": str(e)}
        if name == "senses_listen":
            from .pipeline import Senses
            try:
                return (senses or Senses()).listen(
                    args["audio_path"], args.get("language"))
            except FileNotFoundError as e:
                return {"error": "audio_not_found", "hint": str(e)}
        if name == "senses_speak":
            if args.get("license_checked") is not True:
                return {"error": "license_not_checked",
                        "hint": "read the Piper voice MODEL_CARD first "
                                "(per-voice licenses vary; some exclude "
                                "commercial synthesis), then pass "
                                "license_checked=true"}
            from .pipeline import Senses
            from .voices import LicenseError
            try:
                out = (senses or Senses()).speak(
                    args["text"], args["voice_path"], args["out_wav"],
                    commercial=args.get("commercial") is True)
            except LicenseError as e:
                return {"error": "license_refused", "hint": str(e)}
            except FileNotFoundError as e:
                return {"error": "voice_not_found", "hint": str(e)}
            return {**out, "engine": "piper (offline, local)"
                    if out.get("wav_created") else
                    "none (piper missing, no WAV fabricated)"}
        if name == "senses_voices":
            from .voices import discover_voices
            return {"voices": [v.to_dict()
                               for v in discover_voices(args["dirs"])]}
        if name in ("senses_credibility", "senses_record_outcome"):
            from .journal import EventJournal
            j = EventJournal(args.get("journal_path",
                                      "siraj-senses-journal.db"))
            try:
                if name == "senses_credibility":
                    half = args.get("half_life_days", 30.0)
                    unique = args.get("unique_proof", False)
                    if not isinstance(unique, bool):
                        return {"error": "bad_request",
                                "hint": "unique_proof must be "
                                        "true or false"}
                    whitewash = args.get("whitewash_guard", False)
                    if not isinstance(whitewash, bool):
                        return {"error": "bad_request",
                                "hint": "whitewash_guard must be "
                                        "true or false"}
                    forgive = args.get(
                        "inheritance_forgiveness", False)
                    if not isinstance(forgive, bool):
                        return {"error": "bad_request",
                                "hint": "inheritance_forgiveness "
                                        "must be true or false"}
                    diverse = args.get("partner_diversity", False)
                    if not isinstance(diverse, bool):
                        return {"error": "bad_request",
                                "hint": "partner_diversity must be "
                                        "true or false"}
                    standing = args.get("partner_standing", False)
                    if not isinstance(standing, bool):
                        return {"error": "bad_request",
                                "hint": "partner_standing must be "
                                        "true or false"}
                    seeded = args.get("seeded_standing", False)
                    if not isinstance(seeded, bool):
                        return {"error": "bad_request",
                                "hint": "seeded_standing must be "
                                        "true or false"}
                    witness = args.get("witness_diversity", False)
                    if not isinstance(witness, bool):
                        return {"error": "bad_request",
                                "hint": "witness_diversity must "
                                        "be true or false"}
                    ceiling = args.get(
                        "correlation_ceiling", False)
                    if not isinstance(ceiling, bool):
                        return {"error": "bad_request",
                                "hint": "correlation_ceiling must "
                                        "be true or false"}
                    dissent = args.get(
                        "dissent_proven_independence", False)
                    if not isinstance(dissent, bool):
                        return {"error": "bad_request",
                                "hint": "dissent_proven_"
                                        "independence must be "
                                        "true or false"}
                    clawback = args.get(
                        "double_fault_clawback", False)
                    if not isinstance(clawback, bool):
                        return {"error": "bad_request",
                                "hint": "double_fault_"
                                        "clawback must be "
                                        "true or false"}
                    baseline = args.get(
                        "expected_coincidence_baseline",
                        False)
                    if not isinstance(baseline, bool):
                        return {"error": "bad_request",
                                "hint": "expected_"
                                        "coincidence_baseline "
                                        "must be true or false"}
                    stratified = args.get(
                        "difficulty_stratified_baseline",
                        False)
                    if not isinstance(stratified, bool):
                        return {"error": "bad_request",
                                "hint": "difficulty_"
                                        "stratified_baseline "
                                        "must be true or false"}
                    soft = args.get(
                        "soft_band_membership", False)
                    if not isinstance(soft, bool):
                        return {"error": "bad_request",
                                "hint": "soft_band_membership "
                                        "must be true or false"}
                    split = args.get(
                        "split_dilution_correction", False)
                    if not isinstance(split, bool):
                        return {"error": "bad_request",
                                "hint": "split_dilution_"
                                        "correction must be "
                                        "true or false"}
                    kish = args.get(
                        "kish_deflated_band_shrink", False)
                    if not isinstance(kish, bool):
                        return {"error": "bad_request",
                                "hint": "kish_deflated_"
                                        "band_shrink must be "
                                        "true or false"}
                    overlap = args.get(
                        "band_overlap_blend", False)
                    if not isinstance(overlap, bool):
                        return {"error": "bad_request",
                                "hint": "band_overlap_blend "
                                        "must be true or false"}
                    separation = args.get(
                        "separation_weighted_overlap", False)
                    if not isinstance(separation, bool):
                        return {"error": "bad_request",
                                "hint": "separation_weighted_"
                                        "overlap must be true "
                                        "or false"}
                    evidence = args.get(
                        "evidence_weighted_separation", False)
                    if not isinstance(evidence, bool):
                        return {"error": "bad_request",
                                "hint": "evidence_weighted_"
                                        "separation must be true "
                                        "or false"}
                    rate_var = args.get(
                        "rate_variance_priced_"
                        "separation", False)
                    if not isinstance(rate_var, bool):
                        return {"error": "bad_request",
                                "hint": "rate_variance_priced_"
                                        "separation must be true "
                                        "or false"}
                    pooled_rel = args.get(
                        "pooled_relative_mass_"
                        "threshold", False)
                    if not isinstance(pooled_rel, bool):
                        return {"error": "bad_request",
                                "hint": "pooled_relative_mass_"
                                        "threshold must be true "
                                        "or false"}
                    shrunk = args.get(
                        "shrunk_pooled_threshold", False)
                    if not isinstance(shrunk, bool):
                        return {"error": "bad_request",
                                "hint": "shrunk_pooled_"
                                        "threshold must be "
                                        "true or false"}
                    known_exp = args.get(
                        "known_exposure_shrink_weight",
                        False)
                    if not isinstance(known_exp, bool):
                        return {"error": "bad_request",
                                "hint": "known_exposure_"
                                        "shrink_weight must "
                                        "be true or false"}
                    known_only = args.get(
                        "known_only_pooled_rate", False)
                    if not isinstance(known_only, bool):
                        return {"error": "bad_request",
                                "hint": "known_only_"
                                        "pooled_rate must "
                                        "be true or false"}
                    miss_share = args.get(
                        "missingness_share_priced_"
                        "prior", False)
                    if not isinstance(miss_share, bool):
                        return {"error": "bad_request",
                                "hint": "missingness_share_"
                                        "priced_prior must "
                                        "be true or false"}
                    unk_delta = args.get(
                        "unknown_pattern_fault_"
                        "delta", False)
                    if not isinstance(unk_delta, bool):
                        return {"error": "bad_request",
                                "hint": "unknown_pattern_"
                                        "fault_delta must "
                                        "be true or false"}
                    solo_shadow = args.get(
                        "one_sided_unknown_"
                        "shadow", False)
                    if not isinstance(solo_shadow, bool):
                        return {"error": "bad_request",
                                "hint": "one_sided_"
                                        "unknown_shadow "
                                        "must be true or "
                                        "false"}
                    asym = args.get(
                        "discordant_asymmetry_"
                        "shadow", False)
                    if not isinstance(asym, bool):
                        return {"error": "bad_request",
                                "hint": "discordant_"
                                        "asymmetry_shadow "
                                        "must be true or "
                                        "false"}
                    sign_ev = args.get(
                        "exact_sign_evidence_"
                        "shadow", False)
                    if not isinstance(sign_ev, bool):
                        return {"error": "bad_request",
                                "hint": "exact_sign_"
                                        "evidence_shadow "
                                        "must be true or "
                                        "false"}
                    mid_p = args.get(
                        "mid_p_sign_evidence_"
                        "shadow", False)
                    if not isinstance(mid_p, bool):
                        return {"error": "bad_request",
                                "hint": "mid_p_sign_"
                                        "evidence_shadow "
                                        "must be true or "
                                        "false"}
                    prior_sens = args.get(
                        "prior_sensitivity_sign_"
                        "shadow", False)
                    if not isinstance(prior_sens, bool):
                        return {"error": "bad_request",
                                "hint": "prior_sensitivity_"
                                        "sign_shadow "
                                        "must be true or "
                                        "false"}
                    eps_contam = args.get(
                        "epsilon_contamination_sign_"
                        "shadow", False)
                    if not isinstance(eps_contam, bool):
                        return {"error": "bad_request",
                                "hint": "epsilon_"
                                        "contamination_sign_"
                                        "shadow must be "
                                        "true or false"}
                    breakdown = args.get(
                        "contamination_breakdown_"
                        "certificate", False)
                    if not isinstance(breakdown, bool):
                        return {"error": "bad_request",
                                "hint": "contamination_"
                                        "breakdown_"
                                        "certificate must be "
                                        "true or false"}
                    max_bias = args.get(
                        "maximum_bias_area_shadow", False)
                    if not isinstance(max_bias, bool):
                        return {"error": "bad_request",
                                "hint": "maximum_bias_"
                                        "area_shadow must be "
                                        "true or false"}
                    gross_err = args.get(
                        "gross_error_sensitivity_"
                        "certificate", False)
                    if not isinstance(gross_err, bool):
                        return {"error": "bad_request",
                                "hint": "gross_error_"
                                        "sensitivity_"
                                        "certificate must be "
                                        "true or false"}
                    half_life_cert = args.get(
                        "evidence_half_life_"
                        "certificate", False)
                    if not isinstance(half_life_cert, bool):
                        return {"error": "bad_request",
                                "hint": "evidence_half_"
                                        "life_certificate "
                                        "must be true or "
                                        "false"}
                    elasticity_cert = args.get(
                        "distrust_elasticity_"
                        "certificate", False)
                    if not isinstance(elasticity_cert, bool):
                        return {"error": "bad_request",
                                "hint": "distrust_"
                                        "elasticity_certificate "
                                        "must be true or "
                                        "false"}
                    unit_elastic_cert = args.get(
                        "unit_elastic_point_"
                        "certificate", False)
                    if not isinstance(unit_elastic_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "unit_elastic_"
                                        "point_certificate "
                                        "must be true or "
                                        "false"}
                    curvature_cert = args.get(
                        "elasticity_curvature_"
                        "certificate", False)
                    if not isinstance(curvature_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "elasticity_"
                                        "curvature_certificate "
                                        "must be true or "
                                        "false"}
                    turning_cert = args.get(
                        "turning_point_curvature_"
                        "certificate", False)
                    if not isinstance(turning_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "turning_point_"
                                        "curvature_certificate "
                                        "must be true or "
                                        "false"}
                    width_cert = args.get(
                        "transition_width_"
                        "certificate", False)
                    if not isinstance(width_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_width_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    skew_cert = args.get(
                        "transition_skew_"
                        "certificate", False)
                    if not isinstance(skew_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_skew_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    wide_cert = args.get(
                        "wide_window_skew_"
                        "certificate", False)
                    if not isinstance(wide_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "wide_window_skew_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    kurt_cert = args.get(
                        "transition_kurtosis_"
                        "certificate", False)
                    if not isinstance(kurt_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_kurtosis_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    l_kurt_cert = args.get(
                        "transition_l_kurtosis_"
                        "certificate", False)
                    if not isinstance(l_kurt_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_l_kurtosis_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    l_skew_cert = args.get(
                        "transition_l_skewness_"
                        "certificate", False)
                    if not isinstance(l_skew_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_l_skewness_"
                                        "certificate "
                                        "must be true or "
                                        "false"}
                    trim_l_skew_cert = args.get(
                        "transition_trimmed_l_skewness_"
                        "certificate", False)
                    if not isinstance(trim_l_skew_cert,
                                      bool):
                        return {"error": "bad_request",
                                "hint": "transition_trimmed_"
                                        "l_skewness_certificate "
                                        "must be true or "
                                        "false"}
                    gap_cert = args.get(
                        "transition_l_ratio_diagram_gap_"
                        "certificate", False)
                    if not isinstance(gap_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_l_ratio_"
                                        "diagram_gap_certificate "
                                        "must be true or "
                                        "false"}
                    split_cert = args.get(
                        "transition_asymmetric_trim_"
                        "split_certificate", False)
                    if not isinstance(split_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_asymmetric_"
                                        "trim_split_certificate "
                                        "must be true or "
                                        "false"}
                    l_cv_cert = args.get(
                        "transition_l_cv_certificate",
                        False)
                    if not isinstance(l_cv_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_l_cv_"
                                        "certificate must be "
                                        "true or false"}
                    tau5_cert = args.get(
                        "transition_tau5_certificate",
                        False)
                    if not isinstance(tau5_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_tau5_"
                                        "certificate must be "
                                        "true or false"}
                    ppcc_cert = args.get(
                        "transition_filliben_ppcc_certificate",
                        False)
                    if not isinstance(ppcc_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_filliben_"
                                        "ppcc_certificate must "
                                        "be true or false"}
                    sw_cert = args.get(
                        "transition_shapiro_wilk_certificate",
                        False)
                    if not isinstance(sw_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_shapiro_"
                                        "wilk_certificate must "
                                        "be true or false"}
                    sf_cert = args.get(
                        "transition_shapiro_francia_certificate",
                        False)
                    if not isinstance(sf_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_shapiro_"
                                        "francia_certificate must "
                                        "be true or false"}
                    ad_cert = args.get(
                        "transition_anderson_darling_certificate",
                        False)
                    if not isinstance(ad_cert, bool):
                        return {"error": "bad_request",
                                "hint": "transition_anderson_"
                                        "darling_certificate must "
                                        "be true or false"}
                    return j.credibility(
                        half_life_days=None if half is None
                        else float(half), unique_proof=unique,
                        whitewash_guard=whitewash,
                        inheritance_forgiveness=forgive,
                        partner_diversity=diverse,
                        partner_standing=standing,
                        seeded_standing=seeded,
                        witness_diversity=witness,
                        correlation_ceiling=ceiling,
                        dissent_proven_independence=dissent,
                        double_fault_clawback=clawback,
                        expected_coincidence_baseline=baseline,
                        difficulty_stratified_baseline=(
                            stratified),
                        soft_band_membership=soft,
                        split_dilution_correction=split,
                        kish_deflated_band_shrink=kish,
                        band_overlap_blend=overlap,
                        separation_weighted_overlap=(
                            separation),
                        evidence_weighted_separation=(
                            evidence),
                        rate_variance_priced_separation=(
                            rate_var),
                        pooled_relative_mass_threshold=(
                            pooled_rel),
                        shrunk_pooled_threshold=shrunk,
                        known_exposure_shrink_weight=(
                            known_exp),
                        known_only_pooled_rate=known_only,
                        missingness_share_priced_prior=(
                            miss_share),
                        unknown_pattern_fault_delta=(
                            unk_delta),
                        one_sided_unknown_shadow=(
                            solo_shadow),
                        discordant_asymmetry_shadow=(
                            asym),
                        exact_sign_evidence_shadow=(
                            sign_ev),
                        mid_p_sign_evidence_shadow=(
                            mid_p),
                        prior_sensitivity_sign_shadow=(
                            prior_sens),
                        epsilon_contamination_sign_shadow=(
                            eps_contam),
                        contamination_breakdown_certificate=(
                            breakdown),
                        maximum_bias_area_shadow=max_bias,
                        gross_error_sensitivity_certificate=(
                            gross_err),
                        evidence_half_life_certificate=(
                            half_life_cert),
                        distrust_elasticity_certificate=(
                            elasticity_cert),
                        unit_elastic_point_certificate=(
                            unit_elastic_cert),
                        elasticity_curvature_certificate=(
                            curvature_cert),
                        turning_point_curvature_certificate=(
                            turning_cert),
                        transition_width_certificate=(
                            width_cert),
                        transition_skew_certificate=(
                            skew_cert),
                        wide_window_skew_certificate=(
                            wide_cert),
                        transition_kurtosis_certificate=(
                            kurt_cert),
                        transition_l_kurtosis_certificate=(
                            l_kurt_cert),
                        transition_l_skewness_certificate=(
                            l_skew_cert),
                        transition_trimmed_l_skewness_certificate=(
                            trim_l_skew_cert),
                        transition_l_ratio_diagram_gap_certificate=(
                            gap_cert),
                        transition_asymmetric_trim_split_certificate=(
                            split_cert),
                        transition_l_cv_certificate=(
                            l_cv_cert),
                        transition_tau5_certificate=(
                            tau5_cert),
                        transition_filliben_ppcc_certificate=(
                            ppcc_cert),
                        transition_shapiro_wilk_certificate=(
                            sw_cert),
                        transition_shapiro_francia_certificate=(
                            sf_cert),
                        transition_anderson_darling_certificate=(
                            ad_cert))
                if not isinstance(args["verified"], bool):
                    return {"error": "bad_request",
                            "hint": "verified must be true or false"}
                return j.record_outcome(
                    args["source"], args["verified"],
                    float(args.get("weight", 1.0)),
                    str(args.get("note", "")))
            except ValueError as e:
                return {"error": "bad_request", "hint": str(e)}
            finally:
                j.close()
        if name == "senses_replay":
            from .journal import EventJournal
            j = EventJournal(args.get("journal_path",
                                      "siraj-senses-journal.db"))
            try:
                return j.replay(args["session"])
            finally:
                j.close()
        return {"error": "unknown_tool", "hint": f"no tool named {name!r}",
                "tools": [t["name"] for t in tool_schemas()]}
    except InstallHint as e:
        return {"error": "missing_dependency", "hint": str(e)}
    except (KeyError, ValueError) as e:
        return {"error": "bad_request", "hint": str(e)}

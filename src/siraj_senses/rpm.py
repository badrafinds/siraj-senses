"""RPM package (.rpm) container mirror.

The .deb sibling for Fedora/RHEL. An .rpm looks like a clean
installable artifact, but it is three nested witnesses. The
lead names the package; the signature header may name the
signer by key (PGP/GPG/RSA/DSA/ECDSA tags) beside its hashes;
the main header is a tag store that routinely carries the
build host, the packager's name and email, a build cookie
(host + time), the source RPM name, changelog entries signed
with author names/emails/dates, scriptlets (pre/post/preun/
postun) with /home/<name>/ paths and curl/wget fetches baked
in from the build machine, and a per-file inventory: owner
and group names (root only when built clean), mtimes, modes
with setuid bits, symlink targets, and file digests. The
payload is a (usually compressed) cpio archive repeating the
story per installed file: uid/gid, mtimes, device nodes.

rpm_facts() censuses all of it presence-only: names, emails,
paths and field values are counted and classified, never
echoed. The original combination is the header-vs-payload
divergence census: the header file inventory (BASENAMES x
DIRNAMES x DIRINDEXES), the cpio payload entries and the
header FILEDIGESTS are three claims about the same payload --
a file in the cpio but missing from the header, a header
entry with no payload file, or a digest that does not match
the shipped bytes means the package was edited after it was
built (or built by hand), and each divergence ranks as its
own leak. Sensitive payload names (.env, id_rsa, *.pem,
credentials) rank highest: an .rpm installs them system-wide.
zstd payloads are named not-censused (stdlib has no zstd),
never silently passed.

strip_rpm_metadata() rebuilds the package with the build
host / packager / cookie / changelog authors replaced by a
placeholder, build time and file mtimes zeroed, file owners
reset to root, scriptlet home-path/email strings blanked
same-length, and the cpio uid/gid/mtimes zeroed -- then
recomputes the signature-header hashes (size/MD5/SHA-256)
for the rebuilt bytes so the header inventories agree with
the payload again. Payload file contents are SHA-256 proven
identical before/after. Signed packages (any PGP/GPG/RSA/
DSA/ECDSA tag), zstd payloads and unparseable headers are
refused: rebuilding would silently invalidate the signature
or drop bytes nobody censused. Sensitive payload files,
setuid bits and scriptlet network fetches are kept, so they
stay named warnings.
"""
import bz2
import gzip
import hashlib
import io
import lzma
import os
import re
import struct

_LEAD_MAGIC = b"\xed\xab\xee\xdb"
_HEADER_MAGIC = b"\x8e\xad\xe8\x01"
_HOME_RE = re.compile(rb"/(?:home|Users)/[A-Za-z0-9._-]+")
_EMAIL_RE = re.compile(
    rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_FETCH_RE = re.compile(rb"\b(?:curl|wget)\b")
_SENSITIVE = (".env", "id_rsa", "id_ed25519", "id_ecdsa",
              ".pem", ".key", "credentials", ".aws/",
              ".ssh/", "shadow", ".netrc")
_MAX_INDEX = 100000
_MAX_ENTRIES = 200000
_PLACEHOLDER = "Unknown <unknown@example.invalid>"

# Header value types (rpmtypes.h).
_T_NULL, _T_CHAR, _T_INT8, _T_INT16, _T_INT32, _T_INT64 = \
    0, 1, 2, 3, 4, 5
_T_STRING, _T_BIN, _T_STRING_ARRAY, _T_I18NSTRING = 6, 7, 8, 9
_TYPE_SIZE = {_T_CHAR: 1, _T_INT8: 1, _T_INT16: 2,
              _T_INT32: 4, _T_INT64: 8}
_TYPE_FMT = {_T_CHAR: "B", _T_INT8: "B", _T_INT16: "H",
             _T_INT32: "I", _T_INT64: "Q"}

# Main-header tags this census reads (rpmtag.h).
TAG_NAME, TAG_VERSION, TAG_RELEASE = 1000, 1001, 1002
TAG_BUILDTIME, TAG_BUILDHOST = 1006, 1007
TAG_PACKAGER, TAG_OS, TAG_ARCH = 1015, 1021, 1022
TAG_PREIN, TAG_POSTIN, TAG_PREUN, TAG_POSTUN = \
    1023, 1024, 1025, 1026
TAG_FILESIZES, TAG_FILEMODES = 1028, 1030
TAG_FILEMTIMES, TAG_FILEDIGESTS = 1034, 1035
TAG_FILELINKTOS, TAG_FILEUSERNAME = 1036, 1039
TAG_FILEGROUPNAME, TAG_SOURCERPM = 1040, 1044
TAG_CHANGELOGTIME, TAG_CHANGELOGNAME = 1080, 1081
TAG_CHANGELOGTEXT, TAG_COOKIE = 1082, 1094
TAG_DIRINDEXES, TAG_BASENAMES, TAG_DIRNAMES = 1116, 1117, 1118
TAG_PAYLOADFORMAT, TAG_PAYLOADCOMPRESSOR = 1124, 1125
TAG_FILEDIGESTALGO = 5011
_SCRIPT_TAGS = (TAG_PREIN, TAG_POSTIN, TAG_PREUN, TAG_POSTUN)
# Signature-header tags: hashes we can recompute vs keys we
# cannot. SIGSIZE/PGP/MD5/GPG/PAYLOADSIZE in the 1000s;
# DSA/RSA/SHA1/ECDSA/SHA256 in the 260s (RPMSIGTAG_*).
_SIG_HASH_TAGS = {1000, 1004, 1007, 269, 273, 274}
_SIG_KEY_TAGS = {1002, 1005, 267, 268, 270, 271, 272}
# Digest algorithms (PGPHASHALGO_*): only these are checked.
_DIGEST_ALGOS = {1: "md5", 2: "sha1", 8: "sha256",
                 9: "sha384", 10: "sha512"}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(
                rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


def _decode(typ, count, raw):
    """One header value from its store slice, or None."""
    try:
        if typ in _TYPE_FMT:
            size = _TYPE_SIZE[typ]
            vals = [struct.unpack_from(
                ">" + _TYPE_FMT[typ], raw, i * size)[0]
                for i in range(count)]
            return vals[0] if count == 1 else vals
        if typ == _T_BIN:
            return bytes(raw[:count])
        if typ in (_T_STRING, _T_I18NSTRING):
            return raw.split(b"\x00")[0].decode(
                "utf-8", "replace")
        if typ == _T_STRING_ARRAY:
            parts = raw.split(b"\x00")
            return [p.decode("utf-8", "replace")
                    for p in parts[:count]]
    except (struct.error, IndexError):
        return None
    return None


def _parse_header(data, at):
    """(entries, end) for the header at `at`, or None.

    Entries keep tag/type/count and the decoded value; the
    store is not retained beyond decoding."""
    if data[at:at + 4] != _HEADER_MAGIC or at + 16 > len(data):
        return None
    nindex, hsize = struct.unpack_from(">II", data, at + 8)
    if nindex > _MAX_INDEX or hsize > len(data):
        return None
    index_at = at + 16
    store_at = index_at + 16 * nindex
    end = store_at + hsize
    if end > len(data):
        return None
    store = data[store_at:end]
    entries = []
    for i in range(nindex):
        tag, typ, offset, count = struct.unpack_from(
            ">IIII", data, index_at + 16 * i)
        if offset > hsize:
            return None
        entries.append({
            "tag": tag, "type": typ, "count": count,
            "value": _decode(typ, count, store[offset:])})
    return entries, end


def _parse(data):
    """Lead + signature header + main header + payload."""
    if len(data) < 96 or not data.startswith(_LEAD_MAGIC):
        return None
    lead_name = data[10:76].split(b"\x00")[0].decode(
        "utf-8", "replace")
    sig = _parse_header(data, 96)
    if sig is None:
        return None
    sig_entries, sig_end = sig
    # Signature header is padded to an 8-byte boundary.
    main_at = sig_end + (-sig_end % 8)
    main = _parse_header(data, main_at)
    if main is None:
        return None
    main_entries, main_end = main
    return {"lead_major": data[4], "lead_minor": data[5],
            "lead_name_present": bool(lead_name),
            "sig_entries": sig_entries,
            "main_entries": main_entries,
            "payload": data[main_end:]}


def _by_tag(entries):
    out = {}
    for entry in entries:
        out.setdefault(entry["tag"], entry["value"])
    return out


def _as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _header_files(tags):
    """Header file inventory: DIRNAMES[DIRINDEXES[i]] +
    BASENAMES[i], the three-array join RPM uses."""
    basenames = _as_list(tags.get(TAG_BASENAMES))
    dirnames = _as_list(tags.get(TAG_DIRNAMES))
    dirindexes = _as_list(tags.get(TAG_DIRINDEXES))
    files = []
    for i, base in enumerate(basenames):
        directory = ""
        if i < len(dirindexes) and isinstance(
                dirindexes[i], int) and \
                0 <= dirindexes[i] < len(dirnames):
            directory = dirnames[dirindexes[i]]
        files.append(directory + str(base))
    return files


def _decompress_payload(payload, compressor):
    """(raw_cpio, status): status ok / zstd_not_censused /
    unknown_compressor / corrupt."""
    comp = (compressor or "").lower()
    try:
        if comp in ("", "none"):
            return payload, "ok"
        if comp == "gzip":
            return gzip.decompress(payload), "ok"
        if comp == "xz":
            return lzma.decompress(
                payload, format=lzma.FORMAT_XZ), "ok"
        if comp == "bzip2":
            return bz2.decompress(payload), "ok"
        if comp == "lzma":
            return lzma.decompress(
                payload, format=lzma.FORMAT_ALONE), "ok"
        if comp == "zstd":
            return None, "zstd_not_censused"
    except (OSError, EOFError, lzma.LZMAError):
        return None, "corrupt"
    return None, "unknown_compressor"


def _cpio_entries(raw):
    """newc cpio entries: name/mode/uid/gid/mtime/body."""
    entries, at = [], 0
    while at + 110 <= len(raw) and \
            len(entries) < _MAX_ENTRIES:
        head = raw[at:at + 110]
        if head[:6] not in (b"070701", b"070702"):
            break
        try:
            fields = [int(head[6 + 8 * i:14 + 8 * i], 16)
                      for i in range(13)]
        except ValueError:
            break
        (_ino, mode, uid, gid, _nlink, mtime, filesize,
         _dmaj, _dmin, _rmaj, _rmin, namesize,
         _check) = fields
        name_at = at + 110
        name = raw[name_at:name_at + max(namesize - 1, 0)]
        data_at = name_at + namesize
        data_at += (-data_at % 4)
        body = raw[data_at:data_at + filesize]
        if len(body) < filesize:
            break
        text = name.decode("utf-8", "replace")
        if text == "TRAILER!!!":
            at = data_at + filesize
            break
        entries.append({"name": text, "mode": mode,
                        "uid": uid, "gid": gid,
                        "mtime": mtime, "body": body})
        at = data_at + filesize + (-filesize % 4)
    trailing = max(0, len(raw) - at) if entries else len(raw)
    return entries, trailing


def _norm(name):
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    return "/" + name.lstrip("/")


def _census(path):
    with open(path, "rb") as f:
        data = f.read()
    size = len(data)
    parsed = _parse(data)
    if parsed is None:
        return size, None, {}, None
    leaks, census = {}, {}
    tags = _by_tag(parsed["main_entries"])
    sig_tags = {e["tag"] for e in parsed["sig_entries"]}
    census["lead_version"] = (
        f"{parsed['lead_major']}.{parsed['lead_minor']}")
    census["signed"] = bool(sig_tags & _SIG_KEY_TAGS)
    if census["signed"]:
        _leak(leaks, "signature_names_signer_key", 2)
    census["signature_hash_tags"] = len(
        sig_tags & _SIG_HASH_TAGS)
    census["header_tags"] = len(parsed["main_entries"])
    census["payload_bytes"] = len(parsed["payload"])
    census["payload_format"] = tags.get(TAG_PAYLOADFORMAT) \
        if isinstance(tags.get(TAG_PAYLOADFORMAT), str) \
        else None
    compressor = tags.get(TAG_PAYLOADCOMPRESSOR)
    census["payload_compressor"] = compressor \
        if isinstance(compressor, str) else None

    if tags.get(TAG_BUILDHOST) and \
            tags[TAG_BUILDHOST] != "unknown.invalid":
        census["build_host_present"] = True
        _leak(leaks, "build_host_named", 3)
    if tags.get(TAG_PACKAGER) and \
            tags[TAG_PACKAGER] != _PLACEHOLDER:
        census["packager_present"] = True
        blob = str(tags[TAG_PACKAGER]).encode()
        _leak(leaks, "packager_identity",
              4 if _EMAIL_RE.search(blob) else 3)
    if tags.get(TAG_COOKIE) and \
            tags[TAG_COOKIE] != "unknown.invalid":
        census["build_cookie_present"] = True
        _leak(leaks, "build_cookie_host_and_time", 3)
    if tags.get(TAG_SOURCERPM):
        census["source_rpm_present"] = True
        _leak(leaks, "source_rpm_named", 1)
    if tags.get(TAG_BUILDTIME):
        census["build_time_present"] = True
        _leak(leaks, "build_time_stamped", 2)
    changelog_names = [n for n in _as_list(
        tags.get(TAG_CHANGELOGNAME)) if n != _PLACEHOLDER]
    census["changelog_entries"] = len(changelog_names)
    if changelog_names:
        blob = "\n".join(str(n) for n in changelog_names)
        _leak(leaks, "changelog_author_emails"
              if _EMAIL_RE.search(blob.encode())
              else "changelog_authors_named", 3)

    scripts = [str(tags[t]).encode() for t in _SCRIPT_TAGS
               if tags.get(t)]
    census["scriptlets"] = len(scripts)
    if any(_HOME_RE.search(s) for s in scripts):
        _leak(leaks, "scriptlet_home_paths", 4)
    if any(_EMAIL_RE.search(s) for s in scripts):
        _leak(leaks, "scriptlet_emails", 3)
    if any(_FETCH_RE.search(s) for s in scripts):
        _leak(leaks, "scriptlet_network_fetches", 3)

    header_files = _header_files(tags)
    census["header_files"] = len(header_files)
    owners = {str(u) for u in _as_list(
        tags.get(TAG_FILEUSERNAME)) if u and u != "root"}
    groups = {str(g) for g in _as_list(
        tags.get(TAG_FILEGROUPNAME)) if g and g != "root"}
    if owners or groups:
        _leak(leaks, "file_owner_names", 4)
    census["nonroot_owner_names"] = len(owners | groups)
    modes = [m for m in _as_list(tags.get(TAG_FILEMODES))
             if isinstance(m, int)]
    if any(m & 0o6000 for m in modes):
        _leak(leaks, "setuid_or_setgid_files", 3)
    if any(m & 0o170000 in (0o020000, 0o060000, 0o010000)
           for m in modes):
        _leak(leaks, "device_or_fifo_nodes", 3)
    if any(_HOME_RE.search(str(t).encode())
           for t in _as_list(tags.get(TAG_FILELINKTOS)) if t):
        _leak(leaks, "symlink_into_home_directory", 4)
    if any(t for t in _as_list(tags.get(TAG_FILEMTIMES))):
        _leak(leaks, "file_build_times", 2)

    raw, status = _decompress_payload(
        parsed["payload"], census["payload_compressor"])
    census["payload_census"] = status
    payload_files = {}
    if raw is None:
        _leak(leaks, f"payload_{status}", 2)
        census["payload_entries"] = None
    else:
        entries, trailing = _cpio_entries(raw)
        census["payload_entries"] = len(entries)
        census["cpio_trailing_bytes"] = trailing
        if any(e["uid"] or e["gid"] for e in entries):
            _leak(leaks, "cpio_owner_ids", 2)
        if any(e["mtime"] for e in entries):
            _leak(leaks, "cpio_build_times", 2)
        sensitive = 0
        for entry in entries:
            name = _norm(entry["name"])
            if entry["mode"] & 0o170000 == 0o100000:
                payload_files[name] = entry["body"]
                base = name.rsplit("/", 1)[-1]
                if base in _SENSITIVE or any(
                        s in name for s in _SENSITIVE
                        if s.endswith(("/", ".pem", ".key"))):
                    sensitive += 1
        census["sensitive_payload_files"] = sensitive
        if sensitive:
            _leak(leaks, "sensitive_payload_file", 4)
        census["payload_files"] = len(payload_files)

        # Header-vs-payload divergence: three claims, one
        # payload. Directories in the header have no cpio
        # body claim, so only regular files are joined.
        header_set = {_norm(n) for i, n in
                      enumerate(header_files)
                      if i >= len(modes)
                      or modes[i] & 0o170000 == 0o100000}
        payload_set = set(payload_files)
        census["header_only_files"] = len(
            header_set - payload_set)
        census["payload_only_files"] = len(
            payload_set - header_set)
        if census["header_only_files"]:
            _leak(leaks, "header_files_missing_from_payload", 3)
        if census["payload_only_files"]:
            _leak(leaks, "payload_files_missing_from_header", 3)
        digests = _as_list(tags.get(TAG_FILEDIGESTS))
        algo = _DIGEST_ALGOS.get(tags.get(TAG_FILEDIGESTALGO),
                                 "sha256" if digests else None)
        census["file_digest_algo"] = algo
        mismatched = 0
        if algo:
            for i, name in enumerate(header_files):
                body = payload_files.get(_norm(name))
                if body is None or i >= len(digests) \
                        or not digests[i]:
                    continue
                if hashlib.new(algo, body).hexdigest() != \
                        str(digests[i]).lower():
                    mismatched += 1
        census["digest_mismatches"] = mismatched
        if mismatched:
            _leak(leaks, "file_digest_mismatch_edited_after_"
                         "build", 4)
    return size, census, leaks, parsed


def rpm_facts(path):
    """RPM package facts, zero models, nothing installed.

    Presence-only census of the three nested witnesses:
    signature-header signer tags, main-header build host /
    packager / cookie / changelog authors / scriptlets /
    file owners, and the cpio payload -- plus the
    header-vs-payload-vs-digest divergence census; one
    share_gate. Names, emails, paths and field values never
    echoed. zstd payloads named not-censused."""
    size, census, leaks, _p = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if census is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no RPM lead/header magic; "
                            "nothing installed or extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "rpm", "size_bytes": size,
        "extension_mismatch": ext in (
            "deb", "zip", "tar", "exe", "jpg", "png", "pdf",
            "txt"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("cpio_trailing_bytes", 0),
        "trailing_kind": "bytes_after_cpio_trailer"
        if census.get("cpio_trailing_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "container census only; payload binaries "
                    "and scriptlets are not claimed clean -- "
                    "secrets compiled or scripted in stay in",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _blank(blob):
    blob = _HOME_RE.sub(
        lambda m: b"/" + b"x" * (len(m.group()) - 1), blob)
    return _EMAIL_RE.sub(
        lambda m: b"x" * len(m.group()), blob)


def _encode_value(typ, value):
    """(count, store bytes) for one header entry."""
    if typ in _TYPE_FMT:
        vals = value if isinstance(value, list) else [value]
        return len(vals), b"".join(
            struct.pack(">" + _TYPE_FMT[typ], int(v))
            for v in vals)
    if typ == _T_BIN:
        raw = bytes(value or b"")
        return len(raw), raw
    if typ == _T_STRING_ARRAY:
        vals = [str(v) for v in _as_list(value)]
        return len(vals), b"".join(
            v.encode() + b"\x00" for v in vals)
    # STRING / I18NSTRING / CHAR-as-text fallback.
    return 1, str(value).encode() + b"\x00"


def _build_header(entries):
    """Serialise entries [(tag, type, value)] as a header,
    store offsets aligned to each type's size."""
    store, index = bytearray(), []
    for tag, typ, value in entries:
        align = _TYPE_SIZE.get(typ, 1)
        while len(store) % align:
            store.append(0)
        count, raw = _encode_value(typ, value)
        index.append((tag, typ, len(store), count))
        store += raw
    out = bytearray(_HEADER_MAGIC + b"\x00" * 4)
    out += struct.pack(">II", len(index), len(store))
    for tag, typ, offset, count in index:
        out += struct.pack(">IIII", tag, typ, offset, count)
    out += store
    return bytes(out)


def _rebuild_cpio(raw):
    entries, _trailing = _cpio_entries(raw)
    out = bytearray()
    for ino, entry in enumerate(entries, start=1):
        name = entry["name"].encode() + b"\x00"
        fields = (ino, entry["mode"], 0, 0, 1, 0,
                  len(entry["body"]), 0, 0, 0, 0,
                  len(name), 0)
        out += b"070701" + b"".join(
            f"{v:08x}".encode() for v in fields)
        out += name
        out += b"\x00" * (-(110 + len(name)) % 4)
        out += entry["body"]
        out += b"\x00" * (-len(entry["body"]) % 4)
    name = b"TRAILER!!!\x00"
    fields = (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(name), 0)
    out += b"070701" + b"".join(
        f"{v:08x}".encode() for v in fields)
    out += name
    out += b"\x00" * (-(110 + len(name)) % 4)
    return bytes(out)


def _compress_payload(raw, compressor):
    comp = (compressor or "").lower()
    if comp in ("", "none"):
        return raw
    if comp == "gzip":
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb",
                           mtime=0) as gz:
            gz.write(raw)
        return buf.getvalue()
    if comp == "xz":
        return lzma.compress(raw, format=lzma.FORMAT_XZ)
    if comp == "bzip2":
        return bz2.compress(raw)
    if comp == "lzma":
        return lzma.compress(raw, format=lzma.FORMAT_ALONE)
    raise ValueError(f"payload compressor {comp!r} refused: "
                     "cannot rebuild what was not censused")


def strip_rpm_metadata(path, output_path):
    """Copy an .rpm with the builder witnesses scrubbed.

    Build host / packager / cookie / changelog authors
    placeholdered, build time and file mtimes zeroed, file
    owners reset to root, scriptlet home-path/email strings
    blanked same-length, cpio uid/gid/mtimes zeroed, and
    the signature-header size/MD5/SHA-256 recomputed for
    the rebuilt bytes. Payload contents SHA-256 proven
    identical, facts re-run on the output. Signed packages
    and zstd payloads refused; sensitive payload, setuid
    bits and scriptlet network fetches kept as warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output "
                         "must differ")
    before = rpm_facts(path)
    if before["format"] != "rpm":
        raise ValueError("not an RPM package by lead/header "
                         "magic; nothing written")
    census = before["metadata_census"]
    if census.get("signed"):
        raise ValueError("signed .rpm refused: rebuilding "
                         "would invalidate the signature; "
                         "strip then re-sign, or rebuild "
                         "unsigned")
    if census.get("payload_census") != "ok":
        raise ValueError(
            f"payload {census.get('payload_census')} "
            "refused: bytes nobody censused are never "
            "dropped silently")
    with open(path, "rb") as f:
        data = f.read()
    parsed = _parse(data)
    tags = _by_tag(parsed["main_entries"])
    compressor = census.get("payload_compressor")
    raw, _status = _decompress_payload(
        parsed["payload"], compressor)
    entries, _trailing = _cpio_entries(raw)
    payload_hashes = {
        _norm(e["name"]): hashlib.sha256(e["body"]).hexdigest()
        for e in entries
        if e["mode"] & 0o170000 == 0o100000}

    scrubbed = []
    for entry in parsed["main_entries"]:
        tag, typ, value = entry["tag"], entry["type"], \
            entry["value"]
        if tag in (62, 63):
            continue        # immutable region: offsets die
        if tag in (TAG_BUILDHOST, TAG_COOKIE):
            value = "unknown.invalid"
        elif tag == TAG_PACKAGER:
            value = _PLACEHOLDER
        elif tag == TAG_CHANGELOGNAME:
            value = [_PLACEHOLDER] * len(_as_list(value)) \
                if typ == _T_STRING_ARRAY else _PLACEHOLDER
        elif tag == TAG_BUILDTIME:
            value = 0
        elif tag == TAG_FILEMTIMES:
            value = [0] * len(_as_list(value))
        elif tag in (TAG_FILEUSERNAME, TAG_FILEGROUPNAME):
            value = ["root"] * len(_as_list(value)) \
                if typ == _T_STRING_ARRAY else "root"
        elif tag in _SCRIPT_TAGS and isinstance(value, str):
            value = _blank(value.encode()).decode(
                "utf-8", "replace")
        scrubbed.append((tag, typ, value))
    main_header = _build_header(scrubbed)
    payload = _compress_payload(_rebuild_cpio(raw), compressor)
    body = main_header + payload

    # Recompute the hash-only signature header for the
    # rebuilt bytes: SIGSIZE (header+payload), MD5 and
    # SHA-256 (header), SHA-256ALT kept out -- only tags
    # the original carried are rewritten, never invented.
    sig_values = {
        1000: (_T_INT32, len(body)),
        1004: (_T_BIN, hashlib.md5(body).digest()),
        1007: (_T_INT32, len(payload)),
        269: (_T_STRING,
              hashlib.sha1(main_header).hexdigest()),
        273: (_T_STRING,
              hashlib.sha256(main_header).hexdigest()),
    }
    sig_entries = []
    for entry in parsed["sig_entries"]:
        if entry["tag"] in (62, 63):
            continue
        if entry["tag"] in sig_values:
            typ, value = sig_values[entry["tag"]]
            sig_entries.append((entry["tag"], typ, value))
        else:
            sig_entries.append((entry["tag"], entry["type"],
                                entry["value"]))
    sig_header = _build_header(sig_entries)
    lead = data[:96]
    out = lead + sig_header
    out += b"\x00" * (-len(out) % 8)
    out += body
    with open(output_path, "wb") as f:
        f.write(out)

    after = rpm_facts(output_path)
    _size, _c, _l, reparsed = _census(output_path)
    raw_after, _s = _decompress_payload(
        reparsed["payload"],
        after["metadata_census"].get("payload_compressor"))
    entries_after, _t = _cpio_entries(raw_after)
    hashes_after = {
        _norm(e["name"]): hashlib.sha256(e["body"]).hexdigest()
        for e in entries_after
        if e["mode"] & 0o170000 == 0o100000}
    return {
        "format": "rpm", "output_path": str(output_path),
        "bytes_before": len(data), "bytes_after": len(out),
        "payload_contents_identical":
            payload_hashes == hashes_after,
        "leaks_before": before["metadata_leaks"],
        "leaks_after": after["metadata_leaks"],
        "share_gate_before": before["share_gate"],
        "share_gate_after": after["share_gate"],
        "facts_after": after,
        "boundary": "builder witnesses scrubbed and hashes "
                    "recomputed; sensitive payload, setuid "
                    "bits and scriptlet fetches, if any, "
                    "were kept and stay named warnings",
    }

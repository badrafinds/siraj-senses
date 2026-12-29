"""Debian package (.deb) container mirror.

A .deb looks like a clean installable artifact, but it is
three nested witnesses. The outer ar archive stamps every
member with the build moment and the builder's uid/gid. The
control tar names people in plain text: Maintainer,
Original-Maintainer and Uploaders carry name + email, custom
X-* fields ride along, and the maintainer scripts
(preinst/postinst/prerm/postrm/config) routinely bake in
/home/<name>/ paths, email addresses and curl/wget fetches
from the build machine. The data tar repeats the story per
installed file: uname/gname of whoever built it (root only
when fakeroot was used), mtimes, setuid bits, device nodes,
symlinks pointing into a home directory, and the shipped
changelog.gz whose every entry is signed with an author
name, email and date. debsigs/dpkg-sig members (_gpgorigin,
_gpgbuilder, _gpgmaint) name the signer by key.

deb_facts() censuses all of it presence-only: names, emails,
paths and field values are counted and classified, never
echoed. The original combination is the three-inventory
divergence census: control's md5sums inventory, the
conffiles list and the data tar's actual file list are
three claims about the same payload -- a file in data but
missing from md5sums, an md5sums entry with no file, a
conffile that does not exist, or a checksum that does not
match the shipped bytes means the package was edited after
it was built (or built by hand), and each divergence ranks
as its own leak. Sensitive payload names (.env, id_rsa,
*.pem, credentials) rank highest: a .deb installs them
system-wide. zstd members are named not-censused (stdlib
has no zstd), never silently passed.

strip_deb_metadata() rebuilds the ar with zeroed member
stamps, a control tar whose identity fields are replaced
with a placeholder, script home-path/email strings blanked
same-length, and a data tar with owner names/ids and
mtimes zeroed and changelog author emails blanked -- then
recomputes md5sums for any file it touched, so the three
inventories agree again instead of diverging. Payload file
contents (changelog excepted) are SHA-256 proven identical
before/after. Signed packages (_gpg* members), zstd
members and unknown non-underscore members are refused:
rebuilding would silently invalidate the signature or
drop bytes nobody censused. Sensitive payload files,
setuid bits and script network fetches are kept, so they
stay named warnings.
"""
import bz2
import gzip
import hashlib
import io
import lzma
import os
import re
import tarfile

_AR_MAGIC = b"!<arch>\n"
_IDENTITY_FIELDS = ("maintainer", "original-maintainer",
                    "uploaders")
_SCRIPTS = ("preinst", "postinst", "prerm", "postrm", "config")
_HOME_RE = re.compile(rb"/(?:home|Users)/[A-Za-z0-9._-]+")
_EMAIL_RE = re.compile(
    rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_FETCH_RE = re.compile(rb"\b(?:curl|wget)\b")
_SENSITIVE = (".env", "id_rsa", "id_ed25519", "id_ecdsa",
              ".pem", ".key", "credentials", ".aws/",
              ".ssh/", "shadow", ".netrc")
_MAX_MEMBERS = 64
_MAX_ENTRIES = 200000
_PLACEHOLDER = "Unknown <unknown@example.invalid>"


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(
                rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


def _parse_ar(data):
    """Return (members, trailing) or None. Member dicts keep
    raw header fields; payloads stay as slices of `data`."""
    if not data.startswith(_AR_MAGIC):
        return None
    members, at = [], len(_AR_MAGIC)
    while at + 60 <= len(data) and len(members) < _MAX_MEMBERS:
        head = data[at:at + 60]
        if head[58:60] != b"`\n":
            break
        try:
            size = int(head[48:58].decode("ascii").strip() or 0)
            mtime = int(head[16:28].decode("ascii").strip() or 0)
            uid = int(head[28:34].decode("ascii").strip() or 0)
            gid = int(head[34:40].decode("ascii").strip() or 0)
        except (ValueError, UnicodeDecodeError):
            break
        name = head[0:16].decode("ascii", "replace").strip()
        name = name.rstrip("/")
        body = data[at + 60:at + 60 + size]
        if len(body) < size:
            break
        members.append({"name": name, "mtime": mtime,
                        "uid": uid, "gid": gid, "body": body})
        at += 60 + size + (size % 2)
    if not members:
        return None
    return members, max(0, len(data) - at)


def _compression(name):
    for ext, kind in ((".gz", "gzip"), (".xz", "xz"),
                      (".bz2", "bzip2"), (".zst", "zstd"),
                      (".lzma", "lzma")):
        if name.endswith(ext):
            return kind
    return "none"


def _decompress(kind, body):
    if kind == "gzip":
        return gzip.decompress(body)
    if kind == "xz":
        return lzma.decompress(body)
    if kind == "bzip2":
        return bz2.decompress(body)
    if kind == "none":
        return body
    return None  # zstd/lzma-old: named, not censused


def _compress(kind, raw):
    if kind == "gzip":
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb",
                           mtime=0) as gz:
            gz.write(raw)
        return buf.getvalue()
    if kind == "xz":
        return lzma.compress(raw)
    if kind == "bzip2":
        return bz2.compress(raw)
    return raw


def _tar_entries(raw):
    """[(TarInfo, content-or-None)] for regular files read
    fully; other kinds carry None. Bounded entry count."""
    out = []
    with tarfile.open(fileobj=io.BytesIO(raw),
                      mode="r:") as tar:
        for info in tar:
            if len(out) >= _MAX_ENTRIES:
                break
            content = None
            if info.isfile() and info.size <= 64 * 1024 * 1024:
                f = tar.extractfile(info)
                content = f.read() if f else b""
            out.append((info, content))
    return out


def _norm(name):
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    return name.strip("/")


def _parse_control(text):
    fields, order = {}, []
    key = None
    for line in text.splitlines():
        if line[:1] in (" ", "\t") and key:
            fields[key] += "\n" + line
        elif ":" in line:
            key, _, value = line.partition(":")
            key = key.strip().lower()
            fields[key] = value.strip()
            order.append(key)
    return fields, order


def _census(path):
    with open(path, "rb") as f:
        data = f.read()
    size = len(data)
    parsed = _parse_ar(data)
    if parsed is None:
        return size, None, {}, None
    members, trailing = parsed
    leaks, census = {}, {}
    names = [m["name"] for m in members]
    census["members"] = names
    census["trailing_bytes"] = trailing
    if trailing:
        _leak(leaks, "overlay_appended_bytes", 2)
    if any(m["mtime"] for m in members):
        _leak(leaks, "ar_member_build_times", 2)
    if any(m["uid"] or m["gid"] for m in members):
        _leak(leaks, "ar_member_owner_ids", 2)
    signed = [n for n in names if n.startswith("_gpg")]
    census["signed"] = bool(signed)
    if signed:
        _leak(leaks, "package_signature_member", 2)
    unknown = [n for n in names
               if not n.startswith("_")
               and n != "debian-binary"
               and not n.startswith(("control.tar",
                                     "data.tar"))]
    census["unknown_members"] = len(unknown)
    if unknown:
        _leak(leaks, "unknown_ar_member", 3)
    order = [n.split(".tar")[0] for n in names
             if n.startswith(("control.tar", "data.tar"))]
    if order != sorted(order, key=lambda n: n != "control"):
        _leak(leaks, "member_order_divergence", 2)
    if not names or names[0] != "debian-binary":
        _leak(leaks, "debian_binary_not_first", 2)

    control = next((m for m in members
                    if m["name"].startswith("control.tar")),
                   None)
    payload = next((m for m in members
                    if m["name"].startswith("data.tar")), None)
    census["control_compression"] = (
        _compression(control["name"]) if control else None)
    census["data_compression"] = (
        _compression(payload["name"]) if payload else None)
    for label, member in (("control", control),
                          ("data", payload)):
        if member is not None and _decompress(
                _compression(member["name"]),
                member["body"]) is None:
            _leak(leaks, f"{label}_member_not_censused", 2)

    md5_inventory, conffiles = {}, []
    if control is not None:
        raw = _decompress(census["control_compression"],
                          control["body"])
        if raw is not None:
            census.update(_census_control(raw, leaks))
            md5_inventory = census.pop("_md5", {})
            conffiles = census.pop("_conffiles", [])
    data_files = {}
    if payload is not None:
        raw = _decompress(census["data_compression"],
                          payload["body"])
        if raw is not None:
            census.update(_census_data(raw, leaks, data_files))

    # Three-inventory divergence: md5sums vs conffiles vs data.
    divergence = {}
    if md5_inventory and data_files:
        divergence["in_data_not_in_md5sums"] = len(
            set(data_files) - set(md5_inventory))
        divergence["in_md5sums_not_in_data"] = len(
            set(md5_inventory) - set(data_files))
        divergence["checksum_mismatch"] = sum(
            1 for name, digest in md5_inventory.items()
            if name in data_files
            and data_files[name] is not None
            and hashlib.md5(data_files[name]).hexdigest()
            != digest)
    if conffiles and data_files:
        divergence["conffile_missing_from_data"] = sum(
            1 for c in conffiles if c not in data_files)
    census["inventory_divergence"] = divergence
    if divergence.get("checksum_mismatch"):
        _leak(leaks, "md5sums_checksum_mismatch", 3)
    if divergence.get("in_md5sums_not_in_data") or \
            divergence.get("conffile_missing_from_data"):
        _leak(leaks, "inventory_entry_without_file", 3)
    if divergence.get("in_data_not_in_md5sums"):
        _leak(leaks, "file_missing_from_md5sums", 2)
    return size, census, leaks, members


def _census_control(raw, leaks):
    out = {}
    entries = _tar_entries(raw)
    out["control_entries"] = len(entries)
    owners = {i.uname for i, _ in entries if i.uname
              and i.uname != "root"}
    if owners:
        _leak(leaks, "control_tar_owner_names", 4)
    if any(i.mtime for i, _ in entries):
        _leak(leaks, "control_tar_build_times", 2)
    by_name = {_norm(i.name): c for i, c in entries
               if c is not None}
    fields, order = {}, []
    if "control" in by_name:
        fields, order = _parse_control(
            by_name["control"].decode("utf-8", "replace"))
    out["control_fields"] = order
    for field in _IDENTITY_FIELDS:
        if fields.get(field):
            _leak(leaks, f"control_{field.replace('-', '_')}"
                         "_identity", 3)
    if any(k.startswith("x-") for k in fields):
        _leak(leaks, "control_custom_x_fields", 1)
    if fields.get("homepage"):
        _leak(leaks, "control_homepage_url", 1)
    control_blob = by_name.get("control", b"")
    if _HOME_RE.search(control_blob):
        _leak(leaks, "control_home_path", 4)
    scripts = [s for s in _SCRIPTS if s in by_name]
    out["maintainer_scripts"] = scripts
    for script in scripts:
        blob = by_name[script]
        if _HOME_RE.search(blob):
            _leak(leaks, "script_home_path", 4)
        if _EMAIL_RE.search(blob):
            _leak(leaks, "script_email_address", 3)
        if _FETCH_RE.search(blob):
            _leak(leaks, "script_network_fetch", 2)
    md5 = {}
    for line in by_name.get("md5sums", b"").decode(
            "utf-8", "replace").splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            md5[_norm(parts[1].strip().lstrip("*"))] = \
                parts[0].lower()
    out["_md5"] = md5
    out["md5sums_entries"] = len(md5)
    conffiles = [_norm(line.split()[0]) for line in
                 by_name.get("conffiles", b"").decode(
                     "utf-8", "replace").splitlines()
                 if line.strip()]
    out["_conffiles"] = conffiles
    out["conffiles_entries"] = len(conffiles)
    return out


def _census_data(raw, leaks, data_files):
    out = {}
    entries = _tar_entries(raw)
    out["data_entries"] = len(entries)
    owners = {i.uname for i, _ in entries if i.uname
              and i.uname != "root"}
    if owners:
        _leak(leaks, "data_tar_owner_names", 4)
    if any(i.uid or i.gid for i, _ in entries):
        _leak(leaks, "data_tar_owner_ids", 2)
    if any(i.mtime for i, _ in entries):
        _leak(leaks, "data_tar_build_times", 2)
    if any(i.mode & 0o6000 for i, _ in entries):
        _leak(leaks, "setuid_or_setgid_files", 3)
    if any(i.isdev() or i.isfifo() for i, _ in entries):
        _leak(leaks, "device_or_fifo_nodes", 3)
    sensitive = 0
    for info, content in entries:
        name = _norm(info.name)
        if info.isfile():
            data_files[name] = content
            base = name.rsplit("/", 1)[-1]
            if base in _SENSITIVE or any(
                    s in name for s in _SENSITIVE
                    if s.endswith(("/", ".pem", ".key"))):
                sensitive += 1
        if info.issym() and _HOME_RE.search(
                info.linkname.encode()):
            _leak(leaks, "symlink_into_home_directory", 4)
        if "/changelog" in name and content:
            text = content
            if name.endswith(".gz"):
                try:
                    text = gzip.decompress(content)
                except OSError:
                    text = b""
            if _EMAIL_RE.search(text):
                _leak(leaks, "changelog_author_emails", 3)
    out["sensitive_payload_files"] = sensitive
    if sensitive:
        _leak(leaks, "sensitive_payload_file", 4)
    out["data_files"] = len(data_files)
    return out


def deb_facts(path):
    """Debian package facts, zero models, nothing installed.

    Presence-only census of the three nested witnesses: ar
    member stamps, control identity fields and maintainer
    scripts, data-tar owners/times/setuid/symlinks/changelog
    authors, signature members, and the md5sums/conffiles/
    data three-inventory divergence; one share_gate. Names,
    emails, paths and field values never echoed."""
    size, census, leaks, _m = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if census is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no ar magic; nothing installed "
                            "or extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "deb", "size_bytes": size,
        "extension_mismatch": ext in (
            "rpm", "zip", "tar", "exe", "jpg", "png", "pdf",
            "txt"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("trailing_bytes", 0),
        "trailing_kind": "overlay_after_ar_members"
        if census.get("trailing_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "container census only; payload binaries "
                    "and scripts are not claimed clean -- "
                    "secrets compiled or scripted in stay in",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _blank(blob):
    blob = _HOME_RE.sub(
        lambda m: b"/home/" + b"x" * (len(m.group()) - 6), blob)
    return _EMAIL_RE.sub(
        lambda m: b"x" * len(m.group()), blob)


def _scrub_control_file(blob):
    lines = []
    for line in blob.decode("utf-8", "replace").splitlines():
        key = line.split(":", 1)[0].strip().lower() \
            if ":" in line and line[:1] not in (" ", "\t") \
            else None
        if key in _IDENTITY_FIELDS:
            lines.append(f"{line.split(':', 1)[0]}: "
                         f"{_PLACEHOLDER}")
        else:
            lines.append(line)
    return ("\n".join(lines) + "\n").encode()


def _rebuild_tar(raw, transform):
    """Rebuild a tar with owner/time stamps zeroed;
    transform(name, content) -> new content or None."""
    entries = _tar_entries(raw)
    buf = io.BytesIO()
    changed = {}
    with tarfile.open(fileobj=buf, mode="w",
                      format=tarfile.PAX_FORMAT) as tar:
        for info, content in entries:
            new = tarfile.TarInfo(info.name)
            new.mode = info.mode
            new.type = info.type
            new.linkname = info.linkname
            new.devmajor = info.devmajor
            new.devminor = info.devminor
            new.uname = new.gname = ""
            new.uid = new.gid = 0
            new.mtime = 0
            if info.isfile():
                body = content if content is not None else b""
                replaced = transform(_norm(info.name), body)
                if replaced is not None and replaced != body:
                    changed[_norm(info.name)] = replaced
                    body = replaced
                new.size = len(body)
                tar.addfile(new, io.BytesIO(body))
            else:
                new.size = 0
                tar.addfile(new)
    return buf.getvalue(), changed


def _ar_member(name, body):
    head = (f"{name + '/':<16}{0:<12}{0:<6}{0:<6}"
            f"{0o100644:<8o}{len(body):<10}`\n").encode()
    assert len(head) == 60
    return head + body + (b"\n" if len(body) % 2 else b"")


def strip_deb_metadata(path, output_path):
    """Copy a .deb with the builder witnesses scrubbed.

    Zeroes ar member stamps, replaces control identity
    fields with a placeholder, blanks script home-path/email
    strings same-length, zeroes data-tar owners/times,
    blanks changelog author emails, then recomputes
    md5sums for touched files so the three inventories
    agree. Payload contents (changelog excepted) SHA-256
    proven identical, facts re-run on the output. Signed,
    zstd and unknown-member packages are refused; sensitive
    payload files, setuid bits and script fetches are kept
    as named warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output "
                         "must differ")
    before = deb_facts(path)
    if before["format"] != "deb":
        raise ValueError("not a Debian package by ar magic; "
                         "nothing written")
    census = before["metadata_census"]
    if census.get("signed"):
        raise ValueError("signed .deb refused: rebuilding "
                         "would invalidate the _gpg signature; "
                         "strip then re-sign, or rebuild "
                         "unsigned")
    if census.get("unknown_members"):
        raise ValueError("unknown non-underscore ar member "
                         "refused: bytes nobody censused are "
                         "never dropped silently")
    _size, _c, _l, members = _census(path)
    by_kind = {}
    for member in members:
        if member["name"].startswith("control.tar"):
            by_kind["control"] = member
        elif member["name"].startswith("data.tar"):
            by_kind["data"] = member
    for kind, member in by_kind.items():
        if _decompress(_compression(member["name"]),
                       member["body"]) is None:
            raise ValueError(
                f"{kind} member compression not supported "
                "by stdlib (zstd); rebuild with gzip/xz "
                "first -- nothing written")

    payload_before = {}
    data_changed = {}
    ordered = sorted(members, key=lambda m: 0 if
                     m["name"].startswith("data.tar") else 1)
    built = {}
    for member in ordered:
        name = member["name"]
        if name == "debian-binary" or name.startswith("_"):
            built[name] = member["body"]
        elif name.startswith("data.tar"):
            raw = _decompress(_compression(name),
                              member["body"])
            for info, content in _tar_entries(raw):
                if info.isfile() and content is not None:
                    payload_before[_norm(info.name)] = \
                        hashlib.sha256(content).hexdigest()

            def scrub_data(fname, body):
                if "/changelog" in fname:
                    if fname.endswith(".gz"):
                        try:
                            text = gzip.decompress(body)
                        except OSError:
                            return None
                        buf = io.BytesIO()
                        with gzip.GzipFile(
                                fileobj=buf, mode="wb",
                                mtime=0) as gz:
                            gz.write(_blank(text))
                        return buf.getvalue()
                    return _blank(body)
                return None

            raw_new, data_changed = _rebuild_tar(
                raw, scrub_data)
            built[name] = _compress(_compression(name),
                                    raw_new)
        elif name.startswith("control.tar"):
            raw = _decompress(_compression(name),
                              member["body"])

            def scrub_control(fname, body):
                if fname == "control":
                    return _scrub_control_file(_blank(body))
                if fname in _SCRIPTS:
                    return _blank(body)
                if fname == "md5sums" and data_changed:
                    lines = []
                    for line in body.decode(
                            "utf-8", "replace").splitlines():
                        parts = line.split(None, 1)
                        if len(parts) == 2:
                            target = _norm(
                                parts[1].strip().lstrip("*"))
                            if target in data_changed:
                                digest = hashlib.md5(
                                    data_changed[target]
                                ).hexdigest()
                                line = f"{digest}  {parts[1].strip()}"
                        lines.append(line)
                    return ("\n".join(lines) + "\n").encode()
                return None

            raw_new, _ch = _rebuild_tar(raw, scrub_control)
            built[name] = _compress(_compression(name),
                                    raw_new)
    new_members = [(m["name"], built[m["name"]])
                   for m in members]

    with open(output_path, "wb") as out:
        out.write(_AR_MAGIC)
        for name, body in new_members:
            out.write(_ar_member(name, body))

    _s, _c2, _l2, members_after = _census(output_path)
    identical = True
    for member in members_after:
        if member["name"].startswith("data.tar"):
            raw = _decompress(_compression(member["name"]),
                              member["body"])
            seen = {}
            for info, content in _tar_entries(raw):
                if info.isfile() and content is not None:
                    seen[_norm(info.name)] = hashlib.sha256(
                        content).hexdigest()
            for fname, digest in payload_before.items():
                if fname in data_changed:
                    continue
                if seen.get(fname) != digest:
                    identical = False
    after = deb_facts(output_path)
    scrubbed = {"ar_member_build_times", "ar_member_owner_ids",
                "control_tar_owner_names",
                "control_tar_build_times",
                "data_tar_owner_names", "data_tar_owner_ids",
                "data_tar_build_times", "script_home_path",
                "script_email_address", "control_home_path",
                "changelog_author_emails",
                "overlay_appended_bytes"}
    dropped = sorted(
        (set(before["metadata_leaks"]) & scrubbed)
        | {k for k in before["metadata_leaks"]
           if k.startswith("control_")
           and k.endswith("_identity")})
    warnings = []
    if "sensitive_payload_file" in before["metadata_leaks"]:
        warnings.append("sensitive payload files kept -- "
                        "remove them from the package, "
                        "scrubbing metadata does not unship "
                        "a secret")
    if "setuid_or_setgid_files" in before["metadata_leaks"]:
        warnings.append("setuid/setgid bits kept -- review "
                        "whether the payload needs them")
    if "script_network_fetch" in before["metadata_leaks"]:
        warnings.append("maintainer-script network fetches "
                        "kept -- review what install time "
                        "downloads")
    if "symlink_into_home_directory" in \
            before["metadata_leaks"]:
        warnings.append("symlink into a home directory kept "
                        "(target is payload) -- repoint it "
                        "before sharing")
    warnings.append("payload binaries/scripts are not "
                    "cleaned by scrubbing container metadata")
    verdict = ("clean" if after["share_gate"] in (
        "clean_to_share", "share_with_note") and identical
        and not warnings[:-1] else "inspect_output")
    return {"verdict": verdict, "payload_identical": identical,
            "properties_dropped": dropped,
            "share_gate_before": before["share_gate"],
            "share_gate_after": after["share_gate"],
            "leaks_before": before["metadata_leaks"],
            "leaks_after": after["metadata_leaks"],
            "warnings": warnings}

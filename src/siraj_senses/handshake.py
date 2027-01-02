"""Registry handshake rehearsal: prove the listing before it exists.

The official MCP Registry is a metaregistry: it stores a
``server.json`` pointer at a package on PyPI/npm/OCI, verifies the
namespace (``io.github.<user>/...`` via GitHub auth) and package
ownership (for PyPI, an ``mcp-name:`` marker in the package README;
for OCI, the ``io.modelcontextprotocol.server.name`` image label),
and indexers then handshake the installed server with
``initialize`` + ``tools/list``. Every one of those steps can fail
on publish day for a reason that was knowable months earlier:
description over the 100-character ceiling, ``server.json``
version drifted from ``pyproject.toml``, missing ownership marker,
a tool with no description or a malformed ``inputSchema``.

This module rehearses all of it locally, stdlib only, while the
package gate is still shut: ``validate_server_json`` locks the
manifest to the package (name shape, description ceiling, version
in three places, and either the oci/stdio GHCR entry with its
Dockerfile ownership label or the pypi/stdio/uvx entry with its
``mcp`` positional argument and README marker), and
``rehearse_registry_handshake``
spawns the real stdio server exactly as an indexer would and
asserts the replies. Nothing here publishes anything; it makes
publish day a formality instead of a first attempt.

Honest scope: this validates against the rules the registry
documents (schema 2025-12-11), not against the live registry --
only a real submission proves acceptance, and the report says
``published: False`` so a green rehearsal is never dressed up
as a listing.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

from . import __version__

SERVER_NAME = "io.github.badrafinds/siraj-senses"
_NAME_RE = re.compile(r"^[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+$")
_VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"', re.M)


def _pyproject_version(root):
    text = (pathlib.Path(root) / "pyproject.toml").read_text(
        encoding="utf-8")
    match = _VERSION_RE.search(text)
    return match.group(1) if match else None


def validate_server_json(root):
    """Check the draft ``server.json`` against the package.

    Returns ``{"ok": bool, "errors": [...], "published": False}``;
    bad input is reported, never raised, so CI shows every drift
    at once instead of the first one.
    """
    root = pathlib.Path(root)
    errors = []
    try:
        manifest = json.loads(
            (root / "server.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"ok": False, "published": False,
                "errors": [f"server.json unreadable: {e}"]}
    name = manifest.get("name", "")
    if not _NAME_RE.match(name or ""):
        errors.append(f"name {name!r} is not namespace/identifier")
    if name != SERVER_NAME:
        errors.append(f"name {name!r} != {SERVER_NAME!r}")
    description = manifest.get("description", "")
    if not 1 <= len(description) <= 100:
        errors.append(
            f"description is {len(description)} chars, ceiling 100")
    package_version = _pyproject_version(root)
    for label, value in (("server.json version",
                          manifest.get("version")),
                         ("pyproject version", package_version),
                         ("__version__", __version__)):
        if value != package_version:
            errors.append(f"{label} {value!r} != "
                          f"pyproject {package_version!r}")
    packages = manifest.get("packages") or []
    if len(packages) != 1:
        errors.append(f"expected 1 package entry, got {len(packages)}")
    else:
        pkg = packages[0]
        if (pkg.get("transport") or {}).get("type") != "stdio":
            errors.append("transport.type must be 'stdio'")
        if pkg.get("registryType") == "oci":
            want = ("ghcr.io/badrafinds/siraj-senses:"
                    + str(package_version))
            if pkg.get("identifier") != want:
                errors.append(f"identifier must be {want!r}")
            try:
                dockerfile = (root / "Dockerfile").read_text(
                    encoding="utf-8")
            except OSError:
                dockerfile = ""
            label = ("io.modelcontextprotocol.server.name="
                     f'"{SERVER_NAME}"')
            if label not in dockerfile:
                errors.append("Dockerfile lacks the OCI ownership "
                              f"label {label!r}")
        elif pkg.get("registryType") == "pypi":
            if pkg.get("identifier") != "siraj-senses":
                errors.append("identifier must be 'siraj-senses'")
            if pkg.get("version") != package_version:
                errors.append("package version drifted from pyproject")
            if pkg.get("runtimeHint") != "uvx":
                errors.append("runtimeHint must be 'uvx' for PyPI")
            args = pkg.get("packageArguments") or []
            if not any(a.get("type") == "positional"
                       and a.get("value") == "mcp" for a in args):
                errors.append("packageArguments must pass positional "
                              "'mcp' (uvx siraj-senses mcp starts "
                              "the server)")
            try:
                readme = (root / "README.md").read_text(
                    encoding="utf-8")
            except OSError:
                readme = ""
            if f"mcp-name: {SERVER_NAME}" not in readme:
                errors.append("README lacks the PyPI ownership "
                              f"marker 'mcp-name: {SERVER_NAME}'")
        else:
            errors.append("registryType must be 'oci' or 'pypi'")
    return {"ok": not errors, "published": False, "errors": errors,
            "name": name, "version": manifest.get("version")}


def rehearse_registry_handshake(root=None, timeout=30):
    """Spawn the stdio server as a registry indexer would.

    Sends ``initialize`` (protocol 2025-03-26), the
    ``notifications/initialized`` notification, then ``tools/list``;
    asserts the protocol echo, server identity/version, and that
    every tool carries a unique name, a description and an object
    ``inputSchema``. No shell, fixed argv, bounded by ``timeout``.
    """
    env = dict(os.environ)
    if root is not None:
        src = pathlib.Path(root) / "src"
        if src.is_dir():
            env["PYTHONPATH"] = str(src)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "registry-rehearsal",
                                   "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list",
         "params": {}},
    ]
    errors = []
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "siraj_senses.cli", "mcp"],
            input="\n".join(json.dumps(r) for r in requests) + "\n",
            capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "published": False, "tools": 0,
                "errors": [f"server did not answer: {e}"]}
    replies = {}
    for line in proc.stdout.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            errors.append(f"non-JSON line on stdout: {line[:60]!r}")
            continue
        if "id" in message:
            replies[message["id"]] = message
    init = (replies.get(1) or {}).get("result") or {}
    if init.get("protocolVersion") != "2025-03-26":
        errors.append("initialize did not echo protocolVersion")
    info = init.get("serverInfo") or {}
    if info.get("name") != "siraj-senses":
        errors.append(f"serverInfo.name {info.get('name')!r}")
    if info.get("version") != __version__:
        errors.append(f"serverInfo.version {info.get('version')!r} "
                      f"!= __version__ {__version__!r}")
    tools = ((replies.get(2) or {}).get("result") or {}).get(
        "tools") or []
    names = [t.get("name") for t in tools]
    if len(names) != len(set(names)):
        errors.append("duplicate tool names in tools/list")
    for tool in tools:
        if not tool.get("description"):
            errors.append(f"tool {tool.get('name')!r} has no "
                          "description")
        schema = tool.get("inputSchema") or {}
        if schema.get("type") != "object":
            errors.append(f"tool {tool.get('name')!r} inputSchema "
                          "is not an object schema")
    if not tools:
        errors.append("tools/list returned no tools")
    return {"ok": not errors, "published": False,
            "tools": len(tools), "errors": errors,
            "protocolVersion": init.get("protocolVersion"),
            "serverInfo": info}

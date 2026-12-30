"""Example 85: registry handshake rehearsal.

The MCP Registry listing cannot exist until the package is on
PyPI, but every failure that would greet publish day -- version
drift, an over-long description, a missing ownership marker, a
tool an indexer would reject -- is knowable now. This rehearses
the manifest checks and the indexer handshake against the real
stdio server, and says plainly that nothing is published yet.
"""
import pathlib

from siraj_senses.handshake import (rehearse_registry_handshake,
                                    validate_server_json)

root = pathlib.Path(__file__).resolve().parent.parent
manifest = validate_server_json(root)
handshake = rehearse_registry_handshake(root)
print(f"server.json ok: {manifest['ok']} "
      f"({manifest['name']} {manifest['version']})")
print(f"handshake ok: {handshake['ok']} "
      f"({handshake['tools']} tools, "
      f"protocol {handshake['protocolVersion']})")
print(f"published: {manifest['published']} -- rehearsal only, "
      "the PyPI gate comes first")
assert manifest["ok"] and handshake["ok"]

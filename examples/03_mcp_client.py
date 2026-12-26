"""Example 3 — talk to the MCP stdio server like an agent client.

Spawns `python -m siraj_senses.cli mcp`, does the JSON-RPC handshake,
lists tools, calls senses_vad on the committed WAV fixture (stdlib
energy fallback if Silero is not installed). Zero dependencies.
Run from the repo root:

    PYTHONPATH=src python3 examples/03_mcp_client.py
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).parents[1]
env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
proc = subprocess.Popen(
    [sys.executable, "-m", "siraj_senses.cli", "mcp"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)


def rpc(method, params=None, id=None):
    msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if id is not None:
        msg["id"] = id
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    if id is None:
        return None
    return json.loads(proc.stdout.readline())


init = rpc("initialize", {"protocolVersion": "2024-11-05",
                          "capabilities": {},
                          "clientInfo": {"name": "example", "version": "1"}},
           id=1)
print("server:", init["result"]["serverInfo"])
rpc("notifications/initialized")
tools = rpc("tools/list", id=2)["result"]["tools"]
print("tools:", [t["name"] for t in tools])
call = rpc("tools/call", {
    "name": "senses_vad",
    "arguments": {"audio_path": str(ROOT / "tests/fixtures/tone.wav")}},
    id=3)
result = call["result"]["structuredContent"]
print("vad events:", [(e["start"], e["end"], e["source"])
                      for e in result["events"]])
assert len(result["events"]) == 1
proc.stdin.close()
proc.wait(timeout=10)
print("OK: MCP handshake + tools/list + senses_vad over stdio")

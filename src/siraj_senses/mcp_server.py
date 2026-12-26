"""MCP stdio server: JSON-RPC 2.0 over stdin/stdout, stdlib only.

Wraps tools.dispatch so any MCP client can use the senses without
in-process imports. One JSON message per line (the MCP stdio framing).
Honest by construction: tool errors come back as isError results with
the dispatcher's hint, protocol errors as JSON-RPC errors, and bad
input never crashes the loop — the server answers and keeps serving.
"""
import json, sys
from . import __version__
from .tools import dispatch, tool_schemas

PROTOCOL_VERSION = "2024-11-05"

# JSON-RPC 2.0 error codes.
PARSE_ERROR, INVALID_REQUEST = -32700, -32600
METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32601, -32602, -32603


def _result(msg_id, result):
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id, code, message):
    return {"jsonrpc": "2.0", "id": msg_id,
            "error": {"code": code, "message": message}}


def _initialize(params):
    # Echo the client's protocol version when offered (MCP negotiation:
    # server replies with a version it supports; ours is additive-only,
    # so the client's version is safe), else our default.
    version = params.get("protocolVersion") or PROTOCOL_VERSION
    return {"protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "siraj-senses", "version": __version__}}


def _call_tool(params):
    name = params.get("name")
    if not isinstance(name, str) or not name:
        raise ValueError("tools/call requires params.name (string)")
    args = params.get("arguments") or {}
    if not isinstance(args, dict):
        raise ValueError("tools/call params.arguments must be an object")
    out = dispatch(name, args)
    return {"content": [{"type": "text",
                          "text": json.dumps(out, indent=2)}],
            "structuredContent": out,
            "isError": isinstance(out, dict) and "error" in out}


_METHODS = {
    "initialize": _initialize,
    "ping": lambda params: {},
    "tools/list": lambda params: {"tools": tool_schemas()},
    "tools/call": _call_tool,
}


def handle(message):
    """One decoded JSON-RPC message -> response dict, or None.

    None means notification (no id): never reply, per JSON-RPC and MCP
    (e.g. notifications/initialized). Batches return a list.
    """
    if isinstance(message, list):  # JSON-RPC batch
        if not message:
            return _error(None, INVALID_REQUEST, "empty batch")
        replies = [r for r in (handle(m) for m in message) if r is not None]
        return replies or None
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" \
            or not isinstance(message.get("method"), str):
        msg_id = message.get("id") if isinstance(message, dict) else None
        return _error(msg_id, INVALID_REQUEST,
                      "expected a JSON-RPC 2.0 request object")
    msg_id = message.get("id")
    if "id" not in message:  # notification: act silently, never reply
        return None
    handler = _METHODS.get(message["method"])
    if handler is None:
        return _error(msg_id, METHOD_NOT_FOUND,
                      f"no method {message['method']!r}")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        return _error(msg_id, INVALID_PARAMS, "params must be an object")
    try:
        return _result(msg_id, handler(params))
    except ValueError as e:
        return _error(msg_id, INVALID_PARAMS, str(e))
    except Exception as e:  # never crash on a tool's bad day
        return _error(msg_id, INTERNAL_ERROR, f"{type(e).__name__}: {e}")


def handle_line(line):
    """One raw stdin line -> raw response line, or None (blank/notification)."""
    line = line.strip()
    if not line:
        return None
    try:
        message = json.loads(line)
    except ValueError:
        return json.dumps(_error(None, PARSE_ERROR, "invalid JSON"))
    reply = handle(message)
    return None if reply is None else json.dumps(reply)


def serve_stdio(stdin=None, stdout=None):
    """Serve until EOF. Returns 0; stdout carries protocol only."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        reply = handle_line(line)
        if reply is not None:
            stdout.write(reply + "\n")
            stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(serve_stdio())

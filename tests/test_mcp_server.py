import io, json, os, pathlib, subprocess, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import __version__
from siraj_senses.mcp_server import handle, handle_line, serve_stdio

def req(method, params=None, msg_id=1):
    m = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        m["params"] = params
    return m

class McpHandle(unittest.TestCase):
    def test_initialize_echoes_version_and_names_server(self):
        r = handle(req("initialize", {"protocolVersion": "2025-03-26",
                                      "capabilities": {},
                                      "clientInfo": {"name": "t",
                                                     "version": "0"}}))
        self.assertEqual(r["id"], 1)
        self.assertEqual(r["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(r["result"]["serverInfo"],
                         {"name": "siraj-senses", "version": __version__})
        self.assertIn("tools", r["result"]["capabilities"])
    def test_initialize_without_params_uses_default(self):
        r = handle(req("initialize"))
        self.assertTrue(r["result"]["protocolVersion"])
    def test_ping(self):
        self.assertEqual(handle(req("ping", {}, msg_id="x")),
                         {"jsonrpc": "2.0", "id": "x", "result": {}})
    def test_tools_list_matches_schemas(self):
        tools = handle(req("tools/list"))["result"]["tools"]
        self.assertEqual({t["name"] for t in tools},
            {"senses_look", "senses_image_facts", "senses_strip_image", "senses_audio_facts", "senses_strip_audio","senses_video_facts","senses_strip_video","senses_archive_facts","senses_strip_archive","senses_tar_facts","senses_strip_tar","senses_sqlite_facts","senses_strip_sqlite","senses_font_facts","senses_strip_font","senses_sevenzip_facts","senses_strip_sevenzip","senses_rar_facts","senses_strip_rar","senses_iso_facts","senses_strip_iso","senses_elf_facts","senses_strip_elf","senses_pe_facts","senses_strip_pe","senses_macho_facts","senses_strip_macho","senses_deb_facts","senses_strip_deb","senses_rpm_facts","senses_strip_rpm","senses_share_check","senses_context_carry","senses_document_facts", "senses_listen", "senses_speak", "senses_voices",
             "senses_fuse", "senses_turn_check", "senses_doctor", "senses_credibility", "senses_record_outcome", "senses_reconcile", "senses_readback", "senses_identifier_check", "senses_identifier_readback", "senses_replay", "senses_read_document","senses_vad","senses_stream_listen"})
        for t in tools:
            self.assertEqual(t["inputSchema"]["type"], "object")
    def test_tools_call_doctor(self):
        r = handle(req("tools/call", {"name": "senses_doctor",
                                      "arguments": {}}))["result"]
        self.assertFalse(r["isError"])
        self.assertEqual(len(r["structuredContent"]["adapters"]), 7)
        self.assertEqual(json.loads(r["content"][0]["text"]),
                         r["structuredContent"])
    def test_tools_call_fuse_no_models(self):
        events = [{"modality": "ocr", "label": "text", "confidence": 0.98,
                   "text": "Total 4,900 DZD", "bbox": [0.2, 0.7, 0.6, 0.8]}]
        r = handle(req("tools/call", {"name": "senses_fuse",
                                      "arguments": {"events": events}}))
        self.assertFalse(r["result"]["isError"])
        self.assertEqual(r["result"]["structuredContent"]
                         ["summary"]["read_text"], "Total 4,900 DZD")
    def test_tool_error_is_iserror_not_crash(self):
        # Unknown tool and the speak license gate are data, not fakes.
        for args in ({"name": "senses_smell", "arguments": {}},
                     {"name": "senses_speak",
                      "arguments": {"text": "hi", "voice_path": "v.onnx",
                                    "out_wav": "o.wav"}}):
            r = handle(req("tools/call", args))["result"]
            self.assertTrue(r["isError"])
            self.assertIn("error", r["structuredContent"])
    def test_notification_gets_no_reply(self):
        self.assertIsNone(handle({"jsonrpc": "2.0",
                                  "method": "notifications/initialized"}))
        self.assertIsNone(handle_line(
            '{"jsonrpc":"2.0","method":"notifications/cancelled",'
            '"params":{"requestId":1}}'))
    def test_unknown_method(self):
        r = handle(req("resources/list"))
        self.assertEqual(r["error"]["code"], -32601)
        self.assertEqual(r["id"], 1)
    def test_invalid_params(self):
        for params in ({"arguments": {}},                 # no name
                       {"name": "senses_doctor",
                        "arguments": [1, 2]},              # args not object
                       "not-an-object"):
            r = handle(req("tools/call", params))
            self.assertEqual(r["error"]["code"], -32602, params)
    def test_invalid_request_and_parse_error(self):
        for bad in ({"id": 1, "method": "ping"},          # no jsonrpc
                    {"jsonrpc": "2.0", "id": 1},          # no method
                    "hello", 42, None):
            r = handle(bad)
            self.assertEqual(r["error"]["code"], -32600, bad)
        r = json.loads(handle_line("{not json"))
        self.assertEqual(r["error"]["code"], -32700)
        self.assertIsNone(r["id"])
        self.assertIsNone(handle_line("   "))
    def test_batch_skips_notifications(self):
        r = handle([req("ping", {}, 1),
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    req("tools/list", {}, 2)])
        self.assertEqual([x["id"] for x in r], [1, 2])
        self.assertEqual(handle([])["error"]["code"], -32600)

class McpStdio(unittest.TestCase):
    def test_serve_stdio_in_process_survives_garbage(self):
        lines = "\n".join([
            json.dumps(req("initialize", {"protocolVersion": "2024-11-05"})),
            '{"jsonrpc":"2.0","method":"notifications/initialized"}',
            "garbage, not json",
            json.dumps(req("tools/call",
                           {"name": "senses_doctor", "arguments": {}}, 2)),
            json.dumps(req("ping", {}, 3)),
        ]) + "\n"
        out = io.StringIO()
        self.assertEqual(serve_stdio(io.StringIO(lines), out), 0)
        replies = [json.loads(l) for l in out.getvalue().splitlines()]
        # notification silent; parse error answered; loop kept serving.
        self.assertEqual([r.get("id") for r in replies], [1, None, 2, 3])
        self.assertEqual(replies[1]["error"]["code"], -32700)
        self.assertFalse(replies[2]["result"]["isError"])
    def test_subprocess_stdio_smoke(self):
        root = pathlib.Path(__file__).parents[1]
        env = {**os.environ, "PYTHONPATH": str(root / "src")}
        payload = "\n".join([
            json.dumps(req("initialize", {"protocolVersion": "2024-11-05"})),
            '{"jsonrpc":"2.0","method":"notifications/initialized"}',
            json.dumps(req("tools/list", {}, 2)),
        ]) + "\n"
        p = subprocess.run([sys.executable, "-m", "siraj_senses.cli", "mcp"],
                           input=payload, capture_output=True, text=True,
                           timeout=30, env=env, cwd=root)
        self.assertEqual(p.returncode, 0, p.stderr)
        replies = [json.loads(l) for l in p.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2])
        self.assertEqual(len(replies[1]["result"]["tools"]), 50)

if __name__ == "__main__":
    unittest.main()

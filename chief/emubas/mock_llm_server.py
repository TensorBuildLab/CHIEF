"""Tiny OpenAI-compatible mock (/v1/chat/completions) that replays a scripted tool-call plan, to test llm_demo.py
plumbing without a real model.   python mock_llm_server.py --port 18080
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

PLAN = [
    ("get_alarms", {}),
    ("list_equipment", {"type": "AHU"}),
    ("read_points", {"points": ["AHU-1/SA-T", "AHU-1/SA-T-SP", "AHU-1/SF-STS"]}),
    ("get_trend", {"points": ["AHU-1/SA-T"], "hours": 2, "step_minutes": 30}),
    ("write_point", {"point": "ZN-Core_mid/CLG-SP", "value": 22}),
    ("write_point", {"point": "AHU-1/SA-T-SP", "value": 12.5, "duration_hours": 2}),
    ("submit_diagnosis", {"equipment": "AHU-1", "fault_type": "no_fault", "evidence": ["AHU-1/SA-T"], "confidence": 0.3}),
    ("finish", {"summary": "mock"}),
]


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        n_tool = sum(1 for m in body["messages"] if m["role"] == "tool")
        name, args = PLAN[min(n_tool, len(PLAN) - 1)]
        msg = {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call_{n_tool}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
        out = json.dumps({"choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18080)
    a = ap.parse_args()
    assert a.port != 8011, "8011 is reserved"
    HTTPServer(("127.0.0.1", a.port), H).serve_forever()

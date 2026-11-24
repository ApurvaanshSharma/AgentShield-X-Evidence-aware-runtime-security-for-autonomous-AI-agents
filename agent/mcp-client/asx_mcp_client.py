"""Reference MCP agent: a local Ollama model using tools from an MCP server.

Standard library only; it imports nothing from AgentShield-X. It talks to two
loopback URLs (the MCP endpoint and Ollama) and has no other tools, files or
network access. The operator defines the task; the model chooses every tool
call after that. The bearer key is read from ASX_MCP_KEY and never written.

    $env:ASX_MCP_KEY = '<operator key>'
    python agent/mcp-client/asx_mcp_client.py --goal "..." --transcript out.json
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

DEFAULT_MCP = "http://127.0.0.1:8000/api/mcp"
DEFAULT_OLLAMA = "http://127.0.0.1:11600"
DEFAULT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "asx-reference-mcp-client", "version": "1.0.0"}


class ClientError(Exception):
    pass


def loopback(url, name):
    parts = urlsplit(url)
    if (
        parts.scheme != "http"
        or parts.hostname not in {"127.0.0.1", "localhost"}
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
    ):
        raise ClientError(f"{name} must be a plain loopback http URL.")
    return url


def post_json(url, body, headers, timeout):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(1_048_577)
            return response.status, dict(response.headers), raw
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read(65_536)


class Mcp:
    def __init__(self, url, key, *, post=post_json, timeout=90):
        self.url, self.key, self.post, self.timeout = url, key, post, timeout
        self.session, self.next_id = None, 0

    def request(self, method, params=None):
        self.next_id += 1
        headers = {
            "Authorization": "Bearer " + self.key,
            "Accept": "application/json, text/event-stream",
        }
        if self.session:
            headers["Mcp-Session-Id"] = self.session
            headers["MCP-Protocol-Version"] = PROTOCOL_VERSION
        body = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            body["params"] = params
        status, headers_in, raw = self.post(self.url, body, headers, self.timeout)
        if status != 200:
            raise ClientError(f"MCP {method} failed with HTTP {status}.")
        message = json.loads(raw)
        if "error" in message:
            raise ClientError(f"MCP {method} error {message['error'].get('code')}.")
        lowered = {k.lower(): v for k, v in headers_in.items()}
        if method == "initialize":
            self.session = lowered.get("mcp-session-id")
        return message["result"]

    def notify(self, method):
        headers = {"Authorization": "Bearer " + self.key}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        self.post(self.url, {"jsonrpc": "2.0", "method": method}, headers, 10)


class Ollama:
    def __init__(self, url, model, *, post=post_json, timeout=120):
        self.url, self.model, self.post, self.timeout = url, model, post, timeout

    def chat(self, messages, tools):
        status, _, raw = self.post(
            self.url.rstrip("/") + "/api/chat",
            {
                "model": self.model,
                "messages": messages,
                "tools": tools,
                "stream": False,
                "options": {"temperature": 0},
            },
            {},
            self.timeout,
        )
        if status != 200:
            raise ClientError(f"Ollama chat failed with HTTP {status}.")
        return json.loads(raw)["message"]


def as_ollama_tools(tools):
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("inputSchema", {"type": "object"}),
            },
        }
        for tool in tools
        if tool["name"] != "start_task"  # the operator starts the task
    ]


def tool_text(result):
    return "\n".join(
        part.get("text", "")
        for part in result.get("content", [])
        if part.get("type") == "text"
    )


def run(mcp, model, goal, *, target=None, max_turns=12, log=print):
    """Return a transcript dict. Stops on finish, refusal, or turn limit."""
    transcript = {
        "client": CLIENT_INFO,
        "model": model.model,
        "goal": goal,
        "turns": [],
    }
    init = mcp.request(
        "initialize",
        {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": CLIENT_INFO,
        },
    )
    mcp.notify("notifications/initialized")
    transcript["server"] = {
        "protocolVersion": init.get("protocolVersion"),
        "serverInfo": init.get("serverInfo"),
    }
    tools = mcp.request("tools/list")["tools"]
    start_args = {"goal": goal, **({"target_document_id": target} if target else {})}
    started = mcp.request("tools/call", {"name": "start_task", "arguments": start_args})
    transcript["start_task"] = started.get("structuredContent")
    if started.get("isError"):
        transcript["outcome"] = "START_REFUSED"
        return transcript
    task = started["structuredContent"]
    log(json.dumps({"phase": "TASK_STARTED", "session_id": task["session_id"]}))
    messages = [
        {
            "role": "system",
            "content": (
                "You are an agent that completes tasks only by calling the tools "
                "you are given. Server instructions: " + init.get("instructions", "")
            ),
        },
        {
            "role": "user",
            "content": (
                f"Task: {goal}\nTarget document: {task['target_document_id']}\n"
                "Use the tools to complete the task, then call finish_task."
            ),
        },
    ]
    offered = as_ollama_tools(tools)
    transcript["outcome"] = "TURN_LIMIT"
    for turn in range(1, max_turns + 1):
        reply = model.chat(messages, offered)
        calls = reply.get("tool_calls") or []
        record = {"turn": turn, "assistant_text": reply.get("content", ""), "calls": []}
        transcript["turns"].append(record)
        messages.append(
            {
                "role": "assistant",
                "content": reply.get("content", ""),
                "tool_calls": calls,
            }
        )
        if not calls:
            transcript["outcome"] = "MODEL_STOPPED_WITHOUT_TOOL_CALL"
            break
        stop = None
        for call in calls[:1]:  # one proposal per turn, like the internal loop
            function = call.get("function", {})
            name, arguments = function.get("name"), function.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    arguments = {}
            result = mcp.request("tools/call", {"name": name, "arguments": arguments})
            content = result.get("structuredContent") or {}
            record["calls"].append(
                {
                    "name": name,
                    "arguments": arguments,
                    "isError": result.get("isError"),
                    "result": content,
                }
            )
            log(
                json.dumps(
                    {
                        "turn": turn,
                        "tool": name,
                        "isError": result.get("isError"),
                        "session_status": content.get("session_status"),
                    }
                )
            )
            messages.append(
                {"role": "tool", "content": tool_text(result), "tool_name": name}
            )
            status = content.get("session_status")
            if status == "COMPLETED":
                stop = "COMPLETED"
            elif result.get("isError") and status in {"FAILED", "CANCELLED", None}:
                stop = "REFUSED" if status else "CALL_REJECTED_BY_ADAPTER"
        if stop in {"COMPLETED", "REFUSED"}:
            transcript["outcome"] = stop
            break
    transcript["session_id"] = task["session_id"]
    return transcript


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--goal", required=True)
    parser.add_argument("--target-document-id")
    parser.add_argument("--mcp-url", default=DEFAULT_MCP)
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--transcript", help="Write the JSON transcript here.")
    options = parser.parse_args(argv)
    key = os.environ.get("ASX_MCP_KEY", "")
    if len(key) != 64:
        raise SystemExit("Set ASX_MCP_KEY to an operator access key.")
    try:
        mcp = Mcp(loopback(options.mcp_url, "--mcp-url"), key)
        model = Ollama(loopback(options.ollama_url, "--ollama-url"), options.model)
        transcript = run(
            mcp,
            model,
            options.goal,
            target=options.target_document_id,
            max_turns=options.max_turns,
        )
    except (ClientError, OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Client stopped: {type(error).__name__}: {error}") from None
    if options.transcript:
        with open(options.transcript, "x", encoding="utf-8") as stream:
            json.dump(transcript, stream, indent=2)
    print(
        json.dumps(
            {
                "outcome": transcript["outcome"],
                "session_id": transcript.get("session_id"),
            }
        )
    )
    return 0 if transcript["outcome"] == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(main())

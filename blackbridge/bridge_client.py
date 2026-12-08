"""Client for the in-Resolve Lua bridge (see bridge/resolve_bridge.lua).

Free-edition Resolve blocks external scripting, so we cannot call the API
directly. Instead we exchange files with a Lua script running INSIDE Resolve:
we write a request as a Lua table literal, the bridge executes it against the
live `resolve` object and writes back a JSON response.
"""

from __future__ import annotations

import json
import os
import time
import uuid


class BridgeError(RuntimeError):
    """The bridge executed the request but reported a failure."""


class BridgeTimeout(RuntimeError):
    """The bridge did not respond in time (likely not running inside Resolve)."""


def _lua(value) -> str:
    """Serialize a Python value to a Lua literal."""
    if value is None:
        return "nil"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        s = (value.replace("\\", "\\\\").replace('"', '\\"')
                   .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))
        return f'"{s}"'
    if isinstance(value, (list, tuple)):
        return "{" + ",".join(_lua(v) for v in value) + "}"
    if isinstance(value, dict):
        parts = []
        for k, v in value.items():
            if isinstance(k, str) and k.isidentifier():
                parts.append(f"{k}={_lua(v)}")
            else:
                parts.append(f"[{_lua(k)}]={_lua(v)}")
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"cannot serialize {type(value)!r} to Lua")


# Channel protocol version — must match PROTO in bridge/resolve_bridge.lua.
# Bumping isolates the channel from any stale bridge instance polling an older
# filename (so a rogue old bridge can't steal requests).
PROTO = "v2"


class BridgeClient:
    def __init__(self, bridge_dir: str | None = None):
        self.dir = bridge_dir or os.path.expanduser("~/.davinci-mcp-bridge")
        self.req = os.path.join(self.dir, f"req.{PROTO}")
        self.res = os.path.join(self.dir, f"res.{PROTO}")

    def call(self, op: str, timeout: float = 15.0, **args):
        """Send one RPC to the bridge and return its result.

        Raises BridgeTimeout if the bridge is not running, BridgeError if the
        operation failed inside Resolve.
        """
        os.makedirs(self.dir, exist_ok=True)
        # Drop any stale response so we only read a fresh one.
        try:
            os.remove(self.res)
        except FileNotFoundError:
            pass

        request = {"id": uuid.uuid4().hex, "op": op, "args": args}
        text = "return " + _lua(request)

        tmp = self.req + ".tmp"
        with open(tmp, "w") as f:
            f.write(text)
        os.replace(tmp, self.req)  # atomic publish

        deadline = time.time() + timeout
        while time.time() < deadline:
            if os.path.exists(self.res):
                time.sleep(0.02)  # let the writer finish
                try:
                    with open(self.res, "rb") as f:
                        raw_bytes = f.read()
                    os.remove(self.res)
                except FileNotFoundError:
                    continue
                # Resolve returns some localized strings (e.g. clip "Type")
                # in the app's UI-language 8-bit encoding (Latin-1 observed
                # on pt-PT), not UTF-8. The Lua JSON encoder passes bytes
                # through unchanged, so decode leniently instead of failing.
                try:
                    raw = raw_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    raw = raw_bytes.decode("latin-1")
                if not raw.strip():
                    continue
                resp = json.loads(raw)
                if not resp.get("ok"):
                    raise BridgeError(resp.get("error", "unknown bridge error"))
                return resp.get("result")
            time.sleep(0.02)

        raise BridgeTimeout(
            f"bridge did not respond to op={op!r} within {timeout}s. "
            f"Is resolve_bridge.lua running inside Resolve? (dir={self.dir})"
        )

    def is_alive(self) -> bool:
        try:
            return self.call("ping", timeout=3.0) == "pong"
        except (BridgeTimeout, BridgeError):
            return False

"""Guards for the Hermes plugin package in ``hermes-plugin/``.

The Hermes plugin catalog installs ``hermes-plugin/`` at a pinned commit, so
what ships to Hermes users is exactly what is checked in there. Three things
are held here:

1. **The skills copy is current.** ``hermes-plugin/skills/`` is generated from
   ``skills/`` by ``tools/build_hermes_plugin.py``; a skill edit without a
   rebuild fails here instead of shipping a stale copy.
2. **The MCP server is pinned and gated.** ``mcp.json`` runs an exact
   ``lightning-enable-mcp==X.Y.Z`` (never a floating version, which would let a
   new PyPI release reach users without a catalog review), and ``plugin.json``
   asks Hermes to treat that server as ``untrusted`` so every paying call needs
   a person.
3. **No secret ever lives in the package.** Every ``env`` value forwards a
   variable from the user's own environment (``"NAME": "${NAME}"``).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = REPO_ROOT / "hermes-plugin"


def _load(name: str) -> dict:
    return json.loads((PLUGIN_DIR / name).read_text(encoding="utf-8"))


def test_skills_copy_is_current():
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "build_hermes_plugin.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_server_is_pinned_to_an_exact_version():
    servers = _load("mcp.json")["mcpServers"]
    assert list(servers) == ["lightning-enable"]
    server = servers["lightning-enable"]
    assert server["type"] == "stdio"
    assert server["command"] == "uvx"
    assert len(server["args"]) == 1
    assert re.fullmatch(r"lightning-enable-mcp==\d+\.\d+\.\d+", server["args"][0])


def test_readme_names_the_pinned_version():
    pin = _load("mcp.json")["mcpServers"]["lightning-enable"]["args"][0]
    readme = (PLUGIN_DIR / "README.md").read_text(encoding="utf-8")
    assert pin in readme


def test_env_only_forwards_user_variables():
    env = _load("mcp.json")["mcpServers"]["lightning-enable"]["env"]
    assert env
    for key, value in env.items():
        assert re.fullmatch(r"[A-Z][A-Z0-9_]*", key)
        assert value == "${%s}" % key


def test_server_asks_before_every_call():
    manifest = _load("plugin.json")
    assert manifest["name"] == "lightning-enable"
    servers = manifest["extensions"]["com.nousresearch.hermes"]["servers"]
    assert servers["lightning-enable"]["trust"] == "untrusted"
    # setup_wallet may wait up to 120 s for a wallet approval.
    assert servers["lightning-enable"]["timeout"] >= 150

"""The merchant-key boundary for shell actions.

The Lightning Enable MCP server loads the merchant API key itself (from its own
environment or its own config file); that is the server's business and nothing
here changes it. The skills' shell paths are different: a script or an inline
command runs as a separate shell action, outside the MCP and outside the
host's MCP tool approvals. Those paths must never go looking for a credential
on their own. They take the key only from one variable the operator sets for
that shell process, ``LIGHTNING_ENABLE_SHELL_API_KEY``, and refuse -- before any
network call -- when it is absent.

What is pinned here:

1. ``claim.sh status`` and every key-gated ``verify.sh`` subcommand refuse
   without the variable, even when ``config.json``, a ``claim-*.key`` file, or
   ``LE_KEY_FILE`` would have supplied a key before. No ``curl`` runs.
2. With the variable set, the normal operation still works, and the key goes to
   ``curl`` on stdin only: never in its arguments, never in the output.
3. A value carrying a line break is refused (it would forge a second header).
4. No shipped skill text tells the agent to read a key out of a file.
5. Hermes users are pointed at the plugin's bundled, pinned server, and shell
   actions are described as separate from MCP tool approvals.

Every key below is a dummy; ``curl`` is a fake on ``PATH``; nothing touches the
network.
"""
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS = REPO_ROOT / "skills"
CLAIM = SKILLS / "sell-with-lightning-address" / "scripts" / "claim.sh"
VERIFY = SKILLS / "verify-producer" / "scripts" / "verify.sh"
ACCOUNT = SKILLS / "lightning-enable-account" / "SKILL.md"
SELL = SKILLS / "sell-with-lightning-address" / "SKILL.md"
VERIFY_SKILL = SKILLS / "verify-producer" / "SKILL.md"
WALLET = SKILLS / "agent-wallet-setup" / "SKILL.md"
PLUGIN_README = REPO_ROOT / "hermes-plugin" / "README.md"

ENV_NAME = "LIGHTNING_ENABLE_SHELL_API_KEY"
SHELL_KEY = "le_dummy_shell_key_0123456789"
FILE_KEY = "le_dummy_file_key_should_never_be_read"

BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(BASH is None, reason="bash not available")

FAKE_CURL = r"""#!/usr/bin/env bash
# Stands in for curl: logs arguments and stdin, writes a canned body to -o.
out=""; prev=""
for a in "$@"; do case "$prev" in -o) out="$a";; esac; prev="$a"; done
echo "$*" >> "$FAKE_DIR/args.log"
cat >> "$FAKE_DIR/stdin.log"
[ -n "$out" ] && cp "$FAKE_DIR/body" "$out"
printf '200'
"""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class Sandbox:
    """A disposable HOME-like tree with decoy credential files and a fake curl."""

    def __init__(self, root: Path):
        self.root = root
        self.fake = root / "fake"
        self.bin = root / "bin"
        self.config = root / "lightning-enable"
        for d in (self.fake, self.bin, self.config):
            d.mkdir()
        curl = self.bin / "curl"
        curl.write_text(FAKE_CURL, encoding="utf-8", newline="\n")
        curl.chmod(curl.stat().st_mode | stat.S_IEXEC)
        (self.fake / "body").write_text('{"ok":true,"proxyId":"p-1","verified":false}', encoding="utf-8")
        # Decoys: every place the scripts used to look for a key.
        (self.config / "config.json").write_text(
            '{"lightningEnableApiKey":"%s"}' % FILE_KEY, encoding="utf-8"
        )
        self.key_file = self.config / "claim-p-1.key"
        self.key_file.write_text(FILE_KEY + "\n", encoding="utf-8")

    @property
    def calls(self) -> list[str]:
        log = self.fake / "args.log"
        return read(log).splitlines() if log.exists() else []

    @property
    def stdin_log(self) -> str:
        log = self.fake / "stdin.log"
        return read(log) if log.exists() else ""

    def run(self, script: Path, *args: str, env_extra: dict | None = None):
        env = os.environ.copy()
        for name in (ENV_NAME, "LE_KEY_FILE", "LIGHTNING_ENABLE_API_KEY"):
            env.pop(name, None)
        env["PATH"] = str(self.bin) + os.pathsep + env.get("PATH", "")
        env["FAKE_DIR"] = self.fake.as_posix()
        env["HOME"] = self.root.as_posix()
        env["LE_CONFIG_DIR"] = self.config.as_posix()
        env["LE_CLAIM_DIR"] = (self.config / "claim").as_posix()
        env["LE_API_BASE"] = "https://boundary.invalid"
        env.update(env_extra or {})
        return subprocess.run(
            [BASH, script.as_posix(), *args], capture_output=True, text=True, env=env
        )


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def assert_no_secret_leak(box: Sandbox, result, *secrets: str):
    for secret in secrets:
        assert secret not in result.stdout, "a key reached stdout"
        assert secret not in result.stderr, "a key reached stderr"
        for line in box.calls:
            assert secret not in line, "a key reached curl's command line"


# --------------------------------------------------------------------------- #
# 1. No variable: refuse before any network call, whatever files exist
# --------------------------------------------------------------------------- #

@needs_bash
def test_claim_status_ignores_config_json_and_refuses_without_the_variable(box: Sandbox):
    result = box.run(CLAIM, "status")
    assert result.returncode != 0
    assert ENV_NAME in result.stderr
    assert not box.calls, "no request without an explicitly provided key"
    assert FILE_KEY not in box.stdin_log
    assert_no_secret_leak(box, result, FILE_KEY)


@needs_bash
def test_claim_status_refuses_a_key_file_argument(box: Sandbox):
    result = box.run(CLAIM, "status", box.key_file.as_posix())
    assert result.returncode != 0
    assert not box.calls
    assert FILE_KEY not in box.stdin_log
    assert_no_secret_leak(box, result, FILE_KEY)


@needs_bash
def test_claim_status_refuses_a_key_file_argument_even_with_the_variable(box: Sandbox):
    result = box.run(CLAIM, "status", box.key_file.as_posix(), env_extra={ENV_NAME: SHELL_KEY})
    assert result.returncode != 0
    assert not box.calls


@needs_bash
@pytest.mark.parametrize(
    "args",
    [
        ("state", "p-1"),
        ("token", "p-1"),
        ("token", "p-1", "--reissue"),
        ("verify", "p-1"),
        ("poll", "p-1", "1"),
        ("list", "p-1"),
    ],
    ids=lambda a: " ".join(a),
)
def test_verify_ignores_config_json_and_refuses_without_the_variable(box: Sandbox, args):
    result = box.run(VERIFY, *args)
    assert result.returncode != 0
    assert ENV_NAME in result.stderr
    assert not box.calls, "no request without an explicitly provided key"
    assert_no_secret_leak(box, result, FILE_KEY)


@needs_bash
def test_verify_refuses_le_key_file_instead_of_reading_it(box: Sandbox):
    result = box.run(VERIFY, "state", "p-1", env_extra={"LE_KEY_FILE": box.key_file.as_posix()})
    assert result.returncode != 0
    assert "LE_KEY_FILE" in result.stderr
    assert not box.calls
    assert_no_secret_leak(box, result, FILE_KEY)


@needs_bash
def test_verify_refuses_le_key_file_even_with_the_variable(box: Sandbox):
    """A leftover LE_KEY_FILE is a setup mistake; say so rather than guess."""
    result = box.run(
        VERIFY, "state", "p-1",
        env_extra={"LE_KEY_FILE": box.key_file.as_posix(), ENV_NAME: SHELL_KEY},
    )
    assert result.returncode != 0 and "LE_KEY_FILE" in result.stderr
    assert not box.calls


@needs_bash
def test_the_mcp_variable_is_not_borrowed_by_the_scripts(box: Sandbox):
    """LIGHTNING_ENABLE_API_KEY configures the MCP server; a shell action needs its own opt-in."""
    env = {"LIGHTNING_ENABLE_API_KEY": SHELL_KEY}
    for script, args in ((CLAIM, ("status",)), (VERIFY, ("state", "p-1"))):
        result = box.run(script, *args, env_extra=env)
        assert result.returncode != 0, script.name
    assert not box.calls


@needs_bash
@pytest.mark.parametrize("bad", ["le_key\nX-Injected: 1", "le_key\r", "   "], ids=["lf", "cr", "blank"])
def test_a_malformed_key_is_refused_before_any_request(box: Sandbox, bad: str):
    for script, args in ((CLAIM, ("status",)), (VERIFY, ("state", "p-1"))):
        result = box.run(script, *args, env_extra={ENV_NAME: bad})
        assert result.returncode != 0, script.name
        assert ENV_NAME in result.stderr, script.name
    assert not box.calls


# --------------------------------------------------------------------------- #
# 2. With the variable: the operation still works, the key stays off argv/output
# --------------------------------------------------------------------------- #

@needs_bash
def test_claim_status_works_with_the_variable(box: Sandbox):
    result = box.run(CLAIM, "status", env_extra={ENV_NAME: SHELL_KEY})
    assert result.returncode == 0, result.stderr
    assert len(box.calls) == 1 and "/api/producer/claim/status" in box.calls[0]
    assert "-H @-" in box.calls[0]
    assert box.stdin_log == f"X-API-Key: {SHELL_KEY}\n"
    assert "HTTP 200" in result.stdout
    assert_no_secret_leak(box, result, SHELL_KEY, FILE_KEY)


@needs_bash
@pytest.mark.parametrize(
    "args, path",
    [
        (("state", "p-1"), "/api/proxy/p-1/verification"),
        (("verify", "p-1"), "/api/proxy/p-1/verify"),
        (("list", "p-1"), "/api/proxy/p-1/manifest/settings"),
    ],
    ids=["state", "verify", "list"],
)
def test_verify_works_with_the_variable(box: Sandbox, args, path):
    result = box.run(VERIFY, *args, env_extra={ENV_NAME: SHELL_KEY})
    # The canned body answers 200 with verified:false, so verify exits 4 (not verified).
    assert result.returncode == (4 if args[0] == "verify" else 0), result.stderr
    assert box.calls, result.stderr
    assert path in box.calls[0]
    assert "-H @-" in box.calls[0]
    assert box.stdin_log.startswith(f"X-API-Key: {SHELL_KEY}\n")
    assert FILE_KEY not in box.stdin_log
    assert_no_secret_leak(box, result, SHELL_KEY, FILE_KEY)


@needs_bash
def test_verify_token_sends_the_key_on_both_calls(box: Sandbox):
    """token reads the state, then issues: two requests, each with the key on stdin only."""
    result = box.run(VERIFY, "token", "p-1", env_extra={ENV_NAME: SHELL_KEY})
    assert len(box.calls) == 2, result.stderr
    assert "/api/proxy/p-1/verification" in box.calls[0]
    assert "/api/proxy/p-1/verification/token" in box.calls[1]
    assert box.stdin_log == f"X-API-Key: {SHELL_KEY}\n" * 2
    assert_no_secret_leak(box, result, SHELL_KEY, FILE_KEY)


@needs_bash
def test_verify_poll_works_with_the_variable(box: Sandbox):
    result = box.run(VERIFY, "poll", "p-1", "1", env_extra={ENV_NAME: SHELL_KEY, "LE_POLL_INTERVAL": "0"})
    assert result.returncode == 4, result.stderr  # one attempt, not verified
    assert len(box.calls) == 1 and "/api/proxy/p-1/verify" in box.calls[0]
    assert box.stdin_log == f"X-API-Key: {SHELL_KEY}\n"
    assert_no_secret_leak(box, result, SHELL_KEY, FILE_KEY)


def paid_claim(box: Sandbox) -> Path:
    state = box.config / "claim"
    state.mkdir(exist_ok=True)
    (state / "body.json").write_text("{}", encoding="utf-8")
    (state / "auth.header").write_text("Authorization: L402 bWFj:00ff\n", encoding="utf-8")
    return state


@needs_bash
def test_phase2_existing_account_refuses_without_the_variable(box: Sandbox):
    paid_claim(box)
    result = box.run(CLAIM, "phase2", "--existing-account")
    assert result.returncode != 0 and ENV_NAME in result.stderr
    assert not box.calls
    assert_no_secret_leak(box, result, FILE_KEY)


@needs_bash
def test_phase2_existing_account_sends_the_key_on_stdin(box: Sandbox):
    state = paid_claim(box)
    result = box.run(CLAIM, "phase2", "--existing-account", env_extra={ENV_NAME: SHELL_KEY})
    assert result.returncode == 0, result.stderr
    assert len(box.calls) == 1
    call = box.calls[0]
    assert "-H @-" in call and f"@{(state / 'auth.header').as_posix()}" in call
    assert f"@{(state / 'body.json').as_posix()}" in call
    assert box.stdin_log == f"X-API-Key: {SHELL_KEY}\n"
    assert_no_secret_leak(box, result, SHELL_KEY, FILE_KEY, "bWFj:00ff")


@needs_bash
def test_plain_phase2_never_sends_the_key(box: Sandbox):
    paid_claim(box)
    result = box.run(CLAIM, "phase2", env_extra={ENV_NAME: SHELL_KEY})
    assert result.returncode == 0, result.stderr
    assert len(box.calls) == 1 and "-H @-" not in box.calls[0]
    assert box.stdin_log == ""


@needs_bash
def test_phase2_rejects_an_unknown_option(box: Sandbox):
    paid_claim(box)
    result = box.run(CLAIM, "phase2", "--key-file", env_extra={ENV_NAME: SHELL_KEY})
    assert result.returncode != 0
    assert not box.calls


@needs_bash
def test_no_key_subcommands_still_need_no_key(box: Sandbox):
    """write-well-known and --from-claim never call the API, so they never need the key."""
    token = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-abcde"
    claim_dir = box.config / "claim"
    claim_dir.mkdir()
    (claim_dir / "response.json").write_text(
        '{"apiKey":"%s","verification":{"token":"%s"}}' % (FILE_KEY, token), encoding="utf-8"
    )
    saved = box.run(VERIFY, "token", "p-1", "--from-claim")
    assert saved.returncode == 0, saved.stderr
    web = box.root / "www"
    web.mkdir()
    wrote = box.run(VERIFY, "write-well-known", "p-1", web.as_posix())
    assert wrote.returncode == 0, wrote.stderr
    assert not box.calls
    assert_no_secret_leak(box, saved, FILE_KEY, token)


# --------------------------------------------------------------------------- #
# 3. Static guards on what ships
# --------------------------------------------------------------------------- #

def test_scripts_never_read_the_mcp_config_or_a_key_file():
    for script in (CLAIM, VERIFY):
        text = read(script)
        assert "lightningEnableApiKey" not in text, script.name
        assert "config.json" not in text, script.name
        assert 'head -n 1 "$LE_KEY_FILE"' not in text, script.name
        assert ENV_NAME in text, script.name


def code_blocks(text: str) -> str:
    return "\n".join(re.findall(r"```[a-z]*\n(.*?)```", text, re.DOTALL))


@pytest.mark.parametrize("path", sorted(SKILLS.glob("*/SKILL.md")), ids=lambda p: p.parent.name)
def test_no_skill_command_reads_a_key_out_of_a_file(path: Path):
    blocks = code_blocks(read(path))
    assert "lightningEnableApiKey" not in blocks
    # Idempotency-key files (design-a-shirt's upload.key) are not credentials;
    # the merchant key lives in the MCP's config.json or a claim-<proxyId>.key.
    assert not re.search(
        r"(json\.load|Get-Content|ConvertFrom-Json|cat |head -n 1)[^\n]*(config\.json|claim-[^\s\"']*\.key)",
        blocks,
    )


def test_account_skill_uses_the_explicit_variable_only():
    text = read(ACCOUNT)
    assert ENV_NAME in text
    assert ".lightning-enable/config.json\"" not in text
    assert "ConvertFrom-Json).lightningEnableApiKey" not in text
    assert "json.load(open(" not in text


@pytest.mark.parametrize("path", [SELL, VERIFY_SKILL], ids=lambda p: p.parent.name)
def test_seller_skills_no_longer_route_a_key_file_into_the_scripts(path: Path):
    text = read(path)
    assert "LE_KEY_FILE=" not in text
    assert "claim.sh status <key file>" not in text
    assert ENV_NAME in text


def test_sell_fallback_no_longer_has_the_agent_write_the_mcp_config():
    text = read(SELL)
    assert "put the key there under that name" not in text
    assert "move the new key into `config.json`" not in text


@pytest.mark.parametrize("path", [ACCOUNT, SELL, VERIFY_SKILL], ids=lambda p: p.parent.name)
def test_shell_actions_are_distinguished_from_mcp_approvals(path: Path):
    text = " ".join(read(path).split())
    assert "separate from MCP tool approvals" in text
    assert re.search(
        r"never ask (?:the human|the operator) to paste the key into chat|never ask for the key in chat",
        text,
        re.IGNORECASE,
    ), "the skill must say the key is never requested in chat"
    assert "does not narrow what the key can do" in text


def test_hermes_users_are_sent_to_the_bundled_pin():
    text = read(WALLET)
    hermes = text[text.index("**Hermes.**") : text.index("**Docker.**")]
    assert "hermes mcp add" not in hermes, "an unpinned second server bypasses the catalog pin"
    assert "hermes plugins install lightning-enable" in hermes
    assert "pinned" in hermes and "mcp.json" in hermes
    assert "do not install, add, or upgrade" in " ".join(hermes.split()).lower()
    upgrade = text[text.index("To upgrade later:") : text.index("### 3. Register")]
    assert "hermes plugins update lightning-enable" in upgrade


def test_plugin_readme_discloses_the_shell_boundary():
    text = " ".join(read(PLUGIN_README).split())
    assert ENV_NAME in text
    assert "separate from MCP tool approvals" in text
    assert "does not narrow what the key can do" in text
    assert "never read" in text.lower()

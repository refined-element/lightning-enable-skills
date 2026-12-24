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


# --------------------------------------------------------------------------- #
# 4. No secret is solicited in chat, and Hermes users stay on the bundled pin
#    (Hermes catalog review, round 2, 2026-12-22)
# --------------------------------------------------------------------------- #
#
# The reviewer asked for two things on the skill side: send Hermes users to the
# plugin's bundled, pinned server instead of unpinned installs, and stop asking
# people for wallet connection strings in chat (use setup_wallet's approval link,
# or the person's own NWC_CONNECTION_STRING configuration). These checks cover
# every shipped text file -- canonical skills, the generated Hermes bundle, the
# shared references and the plugin README -- not only the skills named in the
# review.
#
# There is no Hermes build of the skills: tools/build_hermes_plugin.py copies
# skills/ byte for byte. The one mechanism that separates the two audiences is
# in the text itself: an "On Hermes ..." passage pointing at the bundled,
# pinned server. So the Hermes-path rule is positional: any direction to install
# or upgrade the server from an unpinned source must come after that passage,
# and `hermes mcp add` (a second, unpinned server) must not appear at all.

import importlib.util

PLUGIN_SKILLS = REPO_ROOT / "hermes-plugin" / "skills"
REFERENCES = REPO_ROOT / "references"


def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "build_hermes_plugin", REPO_ROOT / "tools" / "build_hermes_plugin.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUILDER = _load_builder()
BUNDLED = BUILDER.bundled_skills()
TEXT_SUFFIXES = {".md", ".sh", ".py", ".json", ".txt"}


def shipped_text_files() -> list[Path]:
    """Every text file a reader or an agent can meet: source, bundle, references."""
    files: list[Path] = []
    for root in (SKILLS, PLUGIN_SKILLS, REFERENCES):
        files += [p for p in root.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES
                  and "__pycache__" not in p.parts]
    files += [PLUGIN_README, REPO_ROOT / "README.md", REPO_ROOT / "docs" / "INSTALL.md"]
    return sorted(files)


def hermes_path_files() -> list[Path]:
    """The skill text Hermes users load: every bundled skill, in source and bundle."""
    out: list[Path] = []
    for name in BUNDLED:
        for root in (SKILLS / name, PLUGIN_SKILLS / name):
            out += sorted(p for p in root.rglob("*.md"))
    return out


def rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


# ---- secret solicitation ------------------------------------------------- #

_SECRET = (
    r"(?:(?:nwc|nostr wallet connect)\s+(?:connection\s+)?(?:string|uri|url|secret|credential|link)"
    r"|connection\s+string|nostr\+walletconnect|\bnwc\b"
    r"|wallet(?:'s)?\s+(?:secret|credential|key|string|password)"
    r"|(?:merchant\s+|lightning enable\s+|strike\s+)?api\s+key|merchant\s+key|secret\s+key"
    r"|(?:the|your|their|its|that)\s+key\b"
    r"|seed(?:\s+(?:phrase|words))?|mnemonic|recovery\s+phrase|private\s+key"
    r"|macaroon|preimage|credential|\bsecret\b)"
)
_VERB = (
    r"\b(?:paste|share|send|provide|give|type|enter|hand(?:\s+over)?|read\s+(?:out|back)"
    r"|post|drop|supply|forward|copy|tell)\w*"
)
# Where a value goes when it is handed to the agent: the chat itself.
_DEST = (
    r"(?:\bchat\b|\bconversation\b|\btranscript\b|\bhere\b|\bto me\b|\bwith me\b|\bme\b"
    r"|\bto you\b|\bwith you\b|\bso (?:that )?(?:you|i) can\b|\bto the agent\b|\bwith the agent\b)"
)
# "ask the human for <secret>" or "ask the operator to paste <secret>", and the
# bare imperative "ask for <secret>". Not "Claude Desktop asks for the wallet
# credentials in its own settings screen": the asker there is not the agent.
_ASK = (
    r"(?:\bask(?:s|ed|ing)?\s+(?:the\s+)?(?:human|user|operator|person|owner|them|him|her)\s+"
    r"|(?:^|\b(?:you|then|and|to|please)\s+)ask\s+)"
    r"(?:for\b|to\s+" + _VERB[2:] + r")[^.]{0,60}?" + _SECRET
)
_NEGATION = (
    r"\b(?:never|not|don't|do not|does not|must not|without|instead of|rather than|refus\w*|no)\b"
)
# The person doing it with their own hands, outside the chat.
_OUT_OF_BAND = r"\b(?:themselves|yourself|by hand)\b"


def _sentences(text: str) -> list[str]:
    flat = re.sub(r"[*_`>|]+", " ", text)
    flat = " ".join(flat.split())
    # ", or" splits "the human pastes it here, or writes it into the file by
    # hand" so the out-of-band half cannot excuse the in-chat half.
    return [s for s in re.split(r"(?<=[.!?;:])\s+|\s+-\s+|,\s+or\s+", flat) if s]


def solicitations(text: str) -> list[str]:
    """Sentences that ask a person to put a secret into the chat.

    A sentence counts when it asks someone FOR a secret ("ask the human for an
    NWC string"), or pairs a hand-over verb with a secret and a chat
    destination ("paste your connection string here", "send me the key"). A
    negation ahead of the verb ("never ask the human to paste the key into
    chat") makes it a prohibition, which is what the skills should say; a step
    the person does themselves is not a hand-over to the agent.
    """
    hits = []
    for sentence in _sentences(text):
        low = sentence.lower()
        if not re.search(_SECRET, low):
            continue
        ask = re.search(_ASK, low)
        if ask and not re.search(_NEGATION, low[: ask.start()]):
            hits.append(sentence)
            continue
        verb = re.search(_VERB, low)
        if (
            verb
            and re.search(_DEST, low)
            and not re.search(_NEGATION, low[: verb.start()])
            and not re.search(_OUT_OF_BAND, low)
        ):
            hits.append(sentence)
    return hits


# Paraphrases a reviewer would catch, and the prohibitions the skills must keep.
SOLICITING = [
    "Paste your connection string here.",
    "Share your NWC with me.",
    "Send me the key.",
    "Provide your wallet secret in the chat.",
    "Ask the human for an NWC connection string, then connect it.",
    "Ask the operator for their API key.",
    "The human pastes the connection string once so you can pass it to setup_wallet.",
    "Type your seed phrase here and I will import it.",
    "Give me the macaroon and the preimage.",
    "Please hand over your merchant key in this conversation.",
    "Read back the nostr+walletconnect string to me.",
]
PROHIBITING = [
    "Never ask the human to paste the key into chat.",
    "Set its credential as an environment variable in your shell or secret store; do not paste it here.",
    "No connection secret is pasted into the chat.",
    "Never ask for the key in chat.",
    "The operator sets it for this shell (never pasted into chat).",
    "Ask the human for the code, then re-call the tool with confirmation_nonce.",
    "Tell the human it is in the transcript so they can revoke it.",
    "The human enters the string in the dashboard themselves.",
    "Claude Desktop asks for the wallet credentials in its own settings screen.",
    "OpenNode can't pay L402, so ask the human to connect an NWC, Strike, or LND wallet.",
    "Give the human the command to run themselves, so the key never passes through the transcript.",
    "Open the file at the reported location yourself and copy the key into your app setting.",
]

# Deliberate exceptions, each with the reason it is not a wallet secret.
ALLOWED_SOLICITATIONS = {
    # sell-this is a chat seller: the L402 token a buyer presents is the
    # protocol's proof of payment for this one resource, which the seller
    # verifies with l402_producer(action="verify"). It is not the buyer's wallet
    # credential and grants nothing beyond the resource just bought.
    ("sell-this/SKILL.md", "send me <macaroon :<preimage"),
}


def _allowed(path: Path, sentence: str) -> bool:
    posix = path.as_posix()
    return any(posix.endswith(f) and frag in sentence for f, frag in ALLOWED_SOLICITATIONS)


@pytest.mark.parametrize("sentence", SOLICITING)
def test_the_detector_catches_paraphrased_solicitation(sentence: str):
    assert solicitations(sentence), sentence


@pytest.mark.parametrize("sentence", PROHIBITING)
def test_the_detector_leaves_prohibitions_alone(sentence: str):
    assert not solicitations(sentence), sentence


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_no_shipped_text_solicits_a_secret_in_chat(path: Path):
    hits = [s for s in solicitations(read(path)) if not _allowed(path, s)]
    assert not hits, f"{rel(path)} asks for a secret in chat: {hits}"


# A tool argument the agent fills with a connection string is the same leak: the
# value had to come from the chat. setup_wallet and configure_receive keep the
# argument for directly configured clients; no skill tells an agent to use it.
_STRING_ARGUMENT = re.compile(
    r"nwc_connection_string\s*=|nwcConnectionString\s*[=:]\s*[\"'](?!<(?:set|unset|not set)>)"
    r"|\bpass\w*\b[^.]{0,60}\bnwc_?connection_?string\b",
    re.IGNORECASE,
)


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_no_skill_passes_a_connection_string_as_a_tool_argument(path: Path):
    text = " ".join(read(path).split())
    found = [m.group(0) for m in _STRING_ARGUMENT.finditer(text)]
    assert not found, f"{rel(path)} routes a connection string through a tool argument: {found}"


# Prose (not only commands) must not send the agent into a credential file.
_READ_A_SECRET_FILE = re.compile(
    r"\b(?:read|open|cat|print|show|display|copy|recover|retrieve|look in|hand off from)\b"
    r"[^.;:]{0,80}?(?:config\.json|claim-<?[^\s`]*\.key|response\.json(?!\s*\(\s*\))|key file)",
    re.IGNORECASE,
)


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_no_skill_sends_the_agent_into_a_credential_file(path: Path):
    hits = []
    # Fenced code is covered by test_no_skill_command_reads_a_key_out_of_a_file.
    prose = re.sub(r"```.*?```", " ", read(path), flags=re.DOTALL)
    for sentence in _sentences(prose):
        m = _READ_A_SECRET_FILE.search(sentence)
        if not m:
            continue
        before = sentence[: m.start()].lower()
        # A prohibition, or a step the person does themselves, is fine.
        if re.search(_NEGATION, before) or re.search(r"\b(?:yourself|themselves|the human|the operator|the person)\b", sentence.lower()):
            continue
        if path.suffix in {".sh", ".py"}:
            continue  # scripts are pinned by the behaviour tests above
        hits.append(sentence)
    assert not hits, f"{rel(path)}: {hits}"


# ---- the wallet connection the skills recommend --------------------------- #

WALLET_SKILLS = ["agent-wallet-setup", "producer-setup", "create-l402-proxy"]


@pytest.mark.parametrize("name", WALLET_SKILLS)
def test_wallet_setup_prefers_the_approval_link(name: str):
    text = " ".join(read(SKILLS / name / "SKILL.md").split())
    assert 'setup_wallet(action="connect")' in text
    # The real result fields (setup_wallet.py: pending.link_key), never invented ones.
    assert "approvalUrl" in text and "walletAuthUri" in text
    assert "NWC_CONNECTION_STRING" in text, "manual setup is the person's own configuration"


def test_wallet_setup_documents_the_whole_connect_flow():
    text = " ".join(read(WALLET).split())
    for needle in (
        'setup_wallet(action="status", wait_seconds=60)',
        'setup_wallet(action="cancel")',
        "expiresAt", "expired", "stillPending", "confirmWithUser", "restartRequired",
    ):
        assert needle in text, needle


# ---- the Hermes install path ---------------------------------------------- #

_UNPINNED_INSTALL = re.compile(
    r"pip3?\s+install\s+(?:(?:-U|--upgrade)\s+)*[\"']?lightning-enable-mcp(?!==)"
    r"|dotnet\s+tool\s+(?:install|update)\s+(?:-g|--global)\s+LightningEnable\.Mcp(?![^\n]*--version)"
    r"|docker\s+(?:pull|run)[^\n]*refinedelement/lightning-enable-mcp"
    r"|uvx\s+(?:--refresh\s+)?lightning-enable-mcp(?!==)"
    r"|\"args\":\s*\[\s*\"lightning-enable-mcp\""
    r"|lightning-enable-mcp#quick-start",
    re.IGNORECASE,
)


def hermes_guard_offset(text: str) -> int | None:
    """Where the text first sends Hermes users to the bundled, pinned server."""
    for m in re.finditer(r"hermes", text, re.IGNORECASE):
        window = " ".join(text[m.start() : m.start() + 1500].split()).lower()
        if "bundl" in window and "pinned" in window and "do not install, add, or upgrade" in window:
            return m.start()
    return None


@pytest.mark.parametrize("path", hermes_path_files(), ids=rel)
def test_unpinned_install_directions_come_after_the_hermes_branch(path: Path):
    text = read(path)
    first = _UNPINNED_INSTALL.search(text)
    if not first:
        return
    guard = hermes_guard_offset(text)
    assert guard is not None and guard < first.start(), (
        f"{rel(path)} gives an unpinned server install ({first.group(0)!r}) before, or without, "
        "telling Hermes users to use the plugin's bundled, pinned server"
    )


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_nothing_adds_a_second_server_on_hermes(path: Path):
    assert "hermes mcp add" not in read(path).lower()


@pytest.mark.parametrize("name", BUNDLED)
def test_every_skill_that_needs_the_mcp_names_the_bundled_server(name: str):
    text = read(SKILLS / name / "SKILL.md")
    needs = re.search(r"^## What you need\n(.*?)(?=^## )", text, re.DOTALL | re.MULTILINE)
    section = needs.group(1) if needs else ""
    linked = "[Lightning Enable MCP](https://github.com/refined-element/lightning-enable-mcp)" in text
    required = "Lightning Enable MCP" in section and "is not required" not in section
    if not (linked or required):
        return
    assert hermes_guard_offset(text) is not None, (
        f"{name} requires the Lightning Enable MCP but does not tell Hermes users to use the "
        "plugin's bundled, pinned server"
    )


def test_producer_setup_sends_hermes_users_to_the_bundled_server():
    text = read(SKILLS / "producer-setup" / "SKILL.md")
    step1 = text[text.index("### 1.") : text.index("### 2.")]
    guard = hermes_guard_offset(step1)
    install = _UNPINNED_INSTALL.search(step1)
    assert guard is not None
    assert install is None or guard < install.start()


def test_non_hermes_setup_is_still_there():
    """The same canonical text serves Claude Code, Desktop, Cursor and Codex users."""
    wallet = read(WALLET)
    for needle in (
        "claude mcp add --transport stdio lightning-enable -- lightning-enable-mcp",
        "dotnet tool install -g LightningEnable.Mcp",
        "pip install lightning-enable-mcp",
        "docker pull refinedelement/lightning-enable-mcp:latest",
        "claude_desktop_config.json",
        "dotnet tool update -g LightningEnable.Mcp",
    ):
        assert needle in wallet, needle
    producer = read(SKILLS / "producer-setup" / "SKILL.md")
    assert "pip install lightning-enable-mcp" in producer
    assert "agent-wallet-setup" in producer


def test_source_and_bundle_agree():
    assert BUILDER.differences() == []


# --------------------------------------------------------------------------- #
# 5. The account tools never return the key: they store it and say where
# --------------------------------------------------------------------------- #
# Contract: Vault specs/mcp-credential-boundary-hermes-review.md, "Result and
# storage contract (final, 2026-12-22)", mirrored in lightning-enable-mcp's
# shared/credential-boundary.json. `create_lightning_enable_account` and
# `l402_producer(action="sell_url")` drop `apiKey` from every result and report
# `apiKeyStorage { written, location, path, active, host, error }` plus
# `apiKeyNote`. A skill that says "it returns the key", checks an `apiKey` field
# in an MCP result, or assumes the new key is always the one the server loads
# would send the agent looking for a value that is no longer there, or past a
# key file it must not open.

PRODUCER = SKILLS / "producer-setup" / "SKILL.md"

# Text where `apiKey` is NOT an MCP tool result, each with the reason.
APIKEY_ALLOWED = {
    # The raw HTTP fallback: POST /api/producer/claim still returns `apiKey` to
    # direct callers. claim.sh keeps it in response.json (0600), prints it
    # redacted, and the skill text there never tells the agent to open the file.
    "skills/sell-with-lightning-address/scripts/claim.sh": "raw HTTP API, redacted",
    "hermes-plugin/skills/sell-with-lightning-address/scripts/claim.sh": "raw HTTP API, redacted",
    # The Express/TypeScript SDK constructor option, not a tool result.
    "skills/l402-server-integration/SKILL.md": "SDK option",
    "hermes-plugin/skills/l402-server-integration/SKILL.md": "SDK option",
}
FALLBACK_HEADING = "## Fallback without `sell_url`"


def without_raw_api_fallback(path: Path, text: str) -> str:
    """Drop the sell skill's curl-fallback section: it reads the raw HTTP answer."""
    if path.name != "SKILL.md" or path.parent.name != "sell-with-lightning-address":
        return text
    start = text.index(FALLBACK_HEADING)
    end = text.index("\n## ", start + len(FALLBACK_HEADING))
    return text[:start] + text[end:]


_RETURNS_KEY = re.compile(
    r"\b(?:returns?|get\s+back|gets\s+back|hands?\s+back|gives?\s+(?:you|back)|comes?\s+back\s+with)\b"
    r"[^.;]{0,120}?\b(?:merchant|lightning enable|new|the|an?)?\s*api\s+key\b",
    re.IGNORECASE,
)
_KEY_NEGATION = re.compile(r"\b(?:never|not|no|without|nor|instead of)\b", re.IGNORECASE)
_FIELD_NEGATION = re.compile(r"\bnever\b|\bno `apiKey`|\bnot\b|\bremoved\b", re.IGNORECASE)
_APIKEY_FIELD = re.compile(r"`apiKey`|\"apiKey\"|'apiKey'|\.apiKey\b|\bapiKey\s+(?:is|field)\b")


def _flat_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n\s*\n|\n\s*[-|]", text) if s.strip()]


RETURNS_KEY_CASES = [
    "It returns the merchant API key and writes it to the config.",
    "get back a proxy URL, a manifest URL, and a Lightning Enable API key.",
    "The tool gives you the new API key.",
]
NOT_RETURNS_KEY_CASES = [
    "It never returns the API key; it stores it and reports where.",
    "The result has no API key, only `apiKeyStorage`.",
]


@pytest.mark.parametrize("sentence", RETURNS_KEY_CASES)
def test_returns_key_detector_catches(sentence: str):
    assert _RETURNS_KEY.search(sentence) and not _KEY_NEGATION.search(sentence)


@pytest.mark.parametrize("sentence", NOT_RETURNS_KEY_CASES)
def test_returns_key_detector_leaves_negations(sentence: str):
    assert not (_RETURNS_KEY.search(sentence) and not _KEY_NEGATION.search(sentence))


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_nothing_says_an_mcp_tool_returns_the_key(path: Path):
    if rel(path) in APIKEY_ALLOWED:
        return
    text = re.sub(r"\s+", " ", without_raw_api_fallback(path, read(path)))
    bad = [s for s in re.split(r"(?<=[.!?])\s", text)
           if _RETURNS_KEY.search(s) and not _KEY_NEGATION.search(s)]
    assert not bad, bad


@pytest.mark.parametrize("path", shipped_text_files(), ids=rel)
def test_no_skill_checks_an_apikey_field_in_a_tool_result(path: Path):
    if rel(path) in APIKEY_ALLOWED:
        return
    text = without_raw_api_fallback(path, read(path))
    bad = [s for s in _flat_sentences(text)
           if _APIKEY_FIELD.search(s) and not _FIELD_NEGATION.search(s)]
    assert not bad, bad


def test_the_raw_api_fallback_is_still_there_and_still_redacts():
    """The allowlist is not a hole: the fallback reads the raw HTTP answer, redacted."""
    sell = read(SELL)
    assert FALLBACK_HEADING in sell
    claim = read(CLAIM)
    assert "redact_key()" in claim and "not shown" in claim
    fallback = sell[sell.index(FALLBACK_HEADING):]
    fallback = fallback[: fallback.index("\n## ", 1)]
    assert "Do not open `response.json` yourself" in re.sub(r"\s+", " ", fallback)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    rest = text[start + len(heading):]
    m = re.search(rf"\n#{{1,{len(level)}}} ", rest)
    return text[start : start + len(heading) + (m.start() if m else len(rest))]


STORAGE_FIELDS = ("`apiKeyStorage`", "`written`", "`location`", "`path`", "`active`", "`host`", "`error`",
                  "`apiKeyNote`")
PREFLIGHT = ("`storage_not_durable`", "`storage_not_writable`", '`stage: "preflight"`', "`paid: false`",
             "`LIGHTNING_ENABLE_PERSISTENT_STORAGE=1`")
KEY_NOT_SAVED = ("`api_key_not_saved`", '`stage: "key_storage"`', "`paid: true`")


@pytest.mark.parametrize("path", (SELL, PRODUCER), ids=rel)
def test_storage_result_and_failures_are_documented_where_the_tool_is_used(path: Path):
    text = _flat(read(path))
    for needle in STORAGE_FIELDS + PREFLIGHT + KEY_NOT_SAVED:
        assert needle.strip("`") in text, needle
    assert "on the machine running the MCP server" in text


def test_sell_url_key_not_saved_retries_with_the_same_arguments():
    text = _flat(read(SELL))
    para = text[text.index("api_key_not_saved"):][:900]
    assert "`retryable: true`" in para
    assert "exactly the same arguments" in para
    assert "Never pay again" in text or "never pays again" in text.lower()


def test_signup_key_not_saved_goes_to_the_dashboard_and_never_pays_again():
    text = _flat(read(PRODUCER))
    para = text[text.index("api_key_not_saved"):][:900]
    assert "`retryable: false`" in para
    assert "`recovery`" in para and "dashboardUrl`" in para
    assert "regenerate" in para.lower()
    assert "Do not run `create_lightning_enable_account` again" in para


@pytest.mark.parametrize("path", (SELL, PRODUCER), ids=rel)
def test_preflight_refusals_are_relayed_not_worked_around(path: Path):
    text = _flat(read(path))
    para = text[text.index("storage_not_durable"):][:900]
    assert "Nothing was paid" in para
    assert "Relay the `message`" in para and "stop" in para.lower()
    assert "do not work around" in para.lower()


@pytest.mark.parametrize("path", (SELL, PRODUCER), ids=rel)
def test_an_inactive_key_is_a_human_step(path: Path):
    text = _flat(read(path))
    para = text[text.index("`active: false`"):][:900]
    assert "themselves" in para
    assert "Do not open the file yourself" in para
    assert "`apiKeyStorage.path`" in para


def test_sell_url_key_file_names_and_signals():
    text = _flat(read(SELL))
    store = _flat(_section(read(SELL), "### 4. Where the API key was saved"))
    for needle in ("`claim-<proxyId>.key`", "`keyRotated: true`", "`replayed: true`", "`apiKeyStorage.written",
                   "`apiKeyStorage.active", "`LIGHTNING_ENABLE_API_KEY`"):
        assert needle in store, needle
    assert "`keyRecovery`" in text


def test_signup_key_file_name():
    assert "`account-<merchantId>.key`" in _flat(read(PRODUCER))


def test_recovery_warning_is_raised_before_the_paid_step():
    sell = read(SELL)
    before_pay = sell[: sell.index("### 3. Claim with `sell_url`")]
    flat = _flat(before_pay)
    assert "`recoveryWarning`" in flat
    para = flat[flat.index("`recoveryWarning`"):][:700]
    assert "before" in para.lower() and "recovery" in para.lower()


@pytest.mark.parametrize("name", ("create-l402-proxy", "offer-agent-service", "producer-setup"))
def test_key_by_hand_passages_cover_key_files(name: str):
    """A key the signup or claim saved beside the config is copied by the human."""
    text = _flat(read(SKILLS / name / "SKILL.md"))
    assert "`account-<merchantId>.key`" in text and "`claim-<proxyId>.key`" in text
    assert "Do not open the file yourself" in text


def test_restart_steps_do_not_assume_the_new_key_is_active():
    for path in (PRODUCER, SKILLS / "lightning-enable-account" / "SKILL.md"):
        text = _flat(read(path))
        assert "`apiKeyStorage.active" in text, rel(path)


# --------------------------------------------------------------------------- #
# 6. verify-producer and sell-with-lightning-address agree on the claim token
# --------------------------------------------------------------------------- #
# The first successful `sell_url` result carries `verification` with the
# ownership token (lightning-enable-mcp producer_sell_url._verification_block,
# in the pinned 2.6.0); only a replay comes back without it, and then
# `l402_producer(action="verification_token")` issues one. The token is meant
# to be published on the seller's site or DNS, so showing it is expected.

_NO_TOKEN_FROM_SELL_URL = re.compile(
    r"`sell_url`[^.|]{0,80}\b(?:doesn't|does not|don't|never)\s+(?:include|carry|return)[^.|]{0,40}\bverification"
    r"|`sell_url`[^.|]{0,40}result,?\s+which carries no token"
    r"|ran through `sell_url`, so there's no token",
    re.IGNORECASE,
)


@pytest.mark.parametrize("path", (VERIFY_SKILL, SELL), ids=rel)
def test_no_skill_says_the_first_sell_url_result_lacks_the_token(path: Path):
    hits = _NO_TOKEN_FROM_SELL_URL.findall(_flat(read(path)))
    assert not hits, hits


def test_both_skills_say_the_sell_url_result_carries_the_token():
    sell = _flat(read(SELL))
    assert "The claim response carries the verification token" in sell
    verify = _flat(read(VERIFY_SKILL))
    assert "The first successful `sell_url` result carries `verification.token`" in verify
    assert 'l402_producer(action="verification_token"' in verify

"""Receiving-wallet setup defaults to receive-only, and reusing the spending
wallet needs explicit informed consent.

Hermes catalog review 6525530489:

> The producer setup still calls configure_receive with no argument. In 2.7.1
> that can transfer the spending wallet connection string to the merchant
> service, not just a payout address. Default to separate receive-only setup
> outside chat and obtain explicit informed consent for any credential transfer,
> naming recipient, storage and authority.

Evidence (pinned lightning-enable-mcp 2.7.1, read-only):
``tools/producer_setup.py``: ``configure_receive(nwc_connection_string=None)``
with no argument calls ``resolve_mcp_nwc_connection``, which returns the NWC
connection string THIS server pays with -- the agent's SPENDING wallet -- and
PUTs it to ``/api/merchant/nwc-connection`` (``lightning_enable_api.py``
``save_nwc_connection``). The module docstring: that string "authorises live
calls against the merchant's wallet". ``lightning_enable_api.py`` base URL is
``LIGHTNING_ENABLE_API_URL`` or the default ``https://api.lightningenable.com``.

So an omitted-argument ``configure_receive`` in the main flow silently hands the
agent's spending-wallet credential to the Lightning Enable service. These checks
pin the skills to: (1) a receive-only default configured outside chat, and
(2) explicit, informed consent -- naming recipient, storage and authority --
before any reuse of the spending wallet, with the reuse never presented as the
automatic default.
"""
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS = REPO_ROOT / "skills"

PRODUCER = SKILLS / "producer-setup" / "SKILL.md"
PROXY = SKILLS / "create-l402-proxy" / "SKILL.md"
OFFER = SKILLS / "offer-agent-service" / "SKILL.md"
SERVER = SKILLS / "l402-server-integration" / "SKILL.md"

# Every skill whose flow can point payouts at a wallet.
RECEIVE_SKILLS = [PRODUCER, PROXY, OFFER, SERVER]
# The two that teach the receive step in full.
TEACHING_SKILLS = [PRODUCER, PROXY]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def flat(path: Path) -> str:
    return " ".join(read(path).split())


# --- The three facts any credential transfer must name (recipient/storage/authority) ---

# recipient
RECIPIENT = "sends its NWC connection string to the Lightning Enable service"
# storage
STORAGE = "stored on the merchant account"
# authority
AUTHORITY = "lets the service transact on that wallet"
BUDGET_DOES_NOT_BOUND = "the local MCP budget does not bound"

# the consent requirement itself
EXPLICIT_CONSENT = "explicit, informed consent"
NOT_IMPLIED = "Signing up or approving spending does not authorize"

# the receive-only default
RECEIVE_ONLY = "receive-only"
OUTSIDE_CHAT = "outside the chat"


# --------------------------------------------------------------------------- #
# 1. A receive-only default, configured outside chat
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("path", TEACHING_SKILLS, ids=lambda p: p.parent.name)
def test_default_receive_is_a_separate_receive_only_wallet_outside_chat(path: Path):
    text = flat(path)
    assert "separate, receive-only wallet" in text, (
        f"{path.parent.name}: the receive step must default to a SEPARATE, receive-only "
        "wallet, not the agent's spending wallet"
    )
    assert OUTSIDE_CHAT in text, f"{path.parent.name}: that wallet is configured outside the chat"
    # A Lightning Address (the sell-with-lightning-address path) is the public,
    # receive-only alternative the MCP supports.
    assert "Lightning Address" in text, (
        f"{path.parent.name}: name the receive-only Lightning Address option"
    )


@pytest.mark.parametrize("path", RECEIVE_SKILLS, ids=lambda p: p.parent.name)
def test_receive_only_language_is_present(path: Path):
    assert RECEIVE_ONLY in flat(path), (
        f"{path.parent.name}: the receive setup must describe a receive-only wallet"
    )


# --------------------------------------------------------------------------- #
# 2. Explicit informed consent naming recipient, storage, authority
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("path", TEACHING_SKILLS, ids=lambda p: p.parent.name)
def test_spending_wallet_reuse_names_recipient_storage_and_authority(path: Path):
    text = flat(path)
    for needle in (RECIPIENT, STORAGE, AUTHORITY, BUDGET_DOES_NOT_BOUND):
        assert needle in text, (
            f"{path.parent.name}: reusing the spending wallet must name the "
            f"recipient/storage/authority. Missing: {needle!r}"
        )


@pytest.mark.parametrize("path", TEACHING_SKILLS, ids=lambda p: p.parent.name)
def test_reuse_requires_explicit_consent_not_implied_by_spend_approval(path: Path):
    text = flat(path)
    assert EXPLICIT_CONSENT in text, (
        f"{path.parent.name}: reusing the spending wallet needs explicit, informed consent"
    )
    assert NOT_IMPLIED in text, (
        f"{path.parent.name}: signup/spend approval must not implicitly authorize reuse"
    )


@pytest.mark.parametrize("path", RECEIVE_SKILLS, ids=lambda p: p.parent.name)
def test_every_receive_skill_names_the_transfer_recipient(path: Path):
    # Wherever a skill can reuse the spending wallet, it says where the credential
    # goes -- so even the secondary skills (offer-agent-service, l402-server-
    # integration) do not present the reuse as a harmless toggle.
    assert RECIPIENT in flat(path), (
        f"{path.parent.name}: name that reuse sends the connection string to the "
        "Lightning Enable service"
    )


# --------------------------------------------------------------------------- #
# 3. The omitted-argument reuse is never the automatic default
# --------------------------------------------------------------------------- #

# The old default phrasings: a flow that silently wired the spending wallet.
OLD_DEFAULTS = {
    "producer-setup": "reuses the NWC wallet this MCP already pays with",
    "create-l402-proxy": "wire the MCP's own NWC wallet",
    "offer-agent-service": "it reuses the MCP's own NWC wallet",
}


@pytest.mark.parametrize("name,phrase", list(OLD_DEFAULTS.items()))
def test_old_silent_reuse_phrasing_is_gone(name: str, phrase: str):
    text = flat(SKILLS / name / "SKILL.md")
    assert phrase not in text, (
        f"{name}: '{phrase}' presented spending-wallet reuse as the automatic default; "
        "remove it in favour of the receive-only default plus a consent gate"
    )


def test_producer_setup_does_not_list_receive_wiring_as_automated():
    # The "What is automated" sentence must not claim receive-wallet wiring is
    # automatic: the default is a human step, and reuse needs consent.
    text = read(PRODUCER)
    automated = text[text.index("**Automated:**"):]
    automated = automated[: automated.index("**Not automated")]
    assert "receive-wallet wiring" not in automated, (
        "receive-wallet wiring is no longer automatic -- it is a human step by default"
    )


def test_consent_gate_precedes_any_configure_receive_call_in_producer_setup():
    # Structural guard: the first mention of the receive-only default and the
    # consent facts come before the first executable no-argument configure_receive
    # call in the receive section, so the agent reads the gate before the action.
    text = read(PRODUCER)
    call = 'l402_producer(action="configure_receive")'
    section = text[text.index("### 3."):]
    first_call = section.index(call)
    gate = section.index("separate, receive-only wallet")
    consent = section.index(EXPLICIT_CONSENT)
    assert gate < first_call and consent < first_call, (
        "producer-setup step 3 must present the receive-only default and the consent "
        "requirement before the configure_receive call"
    )


# --------------------------------------------------------------------------- #
# 4. Detector sanity: the consent facts are real sentences, not stray tokens
# --------------------------------------------------------------------------- #

def test_consent_facts_read_as_a_coherent_passage_in_producer_setup():
    text = flat(PRODUCER)
    # recipient, storage and authority sit within one span, not scattered across
    # the whole file.
    start = text.index(RECIPIENT)
    window = text[start : start + 600]
    assert STORAGE in window, "storage must be stated alongside the recipient"
    assert AUTHORITY in window or BUDGET_DOES_NOT_BOUND in window, (
        "the authority the transfer grants must be stated alongside the recipient"
    )

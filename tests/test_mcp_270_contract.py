"""Offline documentation regression guards for MCP release 4a597bc (2.7.0).

The server's CHANGELOG [2.7.0] and shared/credential-boundary.json are
canonical. These tests exercise the shipped instructions, not live payments.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def text(name):
    return re.sub(r"\s+", " ", (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))


PIN = "lightning-enable-mcp==2.7.1"  # 2.7.1 kept the 2.7.0 credential boundary unchanged.


def test_plugin_pins_released_credential_boundary():
    config = json.loads((ROOT / "hermes-plugin/mcp.json").read_text(encoding="utf-8"))
    assert config["mcpServers"]["lightning-enable"]["args"] == [PIN]
    readme = (ROOT / "hermes-plugin/README.md").read_text(encoding="utf-8")
    assert PIN in readme and "==2.7.0" not in readme
    top = (ROOT / "README.md").read_text(encoding="utf-8")
    assert PIN in top and "lightning-enable-mcp==2.7.0" not in top


@pytest.mark.parametrize("name", ["producer-setup", "pay-l402-anywhere", "discover-paid-apis",
                                  "lightning-enable-account", "agent-wallet-setup", "negotiate-and-buy"])
def test_confirmation_gate_names_first_payment(name):
    value = text(name)
    assert "first payment" in value
    # The first-payment rule is a configurable default; say so wherever it is described in prose.
    assert "requireApprovalForFirstPayment" in value


@pytest.mark.parametrize("name", ["producer-setup", "sell-with-lightning-address"])
def test_payment_refusal_and_unknown_are_distinct(name):
    value = text(name)
    assert "`payment_refused`" in value
    assert "`payment_state_unknown`" in value
    assert "not proof that money was spent" in value
    assert "same saved invoice" in value
    assert "Never request a new invoice" in value
    assert "Do not delete or edit" in value


@pytest.mark.parametrize("name", ["producer-setup", "sell-with-lightning-address"])
def test_paid_storage_refusal_is_not_an_unpaid_preflight(name):
    value = text(name)
    assert "`storage_not_writable` with `paid: true`" in value
    assert "not refused for `storage_not_durable`" in value
    assert "before sending the saved token" in value


@pytest.mark.parametrize("name", ["producer-setup", "sell-with-lightning-address"])
def test_storage_active_is_not_a_location_test(name):
    value = text(name)
    assert "`active` is not a location test" in value
    assert "environment value equals the stored key" in value
    assert "`location` and `path`" in value


def test_signup_documents_new_final_and_lock_shapes():
    value = text("producer-setup")
    for code in ("signup_lock_failed", "already_activated", "api_key_not_returned"):
        assert f"`{code}`" in value
    assert "fingerprint still matches" in value
    assert "`paidThisCall: false`" in value


def test_claim_deadlines_are_not_invoice_deadlines():
    value = text("sell-with-lightning-address")
    assert "`tokenExpiresAt` is not the invoice's `expiresAt`" in value
    assert "`claim_lock_failed`" in value
    assert "not proof that money was spent" in value


def test_container_setup_has_persistent_mount_and_opt_in():
    value = text("agent-wallet-setup")
    assert '"-v", "lightning-enable-config:/home/mcpuser/.lightning-enable"' in value
    assert '"-e", "LIGHTNING_ENABLE_PERSISTENT_STORAGE=1"' in value


def test_shared_contract_reference_is_linked_from_both_signup_and_claim():
    reference = ROOT / "skills/producer-setup/references/mcp-270-recovery.md"
    assert reference.is_file()
    value = reference.read_text(encoding="utf-8")
    assert "4a597bc4fb2c8fd1766ca2299db71c070f2a6f4f" in value
    assert "transcript/data-minimization hardening" in value
    assert "host file access can still read credentials" in value
    for name in ("producer-setup", "sell-with-lightning-address", "lightning-enable-account"):
        assert "mcp-270-recovery.md" in text(name)


# --- Drift checks against a pinned copy of the released contract -----------

CONTRACT_PATH = ROOT / "tests/fixtures/mcp-2.7.0-credential-boundary.json"
# shared/credential-boundary.json at refined-element/lightning-enable-mcp 4a597bc.
CONTRACT_SHA256 = "5dbcce0b51fc4d71a6c6af7b468fc1b5eee84b084f82404d143cd55188818485"
RECOVERY_REF = ROOT / "skills/producer-setup/references/mcp-270-recovery.md"
TOOL_DOCS = ("producer-setup", "sell-with-lightning-address")


def contract():
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def ref_text():
    return re.sub(r"\s+", " ", RECOVERY_REF.read_text(encoding="utf-8"))


def _strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)
    elif isinstance(node, str):
        yield node


def test_pinned_contract_copy_is_the_released_file():
    import hashlib

    assert hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest() == CONTRACT_SHA256


@pytest.mark.parametrize("name", TOOL_DOCS)
def test_every_api_key_storage_field_is_documented(name):
    fields = contract()["apiKeyStorage"]["fields"]
    assert set(fields) >= {"written", "location", "path", "active", "host", "error"}
    for doc in (text(name), ref_text()):
        for field in fields:
            assert f"`{field}`" in doc or f" {field}," in doc or f" {field} " in doc, field


def test_sell_url_extra_storage_fields_are_documented():
    for field in contract()["apiKeyStorage"]["sellUrlExtraFields"]:
        assert f"`{field}`" in text("sell-with-lightning-address"), field
        assert f"`{field}`" in ref_text(), field


def test_storage_locations_match_the_contract():
    for location in contract()["apiKeyStorage"]["locations"]:
        assert f"`{location}`" in ref_text(), location


def test_replaced_rotated_key_covers_the_claims_own_key_file():
    value = text("sell-with-lightning-address")
    para = value[value.index("`keyRotated: true`"):][:1400]
    assert "in the config slot or in this claim's own key file" in para
    assert "`replacedRotatedKey` says whether the old key was replaced, not whether the server will load" in para
    assert "this claim's own key file" in ref_text()


def test_every_contract_error_code_is_documented():
    data = contract()
    explicit = {node["error"] for node in data.values()
                if isinstance(node, dict) and isinstance(node.get("error"), str)}
    known = ("payment_refused", "payment_state_unknown", "storage_not_durable",
             "storage_not_writable", "already_activated", "signup_busy", "signup_lock_failed")
    blob = " ".join(_strings(data))
    mentioned = {code for code in known if code in blob}
    assert mentioned == set(known), set(known) - mentioned
    assert explicit >= {"api_key_not_saved", "api_key_not_returned", "claim_busy", "claim_lock_failed"}
    docs = " ".join(text(name) for name in TOOL_DOCS)
    for code in sorted(explicit | mentioned):
        assert re.search(rf"`(?:error: \")?{code}\"?`", docs), code


# Every mention of paying again in the 2.7.0 recovery docs must be a prohibition
# or a description of what to avoid, never an instruction.
_PAY_AGAIN = re.compile(r"\bpa(?:y|ys|ying) again\b", re.I)
_NEGATION = re.compile(r"\b(never|not|no|don't|instead of|would|without)\b", re.I)


@pytest.mark.parametrize("doc", [*(f"skills/{n}/SKILL.md" for n in TOOL_DOCS),
                                 "skills/producer-setup/references/mcp-270-recovery.md"])
def test_recovery_docs_never_instruct_paying_again(doc):
    body = re.sub(r"\s+", " ", (ROOT / doc).read_text(encoding="utf-8"))
    for sentence in re.split(r"(?<=[.!?|])\s+", body):
        if _PAY_AGAIN.search(sentence):
            assert _NEGATION.search(sentence), sentence


def test_sandbox_is_only_the_plan_name_or_negated():
    for path in sorted((ROOT / "skills").rglob("*.md")):
        body = re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))
        for m in re.finditer(r"sandbox", body, re.I):
            window = body[max(0, m.start() - 40): m.end()]
            ok = window.endswith("Free Producer Sandbox") or "Producer Sandbox" in body[m.start() - 9: m.end()]
            ok = ok or re.search(r"\b(not|never|isn't|no) (a |an )?sandbox$", window, re.I)
            assert ok, f"{path.relative_to(ROOT)}: ...{window}"

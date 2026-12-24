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


def test_plugin_pins_released_credential_boundary():
    config = json.loads((ROOT / "hermes-plugin/mcp.json").read_text(encoding="utf-8"))
    assert config["mcpServers"]["lightning-enable"]["args"] == ["lightning-enable-mcp==2.7.0"]
    assert "lightning-enable-mcp==2.7.0" in (ROOT / "hermes-plugin/README.md").read_text(encoding="utf-8")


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

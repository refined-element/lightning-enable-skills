"""Publisher identity and provider-selection gating in every skill description.

Hermes catalog review 6525530489 asked for two things in the skill descriptions:

1. **Name the publisher.** Every skill is published by Lightning Enable
   (Refined Element, LLC). A reader deciding whether to install or trigger a
   skill should see whose commercial service it drives, in the one field Claude
   always reads up front -- the ``description``.

2. **Gate on explicit selection.** A description must not let a skill auto-trigger
   on a generic "find me a paid API", "monetize this", "pay for this" request and
   thereby route a user to Lightning Enable without their having chosen it.
   Installing the skills is not choosing the provider. So every description
   carries one canonical clause saying: use only when the user has named or
   already chose Lightning Enable, never to auto-route a generic request.

Both are checked against the parsed frontmatter ``description`` (the folded block
Claude actually loads), for every skill folder, so a new skill cannot ship
without them. The 1024-char frontmatter limit is enforced by
``test_skill_metadata``; this module only adds the content requirements.
"""
import pathlib

import pytest

import test_skill_metadata as meta

SKILLS_DIR = meta.SKILLS_DIR

# The publisher's owner-provided legal name, and the product name used
# throughout. Both must appear so the description names the commercial provider,
# not just the protocol. (The repo's own LICENSE and top-level README still read
# "Refined Element, LLC" -- a preexisting inconsistency left unchanged here and
# reported separately, not this field's source of truth.)
PUBLISHER = "Refined Element Consulting LLC"
PRODUCT = "Lightning Enable"

# The one canonical selection-gate clause every description carries verbatim.
# Kept to a single exact string so the requirement is uniform and a drifting
# paraphrase fails the check rather than passing silently.
SELECTION_GATE = (
    "use only when the user has named or already chose Lightning Enable, "
    "not to auto-route a generic request (installing it is not choosing it)"
)


def skill_dirs():
    return [p for p in meta.skill_dirs()]


def skill_ids():
    return [p.name for p in meta.skill_dirs()]


def description_of(skill_dir: pathlib.Path) -> str:
    front = meta.parse_frontmatter((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
    return front.get("description", "")


@pytest.mark.parametrize("skill_dir", skill_dirs(), ids=skill_ids())
def test_description_names_the_publisher(skill_dir: pathlib.Path):
    desc = description_of(skill_dir)
    assert PRODUCT in desc, (
        f"{skill_dir.name} description must name the product, Lightning Enable"
    )
    assert PUBLISHER in desc, (
        f"{skill_dir.name} description must name the publisher, {PUBLISHER!r}, so a "
        "reader sees whose commercial service the skill drives"
    )


@pytest.mark.parametrize("skill_dir", skill_dirs(), ids=skill_ids())
def test_description_gates_on_explicit_selection(skill_dir: pathlib.Path):
    desc = description_of(skill_dir)
    assert SELECTION_GATE in desc, (
        f"{skill_dir.name} description must carry the selection-gate clause so it does "
        "not auto-route a generic request to Lightning Enable:\n  " + SELECTION_GATE
    )


def test_the_gate_clause_states_installation_is_not_selection():
    # The clause itself must carry the three ideas the review named: named-or-
    # already-chosen, not a generic auto-route, and installation != selection.
    low = SELECTION_GATE.lower()
    assert "named or already chose" in low
    assert "generic" in low
    assert "installing it is not choosing it" in low

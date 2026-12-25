"""Every message the API can show a patient has a Bangla version in the website's dictionary."""

import ast
import json
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
BN = Path(__file__).resolve().parents[2] / "frontend" / "src" / "i18n" / "bn.json"

CALLS = {"HTTPException", "_conflict", "_missing", "too_many", "AIServiceError", "HospitalServiceError", "UnsafeImageError", "ValueError",
         "suspended_error", "MessageResponse", "AuthResponse", "enforce", "BloodRequestResponse", "ImageAnalysisStatusResponse"}
# Never shown to patients: configuration problems and the staff-only industrial model.
SKIP_FILES = {"config.py", "industrial_inference.py", "database.py"}


def _text(node, constants):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    return None


def messages():
    found = {}
    trees = {p.name: ast.parse(p.read_text(encoding="utf-8")) for p in APP.glob("*.py")}
    constants = {
        target.id: node.value.value
        for tree in trees.values() for node in tree.body if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
    }
    for name, tree in trees.items():
        if name in SKIP_FILES:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in CALLS:
                for arg in [*node.args, *(k.value for k in node.keywords)]:
                    value = _text(arg, constants)
                    if value and " " in value and len(value) > 12:
                        found[value] = name
    return found


@pytest.mark.skipif(not BN.exists(), reason="frontend folder is not here")
def test_every_api_message_has_bangla():
    known, found = json.loads(BN.read_text(encoding="utf-8")), messages()
    assert len(found) > 40
    assert {m: f for m, f in found.items() if m not in known} == {}


@pytest.mark.skipif(not BN.exists(), reason="frontend folder is not here")
def test_every_logged_action_has_a_label():
    import re

    page = (BN.parents[1] / "app" / "admin" / "audit" / "page.js").read_text(encoding="utf-8")
    code = "".join(p.read_text(encoding="utf-8") for p in APP.glob("*.py"))
    actions = set(re.findall(r'"((?:admin|user|account|listings?|doctor|booking|appointment|donor|blood|report|record|lab|prescription|health|payment|ambulance)\.[a-z_]+)"', code))
    assert len(actions) >= 25
    assert {a for a in actions if f'"{a}"' not in page} == set()


@pytest.mark.skipif(not BN.exists(), reason="frontend folder is not here")
def test_specializations_match_the_website_and_have_bangla():
    import re

    from app.doctor import SPECIALIZATIONS

    page = (BN.parents[1] / "lib" / "doctor.js").read_text(encoding="utf-8")
    block = page[page.index("SPECIALIZATIONS = ["):]
    assert tuple(re.findall(r'"([^"]+)"', block[:block.index("]")])) == SPECIALIZATIONS
    assert set(SPECIALIZATIONS) <= set(json.loads(BN.read_text(encoding="utf-8")))


@pytest.mark.skipif(not BN.exists(), reason="frontend folder is not here")
def test_every_notification_has_words():
    import re

    page = (BN.parents[1] / "lib" / "doctor.js").read_text(encoding="utf-8")
    code = "".join(p.read_text(encoding="utf-8") for p in APP.glob("*.py"))
    kinds = set(re.findall(r'notify\(db, [\w.]+, "(\w+)"(?:, row\.id)?\)', code))
    assert len(kinds) == 35 and all(f"{kind}:" in page for kind in kinds)

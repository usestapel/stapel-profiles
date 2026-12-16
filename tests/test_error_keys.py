"""errors.json codegen artifact + drift gate (error-remediation task).

stapel-profiles carries the backend ``errors.json`` artifact — the
language-agnostic registry of every ``error.<status>.<name>`` key the service
can raise, with its HTTP ``status``, ``{param}`` slots, machine-readable
``remediation`` hint, and canonical English text. The committed
``docs/errors.json`` must be exactly what ``generate_error_keys`` emits from the
live error registry — the same byte-stable regenerate-and-diff discipline as the
flow docs and schema.json (auth is the pilot; this mirrors its gate).

Regenerate after adding/changing an error key or its remediation:

    STAPEL_REGEN_ERROR_KEYS=1 python -m pytest \
        tests/test_error_keys.py::test_error_keys_have_no_drift

then commit ``docs/errors.json``. Without the env var the same test is the CI
drift gate: it regenerates into a temp dir and asserts byte-for-byte equality
with the committed artifact (a no-op regen is a no-op diff).
"""
import io
import json
import os
import re
from pathlib import Path

from django.core.management import call_command
from stapel_core.django.api.errors import REMEDIATION_VOCAB

ERRORS_JSON = Path(__file__).resolve().parent.parent / "docs" / "errors.json"


def _generate(out: Path) -> None:
    call_command("generate_error_keys", "--out", str(out), stdout=io.StringIO())


def test_error_keys_have_no_drift(tmp_path, without_cdn_errors):
    if os.environ.get("STAPEL_REGEN_ERROR_KEYS"):
        _generate(ERRORS_JSON)
        return

    out = tmp_path / "errors.json"
    _generate(out)
    generated = out.read_bytes()
    committed = ERRORS_JSON.read_bytes()
    assert committed == generated, (
        "errors.json drifted — run "
        "STAPEL_REGEN_ERROR_KEYS=1 pytest tests/test_error_keys.py and commit "
        "docs/errors.json"
    )


def test_committed_artifact_shape():
    entries = json.loads(ERRORS_JSON.read_text())
    assert isinstance(entries, list) and entries
    codes = [e["code"] for e in entries]
    assert codes == sorted(codes), "entries must be sorted by code"
    assert len(codes) == len(set(codes)), "codes must be unique"
    for e in entries:
        assert set(e) - {"param_types"} == {"code", "status", "params", "remediation", "en", "owner"}
        assert set(e.get("param_types", {})) <= set(e["params"])
        assert e["owner"] is None or isinstance(e["owner"], str)
        assert e["code"].startswith("error.")
        assert e["status"] == int(e["code"].split(".")[1])
        assert isinstance(e["params"], list)
        assert e["remediation"] in REMEDIATION_VOCAB
        assert e["en"] and isinstance(e["en"], str)
        # Every `{param}` slot in the text is declared in params.
        slots = {m.group(1) for m in re.finditer(r"\{(\w+)\}", e["en"])}
        assert slots <= set(e["params"])


def test_service_keys_present_with_declared_remediation():
    entries = {e["code"]: e for e in json.loads(ERRORS_JSON.read_text())}
    # Profiles-declared canon: every service key is a bad-input error, so its
    # remediation is fix_input. The 404 profile_not_found key is the one that
    # overrides the frontend heuristic (which resolves a 404 not_found to retry).
    assert entries["error.404.profile_not_found"]["remediation"] == "fix_input"
    for code in (
        "error.400.cannot_follow_self",
        "error.400.cannot_block_self",
        "error.400.display_name_too_short",
        "error.400.display_name_forbidden_chars",
        "error.400.display_name_emoji",
        "error.400.display_name_invisible_chars",
        "error.400.invalid_currency",
        "error.400.invalid_avatar_format",
        "error.400.avatar_not_found",
    ):
        assert entries[code]["remediation"] == "fix_input", code
    # Cross-cutting core keys (COMMON_ERRORS) are folded into the artifact.
    assert entries["error.404.not_found"]["remediation"] in REMEDIATION_VOCAB


def test_too_many_ids_is_cores_key_not_registered_here():
    """The batch bound answers core's generic key; a second registration with
    another text is what made instances installing two such packages stale."""
    from stapel_profiles.errors import PROFILES_ERRORS, PROFILES_REMEDIATION

    assert "error.400.too_many_ids" not in PROFILES_ERRORS
    assert "error.400.too_many_ids" not in PROFILES_REMEDIATION
    (entry,) = [e for e in json.loads(ERRORS_JSON.read_text()) if e["code"] == "error.400.too_many_ids"]
    assert entry["owner"] == "stapel_core"
    assert entry["param_types"] == {"limit": "integer", "requested": "integer"}

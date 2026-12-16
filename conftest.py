import uuid

import pytest


def pytest_configure(config):
    from django.conf import settings
    if not settings.configured:
        # Single source of truth for this block lives in _codegen_settings.py
        # so the test harness and the contract-emission harness (make
        # contract) can never drift (contract-pipeline.md §3). Tests keep the
        # bare mount + historical REST_FRAMEWORK (unset), exactly as before
        # the extraction.
        from stapel_profiles._codegen_settings import settings_kwargs

        kwargs = settings_kwargs()
        # The sweep-survival proofs (tests/test_cdn_claims.py) run the real
        # stapel-cdn collector, so the suite installs it. It is a test-only
        # dependency; the library itself never imports it.
        import tempfile

        kwargs["INSTALLED_APPS"] = [*kwargs["INSTALLED_APPS"], "stapel_cdn"]
        kwargs["MIGRATION_MODULES"] = {**kwargs["MIGRATION_MODULES"], "cdn": None}
        kwargs["MEDIA_ROOT"] = tempfile.mkdtemp(prefix="stapel_profiles_media_")
        settings.configure(**kwargs)


@pytest.fixture(autouse=True)
def _reset_throttle_state():
    """Public lookups are rate-limited per caller (audit PROFILE-01) and the
    counters live in the process cache, keyed by user/IP — which every test
    shares. Without this reset a test would inherit the budget its
    predecessors spent, and the suite's outcome would depend on its order."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


@pytest.fixture
def user(db):
    from stapel_core.django.users.models import User

    return User.objects.create_user(
        username=f"u-{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password="testpass-1234",
    )


@pytest.fixture
def other_user(db):
    from stapel_core.django.users.models import User

    return User.objects.create_user(
        username=f"u-{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password="testpass-1234",
    )


@pytest.fixture
def authed_client(api_client, user):
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def without_cdn_errors():
    """Hide stapel-cdn's error keys from the registry for one test.

    The suite installs stapel-cdn so the sweep-survival proofs can run the
    real collector. The committed `docs/errors.*` artifacts are emitted by
    `make contract` from a profiles-only instance, so the drift gates compare
    against a registry without the collector's keys.
    """
    from stapel_core.django.api import errors as core_errors

    names = (
        "_GLOBAL_REGISTRY",
        "_LANGUAGE_REGISTRY",
        "_REMEDIATION_REGISTRY",
        "_PARAM_TYPE_REGISTRY",
        "_OWNER_REGISTRY",
    )
    saved = {name: dict(getattr(core_errors, name)) for name in names}
    import json
    from pathlib import Path

    from stapel_cdn.errors import CDN_ERRORS

    committed = {
        entry["code"]
        for entry in json.loads(
            (Path(__file__).resolve().parent / "docs" / "errors.json").read_text()
        )
    }
    # A code the module itself already ships stays visible.
    hidden = set(CDN_ERRORS) - committed
    for name in names:
        registry = getattr(core_errors, name)
        for code in hidden:
            registry.pop(code, None)
    try:
        yield
    finally:
        for name in names:
            registry = getattr(core_errors, name)
            registry.clear()
            registry.update(saved[name])

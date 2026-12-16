"""The avatar claim: every write path registers it, none can lose it.

``stapel-cdn`` reaps every upload nobody claimed ``UNCLAIMED_TTL_HOURS``
after it arrived. ``Profile.avatar`` is a ``CdnRefField``, so the claim is
registered by the field on the only path every ORM write shares. The proofs
below run the REAL sweep (``stapel_cdn.testing.sweep_survival``, a TTL plus an
hour ahead) after each way an avatar can be written:

* serializer ``create`` and ``update`` (the HTTP ``PATCH /me`` path),
* the OAuth avatar import in ``user.registered`` (``update_or_create``),
* a direct / admin ``save()``,

and the release paths: replaced, cleared, archived by a merge, deleted.
A URL, a Gravatar hash or a file key is a legitimate avatar value that is no
CDN ref and claims nothing.
"""
import types
import uuid

import pytest
from stapel_cdn.testing import sweep_survival
from stapel_core.django.cdn import claims
from stapel_core.django.cdn.claims import UntrackedCdnRefWrite

from stapel_profiles.actions import _merge_profiles, handle_user_registered
from stapel_profiles.models import Profile
from stapel_profiles.serializers import ProfileCreateUpdateSerializer

KIND = "avatar"


def _patch_me(user, avatar):
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(user=user)
    return client.patch("/me", {"avatar": avatar, "avatar_source": "cdn"}, format="json")


def _import_event(user_id):
    return types.SimpleNamespace(
        payload={
            "user_id": str(user_id),
            "auth_type": "oauth",
            "avatar_url": "https://provider.example/me.png",
        },
        event_id="evt-reg-claims",
    )


@pytest.mark.django_db
def test_avatar_survives_sweep_every_write_path(user, monkeypatch):
    """Serializer create, serializer update, OAuth import and a direct save
    each leave their avatar claimed through the sweep."""
    import stapel_core.comm as comm

    with sweep_survival() as media:
        # serializer create
        created_ref = media.upload_image(user, kind=KIND)
        ser = ProfileCreateUpdateSerializer(
            data={"avatar_source": "cdn", "avatar": created_ref}
        )
        assert ser.is_valid(), ser.errors
        ser.save(user_id=uuid.uuid4())
        media.assert_survives(created_ref)

        # serializer update, over the public HTTP path
        updated_ref = media.upload_image(user, kind=KIND)
        response = _patch_me(user, updated_ref)
        assert response.status_code == 200, response.data
        assert Profile.objects.get(user_id=user.id).avatar == updated_ref
        media.assert_survives(updated_ref)

        # OAuth import: `cdn.import_from_url` hands back a ref, the handler
        # stores it with `update_or_create`
        imported_ref = media.upload_image(user, kind=KIND)
        oauth_user = uuid.uuid4()
        monkeypatch.setattr(
            comm, "call", lambda name, payload=None, **kw: {"ref": imported_ref}
        )
        handle_user_registered(_import_event(oauth_user))
        assert Profile.objects.get(user_id=oauth_user).avatar == imported_ref
        media.assert_survives(imported_ref)

        # direct / admin write
        direct_ref = media.upload_image(user, kind=KIND)
        profile = Profile.objects.create(user_id=uuid.uuid4())
        profile.avatar = direct_ref
        profile.save()
        media.assert_survives(direct_ref)

        # a create that carries the ref from the start
        created_direct = media.upload_image(user, kind=KIND)
        Profile.objects.create(
            user_id=uuid.uuid4(), avatar=created_direct, avatar_source="cdn"
        )
        media.assert_survives(created_direct)


@pytest.mark.django_db
def test_replaced_avatar_is_released_and_the_new_one_kept(user):
    with sweep_survival() as media:
        first = media.upload_image(user, kind=KIND)
        profile = Profile.objects.create(
            user_id=user.id, avatar=first, avatar_source="cdn"
        )
        media.assert_survives(first)

        # Uploaded after the first sweep: an unclaimed upload does not survive it.
        second = media.upload_image(user, kind=KIND)
        profile.avatar = second
        profile.save()
        media.assert_reaped(first)
        media.assert_survives(second)


@pytest.mark.django_db
def test_cleared_avatar_is_released(user):
    with sweep_survival() as media:
        ref = media.upload_image(user, kind=KIND)
        profile = Profile.objects.create(
            user_id=user.id, avatar=ref, avatar_source="cdn"
        )
        media.assert_survives(ref)

        profile.avatar = None
        profile.save()
        media.assert_reaped(ref)


@pytest.mark.django_db
def test_deleted_profile_releases_its_avatar(user):
    with sweep_survival() as media:
        ref = media.upload_image(user, kind=KIND)
        profile = Profile.objects.create(
            user_id=user.id, avatar=ref, avatar_source="cdn"
        )
        media.assert_survives(ref)

        # The erasure path: a queryset delete, no `Model.delete()`.
        Profile.objects.filter(user_id=user.id).delete()
        assert not Profile.objects.filter(pk=profile.pk).exists()
        media.assert_reaped(ref)


@pytest.mark.django_db
def test_merge_archives_the_profile_and_releases_its_avatar(user, other_user):
    with sweep_survival() as media:
        ref = media.upload_image(user, kind=KIND)
        Profile.objects.create(user_id=user.id, avatar=ref, avatar_source="cdn")
        media.assert_survives(ref)

        _merge_profiles(user.id, other_user.id)
        assert Profile.objects.get(user_id=user.id).merged_into == other_user.id
        media.assert_reaped(ref)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "value,source",
    [
        ("https://provider.example/me.png", "url"),
        ("0123456789abcdef0123456789abcdef", "gravatar"),
        ("uploads/2026/me.png", "file"),
        # Shaped like neither a hash ref: wrong length / not hex.
        ("avatar/not-a-hash", "file"),
    ],
)
def test_non_cdn_avatar_claims_nothing(monkeypatch, value, source):
    from stapel_core.django.cdn import ref_sync

    published = []
    monkeypatch.setattr(
        ref_sync, "sync_cdn_refs", lambda *a, **k: published.append(a)
    )
    profile = Profile(user_id=uuid.uuid4(), avatar=value, avatar_source=source)
    assert claims.claim_refs(profile) == frozenset()

    profile.save()
    profile.avatar = None
    profile.save()
    assert published == []


@pytest.mark.django_db
def test_claim_identity_is_pinned():
    """The key every deployed claim sits under: renaming it orphans them."""
    user_id = uuid.uuid4()
    profile = Profile(user_id=user_id)
    assert claims.claim_key(profile) == ("profiles", "profile", str(user_id))
    resolved = claims.claim_for(Profile)
    assert (resolved.service, resolved.entity_type) == ("profiles", "profile")


@pytest.mark.django_db
def test_merged_profile_claims_nothing():
    ref = "avatar/" + "a" * 64
    live = Profile(user_id=uuid.uuid4(), avatar=ref, avatar_source="cdn")
    assert claims.claim_refs(live) == frozenset({ref})
    archived = Profile(
        user_id=uuid.uuid4(),
        avatar=ref,
        avatar_source="cdn",
        merged_into=uuid.uuid4(),
    )
    assert claims.claim_refs(archived) == frozenset()


@pytest.mark.django_db
def test_bare_queryset_update_of_the_avatar_is_refused(user):
    Profile.objects.create(user_id=user.id)
    with pytest.raises(UntrackedCdnRefWrite):
        Profile.objects.filter(user_id=user.id).update(avatar="avatar/" + "b" * 64)

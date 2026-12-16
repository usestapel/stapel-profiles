# Changelog

## [0.24.0] — 2026-12-16

Requires stapel-core 0.105.0 (stapel-cdn 0.33.0 for the test suite). One
`AlterField` migration (`0021`), no DDL (`sqlmigrate` prints none), no data
migration. `docs/schema.json` is unchanged.

- **The avatar's CDN claim is registered by the field, on every write path.**
  `Profile.avatar` is a `CdnRefField`; the claim key stays
  `profiles/profile/<user_id>`. Before, only `ProfileCreateUpdateSerializer.update`
  claimed it: a profile created with an avatar, the avatar imported from an
  OAuth provider at registration, and any admin or direct write left the
  uploaded image unclaimed, and stapel-cdn destroyed it 48 hours later. The
  hand-written sync in the serializer is gone.
- A URL, Gravatar hash or file-key avatar claims nothing; only
  `<kind>/<64 hex>` values are claimed.
- Replacing, clearing, erasing or archiving (account merge) a profile
  releases the claim. The merge archives through `claims.update`; a bare
  `QuerySet.update(avatar=...)` on a profile now raises `UntrackedCdnRefWrite`.
- Tests prove survival with the real sweep (`stapel_cdn.testing.sweep_survival`)
  for serializer create, serializer update, the OAuth import, a direct save,
  and release for replace, clear, delete and merge; `cdn_claim_proof =
  "require"`. The suite installs stapel-cdn (CI also installs libvips).
- **Upgrade order** for a fleet (MODULE.md, "CDN claim"): pause the sweep ->
  deploy -> `cdn_claims_sync --json` twice -> verify with
  `cdn_sweep_unclaimed --dry-run --as-of +49h --json` -> restore the sweep.
  Media already reaped cannot be restored; `cdn_claims_sync` reports it as
  `unresolved`.

## [0.23.4] — 2026-12-02

Contract artifacts regenerated under stapel-core 0.100.0; floor raised.

## [0.23.3] — 2026-11-20

Patch. No migration. Requires stapel-core 0.99.3. A strict client generated
from the contract could not decode two answers; both now match it.

- **Avatar tiers are strings on the wire.** `avatar_image` on `/me` (GET,
  PATCH), `/{user_id}`, `/batch` and `/me/blocked` left through core's
  `StapelImageSerializer`, so a laddered avatar (`file`/`cdn`) served
  `"tier": 120` where `VariantMetaDTO.tier` declares a string. Every profile
  with an uploaded picture failed to decode.
- **Withheld means null, never absent.** The public read and the batch
  answered a caller without an account (no session or a guest session) with
  `location_*`, the follower counts and `relationship_status` missing, all
  `required`. A field the visibility policy withholds now keeps its key and
  answers `null`; `location_display_name_narrow`/`_broad` are declared
  nullable for that; `relationship_status` is `null` without an account.
- **Follower and following counts are visible to callers without an
  account** (`PROFILES_PUBLIC_FIELDS_ANONYMOUS` default): counts, not the graph.
- **`profiles.W005`**: a visibility policy withholding a field the contract
  declares non-nullable is reported at `manage.py check`.
- **Wire gate on every caller state** (`tests/test_contract_wire.py`): each
  recipe request is replayed with no session, as a guest and as a stranger,
  and every answer is validated against `schema.json` and `schema.v2.json`;
  recipes cover an uploaded avatar with its ladder and the owner's own card.
  Seen red on 0.23.2 for both defects above.
- `docs/schema.v2.json` binds `error.404.not_found` on the language detail
  (core 0.99.3's generic-lookup 404).

## [0.23.2] — 2026-11-20

Patch. No migration, no consumer edit. Requires stapel-core 0.99.1.

- **`error.400.too_many_ids` is core's key.** The batch bound raises it with
  `requested` and `limit` exactly as before (same text, now typed `integer`
  in `errors.json`); this package no longer registers or translates it. Two
  packages registered the key with different texts, so an instance
  installing both failed core's stale-translation gate.

## [0.23.1] — 2026-11-20

Patch. No migration, no consumer edit. Requires stapel-core 0.99.0.

- **Contract profile 2:** `docs/schema.v2.json` (stapel_tools.codegen
  `contract_profile=2`) beside the unchanged-profile `docs/schema.json`, for a
  native client generator: bearer scheme, public operations from the running
  permission stack, error codes bound per response (`x-stapel-errors`).
- **Examples:** 5 of 21 examples did not validate against their own schema —
  `ProfileResponse` / `ProfilePublicResponse` without `display_name`,
  `avatar_image` (and `theme`, `app_language`), the batch and contacts lists
  without a single item. Completed in the DTO docstrings; `Example: false`
  fields are kept by core 0.99.0.
- **Celery is not a dependency.** Nothing at runtime uses it; the
  contract-emission harness imported it unconditionally and the package
  declared `celery>=5.3` to satisfy that. The harness binds an eager app only
  when celery is installed; `tests/test_celery_optional.py` emits the contract
  with celery unimportable.
- Gates (`tests/test_contract_profile2.py`, on stapel-tools 0.84.0's
  `contract_gates`): `schema.v2.json` is profile 2 of the same surface with
  bound codes drawn from `errors.json`; every example in both documents
  validates against its schema (inversion included); no `@action` declares a
  permission, authenticator or throttle its mount never runs.

## [0.23.0] — 2026-11-05

- **`profiles.social_graph {user_id, limit?}` → `{following, blocked,
  truncated}`** — one person's graph as a read-time feed needs it.
  `following` is whom the user follows, newest follow first, minus anyone
  blocked, cut at `min(limit, PROFILES_FOLLOWING_MAX)` (new key, default
  5000) with `truncated: true`. `blocked` is every id with a block in either
  direction, as one undirected list that names no blocker, and is never cut.
  A malformed id raises, so the caller answers 503 rather than an empty
  graph. In-process: `stapel_profiles.relationships.social_graph`.

## [0.22.1] — 2026-10-22

- **Follow works for a registered user with no profile row.** `GET /<id>`
  already answered 200 (an empty profile) for such a person, while
  `POST /<id>/follow` answered 404 because it demanded a stored row. Accounts
  born on paths that never emitted `user.registered` (stapel-auth's phone
  sign-up, admin broker and SSO before 0.49) showed a broken Follow button.
  Follow now asks `cards.existing_users`, the same seam the detail view uses.

## [0.22.0] — 2026-09-18

Minor: the erasure protocol is core's, not this module's copy of it.

`apps.ready()` now calls
`stapel_core.gdpr.register_gdpr_owner("profile", ("account",),
erasure.erase_subject)`. That one call subscribes `gdpr.erasure.requested`,
`gdpr.owner.probe` and the deprecated `user.deleted`, builds the receipt
inside the erasure's transaction with a deterministic `receipt_id`, stays
silent for a subject type this module does not claim, logs and drops a
malformed payload, and answers the probe from the subscriber that erases.

`actions.handle_erasure_requested`, `actions.handle_owner_probe`,
`actions.handle_user_deleted`, `actions._receipt` and the two local payload
schemas are deleted. Nothing about the erasure itself changed: the same
`erasure.erase_account` removes the same rows in both directions and returns
the same counts, under the same owner name `profile` — receipts and
`ErasurePart` rows are keyed by that name, and renaming it would orphan every
row an orchestrator already holds.

**Why it matters in a service.** Core's provider bridge answers
`gdpr.erasure.requested` for a registered `GDPRProvider` that nothing else
answers for. A library that ALSO hand-wrote the protocol made the bridge's
decision an app-level guess (`gdpr.W012` at core 0.85.1): it yields for every
section that app registers, whether or not the hand-written handler speaks for
that one. One registration makes the question exact, and `manage.py check` on
this module's settings now reports neither `gdpr.W012` nor `gdpr.E011` —
pinned by a test, alongside one fan-out writing exactly one receipt per part.

`erasure.erase_subject` takes the protocol's third argument (`workspace_id`,
accepted and ignored — a profile is not partitioned by workspace) and answers
`None` for an unclaimed subject type instead of raising `KeyError`: `None` is
what receipts nothing.

Floor: `stapel-core>=0.85.1`.

## [0.21.1] — 2026-09-17

Patch: delete this module's copies of `gdpr.section.erased` and
`gdpr.owner.alive`. They were refusing other owners' receipts.

`stapel-core` owns both facts and has shipped schemas for them since 0.81.0.
This module's copies pinned `owner` to `{"const": "profile"}` and required
`owner`, `subject_type`, `subject_key` and `counts`, which core leaves
optional.

`stapel_core.comm` registers one schema per action name for the whole process,
so in any service that loaded this copy it became the contract for *every*
emitter — and a receipt from `identity_mirror:iron-profiles`, or from any owner
but `profile`, was rejected. The receipt is emitted inside the erasure's own
transaction, so the rejection rolled the erasure back while the orchestrator
counted a success. Confirmed by `stapel_core.comm.E010` at core 0.82.2.

The floor moves to `stapel-core>=0.81.0`, the release that ships the two
schemas. Tests validate against the owner's schema now, which is the one a
service actually loads.

## [0.21.0] — 2026-09-16

> **Read this before trusting the `v0.20.7` tag.** That tag is pushed and it
> points at `bc6f997`, a commit whose `pyproject.toml` already reads
> **0.21.0** — so publishing from it would upload a 0.21.0 wheel under a
> `v0.20.7` label. The tag is deliberately **left in place**: moving a pushed
> tag is worse than a wrong one, because anyone who already fetched it keeps
> the old target silently.
>
> What each version actually is:
>
> | version | commit | state |
> | --- | --- | --- |
> | 0.20.6 | `6c54441` | tagged `v0.20.6`, published to PyPI |
> | 0.20.7 | **never existed as a tree** | the tag `v0.20.7` points at `bc6f997`, which is 0.21.0 |
> | 0.21.0 | `bc6f997` | the version every artifact in this repo reports |
>
> `bc6f997` carries two pieces of work at once: the backfill fix written as
> 0.20.7, and this release's contract fixes and version bump. Two writers were
> in this tree at the same time and one commit took both sets of staged files.
> Nothing was lost — the backfill notes are a section of 0.21.0 below, with
> their author's prose kept word for word.
>
> `v0.20.7` should not be published. The next tag should be `v0.21.0`, cut from
> a commit whose version matches it.


### Fixed — three fields that declared a concrete type and sent null

Found by `tests/test_contract_wire.py`, added in this release: it performs
every operation the committed `docs/schema.json` declares and validates the
body it gets back. All 24 operations are driven, most in BOTH interesting
states — a profile with an avatar and one without, a written row and an
unwritten one, a verified contact and an unverified one. That mattered: all
three findings are null on the EMPTY state, and a recipe that only ever builds
the fully populated object cannot see them.

`ProfilePublicResponse.created_at` was a required non-nullable string and came
back **null for any registered account with no profile row** — the common state
right after signup. `views._unwritten_profile` answers 200 from an *unsaved*
`Profile(user_id=…)`, and `created_at` is `auto_now_add`, so it is never
stamped. It is now `str | None`. Inventing a timestamp for a row that does not
exist was the other way to make the contract true, and it would have been a lie
about when the profile was made. `GET /{user_id}` and `POST /batch` are the
only two callers of that branch; `ProfileResponse.created_at`, the own-profile
surface, stays non-nullable because nothing answers it from an unwritten row.

`ProfilePublic.avatar_image` was a required non-nullable `StapelImage` and came
back null for every blocked profile without a picture, on `GET /me/blocked`.
`avatar_image()` returns None on its first branch; the field now declares
`allow_null`. This is the one operation whose declared body is the **model**
serializer rather than a DTO — the DTO-shaped surfaces already declared it
nullable because their dataclass says `Optional[StapelImageDTO]`, which is why
it was the only one wrong.

### Added — the contract is proved against the wire

`docs/schema.json` is emitted from `@extend_schema` annotations, and an
annotation is a claim the generator cannot check against the method body.
`tests/test_contract.py` compares the committed document against a fresh
emission of the same annotations: both sides come from the claim.

The new gate drives all 24 operations, `UNDRIVABLE` is empty, and the
mount is the **emission** mount (`profiles/api/`) — the pytest urlconf mounts
the paths bare, so until now no path in the committed document was reachable
under the suite's own urlconf.

One observation left for an owner decision rather than fixed: an **anonymous**
`GET /{user_id}` returns 8 of the 14 declared-required fields. The serializer
states that the declared surface is the member policy, so it is a stated design
rather than an unnoticed lie — but a client generated from the schema still
gets fewer fields than declared when signed out.


### Also in 0.21.0 — the backfill read the shadow table and reported a confident zero

*(Written as `0.20.7`, and it never shipped under that number: the commit that
carried it also carried this release's version bump, so the tree it tagged says
`0.21.0`. The work is unchanged and the prose below is its author's; only the
heading is reparented, so the file describes the version that actually exists.)*


`backfill_profiles` enumerated `get_user_model()`, which is right for a
monolith and useless for a split deployment: there that table is a SHADOW,
populated only when a person has presented a JWT to *this* service. So the
users most likely to lack a profile — the ones who never opened the product —
are missing from it too.

Caught on the fleet it was written for, within minutes of shipping: 33
accounts in auth had no profile row, only **2** of them existed in profiles'
shadow table, and the command printed `missing: 0`. It was telling the truth
about the wrong question, which is the worst shape a backfill can have.

`--user-ids-file` takes the authoritative ids from outside (one per line, `-`
for stdin, blanks/`#`/duplicates tolerated), overrides the local table, and
skips the `is_active` filter because this service cannot know an id's active
state — the caller selected the ids and owns that judgement. The default mode
is unchanged for monoliths, and both modes now name their source in the output
so a run cannot be read without knowing which list it asked.

## [0.20.6] — 2026-09-16

Re-cut of 0.20.5, whose contract artifacts were not regenerated after the
version bump: `docs/capabilities.json` embeds the version string, so the drift
gate failed CI and the PyPI publish never ran. No code difference from 0.20.5
— the tag exists, the release does not, and a re-cut is cheaper than moving a
pushed tag. The gate did its job; the mistake was mine for bumping the version
without running `make contract`.

## [0.20.5] — 2026-09-16 (tagged, never published)

### Fixed — a profile is keyed on the identity, not on the signup flow

Provisioning listened to ``user.registered`` only, and that is the wrong half
of a deliberate pair. Auth emits two different facts and says so in as many
words (``stapel_auth.events.UserProjectionPayload``: "NOT a second
``user.registered``"):

* ``user.registered`` is a **milestone** — a person completed a signup FLOW —
  emitted from the registration helper, carrying dead-reckoning hints auth
  does not even store (``avatar_url``, ``display_name``, ``language``);
* ``user.created`` is the **identity row itself**, emitted from a
  ``post_save`` observer, so it fires for every account born by ANY route:
  org provisioning (``auth.provision_user``), an admin action, a login grant,
  a JWT shadow row.

Subscribing to the milestone alone stranded every account born the other way.
Measured on a live fleet, 2026-09-15: **33 of 265 accounts (12.5%) had no
profile row**, 24 of them with a ``user.created`` event and no
``user.registered`` — and 16 of those had signed up that same month, so it was
accruing rather than historical. The symptom is the one provisioning already
existed to prevent: a public read of that person answers 404 and the product
has no name to render anywhere.

``user.created`` now provisions the row. Both subscriptions stay, and neither
makes the other redundant — this one creates the row, ``user.registered`` goes
on seeding the hints only the milestone carries. ``get_or_create`` makes the
overlap a no-op in whichever order the two arrive, which matters because they
are separate outbox rows with no ordering guarantee between them.

**The two events are NOT merged and neither is deprecated.** They are distinct
facts with distinct payloads and distinct emission points; collapsing them
would lose the hints and the milestone semantics both.

### Added — ``manage.py backfill_profiles``

The source is fixed, but accounts that predate the emitter still have no row,
and so does every deployment adopting this module into a product that already
has users. The command creates the missing EMPTY rows and nothing else: it
invents no name, imports no avatar, and never touches an existing row, so it
cannot overwrite what a human set and is safe to re-run.

``--dry-run`` reports and writes nothing. ``--limit`` bounds a first run.
Inactive accounts are skipped by default (a deactivated account is rendered
nowhere, and the population most likely to be inactive is the one somebody is
in the middle of removing); ``--include-inactive`` overrides. Work is batched
so a large user table does not hold one transaction open for the whole run,
and each row goes through ``get_or_create`` so a race with the live event
handler is a no-op rather than a crash.


## [0.20.4] — 2026-09-14

### Fixed — `docs/capabilities.json` version drift (0.20.3 never published)

0.20.3's tag was cut before `docs/capabilities.json`/`docs/llms.txt` were
regenerated against the bumped `pyproject.toml` version — the installed
egg-info still read 0.20.2 when `make contract` ran, so it baked the old
version string into the emitted docs. CI's contract-drift gate correctly
failed the release on `test_contract.py::test_capabilities_envelope`
(envelope said 0.20.2, `pyproject.toml` said 0.20.3) before the package
ever built — nothing named 0.20.3 reached PyPI. This release is otherwise
identical to 0.20.3.

## [0.20.3] — 2026-09-14

Patch: `display_name` widened from 35 to 80 characters.

### Changed — `display_name` `max_length` 35 → 80

A client fleet's storefront seed hit `400` on `PATCH /profiles/api/v1/me/`
for a 36-character shop name («Магазин электроники «Гаджет Маркет»»). 35
was sized for a person's name; a shop name commonly carries quotes plus a
legal form (ООО/ИП/…) and clears it routinely.

Raised consistently in the two places that declared the bound —
`Profile.display_name` (`models.py`) and `ProfileCreateUpdateSerializer`
(`serializers.py`), which already agreed with each other at 35 — plus the
comm Function payload contract (`schemas/functions/profiles.set_display_name.json`,
enforced at the `profiles.set_display_name` call boundary when
`STAPEL_COMM["VALIDATE_SCHEMAS"]` is on). `profiles.validate_display_name`'s
JSON schema carries no `maxLength` and needed no change; the canon validator
itself (`validators.validate_display_name`) has never checked length — the
bound has always lived on the field, read dynamically off the model in the
registration-hint pre-fill (`actions.py`), so that path needed no change
either.

Migration `0020_alter_display_name_max_length_80` is expand-only —
widening a `CharField`'s `max_length` is metadata-only on every backend this
module targets (Postgres/SQLite/MySQL `VARCHAR`); no data migration, every
existing row already satisfies the wider bound.

`make contract`: `docs/schema.json`'s `display_name` component moves
`maxLength: 35` → `80`; no other line changes.

## [0.20.2] — 2026-09-11

Patch: the registration door actually opens. Measured on a stand, not here —
which is the more interesting half of this entry.

### Fixed — the 403 door's key was buried one level down

`POST /profiles/api/v1/contacts/reveal` as an anonymous caller answered 403
with `localizable_error: "error.403.forbidden"` at the **top level** and
`error.403.contacts_registration_required` nested at
`params.detail.localizable_error`. A client branches on the top-level key, so
the storefront could not tell the door from any other refusal and never sent
anybody to registration.

The cause: `ContactsDoorMixin` built the envelope itself with
`StapelErrorResponse` and handed the whole dict to DRF as the exception's
`detail`. `stapel_exception_handler`'s tier 4 re-dresses every DRF refusal it
does not recognise — it keeps DRF's status and headers and moves the original
body to `params["detail"]`, choosing the top-level key from
`exc.detail.code` → `exc.default_code` → the generic key for the status. A
dict named nothing, so the generic key won.

The fix is to **name** the refusal instead of dressing it:
`ContactsRegistrationRequired.default_code` is the registered key, and the
handler builds the envelope. That is the seam
`stapel_core.django.api.permissions.MandateUnavailable` already uses, and the
one stapel-tools **R012** says a view must not take a refusal away from.

### Fixed — the test harness ran a different exception handler than production

This is the defect behind the defect. `conftest.py` configures Django through
`_codegen_settings.settings_kwargs(contract=False)`, which set no
`REST_FRAMEWORK` at all — so the whole suite ran under DRF's bare exception
handler, which renders a dict `detail` verbatim. Every error-shape assertion
in this module was green against a handler no deployment runs. The test that
should have caught this **asserted the right string and passed**, which is
worse than having no test, because it was counted.

`settings_kwargs(contract=False)` now sets one key:

```python
REST_FRAMEWORK = {"EXCEPTION_HANDLER": "stapel_core.django.api.errors.stapel_exception_handler"}
```

DRF's own defaults still cover authentication, permissions and renderers (the
historical test layout, `force_authenticate`, `AllowAny` views); only the
error seam is now production's. No existing test needed changing —
440 of them were already correct and merely untested where it mattered.

### Changed — the door is on every contacts endpoint, not only the reveal

A guest opening their own contacts screen used to get the generic
`error.403.forbidden` while the storefront button got a named key: one
visitor, two answers, from two screens of the same product. All six views now
carry `ContactsDoorMixin`. With it, no contacts endpoint answers **401** any
more — a caller with no credentials gets the same named 403 as a guest — so
the `401` response declarations are gone from `docs/schema.json` (the only
contract change in this release).

### Added — gates that assert what a client reads

* `test_every_refusal_names_itself_at_the_top_level` — a table of eight
  refusals (both doors on both surfaces, invalid phone, duplicate, foreign
  contact, invalid code) asserting `response.json()["localizable_error"]`
  **is** the specific code, that it is not one of the eight generic
  per-status keys, and that this module's envelope is not also nested inside
  `params.detail`.
* `test_the_reveal_budget_429_names_itself_at_the_top_level`,
  `test_every_otp_refusal_names_itself_at_the_top_level` (429 + 503),
  `test_the_invalid_policy_400_names_itself_and_carries_the_vocabulary`.
* `test_a_guest_gets_the_same_named_door_on_every_contacts_endpoint` — all
  eight method/path pairs.
* `test_the_suite_runs_the_fleets_error_seam` — asserts
  `api_settings.EXCEPTION_HANDLER is stapel_exception_handler`. It guards the
  premise the rest of the section rests on: if the harness ever drifts back,
  this says so instead of every other test quietly going hollow.

Reintroducing the 0.20.1 shape turns 14 of these red, with exactly the
symptom measured on the stand.


## [0.20.1] — 2026-09-11

Patch: the contract artifact, re-emitted against the current `stapel-core`.

`docs/schema.json` carried one stale line — the `error_language` field's
description on the shared `StapelError` component, whose wording
`stapel-core` changed in 0.65.0. Nothing in this module produced it and
nothing in this module reads it, but the drift gate compares bytes, so CI
(which always installs the newest core) went red on 0.20.0's tag and the
release gate correctly refused to publish it. **0.20.0 was tagged and never
published; 0.20.1 is that release plus this one regenerated line.** Nothing
else differs, and the floor is unchanged — the wording is cosmetic, so
raising `stapel-core>=` for it would be a floor nobody's behaviour needs.

The lesson is about the gate, not the line: a contract emitted against one
version of a dependency and verified against whatever is newest is a gate
that can go red without anybody touching the module. It is still the right
gate — it caught a real byte difference between what this package ships and
what its consumers would generate.


## [0.20.0] — 2026-09-11

Minor: a seller can publish a phone number, decide who may read it, and see
how often it was handed over — and a listing still has no phone field.

### Added — `contacts`, an app-internal sub-module

A number is not an attribute of an advert. It is a separate resource with
its own owner, its own proof, its own policy and its own journal, and it is
handed over by **one** endpoint that decides, per number, whether *this*
viewer may have it. Two new tables (`profiles_contact`,
`profiles_contact_reveal`, expand-only migration `0019_contacts`), eight new
endpoints, and one new bit on the public profile.

**The owner's side** — `GET/POST /profiles/api/v1/contacts`,
`PATCH/DELETE .../contacts/<id>`, `POST .../contacts/<id>/verify/request`
and `.../verify/confirm`, `GET .../contacts/<id>/reveals/summary`. Several
numbers per person, each with a label, an on/off switch and a policy
(`members` | `verified` | `nobody`). Stored E.164, unique per
`(owner_key, value)` — the same person may not store one number twice, and
two people *may* share one, because a family phone is a real thing and a
global unique index would answer "is this number already on the site" for
anyone who can hit the create endpoint. Somebody else's contact answers
**404**, never 403: a 403 would confirm the row exists.

**Unproven is invisible.** A new contact has no `verified_at`. It exists, it
is listed to its owner, and it is revealed to nobody until an SMS code
confirms it. The code is not this module's: `CONTACTS["OTP_PROVIDER"]` is a
dotted path defaulting to `stapel_auth.otp.services.PhoneVerificationService`,
so the TTL, the attempt budget, the resend cooldown and `USE_MOCK_SMS_OTP`
stay in the one place the fleet already keeps them. A deployment running
profiles *without* stapel-auth falls back to `contacts.otp.CoreOneTimeCodeProvider`
— the thinnest use of the same `stapel_core.verification.codes` store, this
module's own policy numbers. A path a deployment **stated** raises instead
of falling back: hiding a typo behind a working-looking flow would hand it a
verification policy it never asked for.

### Added — `POST /profiles/api/v1/contacts/reveal`

The one endpoint that emits a stored number to somebody who does not own it.
Four things happen and the order is the design:

1. **the door.** No account, no number. A guest session is
   `is_authenticated` and nobody registered, so `IsNotAnonymousUser` refuses
   it — and the refusal carries `error.403.contacts_registration_required`
   rather than the generic 403, because the storefront's correct reaction is
   to open full registration and it can only know that from the key. The
   signed-out internet gets the **same** key: a 401 for one and a 403 for the
   other would give the frontend two doors to one room.
2. **the budget.** `CONTACTS["REVEAL_PER_HOUR"]` (30) per viewer, spent
   *before* the rows are read, so abandoning responses does not mine the
   endpoint. Over it: 429 `error.429.contacts_reveal_budget` with
   `retry_after` in seconds, so the client can say "in 7 minutes" instead of
   "later". The ceiling is on the **viewer**, not on the number — the thing
   worth stopping is one account walking the catalogue, not many buyers
   calling one popular seller.
3. **the policy**, per number, per viewer. `verified` reads the viewer's
   `is_email_verified` / `is_phone_verified` — the same anchors stapel-auth
   sets, so "verified" means here what it means everywhere else.
4. **the journal.** One `ContactReveal` row per number handed over, with
   viewer, listing id and IP (`stapel_core.netintel.client_ip`). A policy
   says who *may*; only these rows say who *did*.

An empty `phones` list is a normal 200, and "this seller has nothing
published" is deliberately indistinguishable from "nothing for you" — that
distinction is itself a fact about the seller. The owner asking for their own
numbers always gets all of them, unbudgeted and unjournalled. The response
carries `Cache-Control: no-store`, and so does the 429: a cached refusal
would make a spent budget look permanent to a shared cache.

### Added — `contacts` on the public profile reads

`GET /profiles/api/v1/<user_id>` and `POST .../batch` now carry
`contacts: {"phone": bool}` — true iff the person has at least one phone that
is switched on, proven, and not withheld from everyone. It is the **only**
thing the contacts sub-module puts on any other surface, and it is a bit, not
a number. Viewer-independent on purpose: a bit that moved with the viewer
would leak the policy itself ("the button vanished when I signed out, so that
number is members-only") and would make a public field uncacheable. In both
default policy lists (`PROFILES_PUBLIC_FIELDS` and `..._ANONYMOUS`) for the
same reason `created_at` is in both — the visitor who has not registered yet
is exactly the one the "Show phone" button exists to send to registration.
Batched reads precompute it in one query (`CTX_CONTACTS`), so a 50-tile grid
costs four queries rather than fifty-four.

A test greps **every** serialized response this module produces for the
fixture number, and a companion test asserts the owner's own list still
carries it — a leak gate that also passes when the feature is simply broken
is not a gate.

### Added — GDPR covers contacts in both directions

The export carries the numbers this person published (with reveal counts)
*and* `contact_reveals_made` — the reveals they performed, naming the number
by value, with listing and IP. Erasure removes both: their contacts (their
own journal cascading with them) and the rows where they were the **viewer**
of somebody else's number. Those rows name this person and their address, so
they are their data sitting in another owner's counter; erasing them costs
that owner a number in a count, keeping them would leave an erased account's
id and IP in a table anyone could be shown. New receipt counts: `contacts`,
`contact_reveals`.

### Notes

* **Normalisation** is `phonenumbers` with `is_possible_number`, not
  `is_valid_number`. The strict check tests a number against allocation
  metadata that ships with the library and goes stale; a freshly allocated
  range answers False, and refusing it would tell a real person their working
  phone does not exist. What proves a number here is the SMS code, and
  nothing is revealed without one.
* **Storage** is the number as written, not a hash — it is handed back out to
  viewers the policy admits, so a one-way transform would make the feature
  impossible. Column-level encryption is a deployment decision this wave does
  not take; what it does instead is keep the number off every surface but one
  and record every time that one surface emits it.
* `phonenumbers>=8.13` is now a **declared** dependency. It was already
  reachable through stapel-core, but a module that imports a package depends
  on it whether or not a sibling happens to pull it in.
* New settings block `STAPEL_PROFILES["CONTACTS"]` — the module's first
  nested key, read key by key so a deployment may state one knob without
  losing the other two. Structural config, not a capability axis.
* `CONFIG.MD` now exists (the package already shipped it in
  `package-data`): one row per key this module reads, plus the host settings
  it reads outside its own namespace.

## [0.19.2] — 2026-09-07

Patch: a seller page can say how long the seller has been here.

### Added — `created_at` on the public profile reads

`GET /profiles/api/v1/<user_id>` and `POST .../batch` now carry
`created_at`, the ISO 8601 time the **profile** was created. A storefront's
seller panel renders "on the site since March 2024" from it. The fact was on the
model all along and on `/me` only, so the one caller that could read it was
the person themselves — the surface where it matters is somebody else's
page. `profiles.public_cards` already answered with the same fact under the
name `member_since`, coarsened to a date; that projection is unchanged, and
this is the timestamp the model stores.

It is **tenure, not PII**: it names nobody, locates nobody, and nothing
about signing in moves it — `created_at` is not a last-seen or activity
signal, and `updated_at` stays off the public projection. That is why it is
in **both** default policy lists, `PROFILES_PUBLIC_FIELDS` and
`PROFILES_PUBLIC_FIELDS_ANONYMOUS`: the storefront visitor reading a seller
page is usually signed out, and a join date they cannot see is a join date
the page cannot draw. Like every other field on this serializer it is
removable by policy — drop it from `PROFILES_PUBLIC_FIELDS` and it is gone
from both endpoints for everyone, drop it from the anonymous list alone and
members keep it.

## [0.19.1] — 2026-09-06

### `stapel-core` floor raised to 0.60.6 — field-validator `params` now survives DRF's re-raise

`serializers.py`'s `validate_avatar()` field validator raises
`StapelValidationError(ERR_400_AVATAR_URL_SCHEME, params={"schemes": ...})`
(via `validators.validate_avatar_url()`). Below core 0.60.6, DRF's own
field-error collapse (`Serializer.to_internal_value`/`run_validation`)
catches and re-raises that as a plain `ValidationError`, discarding
everything but the error's text and `.code` — a caller below the floor got
the error key with no `schemes` to act on. 0.60.6 packs `error_key`/`params`
into the exception's `.code` itself, so `params` reaches the client through
any depth of DRF re-wrapping. Floor-only; no behaviour here changes.

## [0.19.0] — 2026-09-05

Minor: a storefront seller panel can tell "Частное лицо" from "Компания"
without a second lookup.

### Added — `seller_type` on the public profile reads

`GET /profiles/api/v1/<user_id>` and `POST .../batch` now carry
`seller_type` — the same self-declared trading capacity
(`profiles.public_cards` already answers with it, `cards._card`, 0.17.0's
sibling addition to the comm-layer projection) exposed on the HTTP surface
those two endpoints share. `null` when this deployment's profile model
carries no such field, or when nobody has declared one — a caller cannot
tell the two apart, which is correct: neither means anything it should act
on. Gated by the existing `PROFILES_PUBLIC_FIELDS`/`_ANONYMOUS` policy like
every other field on this serializer, and added to both lists' defaults —
identity-adjacent disclosure, not whereabouts or the social graph.

### Fixed — `rating` removed from the OpenAPI schema (doc correction only)

`ProfileResponse`/`ProfilePublicResponse` declared a `rating: float` that
named no live field: `rating_average`/`rating_count` were added in
migration `0012` and dropped again in `0013`, both inside this package's
first release — no version of `stapel-profiles` ever shipped a model that
had the field, and neither response serializer's real
(`ProfileSerializer`/`ProfilePublicSerializer`) `Meta.fields` ever listed
it. The schema promised a field the API has never returned. No runtime
behaviour changes; `make contract`'s regenerated `docs/schema.json` drops
`rating` from both components.

## [0.18.0] — 2026-09-04

Minor: the visibility policy learns the difference between a session and an
account.

### Fixed — a guest session read the member view of every user id

`PROFILES_PUBLIC_FIELDS_ANONYMOUS` exists so the open internet cannot walk
the member directory for whereabouts and the social graph. It was selected
on `is_authenticated`, and a **guest** — the user a storefront mints from
the first tap on "message the seller" (`POST /auth/api/v1/anonymous/`) — is
`is_authenticated`. So one POST bought the full member view of any user id,
at scrape rate, from a session nobody had registered. Reproduced on a live
stand: anonymous read four fields, the same read behind a guest cookie
returned nine, including `location_*` and the follower counts.

The policy now selects on `IsNotAnonymousUser` — the same predicate the
follow/block views already enforce, so "who counts as a member" has one
definition in this module. A registered caller is unchanged; an opt-out
(`PROFILES_PUBLIC_FIELDS_ANONYMOUS = None` / `["*"]`) still covers every
caller without an account.

Minor, not patch: a guest that used to read `location_*`,
`followers_count`, `following_count` and `relationship_status` now reads the
anonymous set. The module's guest stance is unchanged where it was written
down — a guest still reads its own graph, and still may not write to
anyone's.


## [0.17.0] — 2026-08-30

Minor: the other half of an account's life cycle.

### Added — a merged guest's profile is archived, not stranded

This module subscribed `user.deleted` and nothing else, so it had a silent,
wrong answer for the opposite event. `user.merged` (stapel-auth 0.30.0)
fires when a guest account is folded into an account that already exists on
sign-in: `from_user_id` stops existing, and every row that named it belongs
to `into_user_id` now. Nothing is erased. Until this release the guest's
profile — and every follow and block naming it — kept pointing at an id
that can no longer sign in, invisible to the person and beyond the reach of
any erasure they could later request, because nobody ever requests an
erasure for an id nobody holds.

The failure had no symptom at the seam: nothing raised, nothing retried,
nothing was logged. `stapel_core.lifecycle.E001` (stapel-core 0.52.1)
reports exactly that silence, and `tests/test_user_merged.py` keeps the
check wired to this suite so the answer cannot go missing again.

**Merge policy — the survivor's profile wins, the merged one is archived.**
A profile is keyed by the user id, which is also its primary key, so two
profiles cannot become one row and something has to lose. The survivor
loses nothing: `actions.handle_user_merged` does not read, write or create
the survivor's row. The merged row is kept and flagged with the new
`ProfileCore.merged_into` (migration `0018`), never deleted — it is still a
record of what that person wrote, and the public read already gates on the
account existing in auth (`cards.existing_users`), which a merged account
no longer does.

**Nothing is copied across.** A guest's display name or avatar landing on an
established account would be the same violation `_prefill_display_name`
exists to prevent: the owner of a name is the person it names, and signing
in to a real account is a statement about which identity the person means
to keep. A survivor with no profile row at all therefore stays without one —
a merge is not a registration, and `user.registered` is what provisions
rows.

**Relationships do move.** A follow or a block is a decision about another
person, and dropping it would silently un-block somebody. Rows that would
collide with one the survivor already holds (`unique_relationship`) or
point the survivor at itself (`no_self_relationship`) are dropped instead —
the survivor's own row wins, and neither constraint is ever reached.

Idempotent by construction: the profile update filters on `merged_into IS
NULL` and the relationship walk filters on the merged id, so the second
delivery of an at-least-once event reports zeroes rather than doing the
work twice. A payload missing an id, naming one account twice, or carrying
an id no column can parse is logged and dropped — a raise would make the
bus redeliver a message that can never succeed.

### Fixed — erasing a survivor now takes the rows merged into them

`erasure.erase_account` deleted the subject's own profile and left any row
archived INTO them behind, whose `merged_into` would then name an account
we had just sworn was gone. The merge said those rows are this person's, so
the erasure takes them too; the receipt gains a `profiles_merged_in` count
so the work is stated rather than assumed.

## [0.16.0] — 2026-08-24

Minor: two comm Functions the fleet has been building against, and the end of
client-side blocking.

### Added — `profiles.relationships`: a block a SERVER can enforce

Until now this module owned every block in the fleet (`UserRelationship` with
a `blocked` status, `POST .../<user_id>/block`, `me/blocked`) and published no
way for anything but a browser to consult one. Every block in every product
was therefore enforced by a client hiding a button; anything that spoke to the
API directly — another client, a script, a curl — was not blocked at all.

    call("profiles.relationships", {"pairs": [[a, b], [a, c]]})
    # -> {"blocked": [[a, b]]}

Which of these pairs have a block between them, **in either direction**,
echoed in the orientation the caller asked. Batch, because the caller checks a
page of conversations; one query serves the page whatever its size (the
existing `(follower_id, status)` / `(following_id, status)` indexes serve it,
so there is **no migration** in this release).

**Directionality — stored as an intent, answered as an effect.** The row keeps
its direction (`follower_id` = blocker), because the write side needs it (my
unblock may only remove *my* block), the owner's own screen needs it
(`me/blocked` is a list of people *I* chose) and GDPR needs it (the row names
two people and each direction is counted separately). The answer has no
direction at all, because a block that stopped one arrow would be a block in
name only — B's inbox would stay a channel A could still use.

**Non-disclosure is structural.** There is no field in the answer that *could*
name a blocker, so no consumer can render one and no consumer needs a policy
about who may be told what. Pinned end to end: the answer is byte-identical
whichever party placed the block and whichever way the pair is asked; its key
set is exactly `{"blocked"}`; a blocked person's own `GET .../<blocker_id>`
response is byte-identical before and after the block (not a 403, not a 404,
not a changed count); `.../relationship` still says `neutral`; `me/blocked`
stays empty; and their GDPR export says nothing about the block placed on
them. There is deliberately no accessor for the incoming direction — "who
blocked me" is the one question this module must never answer to the person
asking about themselves.

**An uncheckable block raises.** Over `PROFILES_PAIRS_MAX` (new, default 500)
pairs, or on an id that cannot name a user, the call fails rather than
answering a short or optimistic list. Refusals here are NOT structural like
the display-name providers': an invalid name is a user typing, an uncheckable
block is an outage, and an outage is not consent. The caller turns it into a
503 — which is what stapel-classified's `BLOCK_ENFORCEMENT` already does.

**No new model, and nothing is deleted.** Blocks reuse `UserRelationship`; a
second table would have been two answers to one question. A block writes one
row and deletes nothing — not the counterparty's follow row, not their
profile, and (they live elsewhere) no message, thread, listing or review.
Unblock deletes exactly one row: the caller's own, so a block the other person
placed survives and the pair stays blocked.

**The write stays on the HTTP edge.** `block`/`unblock`/`me/blocked` are not
published as comm Functions. `profiles.set_display_name` exists because
another module can hold legitimate *authority* over a name; a block has no
such authority anywhere — it is the subject's own act about their own safety,
and nothing in the fleet may place one on somebody's behalf. The three views
now share one implementation (`relationships.py`), which is also what
`blocked_pairs` / `is_blocked` (new `__all__` exports) answer in-process.

Consumers: stapel-classified 0.2.1 already calls this exact name and its
`auto` mode stops degrading; stapel-chat enforces at send against the same
contract.

### Added — `profiles.public_cards`: the person, as a stranger sees them

    call("profiles.public_cards", {"user_ids": [a, b]})
    # -> {"profiles": {a: {user_id, display_name, avatar, member_since,
    #                      seller_type}}, "missing": [b]}

The public profile card for a page of ids: display name, avatar with CDN
render metadata, member-since, seller type where the deployment's profile
carries one. stapel-classified renders an initials placeholder with
`meta_reason: "profile_unavailable"` today and switches to this with no
release of its own.

**Never more than the public projection.** The caller is a server, and a
server is not an exemption — the person on the other end is a stranger to the
person reading. Every profile field in a card is gated by
`PROFILES_PUBLIC_FIELDS`, the same setting the public HTTP lookups obey, so a
host that hid the display name from public reads hid it here too without ever
hearing of this function. The card is built key by key from a frozen tuple
(`cards.CARD_KEYS`), never by serializing a model, so a field added to
`Profile` tomorrow cannot leak through this path. `member_since` is a **date**,
not a timestamp — "joined March 2024" is what a marketplace shows; the exact
second is a fingerprint nobody needs.

**One picture, one answer.** The avatar carries the same object chat
attachments and classified listing cards carry, filled from `cdn.describe_many`
(stapel-cdn 0.16+) in ONE call per page: `{ref, mime, ext, bytes, width,
height, aspect, square, animated, preview_b64, preview_kind, variants,
meta_status, meta_reason}`. Degradation is data — a CDN outage keeps the ref,
nulls the numbers and names the gap (`cdn_unavailable`, `unknown_ref`,
`external_avatar`); a conversation never fails to open because the CDN blinked.
The module's avatar READ boundary (audit PROFILE-01) applies here too: a
stored reference today's policy would refuse degrades to "no avatar" rather
than reaching a consumer. New `PROFILES_CARD_MEDIA_FUNCTION` (default
`cdn.describe_many`, `""` disables the enrichment).

Same three-way reading as `POST .../batch`, for the same 0.15.0 reason: a
registered person who has typed nothing gets a renderable card, and `missing`
keeps its one meaning — this id names nobody.

### Changed — the serializer seam comes from the core now

`views.SerializerSeamsMixin` (a local copy of a primitive that existed in
twenty-four modules) is **deleted**; every view derives
`stapel_core.django.api.views.StapelAPIView`. The seam is unchanged for a host
— same two attributes, same two getters, same subclass-and-remount recipe —
and the emitted contract is byte-identical. Floor raised to
`stapel-core>=0.45.0` for it.

### GDPR — shipped with the feature, not after it

A block references two people and either may erase. `erase_account` already
removed relationships in **both** directions and counts them, so the block is
erasable from either end (`relationships_outgoing` / `relationships_incoming`
in the receipt) and the `gdpr.owner.alive` probe answers from the same module
— now pinned by tests that use a block rather than a follow. The subject's
export carries the blocks *they* placed and stays silent about a block placed
*on* them: the incoming row is erased with them, but disclosing it in an
access answer would identify the person who took a protective measure and
defeat the measure.

### Tests

351 passing (309 before): 27 new for the block check — symmetry,
non-disclosure across comm, HTTP and GDPR surfaces, fail-closed refusals, the
write side's "deletes nothing" rule and erasure from either end — and 15 for
the card — the frozen key set, the public-field policy, the three-way reading
and every avatar degradation path. Both suites use **registered fakes** for
`cdn.describe_many` rather than importing a sibling: a test that imports
stapel-cdn passes in the workspace venv and dies on a clean runner.

## [0.15.0] — 2026-08-24

Minor, not patch: `user.registered` now provisions, and a public read that
used to 404 now answers. The wire shape did not change; when it answers did.

### Fixed — a marketplace with no names on it

Live symptom: no names anywhere. Not on the seller block of a listing, not
next to a chat message, not on a review. The accounts existed and were fine;
the product simply had nowhere to read them from.

The profile row was created **lazily, by the OWNER's first `GET .../me`**.
Everything that renders a person *to somebody else* reads
`GET .../<user_id>` instead — and for a registered user who had never opened
their own profile that read was `404 error.404.profile_not_found`. A user who
signed up and went straight to browsing was, to every other user, nobody.

This is a class defect, not three bugs: every consumer that names a second
person hits it, and each of them was individually "working as written". So
both halves are closed here rather than special-cased in the pairs.

**1. Registration provisions the row** (`actions._provision_profile`).
`handle_user_registered` already consumed auth's `user.registered`
(`schemas/emits/user.registered.json`) for the display-name hint and the
OAuth avatar — both *enrichments*, both no-ops for a plain email/OTP
registration, which is why the common case still had no row. Provisioning now
runs FIRST and unconditionally: registration is the event that says a person
exists in this product, so it is the event that creates their row. The row is
empty — the honest state of someone who has typed nothing — but it exists.

Idempotent by construction (`get_or_create`), so at-least-once redelivery
cannot disturb a row the human has since filled in, and same
swallow-not-retry contract as the enrichments: a failure to provision falls
back to the old lazy creation rather than making the outbox replay the whole
registration through every other subscriber.

**2. The public read answers for a registered person with no row**
(`views.ProfileDetailView`, `views.ProfileBatchView`). A missing row for an
id that names a real user is answered with that person's empty-but-renderable
profile. `404` keeps exactly one meaning: **this id names nobody**. Existence
is read through `get_user_model()` (`views._existing_users`) — a read, not a
relation: `user_id` stays a bare UUID and this module still holds **no FK
across modules**. In a microservice the shadow user table (JWT materialisation
+ auth's `user.created` / `user.updated` projection) answers it; a user that
table has not heard of yet degrades to the historical 404, never to something
worse.

Synthesised, **not** get-or-create (`views._unwritten_profile`). These
endpoints are `AllowAny` over every user id, so a get-or-create here would let
unauthenticated traffic write one row per UUID it invents — and this module
already refuses on the write side to create "a row nobody asked for". A read
does not manufacture stored state. The synthesised answer goes through the
same `ProfilePublicSerializer` over the model's own defaults, so there is one
wire contract, not two.

`POST .../batch` moves with it, because the two public endpoints may never
disagree about a person: a registered user with no row is now answered there
too, and `missing` narrows to its true meaning — ids that name nobody.

### Unchanged on purpose — the wire stays honest about an empty name

No `fallback_label`, no synthesized "User 1234", no email local-part promoted
to a public display name. `display_name` is `""` when the person has typed
nothing, and the clients render their own fallback from that (they already
do). The alternative would publish, on an `AllowAny` endpoint answering for
any id, a label the user never chose — and an address they never chose to
publish — while teaching every client that a name it did not get is a name
somebody set. Empty is a fact; a manufactured name is not.

## [0.14.0] — 2026-08-23

Minor, not patch: two new consumed actions and two new emitted ones. No
setting moved and no behaviour a host configured changed, but the comm
contract grew, and a peer integrates against that.

### Added — the owner stops being silent

This module has erased on `user.deleted` since the beginning and has never
said so. stapel-gdpr's orchestrator does not self-certify: an `ErasurePart`
with no receipt keeps the request in `erasing` until it times out thirty days
later, which is exactly what an owner whose consumer was never deployed looks
like. That is the "silent owner" a client inventory found.

`actions.handle_erasure_requested` consumes stapel-gdpr 0.5.0's
`gdpr.erasure.requested` and answers `gdpr.section.erased` with the
`correlation_id` it was asked with and the **counts** of what it removed,
emitted in the same transaction as the deletions. `user.deleted` receipts too
for as long as gdpr keeps emitting it (through 0.5.x); the orchestrator flips
the part once and ignores the second, so the two paths cannot disagree.

`actions.handle_owner_probe` answers `gdpr.owner.probe` with
`gdpr.owner.alive {owner, subject_types}` **from the same module** — that
co-location is the point of the probe: it makes "alive" evidence that the
erasure path is consumed rather than that a container is running. It is what
`gdpr.W006` and `GET /gdpr/api/v1/owners/health` read.

### Added — `erasure.py`, one implementation for every caller

The in-process provider, the deprecated `user.deleted` subscriber and the new
erasure subscriber all land in `erasure.erase_account`, so a deployment cannot
get a different erasure depending on which participation mode it happens to
use. It is idempotent and it counts: the profile row, and the user's
relationships in **both** directions — somebody else's follow row naming this
person is just as much their data.

The claimed subject list is `["account"]` and only that: a profile is not
partitioned by workspace and does not outlive the person it describes.
Claiming a subject this module cannot erase would be worse than claiming
none, because the orchestrator would wait on a receipt that means nothing.

New contracts: `schemas/consumes/gdpr.erasure.requested.json`,
`schemas/consumes/gdpr.owner.probe.json`,
`schemas/emits/gdpr.section.erased.json`, `schemas/emits/gdpr.owner.alive.json`.

### Fixed — the committed contract artifacts were stale

`docs/errors.json` and `docs/errors.en.md` had drifted from a fresh
regeneration and three drift tests were red on a clean checkout. Regenerated.

## [0.13.1] — 2026-08-15

### Changed — `stapel-core` floor raised to 0.26.0

`docs/errors.json` carries an `owner` per entry, and only stapel-core 0.26.0
emits it. The floor lagged behind, so a consumer resolving an older core
regenerated an artifact without `owner` and the drift gate went red — the
field was declared but never required. The floor now matches the artifact
that is committed.

## [0.13.0] — 2026-08-14

### Changed — requires stapel-core >= 0.24.0 (was `>=0.23.1`)

Both policies below branch on the caller being authenticated: anonymous
callers get `PROFILES_PUBLIC_FIELDS_ANONYMOUS` instead of the member field
set, and the new throttles key on `user:<pk>` rather than the shared
`ip:<addr>` bucket. That identity comes from
`stapel_core.django.jwt.authentication`, whose `is_user_blacklisted()`
before core 0.24.0 answered `False` on any non-django_redis cache backend
and swallowed every store error — so a banned or force-logged-out user kept
authenticating, and with that kept the wider field set and a private
throttle budget. Core 0.24.0 makes the ban enforceable on every cache
backend and fail-closed, which is what lets these policies rest on
"authenticated" at all.

### Added — the avatar URL boundary, a public visibility policy, enumeration limits

Security audit PROFILE-01: the avatar was a free-form user-controlled value
handed to every consumer, and the public profile surface had no written-down
answer to "what does it expose" or "how much of the user base may one caller
walk".

- **URL boundary.** `avatar_source=url` is accepted only for the schemes a
  deployment allows (`PROFILES_AVATAR_URL_ALLOWED_SCHEMES`, https by
  default) and only from allowlisted hosts
  (`PROFILES_AVATAR_URL_ALLOWED_HOSTS`); `avatar_source=gravatar` must be an
  email hash, not a path interpolated into a gravatar URL. The read path
  holds the same line: a stored value today's policy would refuse is no
  longer emitted (it degrades to "no avatar"), so a legacy row cannot turn
  into a write failure and cannot reach a client either. New keys
  `error.400.avatar_url_scheme`, `error.400.avatar_url_host`,
  `error.400.avatar_gravatar_hash` (en/ru/es).
- **Referrer policy.** Profile responses declare `PROFILES_REFERRER_POLICY`
  (default `no-referrer`); MODULE.md states the client half of the contract.
- **Public visibility policy.** `PROFILES_PUBLIC_FIELDS` and
  `PROFILES_PUBLIC_FIELDS_ANONYMOUS` (may only narrow) govern what
  `GET .../<user_id>` and `POST .../batch` expose — both go through one
  serializer, so the two doors cannot disagree. The member-facing default is
  the historical field set; the anonymous default is narrower (see below).
- **Enumeration limits.** Per-caller throttles over the existing batching
  cap: `PROFILES_LOOKUP_RATE` (default `120/min`) and the deliberately
  tighter `PROFILES_BATCH_RATE` (default `30/min`), keyed by user when
  authenticated and by IP otherwise; `None` switches one off.

### Changed — two permissive defaults closed (UPGRADE NOTE)

Follow-up to the 2026-08-11 audit. Both switches above shipped open, which
means the safe value was the one nobody had chosen yet. They are now closed
by default, and opening them is an explicit, greppable act. **Both can change
what an existing deployment returns — read this before upgrading.**

- **External avatar hosts are refused unless allowlisted.**
  `PROFILES_AVATAR_URL_ALLOWED_HOSTS` still defaults to `[]`, but `[]` now
  means "no external host is trusted" instead of "any host". An
  `avatar_source=url` avatar is refused on write (`error.400.avatar_url_host`)
  and suppressed on read (`avatar_image` degrades to `null`; the raw `avatar`
  string is untouched in the database) until the deployment names the hosts
  it trusts. Rationale: without an allowlist every profile view fetches an
  image from a host the profile's OWNER picked — a cross-site beacon carrying
  the VIEWER's IP, user agent and referring page.
  *Upgrade:* list your hosts — `STAPEL_PROFILES = {"PROFILES_AVATAR_URL_ALLOWED_HOSTS": ["cdn.example.com", ".example.com"]}`.
  *Opt-out restoring the old behaviour:* `["*"]` (any host), stated once and
  findable by grep. `avatar_source=cdn`/`file`/`gravatar` are unaffected.

- **Anonymous callers get a narrower field set.**
  `PROFILES_PUBLIC_FIELDS_ANONYMOUS` now defaults to
  `["user_id", "display_name", "avatar_source", "avatar", "avatar_image"]`
  instead of `None` ("the same as members"). `GET .../<user_id>` and
  `POST .../batch` are `AllowAny` and answer for any user id, so the old
  default let the open internet walk the member directory for coarse AND
  narrow location plus follower/following counts; throttles bound the rate,
  not the content. `relationship_status` is also gone for anonymous callers —
  it has no meaning without a viewer. Authenticated callers are unaffected.
  *Upgrade:* clients that render location or follow counts for logged-out
  visitors must either authenticate or the deployment must widen the list.
  *Opt-out restoring the old behaviour:*
  `STAPEL_PROFILES = {"PROFILES_PUBLIC_FIELDS_ANONYMOUS": None}` — or `["*"]`
  where a flat setting / env var cannot carry `None`.

The emitted OpenAPI contract is unchanged: it describes the endpoints'
declared surface (the member policy), not one caller's subset.

### Added — `checks.py`, so an opened switch is never silent

`manage.py check` now reports every security switch a deployment has opened
(same genre as `stapel_gdpr.checks` W003 / `stapel_cdn.checks`). Warnings,
not errors — a host is allowed to open them, it just may not do so quietly:
`profiles.W001` (`PROFILES_AVATAR_CHECK="off"` — an avatar reference stored
without confirming the CDN object exists), `profiles.W002`
(`PROFILES_AVATAR_URL_ALLOWED_HOSTS=["*"]`), `profiles.W003` (anonymous
callers given the full member field set) and `profiles.W004`
(`PROFILES_LOOKUP_RATE` / `PROFILES_BATCH_RATE` disabled, so one caller may
enumerate the user base as fast as the service answers).

## [0.12.5] — 2026-08-10

### Fixed — the error reference is gated as reproducible, not merely as present

0.12.4 dropped the 41 core-owned duplicates from `translations/errors.{ru,es}.json`
and shipped. What it could not know: `build_error_docs` read this module's
`translations/` directory and nothing else, while the reference it renders
covers the whole registry — so `docs/errors.ru.md` was correct only because it
had been generated *before* the prune. Regenerating it produced **41 of its 53
rows in English** (`_(en)_` fallbacks), and nothing would have said so:
`test_error_docs_exist_for_every_language` reads the committed file, which was
green.

stapel-core 0.23.1 fixes the reader — `module_catalog` resolves a key this
module does not own from its owner's catalog — so a fresh regeneration is once
again byte-identical to the committed reference (verified: 53/53 ru rows in
Russian, zero `_(en)_`). `test_error_reference_matches_a_fresh_regeneration`
now compares those bytes on every run, so a committed reference can no longer
be green while being unreproducible.

The `stapel-core` pin moves to `>=0.23.1`. It was `>=0.16`, under which 0.12.4's
pruned catalogs resolve to **English at runtime** — the pin, not just the docs,
was the part 0.12.4 left behind.


All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.12.4] — 2026-08-10

### Fixed — this module translates only the error keys it owns

stapel-core 0.22.0 ships its own error catalogs and the loader merges the
owner's, so the 41 core-owned keys duplicated in `translations/errors.ru.json`
and `errors.es.json` were a second, drifting copy — the new catalog gate calls
them `foreign` and fails on them, which is what took 0.12.3's release build
down. Dropped them, and scoped the coverage test to the keys this module owns
(`owned_keys` / `owner_of_dir`). Ships 0.12.3's picker fix, which never
reached PyPI.

## [0.12.3] — 2026-08-10

### Fixed — the language picker is no longer empty either

0.12.2 made a declared language *writable*; the settings screen still had
nothing to offer, because `GET /languages/` lists `Language` rows and the
table is only ever filled by `manage.py sync_languages`. Half a fix: a user
cannot state a preference they are never shown.

`ensure_declared_languages()` materialises a row for every code the project
declared, called from the language list. "Declared" means the project set
`LANGUAGES` itself — Django's 100-entry default is not a claim anybody made,
so an unconfigured project keeps the old behaviour exactly (only seeded rows).
Best-effort: a read-only replica or a race degrades to "show what rows
exist", never to a 500 on the settings screen. `sync_languages` remains the
way to get flags and curated names.

## [0.12.2] — 2026-08-10

### Fixed — a language the deployment declares can actually be chosen

`app_language` and `understands` validated writes against the `Language`
reference table alone, which is populated by `manage.py sync_languages`. So
whether a user could state their language depended on whether anybody had
ever run that command — and nothing anywhere said so. A deployment that
declared `LANGUAGES = [("ru", …), ("en", …)]` and never ran it served an
empty picker (the read side already intersects with `settings.LANGUAGES`)
and answered 400 `does_not_exist` to every write.

Measured on a client sandbox, 2026-08: 0 `Language` rows, 0 of 66
profiles with an `app_language`, and `PATCH {"app_language": "en"}` rejected
as nonexistent while `settings.LANGUAGES` declared exactly `en`. That is
the answer to "did nobody choose, or could nobody choose": **nobody could**.
Downstream, every notification had to guess at its recipient's language.

`LanguageCodeField` now accepts any code the deployment declares and
materialises its row on first use (name from `settings.LANGUAGES`; flags
remain a `sync_languages` concern). Existing rows keep working unchanged and
an undeclared code is still rejected — this widens what a write may say,
never narrows it.

## [0.12.1] — 2026-08-10

### Added — `profiles.language`: ask the owner instead of mirroring the field

A sibling that needs to know which language a user reads in now asks by name:

    call("profiles.language", {"user_id": str(user_id)})
    # -> {"app_language": "en", "auto_detected_language": "ru"}

Two facts, kept apart because a caller ranks them differently — the language
the user **chose** in their language settings, and the one merely **observed**
from an Accept-Language header. Both `null` when absent, including for a
`user_id` with no profile row at all: that is the normal state of an invitee
who has not accepted an invitation yet, and it is an *answer*, not a failure.

The alternative is what it replaces. stapel-notifications mirrored
`app_language` into a local table fed by a bus consumer, and the mirror was
empty for its entire lifetime — 0 rows against 66 profiles on a client
sandbox — for two independent reasons: a monolith on the in-process bus cannot
run a standalone consumer at all (core 0.14.2 now refuses instead of
restart-looping), and the consumer listened on `stapel.profiles.profile-changed`
while the comm plane publishes under the action name `profile.changed`. The
consequence was invisible because a mirror answers `None` both for "the user
chose nothing" and for "the sync never ran", and every notification fell
through to the language of whoever *triggered* it. A call cannot hide that: it
either answers or raises.

Swap-aware like the rest of this module's comm surface (`get_profile_model`),
and a profile model carrying neither field answers `null`/`null` with a
warning rather than raising — "this deployment holds no stated language for
anybody" is a legitimate answer. Contract:
`schemas/functions/profiles.language.json`.

## [0.12.0] — 2026-08-09

### Fixed — the avatar/avatar_source pair can no longer be stored inconsistently

`avatar` and `avatar_source` are one value in two columns, and nothing held
them together. `validate_avatar` only checked the reference when the source
ALREADY said `cdn` — exactly the case that was already correct — so a client
that PATCHed `{avatar: "avatar/<hash>"}` without a source got the model default
(`file`) written next to a CDN ref, silently.

On a client sandbox that was not an edge case. **2 of 2** profiles that
had ever set an avatar were stored this way, on two different people — a 100%
failure rate of the manual upload path. Serializing such a row routed the ref
to the PIL provider, which opened stapel-cdn's variant DIRECTORY as a plain
file and raised: `GET /profiles/api/v1/me` and `POST /profiles/api/v1/batch`
both 500'd. The frontend then read no `display_name`, concluded the account was
unnamed, blocked the meeting door with an "enter your name" dialog, and that
dialog's PATCH re-serialized the same avatar and 500'd again. A cosmetic
reference locked two people out of the product.

The rule is stated once and enforced twice:

- **Model** — `is_cdn_avatar_reference` / `resolve_avatar_source`: an
  `avatar/<64-hex>` reference is produced by exactly one writer in the fleet,
  so it is self-describing. `ProfileCore.save()` writes the source the
  reference implies (widening `update_fields` so a partial save cannot drop the
  repair) and logs the correction at WARNING; `clean()` rejects the pair for
  callers that validate. Every writer — admin, shell, data migration,
  `update_or_create` — passes this gate.
- **Serializer** — a request that STATES a source the reference contradicts is
  refused with the new `error.400.avatar_source_mismatch`, because coercing an
  assertion hides the caller's bug. A request that states nothing has the
  source derived and returned in the response body: there is no assertion to
  correct, and refusing would turn a cosmetic defect into a write failure on
  unrelated fields — the escalation this incident was.

Deriving server-side is the NET. The MECHANISM is `@stapel/profiles-react`
0.15.0, where `useAvatarUpload().upload()` now resolves `{ref, source}` instead
of a bare string and `useSetAvatar()` makes setting an avatar one operation —
the provenance is transported from the one place that knows it, rather than
inferred later.

Pairs with the `stapel_core.media` fix (0.20.1) that stops any unresolvable
reference from raising out of `image()` in the first place.

### Fixed — contract drift that made 0.11.0 unpublishable

0.11.0 bumped `pyproject.toml` without regenerating `docs/capabilities.json`,
which embeds the version. The drift gate failed, the tag built nothing, and
0.11.0 does not exist on PyPI — its Spanish catalogue ships here instead.

## [0.11.0] — 2026-08-09

### Added — Spanish ships as a language of the library, not as a host override

`translations/errors.es.json` (52 keys) + `docs/errors.es.md`, generated by the
same contour that produces Russian — no hand-written JSON, no product-side
override file. 49 values are lifted verbatim from the curated
`stapel-translate` builtin corpus (`origin: seed:stapel-builtin`), which is what
"clients don't spend tokens" means in practice: the corpus was paid for once.
The remaining 3 are machine translations of this module's own keys, recorded
`origin: llm` — **unreviewed**, and counted as such by the gate now that
stapel-core 0.20.1 stopped treating a curated corpus as human sign-off. Nobody
has read these; `translate_catalogs --approve` is the state transition that
changes that, and it has not been run.

Register and terminology follow the corpus rather than being invented per
module: informal *tú* address, *espacio de trabajo*, *llave de acceso*, *nombre
para mostrar*.

The harness in `tests/test_error_i18n.py` is now language-generic — a language
is a tag in `LANGUAGES` plus whatever the corpus does not carry, and the
catalog, the provenance sidecar, the reference page and the gate all follow.
Adding the next language is not a second copy of this work.

### Fixed — the translation catalogs were built into the wheel and then left out of it

`translations/errors.ru.json` has been in this repository since the i18n wave,
and it has never reached anyone who installed the package. `[tool.setuptools.package-data]`
listed `schemas/`, `migrations/`, `docs/` — and not `translations/`, so setuptools
dropped the directory on the way into the wheel. Verified by installing the built
wheel into an empty virtualenv: no `translations/` under the installed package,
and `load_app_catalogs()` therefore found nothing to merge. Every host running
this module in Russian was silently reading the English canon.

`translations/*.json` is now declared, and the check is the install, not the
manifest: the wheel is built, installed into a clean virtualenv, and the
catalogs are listed on disk.

## [0.10.0] — 2026-08-09

### Added — profiles publishes its name surface as comm Functions

Until now this module's "Provides (function)" row read `—`: a sibling that
needed a name had nothing to call by name. stapel-workspaces 0.19.0 filled
that gap the only way left to it — asking Django's app registry whether
`stapel_profiles` runs in this process and then resolving
`stapel_profiles.validators.validate_display_name`,
`stapel_profiles.models.get_profile_model` and
`stapel_profiles.events.publish_profile_changed` **by dotted path**. That
worked where profiles was co-mounted and nowhere else: in a split
deployment the roster's name-edit endpoint answered a permanent
`error.503.profiles_unavailable`. It was also the fleet's only cross-module
symbol resolution. The fix belongs here, not there — the data owner
publishes the operation (`tasks/who-owns-the-name-write.md`):

- **`profiles.set_display_name`** — payload `{user_id, display_name}`, result
  `{ok, display_name, reason}`. The named write of the canonical name,
  performed by profiles on another module's authority, exactly as
  `billing.debit` lets workspaces move credits in billing's ledger: the
  caller's edge already authorized the act, and the owner enforces its own
  invariants — the `validate_display_name` canon, the swap-aware
  `get_profile_model` (SWAP001), get-or-create, and the `profile.changed`
  emission every downstream projection depends on. Refusals are
  **structural** (`ok=False` + `reason`), never exceptions: `reason` is the
  trailing name of this module's own error keys (`display_name_emoji` →
  `error.400.display_name_emoji`), so a caller re-declaring those keys maps
  one to one instead of minting a second name vocabulary. No idempotency key
  — the write is last-write-wins on one field, so at-least-once delivery is
  harmless.
- **`profiles.validate_display_name`** — payload `{display_name}`, result
  `{ok, reason}`. The canon alone, no write, for a caller that stores a
  *displayed* name of its own (workspaces' `WorkspaceInvitation.display_name_hint`
  is the first) and must not grow a second, weaker regex.
- **`profiles.display_names`** — payload `{user_ids}`, result
  `{display_names: {user_id: name}}`. The comm form of `POST /batch`
  narrowed to the field a roster needs, with the same "missing is not
  invented" contract: an id with no row, or an empty name, is absent.

Registered from `apps.ready()`; payload contracts committed under
`schemas/functions/`. No HTTP surface changed, no migration, nothing
removed — a deployment that calls none of these is byte-for-byte unaffected.

## [0.9.1] — 2026-08-02

### Changed — packaging/CI only, no runtime change

- Badge canon + Python 3.14 trove classifier.
- `docs/llms.txt` — the fifth contract artifact (badge-canon §3): the
  module's own context slice for an agent, rendered from
  `capabilities.json` + the contract triad, regenerated by `make contract`
  and checked by the drift gate alongside the existing triad; now shipped
  inside the wheel (`package-data`).
- `package-data` also picks up `docs/capabilities.json`, `docs/flows.json`,
  `docs/errors.json` and `CONFIG.MD` (#184) — a module whose contract
  documents stayed repo-only was publishing code an agent in an installed
  environment could not see.

## [0.9.0] — 2026-07-30

### Changed — every view says, in its own source, what a guest may do (#168)

`stapel-core` 0.16 turns the `AUTH_ANONYMOUS` axis into a question this module
never answered. A guest session is `is_authenticated`, so a bare
`IsAuthenticated` gate lets it through — and nine views here were gated on
exactly that. Nothing in the source said whether that was wanted, which meant
a consumer reading this module could not tell an open door from an oversight.
`stapel_core.adoption` W002 reported all nine against a real deployment.

They now answer, and the answer is one rule:

> **a guest may see the social graph, and may not write to it.**

- **Reads stay open, deliberately.** `GET /me`, `/me/followers`,
  `/me/following`, `/me/blocked` and `/{user_id}/relationship` are scoped to
  `request.user.id`, so a guest's answer is their own — an empty list, or
  `neutral`. That empty answer is the truth and is what a frontend wants when
  it renders a "Follow" button for a visitor who has not registered; a 403
  would only make it render an error. Declared
  `stapel_anonymous_access = ANONYMOUS_ALLOWED`.
- **`GET`/`PATCH /me` is load-bearing for guests, not merely tolerated.** It
  is the view a guest uses to name themselves *before* joining a call in
  a meeting app. Closing it would have broken a product in production, mid-call.
  Its declaration is now the line that stops that from happening by accident.

### Changed (BREAKING for anonymous callers) — follow/block require a real account

`POST /{user_id}/follow`, `/unfollow`, `/block`, `/unblock` now carry
`IsNotAnonymousUser`: an anonymous session gets **403** where it previously
got 200. A follow or a block is a durable `UserRelationship` edge and an
anonymous account is throwaway by construction — the edge outlives the session
that minted it, with nobody left who can undo it. A block is the worse half: a
moderation decision no one can revisit.

Minor, not patch: for a deployment with `AUTH_ANONYMOUS` on, this is a
behaviour change on a live surface, and it is visible in the published
contract (`docs/schema.json` now documents `IsNotAnonymousUser` on those four
operations). Deployments without guest sessions are unaffected — an ordinary
authenticated user passes `IsNotAnonymousUser` exactly as before.

### Changed

- Minimum `stapel-core` raised to `>=0.16` (the release that added
  `ANONYMOUS_ALLOWED` / `ANONYMOUS_DENIED`).

## [0.8.0] — 2026-07-30

### Added — `POST /profiles/api/v1/batch`: many public profiles in one request (#111)

A 16-tile contact grid fired 16 `GET .../<id>` calls and took a **404 for
every person who had never opened settings** — sixteen red console lines for a
screen working exactly as designed. Two things were wrong: the fan-out, and
calling a normal state an error. The second is the one that mattered.

**Why POST with a body, not `GET ?ids=`.** A people grid resolves 50-100 UUIDs
at once — 1.9-3.7 kB of them, past the conservative 2 kB URL ceiling old
proxies/WAFs still enforce and into nginx's default 8 kB request-line budget
once a JWT cookie rides along. A 414 there would read to the user as "the
profile service is down", the exact failure this endpoint exists to remove. A
body also keeps the roster of who is being looked at out of access logs and
`Referer` headers. POST is the transport, not the semantics: the call changes
nothing and is safe to repeat, and giving up HTTP caching costs nothing —
the caller batches precisely *because* it keeps its own per-id cache.

**Missing is not an error.** The answer is `{profiles, missing}`:

* id in `profiles` — there is a profile, here it is;
* id in `missing` — asked, none exists: render the placeholder, cache the
  negative, do not retry, nothing is broken;
* id in neither — it was not part of this request.

The two lists always cover the de-duplicated input exactly, so "absent" is
never a guess. Nothing is invented for a missing id — a filled-in stub would
be this service asserting a display name for a person who never chose one.
Status is `200` in every case, including all-missing.

**The ceiling refuses, it does not truncate.** New `PROFILES_BATCH_MAX_IDS`
(default 100). Over it the request is rejected with the new
`error.400.too_many_ids` carrying **both** numbers (`requested`, `limit`) so a
caller can chunk deterministically. A silent truncation would answer 200 with
a short list and the UI would render the overflow as people who "have no
profile" — a wrong answer delivered as a successful one, with nothing
anywhere saying part of the question was dropped. The count is taken on the
payload as submitted, before de-duplication and before UUID parsing: the
ceiling bounds what the caller sends (a limit that "sometimes lets 150
through" is not one anybody can code against), and a 10k-id body costs no
parses to reject.

`_batch_social_context()` precomputes `followers_count` / `following_count` /
`relationship_status` for the whole page, so the query count is flat in page
size — otherwise a 50-profile batch would have traded 50 HTTP round-trips for
150 SQL queries. Pinned by a test.

### Fixed — the `user.registered` `display_name` hint was read and thrown away (#149)

`actions.handle_user_registered` pulled only `avatar_url` out of the payload,
so the name an org admin typed while provisioning a login never reached the
profile: onboarding always opened on a blank field even though `stapel-auth`
had been shipping `display_name` in the event for a while.

The hint is a **pre-fill, not an assignment** — the owner of a name is the
person it names, never the person who invited them. So the write is guarded
twice, not once. "The stored name is empty" alone is **not** the guard:
delivery is at-least-once, so a user who deliberately *clears* their name
would get the admin's version resurrected by the next redelivery. The pre-fill
therefore also stops at the onboarding boundary (`initial_setup_passed`) —
past setup the name is the human's, empty included, and a late hint is a
no-op.

The hint is untrusted cross-service input, so it is held to this module's own
name canon (`validate_display_name` + the model's `max_length`); a failing
hint is **declined and logged**, never truncated or sanitised into something
the admin did not type, and a whitespace-only hint conjures no profile row at
all. Handled before the avatar import and independently of it: a cosmetic
network failure must not cost the account its name.

Not a patch: the subscriber now writes a field it previously left alone.

## [0.7.3] — 2026-07-26

### Added — `error-keys/` is finally mounted

`ProfilesErrorKeysView` has existed since the port but no `urls*.py` ever mounted it — in
*any* stapel library. stapel-translate's `error_collector` polls
`/{prefix}/api/v1/error-keys/` on every service, so the whole endpoint class
answered 404 from Django's URL resolver and the collector harvested nothing
while reporting a plain `HTTP 404`. It is now mounted in `urls_v1.py` at
`error-keys/` (v1 canon), service/staff-gated as the base view declares.

Deliberately **not** in the contract triad: `ErrorKeysView` sets
`schema = None` and `/error-keys` is on the flows allowlist, so `make
contract` is a no-op diff — this is infrastructure, not product surface.

## [0.7.2] — 2026-07-24

### Fixed — `docs/capabilities.json` version drift (0.7.1 never published)

0.7.1's tag was cut before `docs/capabilities.json` was regenerated against
the bumped `pyproject.toml` version, so CI's contract-drift gate correctly
failed the release on `test_capabilities_envelope` (envelope said 0.7.0,
`pyproject.toml` said 0.7.1) before the package ever built — nothing named
0.7.1 reached PyPI. This release is otherwise identical to 0.7.1.

## [0.7.1] — 2026-07-24

### Fixed — `PATCH /me` silently dropped `display_name`/`theme`

`ProfileCreateUpdateSerializer` (the write side of `/me`) never got
`display_name`/`theme` added to its `fields` when 0.7.0 moved them back into
the `ProfileCore` hard core — only the READ serializer (`ProfileSerializer`)
picked them up. A `PATCH /me` carrying either field validated fine (DRF
silently drops unknown keys) and returned 200, but never wrote the columns —
confirmed against the DB. `ProfileUpdateRequest` (the OpenAPI doc dataclass)
had the same gap; both now declare the two fields, contract regenerated.

## [0.7.0] — 2026-07-22

### Changed — `display_name` + `theme` back in the hard core (partial §66 reversal)

Owner directive 2026-07-22: every product wants a name to show and a
light/dark toggle, and making agents/scaffolds opt into them through the field
registry was friction with no upside. `display_name` (was an identity preset)
and `theme` (was a standard field) are now plain `models.ProfileCore` fields —
present on every profile (default and swapped), serialized on `/me` and the
public profile. `currency_code`/`measurement_units`/`geohash` stay opt-in in
the registry; `first_last_name` remains the one identity preset. Migration
`0017` adds the two columns. Frontends can still hide either field in the
default skin per host — "in the default" is not "forced on screen".

## [0.6.0] — 2026-07-22

### Added — `avatar_image` (renderable descriptor next to the raw ref)

`ProfileResponse` (`/me`) and the public profile now carry `avatar_image`: a
source-agnostic `StapelImage` (`stapel_core.media.image`) denormalized from
`avatar` + `avatar_source`, so a frontend `<Image>` renders the right ladder
tier + blur-up without a second round-trip. The raw `avatar` ref stays writable
for the upload round-trip. `AvatarSource` maps onto the core sources — CDN→cdn
(routed to the CDN provider so its own variant naming is read, the fix for the
empty-ladder avatar gap), FILE→file, URL→link, GRAVATAR→link.

### Changed

- Requires `stapel-core>=0.13` (the `StapelImage` descriptor lives there).

## [0.5.0] — 2026-07-17

### Changed — BREAKING: Profile = constructor (§66, docs/pending/profile-fields.md)

Owner GO (2026-07-17): the hard `Profile` model shrinks to a core every
project needs regardless of domain — `user_id`, avatar (now `avatar_source`
+ `avatar`, prep for §67's source+ref cdn/gravatar/url/file model), the
whole language block, notifications, location, consent, onboarding,
timestamps. `theme`, `currency_code`, `measurement_units` and identity
(`display_name` / `first_name`+`last_name`) leave the hard model —
deletion-driven, one alpha-cut migration, no compat shim (pre-1.0 policy).

- **`field_defs.py`** (new): `STANDARD_FIELDS` / `IDENTITY_PRESETS` registry
  — `ProfileFieldDef` (mandatory docstring), `ProfileFieldKind`,
  `StapelProfileEnum`, `Theme`, `MeasurementUnit`; `assemble_profile_fields()`
  and `build_profile_model()` let a project assemble its own extended
  `Profile` subclass (standard fields + an identity preset + its own custom
  `ProfileFieldDef`s) in its OWN app.
- **`STAPEL_SWAP["PROFILES_PROFILE_MODEL"]`** (new): the first real
  `get_model()` case in the framework — `models.get_profile_model()` is now
  the only sanctioned way any internal code (views/serializers/admin/gdpr/
  events/actions/management commands) reaches the Profile DAO; a project's
  extended model is swapped in by dotted path, no fork required.
- **`GET /profiles/api/v1/field-manifest/`** (new): the active field
  manifest (`STAPEL_PROFILES["FIELDS"]` / `PROFILES_FIELDS`) as
  `[{name, kind, enum_values?, docstring, required, order}]` — the canon
  source for a data-driven frontend skin (owner addendum 17.07, tier 1 of
  the two-tier front-pair answer).
- `avatar` is now source+ref: `avatar_source` (`file` default | `url` |
  `gravatar` | `cdn`) + `avatar` (free-form string, format/existence
  validation applies only when `avatar_source=cdn`). The §67 system check
  for "source=cdn but no cdn service configured" is out of scope here.
- Migration `0016_field_constructor_alpha_cut` (marked `# stapel:
  contract-phase`): removes `display_name`/`currency_code`/
  `measurement_units`/`theme`, adds `avatar_source`, converts `avatar` to a
  plain `CharField`, and detaches the language FK/M2M `related_name`s (now
  `"+"`, since two concrete Profile models may coexist across an app).

## [0.4.5] — 2026-07-17

### Fixed — `GET /languages/` now reflects the project's own configured languages

Owner UX audit (miттудей settings screens, point 5): the endpoint returned
every `Language` row with `is_active=True` regardless of what the PROJECT
actually supports — since `is_active` defaults `True` and nothing seeds/syncs
the table automatically (`sync_languages` is a manual management command),
a deployment that never ran it got an EMPTY list (the frontend then fell
back to showing just the current language, e.g. a single "EN" — the exact
symptom reported), and one that did got the full global fixture (33
languages) regardless of project scope.

- `LanguageViewSet.get_queryset()` now additionally intersects
  `is_active=True` with the project's own `django.conf.settings.LANGUAGES`
  (the standard Django i18n axis) when configured — a project with
  `LANGUAGES = [("en", …), ("ru", …)]` gets exactly those two. A project that
  never touched `LANGUAGES` still gets Django's own large built-in default —
  a permissive no-op, not a behavior change.
- Kept a static `queryset` class attribute alongside `get_queryset()` solely
  so drf-spectacular still introspects the PK field (`code`) correctly for
  the `retrieve` path parameter — dropping it silently renamed the generated
  `{code}` path param to a generic `{id}`.

## [0.4.4] — 2026-07-17

### Fixed — currency default drift: EUR → USD (docs + model)

`Profile.currency_code` still defaulted to `'EUR'` (and every doc/test
example mirrored it), even though the workspace-wide currency default
moved to USD (2026-07-08, `stapel-currencies`/`stapel-listings`
`BASE_CURRENCY`). `test_matches_monolith_profiles_slice` caught the
resulting drift against the monolith's own already-USD schema slice.

- `Profile.currency_code` default `'EUR'` → `'USD'` (migration 0015;
  `help_text` example order flipped to lead with USD).
- `docs/schema.json` / `dto.py` docstrings / tests regenerated and updated
  to match — `make contract` re-run after the version bump (0.4.2/0.4.3's
  known gotcha: `docs/capabilities.json` embeds the package version, so
  bump first or regenerate again).
- `test_matches_monolith_profiles_slice` verified green with no skip hatch.

## [0.4.3] — 2026-07-17

Fix-up #2: 0.4.2's regen still baked the old version into
`docs/capabilities.json` (`make contract` ran before the version bump
landed). Re-ran with 0.4.3 already in `pyproject.toml`; verified match,
suite green.

## [0.4.2] — 2026-07-17

Fix-up: 0.4.1's CI/publish failed on contract drift — `docs/capabilities.json`
embeds the package version and wasn't regenerated for the 0.4.1 bump.
Regenerated via `make contract`; no other diff.

## [0.4.1] — 2026-07-17

Fleet follow-up to stapel-core 0.12.0 (legacy shim sweep). No source
changes needed — the one `stapel_core.kafka` import
(`management/commands/publish_all_profiles.py`) uses `EventType`/`TOPIC_*`,
which core 0.12.0 keeps. Full suite green against core 0.12.0.

### Changed
- `stapel-core` dependency ceiling `<0.12` → `<0.13`.

## [0.4.0] — 2026-07-17

### Removed
- **Breaking:** legacy `PROFILES_AVATAR_CHECK = "http"` mode (direct HTTP
  avatar-existence check via `check_cdn_media_exists`). Valid values are now
  `"comm"` (default, name-addressed `cdn.media_exists` call) and `"off"`;
  any other value falls through to `"comm"`. Hosts still setting `"http"`
  should drop the setting (or set `"off"`). Docs (`conf.py`, `MODULE.md`,
  `docs/capabilities*.json`) and the legacy-mode tests removed with it.

## [0.3.15] — 2026-07-17

### Fixed
- `docs/capabilities.json` regenerated again — 0.3.14's release commit ran
  `make contract` before the version bump landed, so the committed file
  still baked in `0.3.13` (caught by `test_capabilities_envelope` in the
  0.3.14 publish retry, which also failed CI on py3.12 for this reason).

## [0.3.14] — 2026-07-17

### Changed
- `stapel-core` ceiling raised `>=0.10,<0.11` → `>=0.10,<0.12` (core 0.11
  fleet re-pin: default bus, nav, config-checks, error params/language —
  additive for modules).
- `docs/schema.json` regenerated against core 0.11.2 — error object gained
  `error_language` field and a reworded `error` description; no drift
  otherwise.

## [0.3.13] — 2026-07-16

### Changed
- **v1 canon sweep §60** (api-versioning.md §2, §6): `urls.py` renamed to
  `urls_v1.py` (paths inside unchanged); the new root `urls.py` mounts it
  under `v1/` and re-exports `GATE_REGISTRY`. Hosts including
  `stapel_profiles.urls` under `profiles/api/` now serve
  `/profiles/api/v1/...`; bare paths no longer exist (sweep lands before the
  §3 API00x gates are enabled).
- Contract artifacts regenerated (`make contract`): `/v1/` in schema paths —
  the single expected diff.
- `_capabilities.py` canonical_prefix → `/profiles/api/v1`.
- Lint hygiene to a clean `stapel-verify`: explicit `# noqa: R006/R007` on
  pre-existing findings.

### Added — per-module contract emission: `schema` + `flows` triad (contract-pipeline.md Wave 1)

stapel-profiles now emits its **own** API contract per-module, completing the
triad `docs/{schema,flows,errors}.json` (`errors.json` already existed). The
frontend codegen can now read profiles' committed artifacts instead of the
monolith aggregate at floating `main` — contract-pipeline.md verdict **A**
(contract = a reviewable, version-pinned commit). Copied from stapel-auth's
reference implementation (contract-pipeline.md §2-3, ETALON).

- **Harness** (reuses `stapel_tools.codegen`, adds ~90 lines of per-module config):
  - `_codegen_settings.py` — single source of truth for the `settings.configure`
    block, shared with `conftest.py` (extracted, no test-behavior change); a
    `contract=True` mode swaps in the production `REST_FRAMEWORK`.
  - `codegen_urls.py` — mounts `stapel_profiles.urls` alone at the canonical
    `profiles/api/` prefix (no co-mounted sibling — the monolith mounts
    profiles by itself), so emitted paths are `/profiles/api/...` not bare
    `/me`.
  - `_codegen.py` — the `python -m stapel_profiles._codegen --out docs`
    entrypoint. Also explicitly registers drf-spectacular's
    `JWTCookieAuthenticationExtension` (`stapel_core...swagger._register_jwt_auth_extension`)
    — the monolith performs this registration as a side effect of its own
    dev-only Swagger URLs (`DJANGO_ENV=local` in `codegen/generate.sh`), which
    is *global* process state, not tied to any one module's urls.py. Without
    it, protected endpoints would emit without their `security:
    [{"JWTCookieAuth": []}]` entry and diverge from the monolith slice.
- **`docs/schema.json`** (new) — drf-spectacular OpenAPI for profiles only,
  canonical prefix; **`docs/flows.json`** (new) — empty array, profiles has no
  `@flow_step` annotations (confirmed zero profiles-tagged flows in the
  monolith aggregate too).
- **Byte-identity** with the monolith aggregate's profiles slice (paths under
  `/profiles/api/` + their component closure) is **exact**: 13 paths, a
  10-component closure (`StapelError` + 9 profiles-owned schemas), zero diff.
  No cross-module `$ref` — profiles' schema does not reference any
  `stapel_auth`-owned component (the model layer already links to auth's User
  via a bare `user_id` UUID field, not a Django FK), so **no sibling co-mount
  was needed** for closure (contract-pipeline.md §9 Q2 does not apply to this
  module).
- **Gate:** `make contract` / `make contract-check`; `tests/test_contract.py`
  (drift + determinism + canonical-prefix + monolith-slice identity) is the
  CI-enforced gate.

## 0.3.11 — 2026-07-06

### Added — ru error catalog + bilingual error reference (i18n-shipping волна 2)

Reference-pattern application of the `stapel_core.i18n` catalog contour to the
`errors` domain (i18n-shipping.md §5), copied 1:1 from the stapel-auth pilot.

- `translations/errors.ru.json` — flat `{code: text}` ru catalog covering all
  51 keys, with `translations/.state.json` provenance sidecar. 49 keys seeded
  from the curated `stapel-translate` builtin fixtures (`origin:
  seed:stapel-builtin`, no tokens spent), 2 machine-translated (`origin:
  llm`, unreviewed). `translations/.errors.ru.llm-cache.json` is the
  committed, content-hash translation cache.
- `docs/errors.en.md` · `docs/errors.ru.md` — generated human-readable
  references; README + MODULE.md link both languages.
- `tests/test_error_i18n.py` — `check_translation_catalogs` gate + env-gated
  regen (`STAPEL_REGEN_ERROR_I18N=1`).

## 0.3.10 — 2026-07-06

### Added
- **`@on_action("user.registered")` handler** (`actions.py`) — re-hosts an
  OAuth provider avatar onto the CDN. When the event carries a usable
  `avatar_url` (only OAuth registrations populate it today) it calls
  `cdn.import_from_url` and stores the returned `<type>/<hash>` ref on
  `Profile.avatar` via `update_or_create`. Design:
  - **no-op** when `avatar_url` is absent/null/empty (the common
    email/phone/password case) or when `user_id` is missing;
  - **respect-user-choice + idempotency in one guard** — if the profile
    already has a non-empty avatar the handler no-ops *before* fetching, so a
    manually uploaded avatar is never clobbered and an at-least-once
    redelivery never re-imports (nor re-hits the provider);
  - **best-effort, swallow-not-retry** — any fetch/call/save failure is logged
    and swallowed; letting it propagate would make the outbox relay redeliver
    the whole `user.registered` event and re-run every other subscriber in a
    retry storm over a cosmetic, non-critical avatar of an attacker-influenced
    URL. The account simply exists without an avatar.
- `tests/test_user_registered_action.py` — no-op cases, happy path (mocked
  comm call), respect-user-choice, idempotency under redelivery, and the
  swallowed-failure modes.


## 0.3.9 — 2026-07-06

### Added
- **Declarative error registry + `docs/errors.json` codegen artifact.** All ten
  service error keys now declare a machine-readable `remediation` hint via
  `register_service_errors(..., remediation=...)`. Every profiles key is a
  bad-input error, so each declares `fix_input`. This makes the backend canon:
  it overrides the status+name heuristic for `error.404.profile_not_found`,
  which the heuristic would otherwise resolve to `retry` (its default for a 404
  `not_found`) — retrying the same lookup would just loop the failing request.
- `docs/errors.json` — the language-agnostic error-key registry (51 entries:
  core `COMMON_ERRORS` + cross-cutting keys + the ten service keys), emitted by
  `generate_error_keys` and consumed by the frontend (`stapel-react` profiles
  pair) as the errors-bundle source.
- `tests/test_error_keys.py` — byte-stable drift gate (regenerate-and-diff, same
  discipline as schema.json/flow docs) plus artifact-shape and
  declared-remediation assertions. Regenerate with
  `STAPEL_REGEN_ERROR_KEYS=1 pytest tests/test_error_keys.py`.

### Changed
- Test settings (`conftest.py`) install `stapel_core.django.apps.CommonDjangoConfig`
  so the `generate_error_keys` management command is discoverable for the drift
  gate. No `@flow_step` flows exist in this module (0 flows is valid).


## 0.3.8 — 2026-07-06

### Changed
- Pinned `stapel-core` to the `>=0.8,<0.9` window (library-standard §7.1: one
  minor window; floor `0.8.0` is published on PyPI — no pin into the void).
- CI: added the release-track job (library-standard §7.4) — installs the package
  the way an end user does (`pip install .`, dependencies resolved from PyPI
  strictly by the declared pins, no git-main core, no editable siblings), asserts
  `stapel-core` resolves inside the `0.8` window, and runs an import smoke.
  Advisory (continue-on-error) until the whole stapel graph is on PyPI; becomes
  the blocking precondition for a `vX.Y.Z` tag once it is.


## 0.3.7 — 2026-07-06

### Packaging
- Tests excluded from the built wheel/sdist (the `stapel_profiles.tests`
  subpackage is no longer listed in `[tool.setuptools] packages`). Added
  `[project.urls]`, completed the trove classifiers (MIT/OSI, Python 3.13,
  `Typing :: Typed`, OS Independent, `3 :: Only`, Development Status) and a
  `[tool.ruff]` lint section (single source shared with the git hooks/CI).


## 0.3.6 — 2026-07-05

### Fixed — OpenAPI schema warnings
- OpenAPI: `@extend_schema(request=None)` for Follow/Unfollow/Block/Unblock/Unsubscribe
  (bodyless POST endpoints — target is the URL/query param) so drf-spectacular no
  longer errors with "unable to guess serializer". `UnsubscribeView` responses now
  use `OpenApiTypes.OBJECT` instead of bare `dict`.
- Added return type hints on `ProfilePublicSerializer` method fields
  (`get_followers_count -> int`, `get_following_count -> int`,
  `get_relationship_status -> str | None`) so drf-spectacular resolves their types.
  Documentation-only; no runtime behaviour change.

## 0.3.5 — 2026-07-05

### Fixed — `profile.changed` emit is now truly best-effort under ATOMIC_REQUESTS
- `events.publish_profile_changed` now emits inside its own
  `transaction.atomic()` block. The prior "best-effort, swallow never fails the
  request" claim held only in autocommit mode: under `ATOMIC_REQUESTS=True` the
  helper ran inside the request transaction, and a failing emit marked it
  rollback-only (`stapel-core comm/actions.py`), so the swallow did not save the
  request — the next DB query raised `TransactionManagementError` and rolled the
  profile mutation back. The nested atomic isolates an emit failure to a
  savepoint (Django clears `needs_rollback`), so the mutation survives in **both**
  request modes; it also silences the emit-outside-atomic guard's WARNING spam.
  New regression tests cover both modes. No behaviour change on the success path.

## 0.3.4 — 2026-07-05

### Changed
- CI/pre-commit/pre-push now run `stapel_core.lint.emit_check` (outbox-atomicity
  gate, stapel-core 0.3.3+). Hooks guard-fall back to a skip when core is older.
- `events.publish_profile_changed`: annotated the `profile.changed` emit with an
  `emit-check: ok` pragma (EMIT002). It is a best-effort post-commit publisher —
  the helper holds no ORM write of its own, the caller saves+commits the profile
  independently, and the swallow is intentional so a broker/listener outage never
  fails the request. No behaviour change.

## 0.3.3 — 2026-07-05

### Fixed
- Migration drift under Django 6: `Profile.email_messages`, `email_system`,
  `push_messages` and `push_system` gained `help_text` after migration `0010`
  without a follow-up migration. `0014` regenerates the `help_text`-only
  `AlterField`s (no DB/schema change). `makemigrations --check` is now clean.

## 0.3.2 — 2026-07-05

### Fixed
- `user_id` in comm schemas typed uuid, was integer — rejected valid
  `user.deleted` events. `schemas/consumes/user.deleted.json` and
  `schemas/consumes/user.deletion_initiated.json` now type `user_id` as
  `{"type": "string", "format": "uuid"}`, matching the UUID-pk canonical
  user and the auth/gdpr producers.


## 0.3.1 — 2026-07-04

### Added
- `MODULE.md` — agent-facing extension-point map (part of the July 2026
  framework-wide documentation sweep). No functional changes.

## 0.3.0 — 2026-07-03

No functional changes — version alignment with the Stapel 0.3
release train; stapel-core dependency now `>=0.3.0,<0.4`.


## [0.2.0] - 2026-07-02

### Added
- `conf.py` with `profiles_settings = AppSettings("STAPEL_PROFILES", ...)` and the
  `PROFILES_AVATAR_CHECK` setting (`"comm"` default | `"http"` | `"off"`) controlling
  how avatar CDN references are verified.
- `stapel_core.signals.profile_updated` is now sent (kwargs: `profile`,
  `fields_changed`) at every profile mutation point, alongside the
  `profile.changed` comm event.
- `py.typed` marker (PEP 561).
- Tests for avatar validation via comm, `profile.changed` emission
  (schema-validated), and the `profile_updated` signal.

### Changed
- Avatar existence validation now goes through the comm layer by default:
  `stapel_core.comm.call("cdn.media_exists", {"ref": ...}, timeout=2.0)` instead of
  a direct HTTP call. Fails closed (`error.400.avatar_not_found`) when the function
  is unregistered or the provider fails. The legacy HTTP path is available via
  `PROFILES_AVATAR_CHECK = "http"`.
- `publish_profile_changed` now emits the `profile.changed` action via
  `stapel_core.comm.emit` instead of publishing directly to the Kafka bus.
- Renamed `schemas/emits/profile.updated.json` to `schemas/emits/profile.changed.json`
  and aligned the schema with the actually emitted payload (string UUID `user_id`,
  full profile field set, `additionalProperties: false`).

## [0.1.0] - 2026-07-02

### Added
- Initial release: `Profile`, `Language`, `UserRelationship` models, REST API
  (profile CRUD, follow/block relationships, languages, unsubscribe), GDPR
  provider, `user.deleted` action subscription, admin, fixtures and event schemas.

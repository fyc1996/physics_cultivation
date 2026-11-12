"""Small authoritative organization registry and recipient-local context."""

from copy import deepcopy
from math import isfinite

from .world_ledger import reference, whole


VERSION = "npc-org-context/1"
KINDS = {
    "membership": {"actor_ref", "organization_ref", "membership_kind"},
    "affiliation": {"subject_ref", "faction_ref", "identity_ref"},
    "appointment": {"actor_ref", "organization_ref", "role_ref"},
    "permission": {"actor_ref", "organization_ref", "permission_key", "scope_ref"},
    "rule": {"rule_ref", "organization_ref", "scope_ref", "template", "audience", "effect", "permission_key"},
    "tradition_mastery": {"actor_ref", "tradition_ref", "level"},
    "reputation": {"subject_ref", "evaluator_group_ref", "dimension", "value", "evidence_refs"},
}
COLUMNS = {
    "membership": ("actor_ref", "organization_ref"),
    "affiliation": ("subject_ref",),
    "appointment": ("actor_ref", "organization_ref", "role_ref"),
    "permission": ("actor_ref", "organization_ref", "permission_key", "scope_ref"),
    "rule": ("rule_ref",),
    "tradition_mastery": ("actor_ref", "tradition_ref"),
    "reputation": ("subject_ref", "evaluator_group_ref", "dimension"),
}
CATALOGS = {"factions", "traditions", "groups"}
OWN_RECEIPTS = {"membership", "affiliation", "appointment", "permission", "tradition_mastery"}
OPERATIONS = {"record", "close", "disclose", "disclose_tradition", "label"}


def active(row, now):
    return row["valid_from_s"] <= now and (row["valid_to_s"] is None or now < row["valid_to_s"])


def _refs(rows):
    if (not isinstance(rows, (tuple, list)) or not all(map(reference, rows))
            or len(set(rows)) != len(rows)):
        raise ValueError("organization references must be unique")
    return set(rows)


def _fields(row, required, optional=()):
    if not isinstance(row, dict) or not required <= row.keys() <= required | set(optional):
        raise ValueError("invalid organization fields")


def validate_event_payload(data, source):
    _fields(data, {"operation", "payload", "command_id", "affected_actors"})
    if (not isinstance(data["operation"], str) or data["operation"] not in OPERATIONS
            or not isinstance(data["payload"], dict) or not reference(data["command_id"])
            or source != {"kind":"authority_command", "ref":data["command_id"]}):
        raise ValueError("invalid organization event source or operation")
    actors = sorted(_refs(data["affected_actors"]))
    return actors


def validate_basis(basis):
    _fields(basis, {"site_ref", "subject_ref", "rules", "permission_refs"})
    if not reference(basis["site_ref"]) or not reference(basis["subject_ref"]) or not isinstance(basis["rules"], list):
        raise ValueError("invalid organization activity evidence")
    refs = []
    for row in basis["rules"]:
        _fields(row, {"ref", "revision"})
        whole(row["revision"], minimum=1)
        refs.append(row["ref"])
    _refs(refs)
    _refs(basis["permission_refs"])


class OrganizationBook:
    """Operations use the world's clock and are applied only on an unpublished copy."""

    def __init__(self, actors, organizations, sites, research_sites, catalog):
        _fields(catalog, set(), CATALOGS)
        self.catalog = {kind: sorted(_refs(catalog.get(kind, []))) for kind in sorted(CATALOGS)}
        self.actors = frozenset(actors)
        self.organizations = frozenset(organizations)
        self.scopes = frozenset(sites) | research_sites.keys()
        self.groups = self.organizations | set(self.catalog["groups"])
        self.subjects = self.actors | self.organizations
        self.sources = self.subjects | self.groups | set(self.catalog["factions"]) | set(self.catalog["traditions"])
        self.records = {}
        self.claims = {}
        self.labels = {}
        self.notice_refs = set()

    def _membership(self, actor, organization, now):
        return next((row for row in self.records.values() if row["kind"] == "membership"
                     and row["actor_ref"] == actor and row["organization_ref"] == organization
                     and active(row, now)), None)

    def _record_fields(self, data, now, event_refs):
        if not isinstance(data, dict) or not isinstance(data.get("kind"), str) or data["kind"] not in KINDS:
            raise ValueError("unknown organization record kind")
        kind = data["kind"]
        fields = KINDS[kind]
        _fields(data, {"kind", "ref"} | fields, {"valid_to_s"})
        if not reference(data["ref"]) or data["ref"] in self.records:
            raise ValueError("organization record requires an unused reference")
        end = data.get("valid_to_s")
        if end is not None and whole(end) <= now:
            raise ValueError("organization record needs a future expiration")
        special = {"scope_ref", "evidence_refs", "value"}
        if kind == "rule":
            special.add("permission_key")
        if any(not reference(data[key]) for key in fields - special):
            raise ValueError("invalid organization record reference")
        self._check_record_semantics(data, kind, now, event_refs)
        return kind, end

    def _check_record_semantics(self, row, kind, now, event_refs):
        if "organization_ref" in row and row["organization_ref"] not in self.organizations:
            raise ValueError("unregistered organization")
        if "actor_ref" in row and row["actor_ref"] not in self.actors:
            raise ValueError("unregistered organization actor")
        if "subject_ref" in row and row["subject_ref"] not in self.subjects:
            raise ValueError("unregistered organization subject")
        scope = row.get("scope_ref")
        if scope is not None and (not reference(scope) or scope not in self.scopes):
            raise ValueError("unregistered organization scope")
        if kind in {"appointment", "permission"} and not self._membership(row["actor_ref"], row["organization_ref"], now):
            raise ValueError("organization assignment requires active membership")
        if kind == "affiliation" and row["faction_ref"] not in self.catalog["factions"]:
            raise ValueError("unregistered faction")
        if kind == "rule":
            if (row["template"] not in {"knowledge.research", "authority.negotiate"}
                    or row["audience"] not in {"all", "members"}
                    or row["effect"] not in {"allow", "deny", "require_permission"}
                    or (not reference(row["permission_key"]) if row["effect"] == "require_permission"
                        else row["permission_key"] is not None)):
                raise ValueError("invalid organization rule")
        if kind == "tradition_mastery" and (row["tradition_ref"] not in self.catalog["traditions"]
                                            or row["level"] not in {"learned", "mastered"}):
            raise ValueError("invalid tradition mastery")
        if kind == "reputation":
            value = row["value"]
            if (row["evaluator_group_ref"] not in self.groups or type(value) not in (int, float)
                    or not -1 <= value <= 1 or not isfinite(value)
                    or not _refs(row["evidence_refs"]) <= event_refs):
                raise ValueError("invalid reputation or evidence")

    def _claim(self, ref, row, now, source):
        subject = row.get("actor_ref") or row.get("subject_ref") or row.get("organization_ref") or row["tradition_ref"]
        value = {k: deepcopy(v) for k, v in row.items()
                 if k not in {"kind", "source_event_ref", "closed_event_ref", "ref", "revision", "evidence_refs"}}
        return dict(ref=ref, kind=row["kind"], subject_ref=subject, claim_key=row["kind"], value=value,
                    stance="supported", confidence=1, learned_at_s=now, source_ref=source,
                    revision=row.get("revision"), evidence_refs=[ref])

    def _own_receipt(self, row, now):
        actor = row.get("actor_ref", row.get("subject_ref"))
        if row["kind"] not in OWN_RECEIPTS or actor not in self.actors:
            return set()
        ref = "own:" + row["ref"]
        source = row.get("organization_ref", row.get("faction_ref", row.get("tradition_ref")))
        self.claims.setdefault(actor, {})[ref] = self._claim(ref, row, now, source)
        return {actor}

    def _close(self, row, now, event_ref):
        row["valid_to_s"] = now
        row["closed_event_ref"] = event_ref
        return self._own_receipt(row, now)

    def _record(self, data, now, event_ref, event_refs):
        kind, end = self._record_fields(data, now, event_refs)
        keys = COLUMNS[kind]
        previous = [row for row in self.records.values() if kind == row["kind"]
                    and all(row[key] == data[key] for key in keys)]
        if kind == "rule" and previous and any(row["organization_ref"] != data["organization_ref"] for row in previous):
            raise ValueError("rule revisions must keep the issuing organization")
        if kind == "tradition_mastery" and (data["level"] == "mastered" and not previous
                                            or data["level"] == "learned" and any(v["level"] == "mastered" for v in previous)):
            raise ValueError("tradition mastery must follow learning")
        affected = set()
        for row in previous:
            if active(row, now):
                if kind == "membership":
                    raise ValueError("active organization membership already exists")
                affected.update(self._close(row, now, event_ref))
        row = dict(deepcopy(data), valid_from_s=now, valid_to_s=end, source_event_ref=event_ref, closed_event_ref=None)
        if kind == "rule":
            row["revision"] = len(previous) + 1
        if kind in {"appointment", "permission"}:
            membership = self._membership(row["actor_ref"], row["organization_ref"], now)
            row["membership_ref"] = membership["ref"]
        self.records[row["ref"]] = row
        affected.update(self._own_receipt(row, now))
        return affected

    def _disclose(self, operation, data, now):
        id_key = "record_ref" if operation == "disclose" else "tradition_ref"
        _fields(data, {"ref", id_key, "recipient_refs", "source_ref"}, {"available_at_s"})
        ref, source = data["ref"], data["source_ref"]
        recipients = _refs(data["recipient_refs"])
        if (not reference(ref) or ref.startswith("own:") or ref in self.notice_refs or not reference(source)
                or source not in self.sources or not recipients or not recipients <= self.actors
                or not reference(data[id_key])):
            raise ValueError("invalid organization disclosure")
        learned = whole(data.get("available_at_s", now))
        if learned < now:
            raise ValueError("organization disclosure cannot be backdated")
        if operation == "disclose":
            row = self.records.get(data[id_key])
            if row is None:
                raise ValueError("unregistered organization disclosure record")
        else:
            if data[id_key] not in self.catalog["traditions"]:
                raise ValueError("unregistered tradition notice")
            row = dict(kind="tradition", tradition_ref=data[id_key])
        claim = self._claim(ref, row, learned, source)
        for actor in recipients:
            self.claims.setdefault(actor, {})[ref] = deepcopy(claim)
        self.notice_refs.add(ref)
        return recipients

    def apply(self, operation, payload, now, event_ref, event_refs):
        if operation == "record":
            actors = self._record(payload, now, event_ref, event_refs)
        elif operation == "close":
            _fields(payload, {"ref"})
            row = self.records.get(payload["ref"]) if reference(payload["ref"]) else None
            if row is None or not active(row, now):
                raise ValueError("no active organization record to close")
            actors = self._close(row, now, event_ref)
        elif operation in {"disclose", "disclose_tradition"}:
            actors = self._disclose(operation, payload, now)
        elif operation == "label":
            _fields(payload, {"subject_ref", "label", "issuer_ref"})
            if (not all(map(reference, payload.values())) or payload["subject_ref"] not in self.subjects
                    or payload["issuer_ref"] not in self.sources):
                raise ValueError("invalid organization display label")
            self.labels[payload["subject_ref"]] = dict(payload, published_at_s=now, source_event_ref=event_ref)
            actors = set()
        else:
            raise ValueError("invalid organization operation")
        return sorted(actors)

    def observe(self, actor, now):
        if not reference(actor) or actor not in self.actors:
            raise ValueError("unregistered organization observer")
        claims = [deepcopy(row) for row in self.claims.get(actor, {}).values() if row["learned_at_s"] <= now]
        return dict(schema_version=VERSION, observed_at_s=now, claims=claims)

    def authorize_research(self, actor, site, subject, now):
        rules = [row for row in self.records.values() if row["kind"] == "rule"
                 and row["template"] == "knowledge.research" and active(row, now)
                 and row["scope_ref"] in (None, site, subject)
                 and (row["audience"] == "all" or self._membership(actor, row["organization_ref"], now))]
        permissions = []
        for rule in rules:
            if rule["effect"] == "deny":
                raise ValueError("organization_access_denied")
            if rule["effect"] != "require_permission":
                continue
            organization = rule["organization_ref"]
            membership = self._membership(actor, organization, now)
            if membership is None:
                raise ValueError("organization_access_denied")
            granted = sorted(row["ref"] for row in self.records.values()
                             if row["kind"] == "permission" and active(row, now) and row["actor_ref"] == actor
                             and row["organization_ref"] == organization and row["scope_ref"] in (None, site, subject)
                             and row["permission_key"] == rule["permission_key"]
                             and row["membership_ref"] == membership["ref"])
            if not granted:
                raise ValueError("organization_access_denied")
            permissions.append(granted[0])
        return dict(site_ref=site, subject_ref=subject,
                    rules=[dict(ref=row["ref"], revision=row["revision"]) for row in sorted(rules, key=lambda r:r["ref"])],
                    permission_refs=sorted(set(permissions)))

    def authorize_negotiation(self, actor, site, now):
        rules = [row for row in self.records.values() if row["kind"] == "rule"
                 and row["template"] == "authority.negotiate" and active(row, now)
                 and row["scope_ref"] in (None, site)
                 and (row["audience"] == "all" or self._membership(actor, row["organization_ref"], now))]
        for rule in rules:
            if rule["effect"] == "deny":
                raise ValueError("local_rule_prohibited")
        return dict(site_ref=site,
                    rules=[dict(ref=row["ref"], revision=row["revision"]) for row in sorted(rules, key=lambda r: r["ref"])])

    def snapshot(self):
        return deepcopy(dict(schema_version=VERSION, catalog=self.catalog, records=self.records,
                             claims=self.claims, labels=self.labels))

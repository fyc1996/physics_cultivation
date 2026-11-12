"""P1 authority-side resource ledger for conserved stock movements."""

from collections import Counter
from copy import deepcopy

from .world_semantics import MAX_SECOND, unique_records, validate_resource_owners


def reference(value):
    return isinstance(value, str) and bool(value.strip())


def whole(value, *, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_SECOND:
        raise ValueError("expected a bounded integer quantity or simulation second")
    return value


class WorldLedger:
    def __init__(self, resources, owners, sites, kinds):
        self._owners = frozenset(owners)
        self._sites = frozenset(sites)
        self._kinds = frozenset(kinds)
        rows = deepcopy(list(resources))
        if any(not isinstance(row, dict) or not reference(row.get("resource_ref")) for row in rows):
            raise ValueError("invalid resource reference")
        self._resources = unique_records(rows, "resource_ref")
        self._retired = set()
        self.validate()

    def validate(self, records=None):
        records = self._resources if records is None else records
        for ref, row in records.items():
            if (row.keys() != {"resource_ref", "kind", "owner_ref", "quantity", "site_ref"}
                    or not reference(ref) or not reference(row["kind"]) or row["kind"] not in self._kinds
                    or not reference(row["owner_ref"]) or row["site_ref"] is not None
                    and (not reference(row["site_ref"]) or row["site_ref"] not in self._sites)):
                raise ValueError("invalid resource record or site reference")
            count = whole(row["quantity"])
            if row["kind"] == "furnace" and (count != 1 or row["site_ref"] is None):
                raise ValueError("each furnace needs one facility and a registered site")
        validate_resource_owners(records, self._owners)

    def resources(self, owner=None):
        return [deepcopy(row) for _, row in sorted(self._resources.items())
                if owner is None or row["owner_ref"] == owner]

    def totals(self):
        return dict(sorted(self._totals(self._resources).items()))

    @staticmethod
    def _totals(records):
        totals = Counter()
        for row in records.values():
            totals[row["kind"]] += row["quantity"]
        return totals

    def _transfer(self, candidate, transfer, postings):
        wallets = {row["owner_ref"]: ref for ref, row in candidate.items() if row["kind"] == "spirit_stones"}
        required = {"resource_ref", "owner_ref", "recipient_ref", "quantity"}
        if not isinstance(transfer, dict) or not required <= transfer.keys() <= required | {"new_lot_ref"}:
            raise ValueError("invalid resource transfer fields")
        ref, owner, recipient = (transfer[key] for key in ("resource_ref", "owner_ref", "recipient_ref"))
        if not all(reference(value) for value in (ref, owner, recipient)):
            raise ValueError("transfer requires registered resource and owner references")
        source = candidate.get(ref)
        quantity = whole(transfer["quantity"], minimum=1)
        new_lot_ref = transfer.get("new_lot_ref")
        if (owner not in self._owners or recipient not in self._owners or owner == recipient
                or source is None or source["owner_ref"] != owner or source["quantity"] < quantity):
            raise ValueError("unregistered account, mismatched owner or insufficient stock")
        kind = source["kind"]
        if kind == "spirit_stones":
            target_ref = wallets.get(recipient)
            if new_lot_ref is not None or target_ref is None:
                raise ValueError("stone transfers require the recipient's registered wallet")
            candidate[target_ref]["quantity"] = whole(candidate[target_ref]["quantity"] + quantity)
            source["quantity"] -= quantity
        elif kind == "cultivation_material" and quantity < source["quantity"]:
            if not reference(new_lot_ref) or new_lot_ref in candidate or new_lot_ref in self._owners:
                raise ValueError("partial material transfer requires a unique destination lot")
            target_ref = new_lot_ref
            candidate[target_ref] = dict(source, resource_ref=target_ref, owner_ref=recipient, quantity=quantity)
            source["quantity"] -= quantity
        else:
            if new_lot_ref is not None:
                raise ValueError("whole resource transfer retains the original resource reference")
            target_ref = ref
            source["owner_ref"] = recipient
        postings.extend((
            dict(resource_ref=ref, account_ref=owner, kind=kind, bucket="owned", quantity_delta=-quantity),
            dict(resource_ref=target_ref, account_ref=recipient, kind=kind, bucket="owned", quantity_delta=quantity),
        ))

    def plan(self, operations, *, protected=None):
        """Prepare a new ledger root and matched postings without mutating the original."""
        if not isinstance(operations, list) or not operations:
            raise ValueError("resource operations must be a nonempty list")
        candidate = deepcopy(self._resources)
        postings = []
        protected = protected or {}
        supply = Counter()
        retired = set(self._retired)
        for operation in operations:
            if not isinstance(operation, dict):
                raise ValueError("invalid resource operation")
            kind = operation.get("operation")
            fields = {key: value for key, value in operation.items() if key != "operation"}
            first = len(postings)
            if kind == "transfer":
                if reference(fields.get("new_lot_ref")) and fields["new_lot_ref"] in retired:
                    raise ValueError("retired resource reference cannot be reused")
                self._transfer(candidate, fields, postings)
            elif kind in ("generate", "consume", "destroy"):
                posting = self._stock_change(candidate, kind, fields, retired)
                postings.append(posting)
                supply[posting["kind"]] += posting["quantity_delta"]
            elif kind == "process":
                if fields.keys() != {"inputs", "outputs"} or any(
                        not isinstance(fields[key], list) or not fields[key] for key in fields):
                    raise ValueError("processing requires material inputs and outputs")
                for key, mode in (("inputs", "consume"), ("outputs", "generate")):
                    for item in fields[key]:
                        posting = self._stock_change(candidate, mode, item, retired)
                        if posting["kind"] != "cultivation_material":
                            raise ValueError("P1-01 processing accepts cultivation materials only")
                        postings.append(posting)
                        supply[posting["kind"]] += posting["quantity_delta"]
            else:
                raise ValueError("unknown resource operation")
            for posting in postings[first:]:
                posting["operation"] = kind
                ref = posting["resource_ref"]
                if ref in protected:
                    amount, owner = protected[ref]
                    stock = candidate.get(ref)
                    if stock is None or stock["quantity"] < amount or (owner is not None and stock["owner_ref"] != owner):
                        raise ValueError("resource_is_reserved_or_referenced")
        self.validate(candidate)
        expected = self._totals(self._resources)
        expected.update(supply)
        if self._totals(candidate) != expected:
            raise ValueError("resource balance does not match authorized supply changes")
        refs = sorted({row["resource_ref"] for row in postings})
        data = dict(operations=deepcopy(operations), postings=postings, before={key: deepcopy(self._resources.get(key)) for key in refs},
                    after={key: deepcopy(candidate.get(key)) for key in refs}, supply_delta=dict(sorted(
                        (kind, delta) for kind, delta in supply.items() if delta)))
        return candidate, retired, data

    def _stock_change(self, candidate, operation, fields, retired):
        if not isinstance(fields, dict):
            raise ValueError("invalid stock change")
        ref = fields.get("resource_ref")
        if not reference(ref):
            raise ValueError("invalid resource reference")
        if operation == "generate":
            if ref in candidate or ref in retired:
                raise ValueError("generation requires an unused resource reference")
            stock = dict(fields)
            self.validate({ref: stock})
            delta = whole(stock["quantity"], minimum=1)
            candidate[ref] = stock
        else:
            stock = candidate.get(ref)
            if (fields.keys() != {"resource_ref", "owner_ref", "quantity"} or stock is None
                    or fields["owner_ref"] != stock["owner_ref"]):
                raise ValueError("stock removal requires the registered resource owner")
            quantity = whole(fields["quantity"], minimum=1)
            if (quantity > stock["quantity"] or operation == "destroy" and quantity != stock["quantity"]
                    or operation == "consume" and stock["kind"] == "furnace"):
                raise ValueError("stock removal exceeds or contradicts its scope")
            delta = -quantity
            if operation == "destroy":
                del candidate[ref]
                retired.add(ref)
            else:
                stock["quantity"] -= quantity
        return dict(resource_ref=ref, account_ref=stock["owner_ref"], kind=stock["kind"],
                    bucket="owned", quantity_delta=delta)

    def checkpoint(self):
        # Roots are replaced at publication; planning never mutates them.
        return self._resources, self._retired

    def publish(self, checkpoint):
        self._resources, self._retired = checkpoint

    def restore(self, checkpoint):
        self._resources, self._retired = checkpoint

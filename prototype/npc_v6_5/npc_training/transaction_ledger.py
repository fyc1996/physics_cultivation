"""Reservation balances and settlement postings for the frozen transaction protocol."""

from .world_ledger import whole
from .world_semantics import RESERVATION_BUCKETS, settlement_stock


PAYMENT = {"borrow": ("deposit_stones", "borrower"), "trade": ("price_stones", "buyer"),
           "commission": ("fee_stones", "client")}


def wallet(stocks, owner):
    for resource in stocks.values():
        if resource["kind"] == "spirit_stones" and resource["owner_ref"] == owner:
            return resource["resource_ref"]
    raise ValueError("missing_transaction_wallet")


def protection(records, stocks, *, exclude=None, disputes=None):
    held = {}
    for record in records.values():
        for row in record["reservations"]:
            ref = row["resource_ref"]
            amount, owner = held.get(ref, (0, None))
            if row["status"] == "held" and record["transaction_ref"] != exclude:
                amount = (1 if row["kind"] == "furnace" else amount + row["quantity"])
                owner = stocks[ref]["owner_ref"]
            elif row["kind"] == "spirit_stones":
                owner = stocks[ref]["owner_ref"]
            held[ref] = amount, owner
    for case in (disputes or {}).values():
        proposal = case["proposal"]
        if proposal is not None and proposal["status"] == "held":
            ref = proposal["wallet_ref"]
            amount, _ = held.get(ref, (0, None))
            held[ref] = amount + proposal["stones"], proposal["payer"]
            recipient = proposal["recipient_wallet_ref"]
            held.setdefault(recipient, (0, stocks[recipient]["owner_ref"]))
    return held


def remedy_postings(proposal):
    stones = whole(proposal["stones"], minimum=1)
    amount = stones if proposal["status"] == "held" else -stones
    ref, payer = proposal["wallet_ref"], proposal["payer"]
    return [posting(ref, payer, "spirit_stones", "owned", -amount),
            posting(ref, payer, "spirit_stones", "escrow", amount)]


def make_reservations(record, stocks, transactions, *, disputes=None):
    roles, terms, kind = (record[key] for key in ("roles", "terms", "kind"))
    now, start, due = (record[key] for key in ("confirmed_at_s", "scheduled_start_at_s", "fulfillment_due_at_s"))
    held = protection(transactions, stocks, disputes=disputes)
    rows = []

    def reserve(ref, controller, owner, resource, quantity, start_s, until_s):
        stock = settlement_stock(stocks, ref, resource, owner, quantity)
        if resource == "furnace":
            if any(row["kind"] == resource and row["resource_ref"] == ref and row["status"] == "held"
                   and start_s < row["until_s"] and row["start_s"] < until_s
                   for transaction in transactions.values() for row in transaction["reservations"]):
                raise ValueError("furnace_reservation_conflict")
        elif stock["quantity"] - held.get(ref, (0, None))[0] < quantity:
            raise ValueError("insufficient_unreserved_stock")
        rows.append(dict(reservation_ref=f"{record['transaction_ref']}.asset.{len(rows)+1}", resource_ref=ref,
                         controller_ref=controller, kind=resource, quantity=quantity, status="held",
                         reserved_at_s=now, start_s=start_s, until_s=until_s))

    if kind in PAYMENT:
        field, payer = PAYMENT[kind]
        amount = terms[field]
        if amount:
            owner = roles[payer]
            reserve(wallet(stocks, owner), owner, owner, "spirit_stones", amount, now, None)
    if kind == "borrow":
        reserve(terms["item_ref"], roles["borrower"], roles["lender"], "furnace", 1, start, due)
    if kind == "trade":
        reserve(terms["item_ref"], roles["seller"], roles["seller"], "cultivation_material", terms["quantity"], now, None)
    return rows


def posting(ref, account, kind, bucket, amount):
    return dict(resource_ref=ref, account_ref=account, kind=kind, bucket=bucket, quantity_delta=amount)


def plan_postings(world, record, event):
    """Keep physical balances in WorldLedger and journal each escrow/availability posting."""
    stocks, retired = world._ledger.checkpoint()
    matrix = world._domain["transaction_protocol"]["ledger_posting"]["settlement_by_kind"][record["kind"]]
    roles, terms = record["roles"], record["terms"]
    opening = event == "confirm"
    complete = record["phase"] == "settled"
    postings, transfers = [], []
    for reservation in record["reservations"]:
        ref, owner, kind, amount = (reservation[key] for key in ("resource_ref", "controller_ref", "kind", "quantity"))
        postings.append(posting(ref, owner, kind, RESERVATION_BUCKETS[kind], amount if opening else -amount))
        if kind == "furnace":
            continue
        if opening or reservation["status"] == "released":
            postings.append(posting(ref, owner, kind, "owned", -amount if opening else amount))
        elif kind == "spirit_stones":
            recipient = roles[matrix["funds_recipient_role"]]
            dest = wallet(stocks, recipient)
            transfers.append(dict(operation="transfer", resource_ref=ref, owner_ref=owner,
                                  recipient_ref=recipient, quantity=amount))
            postings.append(posting(dest, recipient, kind, "owned", amount))
    if complete and matrix["material_source_role"] is not None:
        ref, amount = terms["item_ref"], terms["quantity"]
        owner, recipient = roles[matrix["material_source_role"]], roles[matrix["material_recipient_role"]]
        stock = settlement_stock(stocks, ref, "cultivation_material", owner, amount)
        dest = ref if stock["quantity"] == amount else f"{record['transaction_ref']}.delivery"
        transfer = dict(operation="transfer", resource_ref=ref, owner_ref=owner, recipient_ref=recipient, quantity=amount)
        if dest != ref:
            transfer["new_lot_ref"] = dest
        transfers.append(transfer)
        if matrix["material_source_bucket"] == "owned":
            postings.append(posting(ref, owner, "cultivation_material", "owned", -amount))
        postings.append(posting(dest, recipient, "cultivation_material", "owned", amount))

    candidate = stocks
    if transfers:
        candidate, retired, _ = world._ledger.plan(
            transfers, protected=protection(world._transactions.records, stocks, exclude=record["transaction_ref"],
                                             disputes=world._transactions.disputes))
    refs = sorted({row["resource_ref"] for row in postings})
    before = [stocks[ref] for ref in refs if ref in stocks]
    after = [candidate[ref] for ref in refs if ref in candidate]
    return (candidate, retired), postings, before, after

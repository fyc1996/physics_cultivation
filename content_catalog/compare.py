"""Read-only, revision-scoped review of authored content and pinned links."""
from . import store


def _selected_entry(db, entry_id, selector):
    if selector == 'working':
        return store.get_entry(db, entry_id)
    if selector == 'adopted':
        return store.get_entry(db, entry_id, adopted=True)
    if isinstance(selector, str) and selector.startswith('snapshot:') and selector[9:]:
        return store.get_entry(db, entry_id, snapshot=selector[9:])
    raise ValueError('revision selector must be working, adopted, or snapshot:ID')


def _review_fields(db, entry):
    fields = {name: entry[name] for name in ('name', 'summary', 'rule_baseline_id')}
    fields.update(('profile.' + name, value) for name, value in entry['profile'].items())
    fields['relations'] = entry['relations']
    for name, table, columns, order in (
        ('path_stages', 'path_stage', 'position,stage_id,stage_revision_id,conditions', 'position'),
        ('provenance', 'field_provenance', 'field_name,origin_kind,rationale', 'field_name'),
        ('sources', 'entry_source', 'source_id,field_name,role', 'source_id,field_name'),
        ('rules', 'revision_rule', 'baseline_id,code', 'baseline_id,code'),
    ):
        fields[name] = [dict(row) for row in db.execute(
            f'SELECT {columns} FROM {table} WHERE revision_id=? ORDER BY {order}',
            (entry['revision_id'],),
        )]
    return fields


def diff_entry(db, entry_id: str, before: str = 'adopted', after: str = 'working') -> dict:
    """Compare two selected revisions in one snapshot without resolving target pins.

    Revision metadata identifies each side; only authored fields and review links
    produce changes. The savepoint also works inside a caller's transaction.
    """
    with store.transaction(db):
        old = _selected_entry(db, entry_id, before)
        new = _selected_entry(db, entry_id, after)
        old_fields = _review_fields(db, old)
        new_fields = _review_fields(db, new)
    return {
        'id': entry_id,
        'kind': old['kind'],
        'from': {'selector': before, 'revision_id': old['revision_id'], 'status': old['status']},
        'to': {'selector': after, 'revision_id': new['revision_id'], 'status': new['status']},
        'changes': [
            {'field': field, 'before': old_fields.get(field), 'after': new_fields.get(field)}
            for field in sorted(old_fields.keys() | new_fields.keys())
            if old_fields.get(field) != new_fields.get(field)
        ],
    }

"""Refresh the local-tax readers and their nationwide reverse index together."""
from collections import defaultdict
from copy import deepcopy

from core.citation_scope import Provision
from core.galaxy_focus import _target
from scripts.build_static_galaxies import EdgeIndex, tidy
from scripts.static_storage import Storage


class _BuildStorage:
    """Resolve both newly written shards and the unchanged public shards."""

    def __init__(self, base, writer):
        self.base = base
        self.stage = Storage(writer.dest, {})

    def read(self, ref):
        if (self.stage.root / ref['url']).is_file():
            return self.stage.read(ref)
        return self.base.read(ref)


def _bind_current_target(row, current):
    target = current.get(row.get('target_id'))
    if target is None:
        return row
    entry, articles = target
    mapped = {**row, 'target_law': entry['name'], 'target_url': entry['url'],
              'target_effective': entry['effective']}
    if row.get('direction') == 'forward' and row.get('neighbor_id') == entry['id']:
        mapped['neighbor_law'] = entry['name']
    if row.get('target_kind') != 'article' or row.get('historical_edition_qualifier'):
        return mapped
    try:
        jo = _target(row.get('target_ref', ''), allow_hyphen=True).jo
    except ValueError:
        return mapped
    article = articles.get(jo)
    if not article:
        mapped['target_provision_status'] = 'missing-from-collected-body'
        mapped['target_reference_note'] = '인용된 번호를 갱신한 본문에서 찾지 못했습니다.'
    elif article.get('deleted'):
        mapped['target_provision_status'] = 'deleted'
        mapped['target_reference_note'] = '갱신한 본문에 삭제 조문으로 표시됩니다.'
    elif mapped.get('target_provision_status') in (
        'missing-from-collected-body', 'not-found-in-collected-edition', 'deleted',
    ):
        mapped.pop('target_provision_status')
        mapped.pop('target_reference_note', None)
    return mapped


def _regional_rows(document, details):
    for detail in details.values():
        yield detail, 'rows'
        yield detail, 'external'
    yield document, 'broad'
    yield document, 'text_connections'
    for annex in document.get('annexes', []):
        yield annex, 'connections'


def _append_new_range_targets(edges, entries, current, introduced, region, national, edge_key):
    if not edges:
        return
    ids = {entry['name']: entry['id'] for entry in entries}
    targets = []
    for ident in introduced:
        entry, articles = current[ident]
        ids[entry['name']] = ident
        targets.append({'name': entry['name'], 'articles': list(articles.values())})
    index = EdgeIndex({'domain': 'local_tax', 'laws': list(ids), 'edges': edges}, targets)
    for ident, numbers in introduced.items():
        entry, _ = current[ident]
        for jo in sorted(numbers):
            result = national[ident, jo]
            seen = {edge_key(row) for row in result if row.get('region') == region}
            for row in index.focus(entry['name'], Provision(jo).label)['rows']:
                if row['direction'] == 'reverse' and edge_key(row) not in seen:
                    result.append({**tidy(row, ids, index.hyphen), 'national': True, 'region': region})


def refresh_local_tax(base, catalog, replacements, writer, as_of, reviewed_corrections=()):
    from scripts.build_edition_refresh_site import (
        edge_from_row, edge_key, load_details, matches, refresh_catalog, store_document,
    )

    old_docs = {entry['id']: base.read(entry['file']) for entry in catalog['laws']}
    direct = [row for row in replacements if any(matches(entry, row) for entry in catalog['laws'])]
    storage = _BuildStorage(base, writer)
    if direct:
        catalog, central_reports, _ = refresh_catalog(
            base, catalog, 'local_tax', direct, writer, as_of,
            reviewed_corrections=reviewed_corrections,
        )
    else:
        central_reports = []
    central_entries = catalog['laws']
    docs = {entry['id']: storage.read(entry['file']) for entry in central_entries}
    updated = {report['id'] for report in central_reports}
    current = {entry['id']: (entry, {a['jo']: a for a in docs[entry['id']]['articles']})
               for entry in central_entries if entry['id'] in updated}
    introduced = {}
    for ident, (_, articles) in current.items():
        prior_numbers = {a['jo'] for a in old_docs[ident]['articles'] if not a.get('deleted')}
        new_numbers = {jo for jo, a in articles.items() if not a.get('deleted')} - prior_numbers
        if new_numbers:
            introduced[ident] = new_numbers

    national = defaultdict(list)
    regional_reports = []
    removed = set()
    renamed = {}
    for region in catalog['regions']:
        if not region.get('catalog'):
            continue
        local = base.read(region['catalog'])
        overlaps = [row for row in replacements if any(matches(entry, row) for entry in local['laws'])]
        if not overlaps and not updated:
            continue
        if overlaps:
            local, report, reverse = refresh_catalog(
                storage, local, 'local_tax', overlaps, writer, as_of,
                context_entries=central_entries, context_documents=docs,
            )
            for item in report:
                regional_reports.append({**item, 'domain': 'local_tax', 'region': region['id']})
                if item['kind'] == 'edition':
                    removed.add((region['id'], item['id']))
                if item['old_name'] != item['name']:
                    renamed[region['id'], item['id']] = item['name']
            for ident, details in reverse.items():
                for jo, cited_by in details.items():
                    national[ident, jo].extend({**r, 'national': True, 'region': region['id']}
                                               for r in cited_by)

        if updated:
            regional_entries = []
            scope_edges = {}
            for entry in local['laws']:
                doc = storage.read(entry['file'])
                details = load_details(storage, entry, doc)
                edited = False
                for section, field in _regional_rows(doc, details):
                    if field not in section:
                        continue
                    previous = section[field]
                    after = [_bind_current_target(row, current) for row in previous]
                    if after != previous:
                        section[field] = after
                        edited = True
                    if field == 'rows' and introduced:
                        for row in after:
                            if (row.get('direction') == 'forward' and row.get('target_id') in introduced
                                    and row.get('source_id') == entry['id']
                                    and not row.get('historical_edition_qualifier')):
                                scope_edges.setdefault(edge_key(row), edge_from_row(row))
                regional_entries.append(store_document(writer, entry, doc, details) if edited else entry)
            local['laws'] = regional_entries
            _append_new_range_targets(list(scope_edges.values()), regional_entries, current, introduced,
                                      region['id'], national, edge_key)
        region['catalog'] = writer.data(local)

    new_entries = []
    for entry in central_entries:
        doc = docs[entry['id']]
        details = load_details(storage, entry, doc)
        for jo, detail in details.items():
            rows = []
            for row in detail.get('rows', []):
                if row.get('national'):
                    key = (row.get('region'), row.get('source_id'))
                    if key in removed:
                        continue
                    row_name = renamed.get(key)
                    if row_name:
                        row = {**row, 'source_law': row_name, 'neighbor_law': row_name}
                rows.append(_bind_current_target(row, current))
            prior = {(r.get('region'), r.get('source_id'), edge_key(r))
                     for r in rows if r.get('national')}
            for row in national.get((entry['id'], jo), []):
                key = (row.get('region'), row.get('source_id'), edge_key(row))
                if key not in prior:
                    rows.append(_bind_current_target(row, current))
                    prior.add(key)
            detail['rows'] = rows
        new_entries.append(store_document(writer, entry, doc, details))

    central_reports = [{**r, 'domain': 'local_tax', 'region': ''} for r in central_reports]
    reports = central_reports + regional_reports
    catalog['laws'] = new_entries
    catalog['built_at'] = as_of
    catalog['edition_updates'] = dict(
        checked_at=as_of, documents=reports,
        note='표시된 지방세 법령·자치법규의 판본과 전국 역인용을 갱신했습니다.',
    )
    return catalog, reports

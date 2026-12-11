"""Regression exercise for central changes and nationwide reverse lookups."""
from collections import defaultdict
from copy import deepcopy
import json
import unittest

from scripts.build_edition_refresh_site import build, edge_from_row, edge_key
from scripts.edition_refresh_local_tax import _append_new_range_targets
from scripts.test_edition_refresh import (
    CENTRAL, LOCAL, digest, public_document,
)


def _central_change(fixture, *, deleted=False):
    entry, _, _ = public_document(fixture.base, CENTRAL, 'local_tax')
    old = fixture.fixture['central'][0]
    fresh = deepcopy(old)
    fresh.update(mst='1201', effective='20261026',
                 source_url='https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=1201&efYd=20261026')
    fresh['articles'][0].update(
        text='제1조 삭제' if deleted else '제1조(합성 검증) 변경된 테스트 본문.',
        deleted=deleted,
    )
    for article in fresh['articles']:
        article['effective'] = fresh['effective']
    return {
        'finding': {
            'provider': 'eflaw', 'key': entry['id'], 'domains': ['local_tax'],
            'serial': old['mst'], 'stable_id': old['law_id'], 'name': entry['name'],
            'url': entry['url'], 'effective': entry['effective'],
            'current': {'provider': 'eflaw', 'stable_id': old['law_id'],
                        'serial': fresh['mst'], 'effective': fresh['effective']},
        },
        'identity': {'provider': 'eflaw', 'stable_id': old['law_id'],
                     'new_serial': fresh['mst'], 'new_effective': fresh['effective']},
        'change_kind': 'edition', 'fresh_document': fresh,
        'validation': {
            'status': 'verified',
            'expected_identity': ['eflaw', old['law_id'], fresh['mst'], fresh['effective']],
            'fresh_document_sha256': digest(json.dumps(fresh, ensure_ascii=False, sort_keys=True).encode()),
        },
    }


class LocalTaxRefreshTests(unittest.TestCase):
    def setUp(self):
        from scripts.test_edition_refresh import EditionRefreshTests
        self.fixture = EditionRefreshTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def rebuild(self, rows):
        fixture = self.fixture
        sources = fixture.root/'central-update.json'
        sources.write_text(json.dumps({
            'base_data_version': 'fixed-public-version', 'as_of': '20261026',
            'rows': rows,
        }, ensure_ascii=False), encoding='utf-8')
        destination = fixture.root/'central-updated-site'
        build(fixture.base, sources, destination, validate_site=False)
        return destination

    def test_unchanged_regional_quote_rebinds_to_updated_central_edition(self):
        base = self.fixture.base
        previous = public_document(base, LOCAL, 'local_tax', 'region1')[2]['1']['rows'][0]
        destination = self.rebuild([_central_change(self.fixture)])
        source = public_document(destination, LOCAL, 'local_tax', 'region1')[2]['1']['rows'][0]
        target = public_document(destination, CENTRAL, 'local_tax')[2]['1']['rows'][0]
        self.assertEqual(source['target_url'], target['target_url'])
        self.assertIn('lsiSeq=1201', source['target_url'])
        self.assertEqual(source['target_effective'], '20261026')
        self.assertEqual(target['target_effective'], '20261026')
        self.assertEqual(source['evidence_id'], previous['evidence_id'])
        self.assertEqual(target['evidence_id'], previous['evidence_id'])
        self.assertEqual(target['raw'], previous['raw'])
        self.assertEqual(target['region'], 'region1')

    def test_updated_local_source_gets_national_reverse_on_updated_target(self):
        changes = [_central_change(self.fixture, deleted=True),
                   self.fixture.change(LOCAL, text=f'「{CENTRAL}」 제2조를 따른다.',
                                       domain='local_tax', region='region1')]
        destination = self.rebuild(changes)
        source = public_document(destination, LOCAL, 'local_tax', 'region1')[2]['1']['rows'][0]
        targets = public_document(destination, CENTRAL, 'local_tax')[2]
        self.assertFalse(any(r.get('national') for r in targets['1']['rows']))
        self.assertEqual(source['target_effective'], '20261026')
        self.assertEqual(source['neighbor_jo'], '2')
        self.assertEqual(targets['2']['rows'][0]['evidence_id'], source['evidence_id'])

    def test_inserted_central_branch_appears_in_reverse_range(self):
        current = {'central': ({'name': CENTRAL, 'id': 'central'},
                               {'2의2': {'jo': '2의2'}})}
        whole_range = f'「{CENTRAL}」 제1조부터 제3조까지'
        source = edge_from_row({
            'source_law': LOCAL, 'source_jo': '1', 'source_ref': '제1조',
            'source_id': 'city', 'target_law': CENTRAL, 'target_id': 'central',
            'target_ref': '제1조', 'source_start': 10,
            'source_end': 10 + len(whole_range), 'raw': whole_range,
        })
        national = defaultdict(list)
        _append_new_range_targets(
            [source], [{'name': LOCAL, 'id': 'city'}], current,
            {'central': {'2의2'}}, 'region1', national, edge_key,
        )
        rows = national['central', '2의2']
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['national'])
        self.assertEqual(rows[0]['region'], 'region1')
        self.assertEqual(rows[0]['raw'], whole_range)
        self.assertEqual(rows[0]['target_ref'], '제2조의2')

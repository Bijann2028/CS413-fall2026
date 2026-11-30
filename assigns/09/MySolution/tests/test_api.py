"""Spec-derived checks through Flask's HTTP test client; no direct record seeding."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from threading import Barrier
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

from MySolution.app import create_app
from MySolution.database import Database

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'schema.json').read_text(encoding='utf-8'))
BASE = '/api/v1'
UNKNOWN = '0' * 32


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    def assertSchema(self, response, name):
        self.assertEqual(response.mimetype, 'application/json')
        schema = dict(SCHEMA, **{'$ref': '#/$defs/' + name})
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(response.get_json())

    def create(self, kind='programs', name='Alpha', **extra):
        body = {'name': name}
        if kind == 'programs': body['source'] = '1 + 2'
        body.update(extra)
        response = self.client.post(f'{BASE}/{kind}', json=body)
        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertSchema(response, 'ProgramEnvelope' if kind == 'programs' else 'CollectionEnvelope')
        return response.get_json()['program' if kind == 'programs' else 'collection']

    def add_case(self, collection, name='Case', source='1 + 2', expected=None, etag=None):
        return self.client.post(f'{BASE}/collections/{collection["id"]}/cases',
                                json={'name': name, 'source': source,
                                      'expected': expected or {'kind': 'value', 'value': '3'}},
                                headers={'If-Match': etag or f'"{collection["revision"]}"'})

    def assertError(self, response, status, code):
        self.assertEqual(response.status_code, status, response.get_json())
        self.assertSchema(response, 'ErrorEnvelope')
        self.assertEqual(response.get_json()['error']['code'], code)

    def test_schema_is_valid(self):
        Draft202012Validator.check_schema(SCHEMA)

    def test_health_json_and_head(self):
        response = self.client.get(BASE + '/health')
        self.assertSchema(response, 'Health')
        self.assertEqual(response.get_json(), {'status': 'ok', 'version': '1.0'})
        head = self.client.head(BASE + '/health')
        self.assertEqual(head.status_code, 200)
        self.assertEqual(head.data, b'')

    def test_bad_json_and_nonobjects(self):
        for data in ['{', '', 'null', '[]', 'true', '"text"', '{"name":"a","name":"b"}',
                     '{"name":NaN}', '{"name":Infinity}', b'\xff']:
            with self.subTest(data=data):
                self.assertError(self.client.post(BASE + '/programs', data=data,
                                 content_type='application/json'), 400, 'invalid_request')

    def test_content_type_body_limit_and_bodyless_methods(self):
        self.assertError(self.client.post(BASE + '/programs', data='{}'), 415, 'invalid_request')
        self.assertError(self.client.post(BASE + '/programs', data='{}', content_type='text/plain'),
                         415, 'invalid_request')
        self.assertError(self.client.post(BASE + '/programs', data=' ' * 262145,
                                         content_type='application/json'), 413, 'invalid_request')
        self.assertError(self.client.get(BASE + '/health', data='{}'), 400, 'invalid_request')
        response = self.client.post(BASE + '/programs', data='{"name":"x","source":"1"}',
                                    content_type='application/json; charset=utf-8')
        self.assertEqual(response.status_code, 201)

    def test_missing_routes_methods_and_allow(self):
        self.assertError(self.client.get(BASE + '/unknown'), 404, 'record_not_found')
        response = self.client.patch(BASE + '/programs')
        self.assertError(response, 405, 'invalid_request')
        self.assertIn('POST', response.headers['Allow'])
        self.assertEqual(self.client.options(BASE + '/programs').status_code, 200)

    def test_program_crud_complete_records(self):
        program = self.create(name='  Alpha  ', description='original')
        self.assertEqual(program['name'], 'Alpha')
        url = BASE + '/programs/' + program['id']
        first = self.client.get(url)
        self.assertEqual(first.headers['ETag'], '"1"')
        response = self.client.put(url, json={'name': 'Renamed', 'source': '4'}, headers={'If-Match': '"1"'})
        self.assertSchema(response, 'ProgramEnvelope')
        saved = response.get_json()['program']
        self.assertEqual((saved['revision'], saved['source'], saved['description']), (2, '4', ''))
        self.assertEqual(saved['created_at'], program['created_at'])
        self.assertGreaterEqual(saved['updated_at'], program['updated_at'])
        self.assertEqual(response.headers['ETag'], '"2"')
        response = self.client.delete(url, headers={'If-Match': '"2"'})
        self.assertEqual((response.status_code, response.data), (204, b''))
        self.assertError(self.client.get(url), 404, 'record_not_found')

    def test_collection_crud_metadata_preserves_cases(self):
        collection = self.create('collections')
        response = self.add_case(collection)
        self.assertEqual(response.status_code, 201)
        before = response.get_json()['collection']
        url = BASE + '/collections/' + collection['id']
        response = self.client.put(url, json={'name': 'Renamed', 'description': 'D'}, headers={'If-Match': '"2"'})
        self.assertSchema(response, 'CollectionEnvelope')
        after = response.get_json()['collection']
        self.assertEqual((after['revision'], after['cases']), (3, before['cases']))
        self.assertEqual(response.headers['ETag'], '"3"')
        self.assertEqual(self.client.get(url).get_json()['collection'], after)
        self.assertEqual(self.client.delete(url, headers={'If-Match': '"3"'}).status_code, 204)
        self.assertError(self.client.get(url), 404, 'record_not_found')

    def test_case_order_update_identity_and_delete(self):
        collection = self.create('collections')
        collection = self.add_case(collection, 'First').get_json()['collection']
        collection = self.add_case(collection, 'Second', 'bad', {'kind': 'error', 'category': 'syntax'}).get_json()['collection']
        first, second = collection['cases']
        url = f'{BASE}/collections/{collection["id"]}/cases/{first["id"]}'
        response = self.client.put(url, json={'name': 'Changed', 'source': 'true + 1',
                                   'expected': {'kind': 'error', 'category': 'type'}}, headers={'If-Match': '"3"'})
        self.assertSchema(response, 'CollectionEnvelope')
        changed = response.get_json()['collection']
        self.assertEqual(changed['revision'], 4)
        self.assertEqual([case['id'] for case in changed['cases']], [first['id'], second['id']])
        response = self.client.delete(url, headers={'If-Match': '"4"'})
        self.assertSchema(response, 'CollectionEnvelope')
        self.assertEqual(response.headers['ETag'], '"5"')
        self.assertEqual(response.get_json()['collection']['cases'], [second])

    def test_required_wrongly_typed_blank_unknown_and_server_owned_fields(self):
        valid = {'name': 'A', 'source': '1'}
        bodies = [{}, {'name': 'A'}, {'source': '1'}]
        for field in ('name', 'source', 'description'):
            for value in (None, True, 12, [], {}):
                bodies.append(dict(valid, **{field: value}))
        for field in ('name', 'source'):
            for value in ('', ' \n\t'):
                bodies.append(dict(valid, **{field: value}))
        for field in ('id', 'created_at', 'updated_at', 'revision', 'extra'):
            bodies.append(dict(valid, **{field: 'unexpected'}))
        for body in bodies:
            with self.subTest(body=body):
                self.assertError(self.client.post(BASE + '/programs', json=body), 400, 'invalid_request')
        self.assertEqual(self.client.get(BASE + '/programs').get_json()['items'], [])

    def test_string_size_boundaries_and_unicode(self):
        self.create(name=' ' + 'a' * 120 + ' ', source='é' * 32768, description='d' * 2000)
        for extra in ({'name': 'a' * 121}, {'source': 'é' * 32769}, {'description': 'd' * 2001},
                      {'source': '\ud800'}, {'name': '\ud800'}):
            body = dict(name='Other', source='1', **{})
            body.update(extra)
            self.assertError(self.client.post(BASE + '/programs', json=body), 400, 'invalid_request')

    def test_collection_and_case_field_validation_is_atomic(self):
        for body in ({}, {'name':' '}, {'name':None}, {'name':'A','source':'1'},
                     {'name':'A','description':False}, {'name':'x'*121}):
            self.assertError(self.client.post(BASE + '/collections', json=body), 400, 'invalid_request')
        collection = self.create('collections')
        valid = {'name':'Case','source':'1','expected':{'kind':'value','value':'1'}}
        bodies = [{k:v for k,v in valid.items() if k != key} for key in valid]
        for key, value in [('name',' '),('source',' '),('source',False),('description',5),
                           ('description','d'*2001),('source','x'*65537),('id',UNKNOWN),('extra',1)]:
            bodies.append(dict(valid, **{key:value}))
        for body in bodies:
            response = self.client.post(f'{BASE}/collections/{collection["id"]}/cases', json=body,
                                        headers={'If-Match':'"1"'})
            self.assertError(response, 400, 'invalid_request')
        self.assertEqual(self.client.get(f'{BASE}/collections/{collection["id"]}').get_json()['collection'], collection)

    def test_unchanged_put_increments_revision_exactly_once(self):
        record = self.create()
        url = f'{BASE}/programs/{record["id"]}'
        body = {key:record[key] for key in ('name','source','description')}
        response = self.client.put(url, json=body, headers={'If-Match':'"1"'})
        self.assertEqual(response.headers['ETag'], '"2"')
        self.assertEqual(response.get_json()['program']['revision'], 2)

    def test_timestamp_ties_use_id_as_stable_secondary_order(self):
        with patch('MySolution.database.now', return_value='2026-11-30T12:00:00.000000Z'):
            records = [self.create(name=name) for name in ('Z','A','M')]
        page = self.client.get(BASE + '/programs').get_json()
        self.assertEqual(page['items'], sorted(records, key=lambda item:item['id']))

    def test_expected_variants_and_nested_unknowns(self):
        collection = self.create('collections')
        valid = [{'kind': 'value', 'value': ''}, {'kind': 'error', 'category': 'syntax'},
                 {'kind': 'error', 'category': 'type'}]
        for index, expected in enumerate(valid):
            response = self.add_case(collection, str(index), expected=expected)
            collection = response.get_json()['collection']
        invalid_expected = [None, [], 'value', {}, {'kind': 'value'}, {'kind': 'value', 'value': 3},
                            {'kind': 'value', 'value': '3', 'category': 'type'},
                            {'kind': 'error', 'category': 'runtime'}, {'kind': 'error', 'category': []},
                            {'kind': 'error', 'category': 'syntax', 'extra': True},
                            {'kind': 'value', 'value': 'v' * 65537}]
        for expected in invalid_expected:
            body = {'name': 'Invalid', 'source': '1', 'expected': expected}
            response = self.client.post(f'{BASE}/collections/{collection["id"]}/cases', json=body,
                                        headers={'If-Match': f'"{collection["revision"]}"'})
            self.assertError(response, 400, 'invalid_request')

    def test_uniqueness_scopes_trimming_and_case_sensitivity(self):
        program = self.create(name='Same')
        self.assertError(self.client.post(BASE + '/programs', json={'name': ' Same ', 'source': '2'}),
                         409, 'duplicate_name')
        self.create(name='same')
        a = self.create('collections', 'Same')
        b = self.create('collections', 'Other')
        self.assertError(self.client.post(BASE + '/collections', json={'name': ' Same '}), 409, 'duplicate_name')
        a = self.add_case(a, ' Same ').get_json()['collection']
        self.assertEqual(a['cases'][0]['name'], 'Same')
        self.assertError(self.add_case(a, 'Same'), 409, 'duplicate_name')
        self.assertEqual(self.add_case(b, 'Same').status_code, 201)

    def test_duplicate_rename_and_invalid_update_leave_everything_unchanged(self):
        a = self.create(name='A')
        self.create(name='B')
        url = BASE + '/programs/' + a['id']
        for body, code in [({'name': 'B', 'source': 'changed'}, 'duplicate_name'),
                           ({'name': 'A', 'source': ''}, 'invalid_request')]:
            self.assertError(self.client.put(url, json=body, headers={'If-Match': '"1"'}),
                             409 if code == 'duplicate_name' else 400, code)
            self.assertEqual(self.client.get(url).get_json()['program'], a)

    def test_missing_precondition_and_malformed_etags(self):
        program = self.create()
        url = BASE + '/programs/' + program['id']
        body = {'name': 'A', 'source': '2'}
        for method in ('put', 'delete'):
            kwargs = {'json': body} if method == 'put' else {}
            self.assertError(getattr(self.client, method)(url, **kwargs), 428, 'precondition_required')
            for tag in ('1', 'W/"1"', '*', '"1", "2"', '"0"', '"01"', ''):
                self.assertError(getattr(self.client, method)(url, headers={'If-Match': tag}, **kwargs),
                                 400, 'invalid_request')

    def test_stale_updates_and_deletes_include_current_revision(self):
        for kind in ('programs', 'collections'):
            record = self.create(kind)
            body = {'name': 'A'}
            if kind == 'programs': body['source'] = '2'
            url = f'{BASE}/{kind}/{record["id"]}'
            saved = self.client.put(url, json=body, headers={'If-Match': '"1"'}).get_json()
            for method in ('put', 'delete'):
                response = getattr(self.client, method)(url, headers={'If-Match': '"1"'},
                                                       **({'json': body} if method == 'put' else {}))
                self.assertError(response, 409, 'revision_conflict')
                self.assertEqual(response.get_json()['error']['current_revision'], 2)
                self.assertEqual(self.client.get(url).get_json(), saved)

    def test_missing_record_and_case_precede_missing_or_stale_preconditions(self):
        for kind in ('programs', 'collections'):
            for match in (None, '"99"'):
                headers = {} if match is None else {'If-Match': match}
                url = f'{BASE}/{kind}/{UNKNOWN}'
                self.assertError(self.client.delete(url, headers=headers), 404, 'record_not_found')
                body = {'name': 'x', **({'source': '1'} if kind == 'programs' else {})}
                self.assertError(self.client.put(url, json=body, headers=headers), 404, 'record_not_found')
        collection = self.create('collections')
        for match in (None, '"99"'):
            headers = {} if match is None else {'If-Match': match}
            url = f'{BASE}/collections/{collection["id"]}/cases/{UNKNOWN}'
            self.assertError(self.client.delete(url, headers=headers), 404, 'record_not_found')
            self.assertError(self.client.put(url, json={'name':'x','source':'1','expected':{'kind':'value','value':'1'}},
                                            headers=headers), 404, 'record_not_found')

    def test_id_validation(self):
        for invalid_id in ('abc', 'x' * 32, 'A' * 32):
            self.assertError(self.client.get(BASE + '/programs/' + invalid_id), 400, 'invalid_request')
        self.assertError(self.client.get(BASE + '/programs/' + UNKNOWN), 404, 'record_not_found')

    def test_case_preconditions_and_failed_case_mutations(self):
        collection = self.create('collections')
        collection = self.add_case(collection, 'First').get_json()['collection']
        collection = self.add_case(collection, 'Second').get_json()['collection']
        parent = f'{BASE}/collections/{collection["id"]}'
        url = parent + '/cases/' + collection['cases'][0]['id']
        body = {'name': 'Second', 'source': '4', 'expected': {'kind': 'value', 'value': '4'}}
        self.assertError(self.client.put(url, json=body, headers={'If-Match': '"3"'}), 409, 'duplicate_name')
        self.assertError(self.client.delete(url, headers={'If-Match': '"2"'}), 409, 'revision_conflict')
        self.assertError(self.client.post(parent + '/cases', json=body), 428, 'precondition_required')
        self.assertEqual(self.client.get(parent).get_json()['collection'], collection)

    def test_empty_list_default_page_and_deterministic_order(self):
        self.assertEqual(self.client.get(BASE + '/programs').get_json(), {'items': [], 'next_cursor': None})
        records = [self.create(name=f'P{i}') for i in range(52)]
        records.sort(key=lambda item: (item['created_at'], item['id']))
        response = self.client.get(BASE + '/programs')
        self.assertSchema(response, 'ProgramPage')
        page = response.get_json()
        self.assertEqual(page['items'], records[:50])
        self.assertEqual(self.client.get(BASE + '/programs?cursor=' + page['next_cursor']).get_json()['items'], records[50:])

    def test_page_and_query_boundaries(self):
        self.assertEqual(self.client.get(BASE + '/programs?limit=100').status_code, 200)
        for suffix in ('?limit=0', '?limit=101', '?limit=-1', '?limit=1.0', '?limit=', '?limit=abc',
                       '?limit=1&limit=2', '?extra=1', '?cursor=', '?cursor=bad', '?cursor=' + UNKNOWN):
            self.assertError(self.client.get(BASE + '/programs' + suffix), 400, 'invalid_request')
        self.assertError(self.client.get(BASE + '/health?limit=1'), 400, 'invalid_request')
        self.assertError(self.client.post(BASE + '/collections?limit=1', json={'name':'A'}), 400, 'invalid_request')

    def test_program_snapshot_survives_updates_deletes_additions_and_replay(self):
        records = [self.create(name=n) for n in ('A', 'B', 'C')]
        records.sort(key=lambda item: (item['created_at'], item['id']))
        first = self.client.get(BASE + '/programs?limit=1').get_json()
        token = first['next_cursor']
        self.client.put(BASE + '/programs/' + records[1]['id'], json={'name':'Changed','source':'9'}, headers={'If-Match':'"1"'})
        self.client.delete(BASE + '/programs/' + records[2]['id'], headers={'If-Match':'"1"'})
        self.create(name='Later')
        second = self.client.get(BASE + '/programs?cursor=' + token).get_json()
        self.assertEqual(second['items'], [records[1]])
        self.assertEqual(self.client.get(BASE + '/programs?cursor=' + token).get_json(), second)
        third = self.client.get(BASE + '/programs?cursor=' + second['next_cursor']).get_json()
        self.assertEqual(third, {'items':[records[2]],'next_cursor':None})
        self.assertError(self.client.get(BASE + '/programs?limit=2&cursor=' + token), 400, 'invalid_request')
        self.assertError(self.client.get(BASE + '/collections?cursor=' + token), 400, 'invalid_request')

    def test_collection_snapshot_deep_copies_cases(self):
        a = self.create('collections', 'A')
        b = self.create('collections', 'B')
        a, b = sorted([a,b], key=lambda item: (item['created_at'], item['id']))
        b = self.add_case(b).get_json()['collection']
        page = self.client.get(BASE + '/collections?limit=1').get_json()
        self.add_case(b, 'Later')
        response = self.client.get(BASE + '/collections?cursor=' + page['next_cursor'])
        self.assertSchema(response, 'CollectionPage')
        self.assertEqual(response.get_json()['items'], [b])

    def test_restart_clears_records_and_cursors(self):
        self.create(name='A'); self.create(name='B')
        token = self.client.get(BASE + '/programs?limit=1').get_json()['next_cursor']
        fresh = create_app().test_client()
        self.assertEqual(fresh.get(BASE + '/programs').get_json()['items'], [])
        self.assertError(fresh.get(BASE + '/programs?cursor=' + token), 400, 'invalid_request')

    def test_same_revision_concurrent_updates_have_one_winner(self):
        for kind in ('programs', 'collections'):
            record = self.create(kind)
            barrier = Barrier(2)
            def update(name):
                with self.app.test_client() as client:
                    body = {'name':name, **({'source':'2'} if kind == 'programs' else {})}
                    barrier.wait(timeout=5)
                    response = client.put(f'{BASE}/{kind}/{record["id"]}', json=body, headers={'If-Match':'"1"'})
                    return response.status_code, response.get_json()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(update, ('Winner A', 'Winner B')))
            self.assertEqual(sorted(status for status, _ in results), [200,409])
            final = self.client.get(f'{BASE}/{kind}/{record["id"]}').get_json()
            winner = next(body for status,body in results if status == 200)
            self.assertEqual(final, winner)
            self.assertEqual(next(iter(final.values()))['revision'], 2)

    def test_concurrent_case_appends_have_one_winner(self):
        collection = self.create('collections')
        barrier = Barrier(2)
        def append(name):
            with self.app.test_client() as client:
                barrier.wait(timeout=5)
                return client.post(f'{BASE}/collections/{collection["id"]}/cases',
                    json={'name':name,'source':'1','expected':{'kind':'value','value':'1'}},
                    headers={'If-Match':'"1"'}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(append, ('A','B'))), [201,409])
        saved = self.client.get(f'{BASE}/collections/{collection["id"]}').get_json()['collection']
        self.assertEqual((saved['revision'],len(saved['cases'])), (2,1))

    def test_capacity_limits_and_recovery_after_delete(self):
        self.app = create_app(Database(max_records=3, max_cases=1))
        self.client = self.app.test_client()
        p = self.create()
        collection = self.create('collections')
        collection = self.add_case(collection).get_json()['collection']
        self.assertError(self.add_case(collection, 'Excess'), 409, 'capacity_limit')
        self.assertError(self.client.post(BASE + '/programs', json={'name':'Too many','source':'1'}), 409, 'capacity_limit')
        self.assertEqual(self.client.get(f'{BASE}/collections/{collection["id"]}').get_json()['collection'], collection)
        self.client.delete(f'{BASE}/programs/{p["id"]}', headers={'If-Match':'"1"'})
        self.create(name='Capacity reused')

    def test_collection_delete_cascades_program_delete_preserves_snapshots(self):
        p = self.create()
        collection = self.create('collections')
        collection = self.add_case(collection, source=p['source']).get_json()['collection']
        self.client.delete(f'{BASE}/programs/{p["id"]}', headers={'If-Match':'"1"'})
        url = f'{BASE}/collections/{collection["id"]}'
        self.assertEqual(self.client.get(url).get_json()['collection'], collection)
        self.client.delete(url, headers={'If-Match':'"2"'})
        case_url = url + '/cases/' + collection['cases'][0]['id']
        self.assertError(self.client.delete(case_url), 404, 'record_not_found')
        self.assertEqual(self.client.get(BASE + '/collections').get_json()['items'], [])

    def test_source_is_opaque_and_never_executed(self):
        source = '__import__("os").system("not a lambda program")'
        p = self.create(source=source)
        self.assertEqual(p['source'], source)

    def test_internal_failure_has_json_envelope_without_details(self):
        with patch.object(self.app.extensions['database'], 'list', side_effect=RuntimeError('private detail')):
            with self.assertLogs(self.app.logger, level='ERROR'):
                response = self.client.get(BASE + '/programs')
        self.assertError(response, 500, 'internal_error')
        self.assertNotIn('private detail', response.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()

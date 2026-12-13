from pathlib import Path
import json
import tempfile
import unittest
import yaml
from jsonschema import Draft202012Validator
from MySolution.app import create_app


class ContractTests(unittest.TestCase):
    def test_openapi_routes_match_implementation(self):
        here=Path(__file__).parents[1]
        spec=yaml.safe_load((here/'openapi.yaml').read_text(encoding='utf-8'))
        self.assertEqual(spec['openapi'],'3.1.0')
        with tempfile.TemporaryDirectory() as folder:
            app=create_app({'DATABASE':str(Path(folder)/'test.sqlite'),'TESTING':True})
            actual={}
            for rule in app.url_map.iter_rules():
                if rule.rule.startswith('/api/') or rule.rule=='/rpc':
                    path=rule.rule.replace('<record_id>','{id}').replace('<collection_id>','{id}').replace('<case_id>','{case_id}')
                    actual[path]={method.lower() for method in rule.methods-{'HEAD','OPTIONS'}}
            expected={path:set(value)-{'parameters','description','summary'} for path,value in spec['paths'].items()}
            self.assertEqual(actual,expected)
        schema=json.loads((here/'schema.json').read_text())
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema|{'$ref':'#/$defs/Health'}).validate({'status':'ok','version':'1.0'})

    def test_browser_bootstrap_requires_all_fallback_signals(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app({'DATABASE':str(Path(folder)/'test.sqlite'),'TESTING':True})
            client=app.test_client()
            headers={'Referer':'http://127.0.0.1:8010/','Sec-Fetch-Site':'same-origin','X-CSRF-Bootstrap':'1'}
            self.assertEqual(client.get('/api/v1/auth/csrf',headers=headers).status_code,200)
            for missing in headers:
                self.assertEqual(client.get('/api/v1/auth/csrf',headers={k:v for k,v in headers.items() if k!=missing}).status_code,403)
            self.assertEqual(client.get('/api/v1/auth/csrf',headers=headers|{'Origin':'https://evil.example'}).status_code,403)

    def test_invalid_json_rpc_retains_parse_error(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app({'DATABASE':str(Path(folder)/'test.sqlite'),'TESTING':True})
            client=app.test_client()
            for body in ['{','{"id":1e999}','{"id":1,"id":2}']:
                response=client.post('/rpc',data=body,content_type='application/json')
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json['error']['code'],-32700)


if __name__=='__main__': unittest.main()

from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from MySolution.app import create_app
from MySolution.auth import HASHER, digest

ORIGIN = 'http://127.0.0.1:8010'


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / 'library.sqlite')
        self.clock = [1000.0]
        self.app = create_app({'DATABASE':self.path, 'ORIGIN':ORIGIN, 'TESTING':True,
                               'CLOCK':lambda:self.clock[0]})
        self.client = self.app.test_client()
        self.secret = secrets.token_urlsafe(24)
        self.tokens = {}
        self.bootstrap(self.client)
        self.register(self.client, 'Alice', self.secret)
        self.login(self.client, 'Alice', self.secret)

    def bootstrap(self, client):
        result = client.get('/api/v1/auth/csrf', headers={'Origin':ORIGIN})
        self.assertEqual(result.status_code,200)
        self.tokens[id(client)] = result.json['csrf_token']
        return result

    def call(self, path, method='GET', body=None, client=None, **headers):
        client = client or self.client
        headers = {'Origin':ORIGIN, 'X-CSRF-Token':self.tokens.get(id(client),''), **headers}
        return client.open('/api/v1'+path, method=method, json=body, headers=headers)

    def register(self, client, name, secret):
        return self.call('/auth/register','POST',{'username':name,'password':secret},client)

    def login(self, client, name, secret):
        result = self.call('/auth/login','POST',{'username':name,'password':secret},client)
        if result.status_code == 200:
            self.tokens[id(client)] = result.json['csrf_token']
        return result

    def other(self):
        client = self.app.test_client()
        self.bootstrap(client)
        self.assertEqual(self.register(client,'Bob',self.secret).status_code,202)
        self.assertEqual(self.login(client,'Bob',self.secret).status_code,200)
        return client

    def program(self, name='Arithmetic'):
        result = self.call('/programs','POST',{'name':name,'source':'1 + 2'})
        self.assertEqual(result.status_code,201,result.json)
        return result.json['program']

    def collection(self):
        result = self.call('/collections','POST',{'name':'Examples'})
        self.assertEqual(result.status_code,201)
        return result.json['collection']

    def test_username_policy_and_duplicate_generic(self):
        first = self.register(self.client,'  Carol  ',self.secret)
        duplicate = self.register(self.client,'CAROL',self.secret)
        self.assertEqual((first.status_code,first.json),(duplicate.status_code,duplicate.json))
        for name in ['ab','_start','\u00e9cole','a'*33,'with space']:
            self.assertEqual(self.register(self.client,name,self.secret).status_code,400)

    def test_password_boundaries_and_blocklist(self):
        for value in ['a'*14,'a'*257,'passwordpassword','123456789012345']:
            self.assertEqual(self.register(self.client,'Carol',value).status_code,400)
        for index, value in enumerate(['a'*15,'a'*64,'a'*256,'a phrase with spaces \u2603']):
            self.assertEqual(self.register(self.client,'User'+str(index),value).status_code,202)

    def test_unicode_normalization(self):
        decomposed = 'cafe\u0301 with a long secret'
        self.assertEqual(self.register(self.client,'Carol',decomposed).status_code,202)
        self.bootstrap(self.client)
        self.assertEqual(self.login(self.client,'carol','caf\u00e9 with a long secret').status_code,200)

    def test_wrong_unknown_equivalent(self):
        wrong = self.login(self.client,'Alice','incorrect long password')
        unknown = self.login(self.client,'Nobody','incorrect long password')
        self.assertEqual((wrong.status_code,wrong.json),(unknown.status_code,unknown.json))

    def test_malformed_verifier_fails_closed(self):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("UPDATE accounts SET verifier='malformed'")
            conn.commit()
        self.assertEqual(self.login(self.client,'Alice',self.secret).status_code,401)

    def test_rehash_after_login(self):
        from argon2 import PasswordHasher
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute('UPDATE accounts SET verifier=?',(PasswordHasher(time_cost=1,memory_cost=8192).hash(self.secret),))
            conn.commit()
        self.assertEqual(self.login(self.client,'Alice',self.secret).status_code,200)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertFalse(HASHER.check_needs_rehash(conn.execute('SELECT verifier FROM accounts').fetchone()[0]))

    def test_session_rotation_and_old_csrf(self):
        raw = self.client.get_cookie('studio_local').value
        old_token = self.tokens[id(self.client)]
        self.assertEqual(self.login(self.client,'Alice',self.secret).status_code,200)
        self.assertNotEqual(raw,self.client.get_cookie('studio_local').value)
        self.assertNotIn(digest(raw),self.app.extensions['auth'].sessions)
        self.assertEqual(self.call('/programs','POST',{'name':'x','source':'1'},**{'X-CSRF-Token':old_token}).status_code,403)

    def test_https_cookie_flags_and_origin_configuration(self):
        app = create_app({'DATABASE':self.path, 'ORIGIN':'https://studio.example', 'TESTING':True})
        response = app.test_client().get('/api/v1/auth/csrf',headers={'Origin':'https://studio.example'})
        cookie = response.headers['Set-Cookie']
        for part in ['__Host-studio-csrf=', 'Secure', 'HttpOnly', 'Path=/', 'SameSite=Lax']:
            self.assertIn(part,cookie)
        self.assertNotIn('Domain=',cookie)
        with self.assertRaises(ValueError):
            create_app({'DATABASE':self.path,'ORIGIN':'http://public.example'})

    def test_idle_expiry(self):
        self.clock[0] += 1801
        self.assertEqual(self.call('/auth/me').status_code,401)

    def test_absolute_expiry_even_with_activity(self):
        for _ in range(43):
            self.clock[0] += 1000
            self.assertEqual(self.call('/auth/me').status_code,200)
        self.clock[0] += 201
        self.assertEqual(self.call('/auth/me').status_code,401)

    def test_logout_revokes_cookie_replay(self):
        raw = self.client.get_cookie('studio_local').value
        self.assertEqual(self.call('/auth/logout','POST').status_code,204)
        self.client.set_cookie('studio_local',raw)
        self.assertEqual(self.call('/auth/me').status_code,401)

    def test_password_change_revokes_other_sessions(self):
        second = self.app.test_client(); self.bootstrap(second); self.login(second,'Alice',self.secret)
        old = self.client.get_cookie('studio_local').value
        result = self.call('/auth/password','PUT',{'current_password':self.secret,'new_password':'A newly selected long passphrase'})
        self.assertEqual(result.status_code,200)
        self.tokens[id(self.client)] = result.json['csrf_token']
        self.assertNotEqual(old,self.client.get_cookie('studio_local').value)
        self.assertEqual(self.call('/auth/me',client=second).status_code,401)
        self.assertEqual(self.call('/auth/me').status_code,200)

    def test_all_routes_require_session(self):
        p=self.program(); c=self.collection(); stranger=self.app.test_client()
        routes = [('/auth/me','GET'),('/auth/logout','POST'),('/auth/password','PUT'),
                  ('/programs','GET'),('/programs','POST'),('/collections','GET'),('/collections','POST')]
        for kind, record in [('programs',p),('collections',c)]:
            routes += [(f'/{kind}/{record["id"]}',m) for m in ['GET','PUT','DELETE']]
        routes += [(f'/collections/{c["id"]}/cases','POST')]
        routes += [(f'/collections/{c["id"]}/cases/{"a"*32}',m) for m in ['PUT','DELETE']]
        for path,method in routes:
            with self.subTest(path=path,method=method):
                self.assertEqual(self.call(path,method,client=stranger).status_code,401)

    def test_malformed_sessions(self):
        for value in ['bad','x'*129,'a'*43]:
            self.client.set_cookie('studio_local',value)
            self.assertEqual(self.call('/auth/me').status_code,401)

    def test_csrf_and_origin_all_mutations(self):
        p=self.program(); c=self.collection()
        routes=[('/auth/register','POST'),('/auth/login','POST'),('/auth/logout','POST'),('/auth/password','PUT'),
                ('/programs','POST'),('/collections','POST'),(f'/collections/{c["id"]}/cases','POST')]
        routes += [(f'/programs/{p["id"]}',m) for m in ['PUT','DELETE']]
        routes += [(f'/collections/{c["id"]}',m) for m in ['PUT','DELETE']]
        routes += [(f'/collections/{c["id"]}/cases/{"a"*32}',m) for m in ['PUT','DELETE']]
        for path,method in routes:
            for headers in [{'X-CSRF-Token':''},{'Origin':'https://evil.example'}]:
                with self.subTest(path=path,headers=headers):
                    self.assertEqual(self.call(path,method,**headers).status_code,403)

    def test_anonymous_csrf_required(self):
        client=self.app.test_client()
        self.assertEqual(self.register(client,'Carol',self.secret).status_code,403)
        self.bootstrap(client)
        self.assertEqual(self.register(client,'Carol',self.secret).status_code,202)

    def test_csrf_context_expires(self):
        client=self.app.test_client(); self.bootstrap(client); self.clock[0]+=601
        self.assertEqual(self.register(client,'Carol',self.secret).status_code,403)

    def test_cross_account_all_operations(self):
        p=self.program(); c=self.collection(); bob=self.other()
        self.assertEqual(self.call('/programs',client=bob).json['items'],[])
        self.assertEqual(self.call('/collections',client=bob).json['items'],[])
        for kind,record in [('programs',p),('collections',c)]:
            for method in ['GET','PUT','DELETE']:
                response=self.call(f'/{kind}/{record["id"]}',method,client=bob)
                missing=self.call(f'/{kind}/{"0"*32}',method,client=bob)
                self.assertEqual((response.status_code,response.json),(missing.status_code,missing.json))
        for suffix,method in [('/cases','POST'),('/cases/'+'a'*32,'PUT'),('/cases/'+'a'*32,'DELETE')]:
            self.assertEqual(self.call(f'/collections/{c["id"]}'+suffix,method,{} if method!='DELETE' else None,client=bob).status_code,404)

    def test_owner_injection_rejected_and_unique_per_user(self):
        self.program(); bob=self.other()
        self.assertEqual(self.call('/programs','POST',{'name':'Arithmetic','source':'2'},client=bob).status_code,201)
        self.assertEqual(self.call('/programs','POST',{'name':'x','source':'1','owner_id':'forged'}).status_code,400)
        self.assertEqual(self.call('/programs?owner_id=forged').status_code,400)

    def test_pagination_snapshot_replay_and_isolation(self):
        first=self.program('first'); self.program('second'); self.program('third')
        page=self.call('/programs?limit=1').json; cursor=page['next_cursor']
        self.call('/programs/'+first['id'],'DELETE',**{'If-Match':'"1"'})
        self.program('fourth')
        continuation=self.call('/programs?cursor='+cursor)
        self.assertEqual(continuation.json,self.call('/programs?cursor='+cursor).json)
        self.assertEqual(continuation.json['items'][0]['name'],'second')
        self.assertEqual(self.call('/programs?cursor='+cursor,client=self.other()).status_code,400)
        self.assertEqual(self.call('/collections?cursor='+cursor).status_code,400)
        self.assertEqual(self.call('/programs?cursor='+cursor+'&limit=2').status_code,400)

    def test_revisions_preconditions_and_atomic_case_order(self):
        c=self.collection(); path='/collections/'+c['id']; case={'name':'value','source':'1+2','expected':{'kind':'value','value':'3'}}
        self.assertEqual(self.call(path+'/cases','POST',case).status_code,428)
        added=self.call(path+'/cases','POST',case,**{'If-Match':'"1"'})
        self.assertEqual(added.status_code,201); self.assertEqual(added.headers['ETag'],'"2"')
        old=self.call(path+'/cases','POST',dict(case,name='other'),**{'If-Match':'"1"'})
        self.assertEqual(old.status_code,409)
        self.assertEqual(self.call(path).json,added.json)
        test=added.json['collection']['cases'][0]
        duplicate=self.call(path+'/cases','POST',case,**{'If-Match':'"2"'})
        self.assertEqual(duplicate.status_code,409)
        self.assertEqual(self.call(path).json,added.json)
        update=self.call(path+'/cases/'+test['id'],'PUT',dict(case,source='4'),**{'If-Match':'"2"'})
        self.assertEqual(update.json['collection']['cases'][0]['id'],test['id'])
        self.assertEqual(self.call(path+'/cases/'+test['id'],'DELETE',**{'If-Match':'"3"'}).json['collection']['cases'],[])

    def test_validation_media_and_read_only(self):
        for body in [{'name':'','source':'1'},{'name':'x','source':''},{'name':'x','source':'a'*65537}]:
            self.assertEqual(self.call('/programs','POST',body).status_code,400)
        response=self.client.post('/api/v1/programs',data='{}',headers={'Origin':ORIGIN,'X-CSRF-Token':self.tokens[id(self.client)]})
        self.assertEqual(response.status_code,415)
        self.program()
        before=Path(self.path).read_bytes()
        self.call('/programs'); self.call('/programs'); self.call('/auth/me')
        self.assertEqual(before,Path(self.path).read_bytes())

    def test_account_and_network_throttling_recovers(self):
        for _ in range(10): self.login(self.client,'Alice','a wrong but long password')
        self.assertEqual(self.login(self.client,'Alice',self.secret).status_code,429)
        self.clock[0]+=61
        self.assertEqual(self.login(self.client,'Alice',self.secret).status_code,200)
        for index in range(41): result=self.login(self.client,'Unknown'+str(index),self.secret)
        self.assertEqual(result.status_code,429)

    def test_restart_persists_data_and_expires_sessions(self):
        p=self.program(); raw=self.client.get_cookie('studio_local').value
        restarted=create_app({'DATABASE':self.path,'TESTING':True,'ORIGIN':ORIGIN})
        client=restarted.test_client(); client.set_cookie('studio_local',raw)
        self.assertEqual(client.get('/api/v1/auth/me').status_code,401)
        bootstrap=client.get('/api/v1/auth/csrf',headers={'Origin':ORIGIN})
        login=client.post('/api/v1/auth/login',json={'username':'Alice','password':self.secret},headers={'Origin':ORIGIN,'X-CSRF-Token':bootstrap.json['csrf_token']})
        self.assertEqual(login.status_code,200)
        self.assertEqual(client.get('/api/v1/programs/'+p['id']).json['program'],p)

    def test_fault_before_commit_rolls_back(self):
        p=self.program()
        def fault(stage):
            if stage=='before_commit': raise sqlite3.OperationalError('test fault')
        self.app.extensions['store'].fault=fault
        with self.assertLogs(self.app.logger,level='ERROR') as logs:
            response=self.call('/programs/'+p['id'],'PUT',{'name':'changed','source':'4'},**{'If-Match':'"1"'})
        self.assertEqual(response.status_code,500)
        self.assertNotIn('test fault',' '.join(logs.output))
        self.app.extensions['store'].fault=None
        self.assertEqual(self.call('/programs/'+p['id']).json['program'],p)

    def test_killed_transaction_before_and_after_commit(self):
        p=self.program()
        for stage in ['before_commit','after_commit']:
            result=subprocess.run([sys.executable,'-B','-m','MySolution.tests.crash_worker',self.path,p['id'],stage],capture_output=True)
            self.assertEqual(result.returncode,73,result.stderr.decode())
            with closing(sqlite3.connect(self.path)) as conn:
                self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(),[])
            record=self.call('/programs/'+p['id']).json['program']
            self.assertEqual(record['revision'],1 if stage=='before_commit' else 2)
            self.assertEqual(record['source'],'1 + 2' if stage=='before_commit' else '99')

    def test_backup_restore_and_integrity(self):
        from MySolution.maintenance import backup, restore, integrity
        p=self.program(); destination=Path(self.temp.name)/'backup.sqlite'; restored=Path(self.temp.name)/'restored.sqlite'
        backup(self.path,destination); integrity(destination); restore(destination,restored)
        with closing(sqlite3.connect(restored)) as conn:
            record=json.loads(conn.execute('SELECT payload FROM records WHERE id=?',(p['id'],)).fetchone()[0])
            self.assertEqual(record,p)
            self.assertEqual({row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")},{'accounts','records'})
        with self.assertRaises(ValueError): backup(self.path,self.path)

    def test_secrets_not_exposed_or_logged(self):
        raw=self.client.get_cookie('studio_local').value
        me=self.call('/auth/me')
        self.assertEqual(set(me.json['user']),{'id','username'})
        for endpoint in ['/auth/me','/health','/programs','/collections']:
            data=self.call(endpoint).get_data(as_text=True)
            for secret in [raw,self.secret,self.tokens[id(self.client)],'$argon2id$']:
                self.assertNotIn(secret,data)
        with closing(sqlite3.connect(self.path)) as conn:
            verifier=conn.execute('SELECT verifier FROM accounts').fetchone()[0]
            self.assertTrue(verifier.startswith('$argon2id$'))
            self.assertNotIn(raw,Path(self.path).read_bytes().decode('latin1'))

    def test_real_lambda3_value_errors_and_compilation(self):
        for method,params,expected in [
            ('lambda.interpret',{'source':'1 + 2'},('result','value','3')),
            ('lambda.interpret',{'source':'('},('error','code',-32010)),
            ('lambda.typecheck',{'source':'true + 1'},('error','code',-32011)),
            ('lambda.compile',{'source':'1+2','target':'javascript'},None),
            ('lambda.compile',{'source':'1+2','target':'python'},None)]:
            response=self.client.post('/rpc',json={'jsonrpc':'2.0','id':1,'method':method,'params':params})
            self.assertEqual(response.status_code,200,response.json)
            if expected:
                a,b,c=expected; self.assertEqual(response.json[a][b],c)
            else: self.assertIn('code',response.json['result'])

    def test_schema_limits_and_foreign_keys(self):
        with self.app.extensions['store'].connect() as conn:
            self.assertEqual(conn.execute('PRAGMA foreign_keys').fetchone()[0],1)
            self.assertEqual(conn.execute('PRAGMA synchronous').fetchone()[0],2)
            self.assertEqual(conn.execute('PRAGMA journal_mode').fetchone()[0],'wal')
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0],1)

    def test_capacity_scopes_and_case_limit(self):
        self.app.config['MAX_RECORDS']=3
        self.app.config['MAX_CASES']=1
        self.program(); c=self.collection()
        path='/collections/'+c['id']+'/cases'
        case={'name':'one','source':'1','expected':{'kind':'value','value':'1'}}
        self.assertEqual(self.call(path,'POST',case,**{'If-Match':'"1"'}).status_code,201)
        self.assertEqual(self.call(path,'POST',dict(case,name='two'),**{'If-Match':'"2"'}).status_code,409)
        self.assertEqual(self.call('/programs','POST',{'name':'over capacity','source':'1'}).status_code,409)
        self.assertEqual(self.call('/programs','POST',{'name':'available for Bob','source':'1'},client=self.other()).status_code,201)

    def test_bootstrap_does_not_invalidate_other_tab(self):
        token=self.tokens[id(self.client)]
        self.bootstrap(self.client)
        self.assertEqual(token,self.tokens[id(self.client)])
        self.assertEqual(self.call('/programs','POST',{'name':'tab','source':'1'},**{'X-CSRF-Token':token}).status_code,201)


if __name__=='__main__': unittest.main()


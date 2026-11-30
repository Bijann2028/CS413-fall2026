import test from 'node:test';
import assert from 'node:assert/strict';
import {StorageAdapter, ApiError} from '../static/adapter.js';
import {LanguageAdapter, matches, runCollection} from '../static/runner.js';

function response(data, status = 200, etag = '"1"') {
  return new Response(JSON.stringify(data), {status, headers: {'Content-Type':'application/json', ETag:etag}});
}
test('adapter sends exact If-Match and isolates resource URLs/envelopes', async () => {
  const calls = [];
  const api = new StorageAdapter('/api/v1', async (url, init) => {
    calls.push({url, ...init}); return response({collection:{id:'col',revision:4}},200,'"4"');
  });
  const result = await api.saveCase('col','case',{name:'edited'},'"3"');
  assert.equal(calls[0].url, '/api/v1/collections/col/cases/case');
  assert.equal(calls[0].method, 'PUT');
  assert.equal(calls[0].headers['If-Match'], '"3"');
  assert.equal(result.etag, '"4"');
  assert.equal(result.record.revision, 4);
});
test('adapter reads all snapshot pages', async () => {
  const urls = [];
  const api = new StorageAdapter('/api/v1', async url => {
    urls.push(url); return response(url.includes('?') ? {items:[2],next_cursor:null} : {items:[1],next_cursor:'opaque'});
  });
  assert.deepEqual(await api.all('programs'), [1,2]);
  assert.equal(urls[1], '/api/v1/programs?cursor=opaque');
});
test('adapter exposes conflict revision and network failures', async () => {
  const api = new StorageAdapter('', async () => response({error:{code:'revision_conflict',message:'Reload',current_revision:4}},409));
  await assert.rejects(api.get('programs','p'), error => error instanceof ApiError && error.currentRevision === 4);
  const offline = new StorageAdapter('', async () => {throw new Error('offline');});
  await assert.rejects(offline.all('programs'), /Database connection failed/);
});
test('adapter accepts empty successful deletes', async () => {
  const api = new StorageAdapter('', async () => new Response(null,{status:204}));
  assert.equal(await api.remove('programs','p','"1"'), null);
});
test('expectations require exact values and exact error categories', () => {
  assert.equal(matches({kind:'value',value:'3'}, {kind:'value',value:'3'}),true);
  assert.equal(matches({kind:'value',value:'3'}, {kind:'value',value:'3 '}),false);
  assert.equal(matches({kind:'error',category:'syntax'}, {kind:'error',category:'type'}),false);
  assert.equal(matches({kind:'error',category:'syntax'}, {kind:'failure',message:'timeout'}),false);
});
test('collection runs preserve original case IDs, names and source during edits', async () => {
  const collection = {id:'c',revision:2,cases:[{id:'a',name:'Before',source:'1',expected:{kind:'value',value:'1'}}]};
  let release;
  const waiting = new Promise(resolve => { release = resolve; });
  const pending = runCollection(collection, async source => {await waiting; return {kind:'value',value:source};});
  collection.cases[0].id = 'new'; collection.cases[0].name = 'After'; collection.cases[0].source = '99';
  collection.revision = 3; release();
  const [result] = await pending;
  assert.deepEqual([result.caseId,result.name,result.source,result.collectionRevision,result.passed],['a','Before','1',2,true]);
});
test('one failed or throwing execution does not stop remaining cases', async () => {
  const c = {id:'c',revision:1,cases:[0,1,2].map(i => ({id:String(i),source:String(i),expected:{kind:'value',value:String(i)}}))};
  const results = await runCollection(c, async source => {if(source === '0') throw Error('offline'); return {kind:'value',value:source};});
  assert.deepEqual(results.map(r=>r.passed),[false,true,true]);
});
test('language adapter sends real protocol and maps syntax/type only', async () => {
  for (const [code,category] of [[-32010,'syntax'],[-32011,'type'],[-32012,null],[-32603,null]]) {
    const adapter = new LanguageAdapter('http://language/rpc',async (url, init) => {
      const request = JSON.parse(init.body);
      assert.equal(request.method,'lambda.interpret'); assert.equal(request.params.source,'source');
      return response({jsonrpc:'2.0',id:request.id,error:{code,message:'failure'}});
    });
    const actual = await adapter.execute('source');
    assert.equal(actual.kind, category ? 'error' : 'failure');
    if(category) assert.equal(actual.category,category);
  }
});
test('language adapter rejects mismatched IDs, malformed results and HTTP/network errors', async () => {
  const responses = [() => response({jsonrpc:'2.0',id:99,result:{value:'3'}}),
    () => response({jsonrpc:'2.0',id:1,result:{value:3}}),
    () => response({jsonrpc:'2.0',id:1,result:{value:'3'},error:{code:-32010}}),
    () => response({},500), () => {throw Error('offline');}];
  for(const fetcher of responses) assert.equal((await new LanguageAdapter('',fetcher).execute('1')).kind,'failure');
});
test('language successful formatted value is retained exactly', async () => {
  const language = new LanguageAdapter('',async (url,init) => response({jsonrpc:'2.0',id:JSON.parse(init.body).id,result:{value:'<lam>',type:'a -> a'}}));
  assert.deepEqual(await language.execute('lam x => x'),{kind:'value',value:'<lam>'});
});

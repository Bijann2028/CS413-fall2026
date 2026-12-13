import {test} from 'node:test';
import assert from 'node:assert/strict';
import {runCollection,matches} from '../static/runner.js';
test('Editing a saved case during execution cannot relabel its result',async()=>{
  const collection={id:'collection',revision:3,cases:[{id:'original',name:'Value',source:'1+2',expected:{kind:'value',value:'3'}}]};
  const results=await runCollection(collection,async source=>{
    collection.cases[0].id='edited'; collection.cases[0].source='4'; collection.revision++;
    return {kind:'value',value:'3'};
  });
  assert.equal(results[0].caseId,'original'); assert.equal(results[0].source,'1+2');
  assert.equal(results[0].collectionRevision,3); assert.equal(results[0].passed,true);
});
test('Transport and runtime failures cannot satisfy expected syntax errors',()=>{
  assert.equal(matches({kind:'error',category:'syntax'},{kind:'failure',message:'timeout'}),false);
  assert.equal(matches({kind:'error',category:'syntax'},{kind:'error',category:'type'}),false);
});

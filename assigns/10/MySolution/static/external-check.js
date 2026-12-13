import {AuthAdapter} from './auth.js';
const $=id=>document.getElementById(id);let saved=null;
let results={origin:location.origin,time_utc:new Date().toISOString()};
const check=(condition,message)=>{if(!condition)throw new Error(message);};
function render(){ $('probe-results').textContent=JSON.stringify(results,null,2); }
async function api(path,method='GET',body,token,credentials='same-origin'){
  const response=await fetch('/api/v1'+path,{method,credentials,headers:{'Content-Type':'application/json','X-CSRF-Token':token||''},body:body===undefined?undefined:JSON.stringify(body)});
  return {status:response.status,data:response.status===204?{}:await response.json()};
}
function random(){return [...crypto.getRandomValues(new Uint8Array(24))].map(b=>b.toString(16).padStart(2,'0')).join('');}
async function account(){const adapter=new AuthAdapter();const name='Outside'+random().slice(0,10),password=random();await adapter.bootstrap();await adapter.register(name,password);await adapter.login(name,password);return {adapter,name,password};}
$('start').onclick=async()=>{
  if(!$('external').checked){$('probe-status').textContent='Confirm that you are on an outside network first.';return;}
  $('start').disabled=true;
  try{
    results.vantage='external network (operator attestation)';
    check(location.protocol==='https:','HTTPS required');results.https_page=true;
    const first=await account();results.registration_login=true;
    let reply=await api('/programs','POST',{name:'Outside recovery check',source:'1 + 2'},first.adapter.token);
    check(reply.status===201,'Authenticated save failed');const record=reply.data.program;results.authenticated_save=true;
    reply=await api('/programs','GET',undefined,undefined,'omit');check(reply.status===401,'Anonymous request was accepted');results.unauthenticated_rejected=true;
    reply=await api('/programs','POST',{name:'Invalid CSRF',source:'1'},'invalid');check(reply.status===403,'Invalid CSRF was accepted');results.invalid_csrf_rejected=true;
    await first.adapter.logout();const second=await account();
    reply=await api('/programs/'+record.id);check(reply.status===404,'Cross-account lookup was accepted');results.cross_account_not_found=true;
    await second.adapter.logout();await first.adapter.login(first.name,first.password);
    saved={...first,record};render();$('finish').disabled=false;
    $('probe-status').textContent='Initial checks passed. Tell the operator to restart the APPLICATION while keeping the tunnel running. Then click Check after application restart.';
  }catch(error){$('probe-status').textContent='Verification failed: '+error.message;results.failure=error.message;render();$('start').disabled=false;}
};
$('finish').onclick=async()=>{
  try{
    check(saved,'Run initial checks first');let reply=await api('/auth/me');check(reply.status===401,'Session still valid: the application has not restarted');
    await saved.adapter.login(saved.name,saved.password);reply=await api('/programs/'+saved.record.id);
    check(reply.status===200&&JSON.stringify(reply.data.program)===JSON.stringify(saved.record),'Saved program changed after restart');
    results.restart_revokes_session_preserves_account_and_program=true;results.completed_utc=new Date().toISOString();render();
    $('download').disabled=false;$('probe-status').textContent='All outside-network checks passed. Download the report and provide it for TESTING.md evidence.';
    await saved.adapter.logout();saved=null;
  }catch(error){$('probe-status').textContent='Restart check: '+error.message;}
};
$('download').onclick=()=>{const blob=new Blob([JSON.stringify(results,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download='external-results.json';link.click();URL.revokeObjectURL(url);};

"""Public HTTPS integration probe. Run on another network with --external.

No generated passwords/cookies/tokens appear in output or saved evidence.
--runtime enables a local supervisor restart test. Otherwise press Enter after
the operator restarts the service while this probe retains credentials in RAM.
"""
import argparse
from datetime import datetime, timezone
import http.cookiejar
import json
from pathlib import Path
import secrets
import subprocess
import time
import urllib.error
import urllib.request


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('origin')
    parser.add_argument('--runtime')
    parser.add_argument('--restart-command-file',help='Private JSON argv array for a cloud application restart; no shell')
    parser.add_argument('--external',action='store_true',help='Attest that this probe runs outside the host network')
    parser.add_argument('--client-label',help='Nonsecret description of the verification client')
    parser.add_argument('--server-label',help='Nonsecret description of the hosting environment')
    parser.add_argument('--output',default='public-results.json')
    args=parser.parse_args(); origin=args.origin.rstrip('/')
    if not origin.startswith('https://'): parser.error('HTTPS required')
    if args.runtime and args.restart_command_file:
        parser.error('Choose one application restart mechanism')
    def client(): return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(agent,path,method='GET',body=None,token=None):
        headers={'Origin':origin}
        if token: headers['X-CSRF-Token']=token
        raw=None
        if body is not None:
            raw=json.dumps(body).encode(); headers['Content-Type']='application/json'
        req=urllib.request.Request(origin+path,data=raw,headers=headers,method=method)
        try: response=agent.open(req,timeout=40)
        except urllib.error.HTTPError as error: response=error
        with response:
            data=response.read()
            parsed=json.loads(data) if data and 'application/json' in response.headers.get('Content-Type','') else {}
            return response.status,parsed,response.headers
    def account():
        agent=client(); name='Probe'+secrets.token_hex(5); secret=secrets.token_urlsafe(24)
        code,data,_=request(agent,'/api/v1/auth/csrf'); assert code==200
        token=data['csrf_token']
        assert request(agent,'/api/v1/auth/register','POST',{'username':name,'password':secret},token)[0]==202
        code,data,headers=request(agent,'/api/v1/auth/login','POST',{'username':name,'password':secret},token)
        assert code==200
        cookie=headers.get('Set-Cookie','')
        assert all(part in cookie for part in ['__Host-studio=','Secure','HttpOnly','SameSite=Lax','Path=/'])
        return agent,name,secret,data['csrf_token']
    results={'time_utc':datetime.now(timezone.utc).isoformat(),'origin':origin,
             'vantage':'external network (operator attestation)' if args.external else 'host via public HTTPS, not an external-device check'}
    if args.client_label: results['client']=args.client_label
    if args.server_label: results['server']=args.server_label
    assert request(client(),'/')[0]==200; results['https_page']=True
    a,name,secret,token=account(); b,_,_,bt=account(); results['registration_login_secure_cookie']=True
    assert request(client(),'/api/v1/programs')[0]==401; results['unauthenticated_rejected']=True
    code,data,_=request(a,'/api/v1/programs','POST',{'name':'Deployment recovery probe','source':'1 + 2'},token)
    assert code==201; record=data['program']; results['authenticated_save']=True
    assert request(b,'/api/v1/programs/'+record['id'])[0]==404; results['cross_account_not_found']=True
    assert request(a,'/api/v1/programs','POST',{'name':'invalid csrf','source':'1'},'wrong')[0]==403
    results['invalid_csrf_rejected']=True
    assert request(a,'/rpc','POST',{'jsonrpc':'2.0','id':1,'method':'lambda.interpret','params':{'source':'1 + 2'}})[1]['result']['value']=='3'
    results['real_lambda3']=True
    if args.restart_command_file:
        argv=json.loads(Path(args.restart_command_file).read_text(encoding='utf-8-sig'))
        if not isinstance(argv,list) or not argv or not all(isinstance(item,str) and item for item in argv):
            parser.error('Restart command file must contain a nonempty JSON array of arguments')
        subprocess.run(argv,check=True,timeout=180)
        deadline=time.monotonic()+90
        while True:
            try:
                healthy=request(client(),'/api/v1/health')[0]==200
            except (urllib.error.URLError,TimeoutError,OSError):
                healthy=False
            if healthy:
                break
            if time.monotonic()>=deadline:
                raise TimeoutError('Public application did not recover after restart')
            time.sleep(2)
    elif args.runtime:
        (Path(args.runtime)/'restart.request').touch()
        time.sleep(4)
    else:
        print('Initial checks passed. Ask the operator to restart the APPLICATION, keep the tunnel alive, then press Enter.',flush=True)
        input()
    # Sessions must be gone after application restart.
    assert request(a,'/api/v1/auth/me')[0]==401
    code,data,_=request(a,'/api/v1/auth/csrf'); assert code==200
    code,data,_=request(a,'/api/v1/auth/login','POST',{'username':name,'password':secret},data['csrf_token']); assert code==200
    assert request(a,'/api/v1/programs/'+record['id'])[1]['program']==record
    results['restart_revokes_session_preserves_account_and_program']=True
    Path(args.output).write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(results,indent=2))


if __name__=='__main__': main()

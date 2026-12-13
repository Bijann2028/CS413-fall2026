"""Rebuild OpenAPI 3.1 (JSON is valid YAML 1.2) from explicit route definitions."""
import json
from pathlib import Path


def main():
    here=Path(__file__).parent
    schema=json.loads((here/'schema.json').read_text(encoding='utf-8'))
    defs=schema['$defs']
    codes=defs['ErrorEnvelope']['properties']['error']['properties']['code']['enum']
    codes[:]=list(dict.fromkeys(codes+[
        'authentication_required','invalid_credentials','csrf_failed','origin_failed','rate_limited','snapshot_limit','invalid_host']))
    def obj(properties,required=None):
        return {'type':'object','properties':properties,'required':required or list(properties),'additionalProperties':False}
    string={'type':'string'}
    defs['User']=obj({'id':{'type':'string','pattern':'^[0-9a-f]{32}$'},'username':string})
    defs['Credentials']=obj({'username':{'type':'string','description':'Trim then ASCII case-fold. 3–32 letters, digits, _ or -, alphanumeric first.'},
                             'password':{'type':'string','maxLength':256,'writeOnly':True,'description':'Registration: at least 15 NFC-normalized code points, blocklist checked. Login: NFC normalized.'}})
    defs['PasswordChange']=obj({'current_password':{'type':'string','maxLength':256,'writeOnly':True},
                                'new_password':{'type':'string','maxLength':256,'writeOnly':True,'description':'At least 15 code points after NFC normalization.'}})
    defs['UserEnvelope']=obj({'user':{'$ref':'#/$defs/User'}})
    defs['AuthSuccess']=obj({'user':{'$ref':'#/$defs/User'},'csrf_token':string})
    defs['CSRF']=obj({'csrf_token':string})
    defs['Acknowledgement']=obj({'message':string})
    (here/'schema.json').write_text(json.dumps(schema,indent=2)+'\n',encoding='utf-8')
    def ref(name): return {'$ref':'#/components/schemas/'+name}
    def convert(value):
        if isinstance(value,dict):
            return {k:(v.replace('#/$defs/','#/components/schemas/') if k=='$ref' else convert(v)) for k,v in value.items()}
        if isinstance(value,list): return [convert(v) for v in value]
        return value
    def response(name,description='Success'):
        return {'description':description,'content':{'application/json':{'schema':ref(name)}}}
    def operation(summary, output, *, public=False, unsafe=False, input=None, status='200', revision=False, deleted=False):
        op={'summary':summary,'security':[] if public else [{'sessionCookie':[]}], 'responses':{}}
        op['responses'][status]={'description':'Deleted or signed out'} if deleted else response(output)
        if not public: op['responses']['401']=response('ErrorEnvelope','Missing, malformed, expired or revoked session')
        for code,label in [('400','Validation'),('404','Unknown or other-account record'),('413','Body limit'),('415','Media type'),('429','Temporary limit'),('500','Internal failure')]:
            op['responses'][code]=response('ErrorEnvelope',label)
        if unsafe:
            op['parameters']=[{'name':'X-CSRF-Token','in':'header','required':True,'schema':string},
                              {'name':'Origin','in':'header','required':True,'schema':string,'description':'Exact configured origin'}]
            op['responses']['403']=response('ErrorEnvelope','CSRF or origin rejected')
        if revision:
            op.setdefault('parameters',[]).append({'name':'If-Match','in':'header','required':True,'schema':{'type':'string','pattern':'^"[1-9][0-9]*"$'}})
            op['responses']['428']=response('ErrorEnvelope','Missing If-Match')
        if unsafe and not deleted: op['responses']['409']=response('ErrorEnvelope','Duplicate name, capacity or revision conflict')
        if input:
            op['requestBody']={'required':True,'content':{'application/json':{'schema':ref(input)}}}
        if output in ('ProgramEnvelope','CollectionEnvelope') and not deleted:
            op['responses'][status]['headers']={'ETag':{'schema':string,'description':'Strong quoted revision'}}
            if status=='201': op['responses'][status]['headers']['Location']={'schema':string,'description':'Resource URL, supplied for root resource creation only'}
        return op
    paths={
        '/api/v1/health':{'get':operation('Public health','Health',public=True)},
        '/api/v1/auth/csrf':{'get':operation('Origin-checked anonymous or session CSRF bootstrap','CSRF',public=True)},
        '/api/v1/auth/register':{'post':operation('Generic registration acknowledgement','Acknowledgement',public=True,unsafe=True,input='Credentials',status='202')},
        '/api/v1/auth/login':{'post':operation('Verify password and rotate session','AuthSuccess',public=True,unsafe=True,input='Credentials')},
        '/api/v1/auth/logout':{'post':operation('Revoke current session',None,unsafe=True,status='204',deleted=True)},
        '/api/v1/auth/me':{'get':operation('Current public account','UserEnvelope')},
        '/api/v1/auth/password':{'put':operation('Change password and revoke other sessions','AuthSuccess',unsafe=True,input='PasswordChange')}
    }
    paths['/api/v1/auth/login']['post']['responses']['401']=response('ErrorEnvelope','Generic incorrect credentials')
    bootstrap=paths['/api/v1/auth/csrf']['get']
    bootstrap['description']='Send exact Origin. Browser same-origin GET may instead send exact-origin Referer, Sec-Fetch-Site: same-origin, and X-CSRF-Bootstrap: 1. Returns token in JSON, context in HttpOnly cookie. Ten-minute anonymous lifetime. Never cross-origin CORS.'
    bootstrap['responses']['403']=response('ErrorEnvelope','Origin context rejected')
    for kind,singular in [('programs','Program'),('collections','Collection')]:
        page=operation('List own '+kind,singular+'Page')
        page['parameters']=[{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':100,'default':50}},
                            {'name':'cursor','in':'query','schema':{'type':'string','pattern':'^[0-9a-f]{32}$'}}]
        paths['/api/v1/'+kind]={'get':page,'post':operation('Create own '+singular.lower(),singular+'Envelope',unsafe=True,input=singular+'Input',status='201')}
        paths['/api/v1/'+kind+'/{id}']={
            'parameters':[{'name':'id','in':'path','required':True,'schema':{'type':'string','pattern':'^[0-9a-f]{32}$'}}],
            'get':operation('Read own record',singular+'Envelope'),
            'put':operation('Replace mutable fields',singular+'Envelope',unsafe=True,input=singular+'Input',revision=True),
            'delete':operation('Delete own record',None,unsafe=True,revision=True,status='204',deleted=True)}
        paths['/api/v1/'+kind+'/{id}']['delete']['responses']['409']=response('ErrorEnvelope','Revision conflict')
    for suffix,methods in [('', ['post']),('/{case_id}',['put','delete'])]:
        path='/api/v1/collections/{id}/cases'+suffix
        paths[path]={'parameters':[{'name':key,'in':'path','required':True,'schema':{'type':'string','pattern':'^[0-9a-f]{32}$'}} for key in (['id','case_id'] if suffix else ['id'])]}
        for method in methods:
            paths[path][method]=operation('Mutate ordered case, return parent collection','CollectionEnvelope',unsafe=True,input=None if method=='delete' else 'CaseInput',revision=True,status='201' if method=='post' else '200')
    paths['/rpc']={'post':{'summary':'Public bounded LAMBDA3 JSON-RPC service','security':[],
        'externalDocs':{'url':'./Assig07/RPC.md'},'description':'Separate execution boundary. See Assig07/RPC.md for complete schemas, limits and examples. No account/library access.',
        'requestBody':{'required':True,'content':{'application/json':{'schema':{'oneOf':[{'type':'object'},{'type':'array','maxItems':10}]}}}},
        'responses':{'200':{'description':'JSON-RPC result or error'},'204':{'description':'Notification'},'429':response('ErrorEnvelope','Worker or network limit')}}}
    spec={'openapi':'3.1.0','info':{'title':'LAMBDA studio authenticated durable library','version':'1.0.0',
          'description':'Single-origin cookie authentication. API.md defines all limits, exact schemas and examples. SQLite commits precede success.'},
          'servers':[{'url':'https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com'},{'url':'http://127.0.0.1:8010'}],
          'paths':paths,'components':{'securitySchemes':{'sessionCookie':{'type':'apiKey','in':'cookie','name':'__Host-studio','description':'studio_local on loopback HTTP only'}},'schemas':convert(defs)}}
    (here/'openapi.yaml').write_text(json.dumps(spec,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__': main()

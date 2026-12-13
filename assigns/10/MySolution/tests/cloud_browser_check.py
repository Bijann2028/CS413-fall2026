"""Real public HTTPS browser check from a client outside the Azure VM network."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import subprocess
import time
from playwright.sync_api import sync_playwright, expect


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('origin')
    parser.add_argument('--restart-command-file',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    if not args.origin.startswith('https://'):
        parser.error('Public HTTPS origin required')
    argv=json.loads(Path(args.restart_command_file).read_text(encoding='utf-8-sig'))
    if not isinstance(argv,list) or not argv or not all(isinstance(x,str) and x for x in argv):
        parser.error('Restart command must be a JSON argv array')
    evidence={'origin':args.origin,'started_utc':datetime.now(timezone.utc).isoformat(),
              'client':'Student Windows laptop, outside Azure VM network',
              'server':'Azure northcentralus Ubuntu VM'}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1100})
        errors=[]; page.on('pageerror',lambda error:errors.append(str(error)))
        try:
            secret=secrets.token_urlsafe(24); handle='Browser'+secrets.token_hex(6)
            response=page.goto(args.origin)
            assert response.status==200
            assert "script-src 'self'" in response.headers['content-security-policy']
            page.locator('#username').fill(handle); page.locator('#password').fill(secret)
            page.locator('#register').click()
            expect(page.locator('#account-status')).to_contain_text('Registration processed')
            page.locator('#password').fill(secret); page.locator('#sign-in').click()
            expect(page.locator('#account-status')).to_contain_text('Signed in as')
            evidence['real_registration_login_csp_enabled']=True
            page.locator('#program-name').fill('Cloud browser arithmetic')
            page.locator('#program-source').fill('1 + 2'); page.locator('#save-program').click()
            expect(page.locator('#status')).to_have_text('program saved.')
            page.reload(); expect(page.locator('#program-list option')).to_have_count(2)
            page.locator('#program-list').select_option(label='Cloud browser arithmetic')
            page.locator('#open-program').click()
            expect(page.locator('#program-source')).to_have_value('1 + 2')
            evidence['program_saved_and_reloaded']=True
            page.locator('#collection-name').fill('Azure LAMBDA3 collection')
            page.locator('#save-collection').click()
            expect(page.locator('#status')).to_have_text('collection saved.')
            for name,source,kind in [('Value','1 + 2','value'),('Syntax','(','syntax')]:
                page.locator('#new-case').click(); page.locator('#case-name').fill(name)
                page.locator('#case-source').fill(source); page.locator('#expected-kind').select_option(kind)
                page.locator('#save-case').click()
                expect(page.locator('#status')).to_have_text('case saved.')
                expect(page.locator('#collection-editor')).to_be_enabled()
            expect(page.locator('#run-collection')).to_be_enabled()
            page.locator('#run-collection').click()
            expect(page.locator('#run-summary')).to_contain_text('2 passed',timeout=20000)
            evidence['real_lambda3_value_and_error_cases']=page.locator('#run-summary').inner_text()
            page.locator('#program-source').fill('Unsaved cloud draft survives reauthentication')
            subprocess.run(argv,check=True,timeout=45); time.sleep(4)
            page.locator('#save-program').click()
            expect(page.locator('#account-status')).to_contain_text('Your session ended')
            expect(page.locator('#program-source')).to_have_value('Unsaved cloud draft survives reauthentication')
            page.locator('#password').fill(secret); page.locator('#sign-in').click()
            expect(page.locator('#account-status')).to_contain_text('Signed in as')
            expect(page.locator('#program-source')).to_have_value('Unsaved cloud draft survives reauthentication')
            evidence['restart_reauthentication_preserves_unsaved_draft']=True
            cookies=page.context.cookies()
            assert cookies and all(cookie['secure'] and cookie['httpOnly'] for cookie in cookies)
            assert page.evaluate('document.cookie')==''
            assert page.evaluate('localStorage.length+sessionStorage.length')==0
            evidence['secure_http_only_no_browser_storage']=True
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            evidence['mobile_no_horizontal_overflow']=True
            assert not errors,errors
            evidence['browser_errors']=errors
            evidence['completed_utc']=datetime.now(timezone.utc).isoformat()
        finally:
            browser.close()
    Path(args.output).write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(evidence,indent=2))


if __name__=='__main__': main()

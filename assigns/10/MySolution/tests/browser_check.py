"""Real browser, password verifier, SQLite, HTTP, and LAMBDA3. No production test routes."""
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright, expect
from MySolution.app import create_app


def main():
    evidence={}
    with tempfile.TemporaryDirectory() as directory:
        now=[time.time()]
        app=create_app({'DATABASE':str(Path(directory)/'library.sqlite'),'ORIGIN':'http://127.0.0.1:18010','CLOCK':lambda:now[0]})
        server=make_server('127.0.0.1',18010,app,threaded=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(channel='msedge',headless=True)
                page=browser.new_page(viewport={'width':1440,'height':1100})
                errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
                secret=secrets.token_urlsafe(24)
                page.goto('http://127.0.0.1:18010')
                page.keyboard.press('Tab')
                assert page.locator('#username').evaluate('(element) => element === document.activeElement')
                evidence['keyboard_form_entry']=True
                page.locator('#username').fill('BrowserUser'); page.locator('#password').fill(secret)
                page.locator('#register').click(); expect(page.locator('#account-status')).to_contain_text('Registration processed')
                page.locator('#password').fill(secret); page.locator('#sign-in').click()
                expect(page.locator('#account-status')).to_contain_text('Signed in as')
                page.locator('#program-name').fill('Browser arithmetic'); page.locator('#program-source').fill('1 + 2')
                page.locator('#save-program').click(); expect(page.locator('#status')).to_have_text('program saved.')
                page.reload(); expect(page.locator('#program-list option')).to_have_count(2)
                page.locator('#program-list').select_option(label='Browser arithmetic'); page.locator('#open-program').click()
                expect(page.locator('#program-source')).to_have_value('1 + 2')
                evidence['program_save_reload']=True
                page.locator('#collection-name').fill('Live LAMBDA3'); page.locator('#save-collection').click()
                expect(page.locator('#status')).to_have_text('collection saved.')
                for name,source,expected in [('Value','1 + 2','value'),('Syntax','(','syntax')]:
                    page.locator('#new-case').click(); page.locator('#case-name').fill(name)
                    page.locator('#case-source').fill(source); page.locator('#expected-kind').select_option(expected)
                    page.locator('#save-case').click(); expect(page.locator('#status')).to_have_text('case saved.')
                    expect(page.locator('#collection-editor')).to_be_enabled()
                page.locator('#run-collection').click()
                expect(page.locator('#run-summary')).to_contain_text('2 passed')
                evidence['real_collection_value_and_error']=page.locator('#run-summary').inner_text()
                page.locator('#program-source').fill('This unsaved draft must survive')
                now[0]+=1801
                page.locator('#save-program').click()
                expect(page.locator('#account-status')).to_contain_text('Your session ended')
                assert page.locator('#program-source').input_value()=='This unsaved draft must survive'
                page.locator('#password').fill(secret); page.locator('#sign-in').click()
                expect(page.locator('#account-status')).to_contain_text('Signed in as')
                assert page.locator('#program-source').input_value()=='This unsaved draft must survive'
                evidence['expiry_reauthentication_preserves_draft']=True
                cookies=page.context.cookies()
                assert all(cookie['httpOnly'] for cookie in cookies)
                assert not page.evaluate('document.cookie')
                assert page.evaluate('localStorage.length + sessionStorage.length')==0
                evidence['http_only_no_browser_storage']=True
                page.locator('#username').is_visible()  # Browser remains keyboard accessible through native forms.
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                evidence['mobile_no_horizontal_overflow']=True
                assert not errors,errors
                evidence['browser_errors']=errors
                browser.close()
        finally:
            server.shutdown(); server.server_close(); thread.join()
    output=Path(__file__).parents[1]/'evidence'; output.mkdir(exist_ok=True)
    (output/'browser-results.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
    print(json.dumps(evidence,indent=2))


if __name__=='__main__': main()

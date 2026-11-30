"""Actual browser + database + unchanged LAMBDA3 service acceptance demonstration.

Run from assigns/09: python -B -m MySolution.tests.browser_check
Successful language executions are never mocked. Explicit fault injection is
limited to B7; B6 only delays delivery of a real language response.
"""
import argparse
import json
from pathlib import Path
import platform
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import WSGIRequestHandler, make_server

from MySolution.app import create_app
from MySolution.language_server import create_language_app


class QuietHandler(WSGIRequestHandler):
    def log(self, kind, message, *args):
        pass


def run(channel='msedge', report=None, screenshot=None):
    database = make_server('127.0.0.1', 0, create_app(), threaded=True, request_handler=QuietHandler)
    language = make_server('127.0.0.1', 0, create_language_app(), threaded=True, request_handler=QuietHandler)
    servers = [database, language]
    threads = [Thread(target=server.serve_forever, daemon=True) for server in servers]
    for thread in threads: thread.start()
    base = f'http://127.0.0.1:{database.server_port}'
    endpoint = f'http://127.0.0.1:{language.server_port}/rpc'
    checks, page_errors = [], []

    def record(name, observed):
        checks.append({'check': name, 'outcome':'passed', 'observed':observed})
        print(f'{name}: PASS - {observed}', flush=True)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=channel, headless=True)
            context = browser.new_context(viewport={'width':1280,'height':1050})
            page = context.new_page()
            page.on('pageerror', lambda error: page_errors.append(str(error)))
            page.goto(base)
            expect(page.locator('#status')).to_have_text('Library connected.')
            expect(page.get_by_text('All programs and collections are cleared', exact=False)).to_be_visible()
            page.locator('#program-name').fill('Browser demo')
            page.locator('#program-source').fill('1 + 2')
            expect(page.locator('#program-state')).to_contain_text('unsaved edits')
            page.locator('#save-program').focus()
            page.keyboard.press('Enter')
            expect(page.locator('#program-state')).to_have_text('Revision 1 · saved')
            program_id = page.locator('#program-list').input_value()
            assert program_id
            page.reload()
            expect(page.locator('#status')).to_have_text('Library connected.')
            page.locator('#program-list').select_option(program_id)
            page.locator('#open-program').click()
            expect(page.locator('#program-source')).to_have_value('1 + 2')
            record('B1', 'Keyboard save; browser reload retained the program in the running database; open restored exact source.')

            page.locator('#program-source').fill('4')
            page.locator('#new-program').click()
            expect(page.locator('#unsaved-dialog')).to_be_visible()
            page.locator('#unsaved-cancel').click()
            expect(page.locator('#program-source')).to_have_value('4')
            page.locator('#new-program').click()
            page.locator('#unsaved-save').click()
            expect(page.locator('#program-name')).to_have_value('')
            page.locator('#program-list').select_option(program_id)
            page.locator('#open-program').click()
            expect(page.locator('#program-source')).to_have_value('4')
            expect(page.locator('#program-state')).to_contain_text('Revision 2')
            page.locator('#program-source').fill('Discard me')
            page.locator('#reload-program').click()
            page.locator('#unsaved-discard').click()
            expect(page.locator('#program-source')).to_have_value('4')
            record('B2', 'Unsaved edits offered save/discard/cancel; cancel preserved edits, save persisted them, discard reloaded the saved source.')

            url = base + '/api/v1/programs/' + program_id
            server_copy = page.request.get(url)
            external = page.request.put(url, data={'name':'Browser demo','source':'99'},
                                        headers={'If-Match':server_copy.headers['etag']})
            assert external.status == 200
            page.locator('#program-source').fill('5')
            page.locator('#save-program').click()
            expect(page.locator('#conflict')).to_be_visible()
            expect(page.locator('#program-source')).to_have_value('5')
            assert page.request.get(url).json()['program']['source'] == '99'
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('#reload-conflict').click()
            expect(page.locator('#program-source')).to_have_value('99')
            expect(page.locator('#program-state')).to_contain_text('Revision 3')
            expect(page.locator('#conflict')).to_be_hidden()
            record('B3', 'Real competing HTTP update caused a visible conflict; local source 5 remained; server source 99 was not overwritten; reload recovered revision 3.')

            page.locator('#collection-name').fill('Smoke tests')
            page.locator('#save-collection').click()
            expect(page.locator('#collection-state')).to_have_text('Revision 1 · saved')
            collection_id = page.locator('#collection-list').input_value()
            def add_case(name, source, kind, value=''):
                page.locator('#new-case').click()
                page.locator('#case-name').fill(name)
                page.locator('#case-source').fill(source)
                page.locator('#expected-kind').select_option(kind)
                page.locator('#expected-value').fill(value)
                page.locator('#save-case').click()
                expect(page.locator('#status')).to_have_text('case saved.')
                expect(page.locator('#case-state')).to_have_text('Existing case · saved')
            add_case('Value', '1 + 2', 'value', '3')
            add_case('Syntax', '(', 'syntax')
            add_case('Type', 'true + 1', 'type')
            add_case('Remove me', '1', 'value', '1')
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('#delete-case').click()
            expect(page.locator('#status')).to_have_text('Case deleted.')
            page.locator('#reload-collection').click()
            expect(page.locator('#case-list option')).to_have_count(4)
            first_case = page.locator('#case-list option').nth(1).get_attribute('value')
            page.locator('#case-list').select_option(first_case)
            page.locator('#open-case').click()
            expect(page.locator('#case-name')).to_have_value('Value')
            page.locator('#case-description').fill('Edited through the studio')
            page.locator('#save-case').click()
            expect(page.locator('#case-state')).to_have_text('Existing case · saved')
            assert page.request.get(base + '/api/v1/collections/' + collection_id).json()['collection']['cases'][0]['description'] == 'Edited through the studio'
            record('B4', 'Created and reloaded a collection; added four cases, deleted one, and edited a case in place while retaining ordered cases.')

            page.locator('#language-url').fill(endpoint)
            page.locator('#run-collection').click()
            expect(page.locator('#run-summary')).to_have_text('3/3 completed · 3 passed · 0 failed', timeout=30000)
            expect(page.locator('#results li.pass')).to_have_count(3)
            expect(page.locator('#results')).to_contain_text('"category":"syntax"')
            expect(page.locator('#results')).to_contain_text('"category":"type"')
            record('B5', 'Real LAMBDA3 HTTP executions passed exact value 3, expected syntax error, and expected type error; no execution mock.')

            # Delay an actual language response, then edit and save a case while
            # the collection is running. The result must still identify the old source.
            held = []
            def hold_real(route):
                held.append((route, route.fetch()))
            page.route(endpoint, hold_real, times=1)
            page.locator('#run-collection').click()
            expect(page.locator('#run-summary')).to_contain_text('Running')
            page.wait_for_function('document.querySelector("#run-collection").disabled')
            # Pump the browser event loop until the real response is captured.
            for _ in range(100):
                if held: break
                page.wait_for_timeout(50)
            assert held, 'No real response intercepted'
            page.locator('#case-source').fill('4')
            page.locator('#save-case').click()
            expect(page.locator('#case-state')).to_have_text('Existing case · saved')
            held[0][0].fulfill(response=held[0][1])
            expect(page.locator('#run-summary')).to_have_text('3/3 completed · 3 passed · 0 failed', timeout=30000)
            first_result = page.locator('#results li').first
            expect(first_result).to_contain_text('Source: 1 + 2')
            expect(first_result).to_contain_text(first_case)
            assert page.request.get(base + '/api/v1/collections/' + collection_id).json()['collection']['cases'][0]['source'] == '4'
            record('B6', 'Edited and saved case source 4 during a real pending run; the original result still used case ID and source 1 + 2, with all original expectations passing.')

            def offline(route): route.abort('failed')
            page.route(endpoint, offline, times=1)
            page.locator('#run-collection').click()
            expect(page.locator('#run-summary')).to_have_text('3/3 completed · 2 passed · 1 failed', timeout=30000)
            expect(page.locator('#results li.fail')).to_have_count(1)
            expect(page.locator('#results')).to_contain_text('Execution unavailable')
            # Restore matching source for the final readable demonstration.
            page.locator('#case-source').fill('1 + 2')
            page.locator('#save-case').click()
            expect(page.locator('#case-state')).to_have_text('Existing case · saved')
            page.locator('#run-collection').click()
            expect(page.locator('#run-summary')).to_have_text('3/3 completed · 3 passed · 0 failed', timeout=30000)
            record('B7', 'An explicitly injected network failure counted as FAIL and did not stop the remaining real error cases; the next run recovered.')

            page.route('**/api/v1/programs/*', offline, times=1)
            page.locator('#reload-program').click()
            expect(page.locator('#status')).to_contain_text('Database connection failed')
            expect(page.locator('#program-source')).to_have_value('99')
            page.locator('#reload-program').click()
            expect(page.locator('#status')).to_have_text('program reloaded.')
            page.locator('#program-name').fill(' ')
            page.locator('#save-program').click()
            expect(page.locator('#status')).to_contain_text('name must not be blank')
            expect(page.locator('#program-state')).to_contain_text('unsaved edits')
            page.locator('#reload-program').click()
            page.locator('#unsaved-discard').click()
            expect(page.locator('#status')).to_have_text('program reloaded.')
            record('B8', 'Database network errors and validation errors were visible, preserved edits, and recovered by reloading.')

            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#program-name').focus()
            assert page.locator('#program-name').evaluate("e => getComputedStyle(e).outlineStyle !== 'none'")
            page.set_viewport_size({'width':1280,'height':1050})
            page.locator('#run-summary').scroll_into_view_if_needed()
            if screenshot:
                Path(screenshot).parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot), full_page=True)
            assert not page_errors, page_errors
            record('B9', '390px layout had no horizontal overflow; keyboard focus had a visible outline; pass/fail is expressed in text; no browser JavaScript errors.')
            result = {'python': platform.python_version(), 'browser':f'{channel} {browser.version}',
                      'checks':checks, 'page_errors':page_errors}
            if report:
                Path(report).parent.mkdir(parents=True, exist_ok=True)
                Path(report).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            browser.close()
            return result
    finally:
        for server in servers: server.shutdown(); server.server_close()
        for thread in threads: thread.join(timeout=5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--channel', default='msedge', help='msedge, chrome, or chromium (installed Playwright browser)')
    parser.add_argument('--report', default='MySolution/examples/browser-results.json')
    parser.add_argument('--screenshot', default='MySolution/examples/studio.png')
    args = parser.parse_args()
    run(None if args.channel == 'chromium' else args.channel, args.report, args.screenshot)

"""Render every slide and verify all text fits the 16:9 canvas."""
import json
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright


def main():
    here=Path(__file__).parents[1]
    folder=Path(tempfile.gettempdir())/'assign10-slide-review'; folder.mkdir(exist_ok=True)
    findings=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1280,'height':800},device_scale_factor=1)
        page.goto((here/'presentation/index.html').resolve().as_uri())
        count=page.locator('.slide').count()
        for index in range(count):
            if index: page.locator('#next').click()
            slide=page.locator('.slide.active')
            bounds=slide.evaluate('''element => {const base=element.getBoundingClientRect(); return [...element.querySelectorAll('h1,.subtitle,li')].map(node=>{const r=node.getBoundingClientRect();return {text:node.textContent, bottom:r.bottom-base.top, right:r.right-base.left};});}''')
            assert all(item['bottom']<660 and item['right']<=1250 for item in bounds), (index+1,bounds)
            slide.screenshot(path=str(folder/f'slide-{index+1:02d}.png'))
            findings.append({'slide':index+1,'text_fits':True})
        browser.close()
    (here/'evidence/slide-review.json').write_text(json.dumps(findings,indent=2),encoding='utf-8')
    print(f'Rendered {len(findings)} slides to {folder}; all text fits.')


if __name__=='__main__': main()

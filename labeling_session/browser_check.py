from prepare import *
from playwright.sync_api import sync_playwright
url=(R/'dashboard/index.html').as_uri()
with sync_playwright() as pw:
 for name in ['probes/profile','browser_profile']:
  ctx=pw.chromium.launch_persistent_context(str(S/name),headless=True,args=['--no-sandbox','--disable-gpu'],offline=True,viewport={'width':1440,'height':900},accept_downloads=True)
  p=ctx.pages[0];events=[]
  p.on('pageerror',lambda exc:events.append(str(exc)));p.on('console',lambda msg:events.append(msg.type+': '+msg.text) if msg.type in ['warning','error'] else None);p.on('requestfailed',lambda req:events.append('FAILED '+req.url))
  p.goto(url)
  if name.startswith('probes'):
   for button in p.locator('nav button[data-page]').all():
    button.click();p.screenshot(path=S/'probes'/(button.get_attribute('data-page')+'.png'))
  p.locator('[data-page=label]').click();key='aquasat-hand-labels-v1'
  read=lambda:json.loads(p.evaluate('(k)=>localStorage.getItem(k)',key) or '[]')
  assert not read()
  if name.startswith('probes'):
   scen=p.locator('#label-scene');chosen=scen.locator('option').nth(2).inner_text();scen.select_option(index=2);events.append('Requested '+chosen+'; selected '+scen.locator('option:checked').inner_text())
   st=p.locator('#image-stage');st.click(position={'x':300,'y':200});events.append('Click: '+str(read()))
   p.locator('#label-lake').select_option(label='Varthur');events.append('Sibling marker filter matches: '+str(p.evaluate("savedLabels.filter(z=>z.scene_id===labelScene.scene_id).length")))
   b=st.bounding_box();p.mouse.move(b['x']+320,b['y']+200);p.mouse.down();p.mouse.move(b['x']+350,b['y']+220,steps=5);p.mouse.up();events.append('After drag: '+str(read()))
   p.locator('[data-page=model]').click();p.locator('#compare-lake').select_option(label='Varthur');events.append('Varthur Compare img: '+str(p.locator('#compare-images img').first.get_attribute('src')))
   for w,h in [(1024,768),(390,844)]:
    p.set_viewport_size({'width':w,'height':h});p.screenshot(path=S/'probes'/f'layout-{w}.png');events.append(f'{w}: document width '+str(p.evaluate('document.documentElement.scrollWidth')))
   (S/'probes/events.txt').write_text('\n'.join(events),encoding='utf8')
  else:
   p.screenshot(path=S/'screenshots/label-tab.png');(S/'localstorage_backup.json').write_text(json.dumps(read()))
   with p.expect_download() as info:p.locator('#export-labels').click()
   info.value.save_as(S/'aquasat-labels-YOUR_NAME-2026-12-07-RAW.json')
  ctx.close()


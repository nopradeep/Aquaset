from prepare import *
from playwright.sync_api import sync_playwright
events=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,args=['--no-sandbox','--disable-gpu'])
 for dpr in [1,2]:
  ctx=b.new_context(offline=True,device_scale_factor=dpr,viewport={'width':1440,'height':900});p=ctx.new_page();p.on('pageerror',lambda err:events.append(str(err)));p.goto((R/'dashboard/index.html').as_uri());p.locator('[data-page=label]').click();p.wait_for_function("document.querySelector('#label-canvas')._transform")
  st=p.locator('#image-stage')
  for zoom in [1,4,8]:
   p.evaluate('(z)=>{labelScale=z;labelOffset={x:8,y:9};drawLabelImage()}',zoom);st.click(position={'x':round(8+20.5*zoom),'y':round(9+10.5*zoom)})
   events.append(f'DPR {dpr} zoom {zoom} target (10,20): '+str(p.evaluate('savedLabels.at(-1)')))
  before=p.evaluate('savedLabels.length');st.click(position={'x':172,'y':93});events.append('duplicate count before/after '+str((before,p.evaluate('savedLabels.length'))))
  p.locator('#show-basemap').check();p.wait_for_timeout(300);events.append('offline Esri naturalWidth '+str(p.locator('#basemap').evaluate('e=>e.naturalWidth')))
  ctx.close()
 ctx=b.new_context();p=ctx.new_page();p.add_init_script("Storage.prototype.setItem=function(){throw new Error('simulated storage unavailable')}");p.on('pageerror',lambda err:events.append(str(err)));p.goto((R/'dashboard/index.html').as_uri());p.locator('[data-page=label]').click();p.locator('#image-stage').click(position={'x':300,'y':200});p.route('**/scenes/varthur*.png',lambda route:route.abort());p.locator('#label-lake').select_option(label='Varthur');p.wait_for_timeout(300);events.append('missing PNG naturalWidth '+str(p.evaluate('labelImg.naturalWidth')));ctx.close();b.close()
(S/'probes/edge-cases.txt').write_text('\n'.join(events))

from prepare import *
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(args=['--no-sandbox']);ctx=b.new_context(offline=True);p=ctx.new_page();p.goto((R/'dashboard/index.html').as_uri());log=[]
 for btn in p.locator('button[data-page]').all():
  btn.click()
  for canvas in p.locator('canvas:visible').all():
   import io; log.append(str((canvas.get_attribute('id'),len(Image.open(io.BytesIO(canvas.screenshot())).getcolors(10000000)))))
 p.locator('[data-page=overview]').click();p.locator('#map-date').select_option(index=1);p.locator('#hotspot-toggle').click();p.locator('#map').hover();log.append('Historical map selected: '+p.locator('#map-date').input_value()+'; hover tooltip display '+p.locator('#map-tip').evaluate('e=>getComputedStyle(e).display'))
 p.locator('[data-page=label]').click();st=p.locator('#image-stage')
 s=sc[0];a=np.array(im(s));bl=np.argwhere(a.max(2)==0)
 if len(bl):
  r,c=map(int,bl[len(bl)//2]);p.evaluate('([r,c])=>{labelScale=4;labelOffset={x:100-c*4,y:100-r*4};drawLabelImage()}',[r,c]);st.click(position={'x':102,'y':102});log.append(f'Black pixel {r},{c}: '+str(p.evaluate('savedLabels.at(-1)')))
 p.locator('#label-lake').focus()
 for i in range(12):
  p.keyboard.press('Tab');log.append(str(p.evaluate("([document.activeElement.id,getComputedStyle(document.activeElement).outlineStyle])")))
 (S/'probes/map-keyboard.txt').write_text('\n'.join(log));ctx.close();b.close()

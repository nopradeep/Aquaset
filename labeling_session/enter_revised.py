from prepare import *
import datetime,shutil
from playwright.sync_api import sync_playwright
T=S/'revised';rows=json.loads((T/'candidates.json').read_text())
notes={21:('Open water','high','Dark continuous blue-black interior, smooth at center without an edge; black neighboring date not diagnostic.'),34:('Algal bloom','medium','Diffuse continuous green discoloration with no sharp mat edges; smoother green at neighboring date. Submerged or floating vegetation is an alternative.'),42:('Open water','high','Smooth dark olive-teal lake interior; neighboring date dark and continuous. Bright patch is outside center.'),43:('Open water','high','Dark gray-green homogeneous center in lake interior, similarly dark on adjacent acquisition.')}
def dump(name,value):(T/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
for x in rows:
 s=next(s for s in sc if s['lake']==x['lake'] and s['date']==x['date']);r,c=x['row'],x['col'];a=np.array(im(s),dtype=float);lon,lat=location(s,r,c)
 k,conf,note=notes.get(x['id'],(None,'low','RGB appearance does not distinguish surface classes reliably.'))
 i=x['id']
 if i not in notes:
  if i in [1,2,7,12,13,14,15,16,19,23,24,25,26,27,28,33]:note='Variable red/brown or sharply mottled patch; sediment versus nonwater/mixed pixels unresolved.'
  elif i in [4,5,6,8,31,32,39,40,41,44,45,46,47,48]:note='Pale or high-contrast patch: cloud, glare or mixed pixels cannot be separated from foam.'
  elif i in [9,10,11,29,30,35,36,37,38]:note='Green patch: mat vegetation versus diffuse discoloration unresolved at this location.'
  else:note='Dark or mixed patch: shadow, turbid or open water cannot be separated confidently.'
 x.update(image_width=s['image_width'],image_height=s['image_height'],lon=lon,lat=lat,dist_to_shore_m=shore(s,r,c),confidence=conf,evidence_visual=note,split='test',decision='exported' if k else 'withheld',crop=f'crops/{i}.png',temporal_support='Paired RGB preview '+x['neighbor']+'; see evidence note.',flags=[] if conf=='high' else [note],rf_overlay_hint=None,weak_rule_agreement=None,annotator='codex-assisted (AI) — requires human verification',timestamp=datetime.datetime.now().astimezone().isoformat(),**{'class':k})
 for radius in [1,2]:
  ar=a[r-radius:r+radius+1,c-radius:c+radius+1];exg=2*ar[:,:,1]-ar[:,:,0]-ar[:,:,2]
  for key,arr in [('rgb',ar),('brightness',ar.mean(2)),('saturation',(ar.max(2)-ar.min(2))/np.maximum(ar.max(2),1)),('exg',exg)]:
   for stat,fn in [('mean',np.mean),('std',np.std)]:x[f'{key}_{stat}_{2*radius+1}x{2*radius+1}']=fn(arr,axis=(0,1)).round(2).tolist()
 x['exg']=x['exg_mean_3x3']
accepted=[x for x in rows if x['decision']=='exported']
with sync_playwright() as pw:
 ctx=pw.chromium.launch_persistent_context(str(T/'production_profile'),headless=True,offline=True,args=['--no-sandbox'],viewport={'width':1440,'height':900});p=ctx.new_page();p.goto((T/'dashboard/index.html').as_uri());p.locator('[data-page=label]').click()
 read=lambda:p.evaluate("JSON.parse(localStorage.getItem('aquasat-hand-labels-v1')||'[]')")
 assert not read()
 for idx,x in enumerate(accepted):
  p.locator('#label-lake').select_option(label=x['lake']);p.locator('#label-scene').select_option(label=x['date']+' · '+x['scene_id']);p.wait_for_function('d=>labelScene.date===d && labelImg.complete && labelImg.naturalWidth>0 && stretched!==null',arg=x['date'])
  p.locator('#label-class').select_option(label=x['class']);p.locator('#label-split').select_option('test')
  st=p.locator('#image-stage');pt=p.evaluate('([r,c])=>({x:labelOffset.x+(c+.5)*labelScale,y:labelOffset.y+(r+.5)*labelScale})',[x['row'],x['col']]);st.click(position=pt)
  saved=read();assert len(saved)==idx+1 and saved[-1]=={k:x[k] for k in saved[-1]},(saved,x);dump('localstorage_backup.json',saved);p.screenshot(path=T/'screenshots'/f'{x["lake"]}-{x["date"]}.png')
 with p.expect_download() as info:p.locator('#export-labels').click()
 info.value.save_as(T/'aquasat-labels-YOUR_NAME-2026-12-08-RAW.json');ctx.close()
dump('aquasat-labels-enriched.json',dict(format='aquasat-labels-v1',README='Sidecar for review only; do not place in labels/ until P0 scene-id fix.',labels=accepted))
(T/'annotation_ledger.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8');table('revised/annotation_ledger.csv',rows);table('revised/uncertain_annotations.csv',[x for x in rows if x['confidence']!='high'])

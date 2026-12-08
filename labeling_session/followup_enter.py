from prepare import *
import datetime,shutil
from playwright.sync_api import sync_playwright
T=S/'followup';rows=json.loads((T/'candidates.json').read_text())
old=json.loads((S/'revised/aquasat-labels-enriched.json').read_text(encoding='utf8'))['labels']
for x in old:
 x['crop']='../revised/'+x['crop'];x['id']='prior-'+str(x['id'])
notes={}
def accept(ids,k,level,note):
 for i in ids:notes[i]=(k,level,note)
accept([1,2,3],'Open water','high','Deep blue/teal contiguous eastern basin, away from the distinct vegetated margin; adjacent acquisition cloud-obscured.')
accept([7,8,9,10],'Open water','high','Continuous dark interior north of the island; center is smooth with no bank or mat edge. Neighbor largely clipped.')
accept([13,14,15],'Open water','high','Continuous navy-black lake interior south of the island; no bright cloud at target center. Adjacent date is cloud-obscured.')
accept([18,19],'Open water','high','Dark blue-black patch in broad continuous lake interior; no sharp shore or plant texture at center.')
accept([23,24,25],'Open water','high','Muted dark teal lake interior; similarly dark on adjacent date, without a bright bank at center.')
accept([26,28,34,35],'Algal bloom','medium','Smooth green discoloration over a broad interior surface, lacking distinct mat edges. Aquatic vegetation remains an alternative.')
accept([43],'Turbid water','medium','Continuous ochre-brown interior, without sharp green mat texture at center. Shallow bottom or pigment-dependent color stretch is an alternative.')
def dump(name,value):(T/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
for x in rows:
 s=next(s for s in sc if s['lake']==x['lake'] and s['date']==x['date']);r,c=x['row'],x['col'];a=np.array(im(s),dtype=float);lon,lat=location(s,r,c)
 k,conf,note=notes.get(x['id'],(None,'low','RGB appearance does not distinguish surface classes reliably.'))
 i=x['id']
 if i not in notes:
  note='Dark, bright-edge or mixed patch; shadow, bottom and open water unresolved.' if i<26 else 'Mixed or strongly stretched RGB colors: vegetation, discoloration, cloud or glint unresolved.'
 x.update(image_width=s['image_width'],image_height=s['image_height'],lon=lon,lat=lat,dist_to_shore_m=shore(s,r,c),confidence=conf,evidence_visual=note,split='test',decision='exported' if k else 'withheld',crop=f'crops/{i}.png',temporal_support='Paired RGB preview '+x['neighbor']+'; see evidence note.',flags=[] if conf=='high' else [note],rf_overlay_hint=None,weak_rule_agreement=None,annotator='codex-assisted (AI) — requires human verification',timestamp=datetime.datetime.now().astimezone().isoformat(),**{'class':k})
 for radius in [1,2]:
  ar=a[r-radius:r+radius+1,c-radius:c+radius+1];exg=2*ar[:,:,1]-ar[:,:,0]-ar[:,:,2]
  for key,arr in [('rgb',ar),('brightness',ar.mean(2)),('saturation',(ar.max(2)-ar.min(2))/np.maximum(ar.max(2),1)),('exg',exg)]:
   for stat,fn in [('mean',np.mean),('std',np.std)]:x[f'{key}_{stat}_{2*radius+1}x{2*radius+1}']=fn(arr,axis=(0,1)).round(2).tolist()
 x['exg']=x['exg_mean_3x3']
rows=old+rows
accepted=[x for x in rows if x['decision']=='exported']
(T/'screenshots').mkdir(exist_ok=True)
with sync_playwright() as pw:
 ctx=pw.chromium.launch_persistent_context(str(S/'revised/production_profile'),headless=True,offline=True,args=['--no-sandbox'],viewport={'width':1440,'height':900});p=ctx.new_page();p.goto((S/'revised/dashboard/index.html').as_uri());p.locator('[data-page=label]').click()
 read=lambda:p.evaluate("JSON.parse(localStorage.getItem('aquasat-hand-labels-v1')||'[]')")
 assert read()==[{k:x[k] for k in ('lake','date','scene_id','row','col','class','split')} for x in old]
 for idx,x in enumerate(accepted[len(old):],start=len(old)):
  p.locator('#label-lake').select_option(label=x['lake']);p.locator('#label-scene').select_option(label=x['date']+' · '+x['scene_id']);p.wait_for_function('d=>labelScene.date===d && labelImg.complete && labelImg.naturalWidth>0 && stretched!==null',arg=x['date'])
  p.locator('#label-class').select_option(label=x['class']);p.locator('#label-split').select_option('test')
  st=p.locator('#image-stage');pt=p.evaluate('([r,c])=>({x:labelOffset.x+(c+.5)*labelScale,y:labelOffset.y+(r+.5)*labelScale})',[x['row'],x['col']]);st.click(position=pt)
  saved=read();assert len(saved)==idx+1 and saved[-1]=={k:x[k] for k in saved[-1]},(saved,x);dump('localstorage_backup.json',saved);p.screenshot(path=T/'screenshots'/f'{x["lake"]}-{x["date"]}.png')
 with p.expect_download() as info:p.locator('#export-labels').click()
 info.value.save_as(T/'aquasat-labels-YOUR_NAME-2026-12-08-RAW.json');ctx.close()
dump('aquasat-labels-enriched.json',dict(format='aquasat-labels-v1',README='Sidecar for review only; do not place in labels/ until P0 scene-id fix.',labels=accepted))
(T/'annotation_ledger.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8');table('followup/annotation_ledger.csv',rows);table('followup/uncertain_annotations.csv',[x for x in rows if x['confidence']!='high'])

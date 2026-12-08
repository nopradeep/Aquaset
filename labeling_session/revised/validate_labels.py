"""Validate production dashboard export and its review evidence; run from any directory."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepare import *
S=Path(__file__).resolve().parent
import argparse
keys='lake date scene_id row col class split'.split()
classes=list(D['coverage'][0]['coverage'])
parser=argparse.ArgumentParser()
parser.add_argument('raw',type=Path,nargs='?',default=next(S.glob('*RAW.json')))
args=parser.parse_args()
errors=[];warnings=[]
def fail_constant(s):raise ValueError('nonfinite '+s)
def records(path):
 try:
  data=json.loads(path.read_text(encoding='utf8'),parse_constant=fail_constant)
  if data.get('format')!='aquasat-labels-v1' or not isinstance(data.get('labels'),list):raise ValueError('bad format or labels')
  return data['labels']
 except (AttributeError,ValueError,OSError) as ex:errors.append(str(ex));return []
def shared(rows):return [[row.get(k) for k in keys] if isinstance(row,dict) else None for row in rows]
raw=records(args.raw);side=records(S/'aquasat-labels-enriched.json');backup=json.loads((S/'localstorage_backup.json').read_text())
ledger=[r for r in map(json.loads,(S/'annotation_ledger.jsonl').read_text(encoding='utf8').splitlines()) if r['decision']=='exported']
for label,source in [('sidecar',side),('ledger',ledger),('backup',backup)]:
 if shared(raw)!=shared(source):errors.append('mismatch: '+label)
windows=collections.defaultdict(list);owners={};counts=collections.Counter();lakes=collections.Counter()
for i,v in enumerate(raw):
 try:
  if not isinstance(v,dict) or not all(k in v for k in keys):raise ValueError('missing keys')
  l,d,sid,r,c,k,split=[v[key] for key in keys]
  if not all(type(x) is str and x.strip() for x in (l,d,sid,split)):raise ValueError('identity/split type')
  if type(k) is int and k in range(5):k=classes[k]
  if k not in classes or split not in ('train','test') or type(r)!=int or type(c)!=int:raise ValueError('schema')
  if split=='train':warnings.append('train at '+str(i))
  s=next((s for s in sc if (s['lake'],s['date'],s['scene_id'])==(l,d,sid)),None)
  if s is None:raise ValueError('unknown lake/date/acquisition')
  if owners.setdefault(sid,l)!=l:raise ValueError('cross-lake acquisition reuse')
  siblings=sorted({x['lake'] for x in sc if x['scene_id']==sid and x['lake']!=l})
  if siblings:warnings.append(f'{sid}: legacy loader also targets {siblings}')
  img=im(s)
  if img.size!=(s['image_width'],s['image_height']) or not (0<=r<img.height and 0<=c<img.width):raise ValueError('raster bounds/dimensions')
  if shore(s,r,c)<30 or not any(img.getpixel((c,r))):raise ValueError('outside, near shore or black')
  for rr,cc,kk in windows[l,d]:
   if (rr,cc)==(r,c):raise ValueError('duplicate' if kk==k else 'conflicting classes')
   if math.hypot(rr-r,cc-c)<(4 if l in ('Sankey Tank','Kaikondrahalli') else 8):warnings.append('spacing '+str(i))
  windows[l,d].append((r,c,k));counts[k]+=1;lakes[l]+=1
  patch=img.crop((c-8,r-8,c+9,r+9)).resize((136,136),Image.Resampling.NEAREST);ImageDraw.Draw(patch).rectangle((64,64,71,71),outline='magenta');patch.save(S/'validation_overlays'/f'{i}.png')
 except (ValueError,TypeError,OSError) as e:errors.append(f'row {i}: {e}')
warnings.extend(l+' <4 points' for l in D['lakes'] if lakes[l]<4);warnings.extend(k+' <5 points' for k in classes if counts[k]<5)
report=dict(errors=errors,warnings=sorted(set(warnings)),exported=len(raw),per_lake=dict(lakes),per_class=dict(counts),per_window={str(k):len(v) for k,v in windows.items()},confidence=dict(collections.Counter(x.get('confidence') for x in side)),geometry='Linear pixel-center mapping from geographic bounds; not an exact projected affine transform. Sub-pixel offsets possible.')
(S/'validation_report.json').write_text(json.dumps(report,indent=2));(S/'validation_report.md').write_text(('# FAIL' if errors else '# PASS: export consistency only')+'\n\n'+str(len(raw))+' exported. See validation_overlays for pixel-center markers.\n\n'+'\n'.join('- '+v for v in errors+warnings))
sys.exit(bool(errors))

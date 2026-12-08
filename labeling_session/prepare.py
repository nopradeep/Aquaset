from pathlib import Path
import csv,json,sys,collections,math
from PIL import Image,ImageDraw
import numpy as np
S=Path(__file__).resolve().parent
R=S.parent
sys.path.insert(0,str(S/'deps'))
from pyproj import Transformer
from shapely.geometry import shape,Point
from shapely.ops import transform
D=json.loads((R/'dashboard/data.js').read_text(encoding='utf8').split('=',1)[1].strip().rstrip(';'))
sc=D['scenes']
def table(name,rows):
 with (S/name).open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def im(s):return Image.open(R/'dashboard'/s['true_color_png']).convert('RGB')
def location(s,r,c):
 w,b,e,n=s['bounds'];return w+(c+.5)*(e-w)/s['image_width'],n-(r+.5)*(n-b)/s['image_height']
project=Transformer.from_crs(4326,32643,always_xy=True).transform
polys={p['lake']:transform(project,shape(p['geometry'])) for p in D['lake_outlines']}
def shore(s,r,c):
 p=Point(project(*location(s,r,c)));g=polys[s['lake']];return g.boundary.distance(p)*(1 if g.contains(p) else -1)
if __name__=='__main__':
 for folder in ['crops','contact_sheets','screenshots','probes','validation_overlays']:(S/folder).mkdir(exist_ok=True)
 table('scene_catalog.csv',[{**{k:s[k] for k in ['lake','date','scene_id','cloud_cover_pct','water_pixels','valid_pixels','image_width','image_height','adaptive_path']},'png_exists':(R/'dashboard'/s['true_color_png']).is_file(),'dimensions_match':im(s).size==(s['image_width'],s['image_height'])} for s in sc])
 ids=collections.defaultdict(list)
 for s in sc:ids[s['scene_id']].append(s['lake'])
 table('shared_ids.csv',[dict(scene_id=k,lakes=';'.join(v),count=len(v)) for k,v in ids.items()])
 plan=[];used=set();ws=[];overview=Image.new('RGB',(600,18*80))
 for lake,counts in zip(D['lakes'],[[3,3,2],[3,3,2],[3,3],[3,3],[3,3],[3,2],[3,2],[3,3]]):
  scenes=[s for s in sc if s['lake']==lake]
  for i,count in enumerate(counts):
   options=[s for s in scenes if s['date'] not in used and s['water_pixels']>=20]
   target=[2019,2026,2023][i];s=min(options,key=lambda x:(x['cloud_cover_pct']>15,abs(int(x['date'][:4])-target),-x['water_pixels']))
   used.add(s['date']);prefix=Path(s['true_color_png']).stem;plan.append({k:s[k] for k in ['lake','date','scene_id']}|{'target':count})
   img=im(s);grid=img.resize((img.width*2,img.height*2),Image.Resampling.NEAREST);draw=ImageDraw.Draw(grid)
   for x in range(0,img.width,20):draw.line((x*2,0,x*2,grid.height),fill='gray');draw.text((x*2,0),str(x))
   for y in range(0,img.height,20):draw.line((0,y*2,grid.width,y*2),fill='gray');draw.text((0,y*2),str(y))
   grid.save(S/'contact_sheets'/f'{prefix}.png')
   pts=[];a=np.array(img);j=scenes.index(s);neighbor=scenes[j-1 if j else 1];other=im(neighbor)
   pool=[(r,c,shore(s,r,c)) for r in range(3,img.height-3,4) for c in range(3,img.width-3,4) if a[r,c].max()>0];pool=[p for p in pool if p[2]>=30]
   for k in range(count):
    if not pool:break
    r,c,d=max(pool,key=lambda p:min([p[2]/10]+[math.hypot(p[0]-y,p[1]-x) for y,x in pts]));pts.append((r,c));pool=[p for p in pool if math.hypot(p[0]-r,p[1]-c)>=8]
    box=(c-8,r-8,c+9,r+9);crop=Image.new('RGB',(272,160));croppath=f'crops/{prefix}_{r}_{c}.png'
    for z,pic in enumerate([img,other]):
     tile=pic.crop(box).resize((136,136),Image.Resampling.NEAREST);crop.paste(tile,(136*z,0))
    ImageDraw.Draw(crop).text((1,138),f'{r},{c} {s["date"]}       {neighbor["date"]}')
    crop.save(S/croppath);row=dict(id=len(ws)+1,**plan[-1],row=r,col=c,dist_to_shore_m=round(d,1),crop=croppath,neighbor=neighbor['date'],confidence='',**{'class':''})
    for radius in [1,2]:
     ar=a[r-radius:r+radius+1,c-radius:c+radius+1].astype(float);m=ar.mean(2);sat=(ar.max(2)-ar.min(2))/np.maximum(ar.max(2),1);ex=2*ar[:,:,1]-ar[:,:,0]-ar[:,:,2]
     for key,arr in [('rgb',ar),('brightness',m),('saturation',sat),('exg',ex)]:
      for stat,fn in [('mean',np.mean),('std',np.std)]:row[f'{key}_{stat}_{radius*2+1}x{radius*2+1}']=fn(arr,axis=(0,1)).round(2).tolist()
    ws.append(row);tile=crop.resize((136,80));overview.paste(tile,(k*180,(len(plan)-1)*80));ImageDraw.Draw(overview).text((k*180+137,(len(plan)-1)*80),str(row['id']))
 table('sampling_plan.csv',plan);table('human_labeling_worksheet.csv',ws);overview.save(S/'overview.png')

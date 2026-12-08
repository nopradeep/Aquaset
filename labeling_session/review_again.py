from prepare import *
from scipy.ndimage import uniform_filter
import shapely, shutil
T=S/'revised';T.mkdir(exist_ok=True)
for folder in ['dashboard','screenshots','crops','validation_overlays','contact_sheets']:(T/folder).mkdir(exist_ok=True)
shutil.copytree(R/'dashboard',T/'dashboard',dirs_exist_ok=True)
p=T/'dashboard/index.html';t=p.read_text(encoding='utf8')
t=t.replace('function showLabelScene(){const rows=labelRows();','function showLabelScene(refreshDates=true){const rows=labelRows();if(refreshDates) ').replace("onchange=()=>{stretched=null;showLabelScene()};$('show-points')","onchange=()=>{stretched=null;showLabelScene(false)};$('show-points')").replace("x=>x.scene_id===$('compare-date').value","x=>x.lake===$('compare-lake').value&&x.scene_id===$('compare-date').value").replace('l=>l.scene_id===labelScene.scene_id','l=>l.lake===labelScene.lake&&l.date===labelScene.date&&l.scene_id===labelScene.scene_id').replace('z.scene_id===item.scene_id','z.lake===item.lake&&z.date===item.date&&z.scene_id===item.scene_id');p.write_text(t,encoding='utf8')
used=set();rows=[];plan=[];sheet=Image.new('RGB',(750,18*126));draw=ImageDraw.Draw(sheet)
for lake,counts in zip(D['lakes'],[[3,3,2],[3,3,2],[3,3],[3,3],[3,3],[3,2],[3,2],[3,3]]):
 scenes=[s for s in sc if s['lake']==lake];choices=[]
 for s in scenes:
  a=np.array(im(s));rr,cc=np.mgrid[3:a.shape[0]-3:2,3:a.shape[1]-3:2];lon,lat=location(s,rr,cc);x,y=project(lon,lat);ok=shapely.contains_xy(polys[lake].buffer(-31),x,y);usable=np.all(a.max(2)>4,axis=0) if False else uniform_filter((a.max(2)>5).astype(float),size=5)>.99
  coords=list(zip(rr[ok&usable[rr,cc]].tolist(),cc[ok&usable[rr,cc]].tolist()));choices.append((s,coords))
 for j,count in enumerate(counts):
  year=[2020,2026,2023][j];options=[(s,pts) for s,pts in choices if pts and s['scene_id'] not in used]
  if not options:continue
  s,pts=min(options,key=lambda z:(z[0]['cloud_cover_pct']>15,not (int(z[0]['date'][:4]) in (range(2019,2022) if j==0 else range(2025,2027) if j==1 else range(2022,2025))),-min(len(z[1]),300),abs(int(z[0]['date'][:4])-year)))
  used.add(s['scene_id']);idx=len(plan);plan.append(dict(lake=lake,date=s['date'],scene_id=s['scene_id'],target=count));a=im(s);chosen=[];n=scenes.index(s);neighbor=scenes[n-1 if n else 1];other=im(neighbor)
  thumb=a.copy();thumb.thumbnail((240,100));sheet.paste(thumb,(0,idx*126));draw.text((0,idx*126+101),lake+' '+s['date'])
  while pts and len(chosen)<count:
   r,c=max(pts,key=lambda q:min([shore(s,*q)/10]+[math.dist(q,z) for z in chosen]));chosen.append((r,c));pts=[q for q in pts if math.dist(q,(r,c))>=8]
   box=(c-8,r-8,c+9,r+9);tile=Image.new('RGB',(272,150))
   for k,img in enumerate([a,other]):tile.paste(img.crop(box).resize((136,136),Image.Resampling.NEAREST),(k*136,0))
   i=len(rows)+1;ImageDraw.Draw(tile).text((1,137),f'{i}: row {r} col {c}; neighbor {neighbor["date"]}');tile.save(T/'crops'/f'{i}.png');xx=245+(len(chosen)-1)*165;sheet.paste(tile.resize((160,88)),(xx,idx*126));draw.text((xx,idx*126+88),str(i));rows.append(dict(id=i,**plan[-1],row=r,col=c,neighbor=neighbor['date']))
  grid=a.resize((a.width*2,a.height*2),Image.Resampling.NEAREST);g=ImageDraw.Draw(grid)
  for x in range(0,a.width,20):g.line((2*x,0,2*x,grid.height),fill='gray');g.text((2*x,0),str(x))
  for y in range(0,a.height,20):g.line((0,2*y,grid.width,2*y),fill='gray');g.text((0,2*y),str(y))
  grid.save(T/'contact_sheets'/f'{lake}-{s["date"]}.png')
sheet.save(T/'review.png');table('revised/sampling_plan.csv',plan);(T/'candidates.json').write_text(json.dumps(rows))

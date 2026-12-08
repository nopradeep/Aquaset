from prepare import *
T=S/'followup';(T/'crops').mkdir(exist_ok=True)
old=json.loads((S/'revised/aquasat-labels-enriched.json').read_text(encoding='utf8'))['labels'];rows=[]
# Regions in the 196 x 70 overview thumbnails, not model predictions.
zones=[('Bellandur',3,(145,27,172,43),3),('Bellandur',3,(62,36,112,51),3),('Madiwala',1,(105,10,157,29),4),('Madiwala',1,(55,40,117,52),2),('Kaikondrahalli',7,(63,28,143,49),5),('Agara',9,(36,13,130,30),4),('Sankey Tank',2,(26,13,91,51),4),('Hebbal',0,(65,28,164,54),5),('Ulsoor',8,(62,27,151,50),3),('Ulsoor',26,(50,23,155,51),4),('Varthur',17,(93,20,158,43),4),('Varthur',19,(34,40,82,55),4),('Bellandur',21,(130,23,173,48),3),('Hebbal',28,(51,27,153,52),3)]
for lake,j,(x0,y0,x1,y1),num in zones:
 scenes=[s for s in sc if s['lake']==lake];s=scenes[j];a=im(s);other=im(scenes[j-1 if j else 1]);w,h=a.size
 pts=[(r,c) for r in range(max(3,int(y0*h/70)),min(h-3,int(y1*h/70)),2) for c in range(max(3,int(x0*w/196)),min(w-3,int(x1*w/196)),2) if shore(s,r,c)>=31 and min(np.array(a.crop((c-1,r-1,c+2,r+2))).max(2).flat)>2]
 prev=[(v['row'],v['col']) for v in old+rows if v['lake']==lake and v['date']==s['date']]
 for k in range(num):
  pts=[p for p in pts if all(math.dist(p,q)>=8 for q in prev)]
  if not pts:break
  r,c=max(pts,key=lambda p:min([shore(s,*p)/10]+[math.dist(p,q) for q in prev]));prev.append((r,c));i=len(rows)+1;box=(c-8,r-8,c+9,r+9);tile=Image.new('RGB',(160,88))
  for n,img in enumerate([a,other]):tile.paste(img.crop(box).resize((80,80),Image.Resampling.NEAREST),(n*80,0))
  tile.save(T/'crops'/f'{i}.png');rows.append(dict(id=i,lake=lake,date=s['date'],scene_id=s['scene_id'],row=r,col=c,neighbor=scenes[j-1 if j else 1]['date']))
m=Image.new('RGB',(680,math.ceil(len(rows)/4)*105));d=ImageDraw.Draw(m)
for v in rows:
 i=v['id'];x=(i-1)%4*170;y=(i-1)//4*105;m.paste(Image.open(T/'crops'/f'{i}.png'),(x,y));d.text((x,y+82),str(i)+' '+v['lake'])
m.save(T/'pairs.png');(T/'candidates.json').write_text(json.dumps(rows))

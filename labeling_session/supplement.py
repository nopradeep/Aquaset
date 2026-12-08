from prepare import *
from PIL import ImageDraw
import csv
plan=list(csv.DictReader((S/'sampling_plan.csv').open()));ws=list(csv.DictReader((S/'human_labeling_worksheet.csv').open()))
for x in ws:
 path=S/x['crop'];img=Image.open(path);d=ImageDraw.Draw(img)
 for origin in (0,136):
  for i in [0,8,16]:
   xx=origin+i*8+4;yy=i*8+4
   d.line((xx,132,xx,135),fill='white');d.line((origin,yy,origin+3,yy),fill='white')
 d.text((2,149),'center col '+x['col']+'   center row '+x['row'],fill='white');img.save(path)
summary=[]
for lake in D['lakes']:
 v=[x for x in sc if x['lake']==lake]
 summary.append(dict(lake=lake,baseline_mean_pct=np.mean([s['baseline_candidate_pct_water'] for s in v]),adaptive_mean_pct=np.mean([s['otsu_candidate_pct_water'] for s in v]),baseline_proxy=sum(s['baseline_open_water_false_positive_proxy_pixels'] for s in v),adaptive_proxy=sum(s['otsu_open_water_false_positive_proxy_pixels'] for s in v)))
table('per_lake_thresholds.csv',summary)
ratio=[(s['bounds'][2]-s['bounds'][0])*math.cos(math.radians(s['bounds'][1]))/(s['bounds'][3]-s['bounds'][1])/(s['image_width']/s['image_height']) for s in sc]
print('bounds aspect / PNG aspect corrected for latitude:',min(ratio),max(ratio));print(summary[1],summary[3])

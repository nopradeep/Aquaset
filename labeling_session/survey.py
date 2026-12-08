from prepare import *
T=S/'followup';T.mkdir(exist_ok=True)
for group in range(4):
 sheet=Image.new('RGB',(1000,12*88))
 for li,l in enumerate(D['lakes'][group*2:group*2+2]):
  for j,s in enumerate(v for v in sc if v['lake']==l):
   x=j%5*200;y=(li*6+j//5)*88;sheet.paste(im(s).resize((196,70)),(x,y));ImageDraw.Draw(sheet).text((x,y+70),f'{l} {j}: {s["date"]}')
 sheet.save(T/f'grid{group}.jpg')

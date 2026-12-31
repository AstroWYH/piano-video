import os,io,json,contextlib,math
from pathlib import Path
import render as r
from training import goals,units,sig
from argparse import Namespace
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from PIL import Image,ImageOps
out=Path('scores/pop30-v2.1.pdf')
out.parent.mkdir(exist_ok=True)
c=Canvas(str(out),pagesize=A4,pageCompression=1)
c.setTitle('流行钢琴30练 · 2.1 精修版');c.setAuthor('晚上学音乐')
W,H=A4
for name,file in [('text','msyh.ttc'),('bold','msyhbd.ttc'),('song','simkai.ttf')]:
 fm.registerFont(TTFont(name,str(Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'/file),subfontIndex=0))
ink='#172e37';teal='#007a80';muted='#52666f';line='#bfcfcd';ochre='#b1451a';blue='#006b81'
def write(x,y,s,size=9,color=ink,font='text',align='left',limit=0):
 s=str(s)
 if limit:size=min(size,size*limit/max(.01,fm.stringWidth(s,font,size)))
 c.setFont(font,size);c.setFillColor(color)
 {'left':c.drawString,'right':c.drawRightString,'center':c.drawCentredString}[align](x,H-y,s)
def rule(y,x=32,x2=W-32,width=.5,color=line):
 c.setLineWidth(width);c.setStrokeColor(color);c.line(x,H-y,x2,H-y)
def page(n):
 c.setFillColor(teal);c.circle(39,H-31,6,stroke=0,fill=1)
 c.setFillColor('#ffffff');c.circle(41.6,H-28.7,5.3,stroke=0,fill=1)
 write(51,34,'晚上学音乐',9,ink,'bold')
 write(W-32,34,'流行钢琴30练    /    2.1 精修版',9,teal,'bold','right')
 rule(44)
 c.bookmarkPage('lesson'+str(n))
 if n:
  c.linkAbsolute('', 'lesson0',(29,H-46,151,H-17),thickness=0)
  write(32,816,'左手指法',8,blue,'bold')
  write(82,816,'右手指法',8,ochre,'bold')
  write(136,816,'从低音读到高音，+ 表示同时按下',8,muted)
  write(W-78,816,'返回目录',8,teal,'bold','right')
  c.linkAbsolute('','lesson0',(W-125,H-820,W-70,H-801),thickness=0)
  write(W-32,817,f'{n:02}',11,ink,'Helvetica-Bold','right')
 else:write(32,816,'每练一页    /    点击曲名跳转    /    练习速度可自行放慢',9,muted)
 rule(801)
data=[json.loads(f.read_text(encoding='utf8')) for f in sorted(Path('assets').glob('pop-*.json'))]
page(0);c.addOutlineEntry('目录','lesson0')
write(30,98,'流行钢琴',38,ink,'song');write(190,98,'30',45,teal,'Times-Roman');write(237,98,'练',38,ink,'song')
write(W-32,96,'五线谱  /  双手指法  /  和弦  /  分段练习',10,muted,'text','right')
write(33,124,'先挑每页标出的几小节。能连续两次不间断地弹完，声音也符合自测要求，再接上下句。',10)
write(33,144,'1 指是拇指，5 指是小指。调号管所有八度，临时升降号通常只管本小节同八度的同名音。',10)
for i,d in enumerate(data):
 n=i+1;x=33+int(i>=15)*272;y=208+i%15*35
 if i%15==0:
  write(x,180,'曲名',9,teal,'bold');write(x+110,180,'练习重点',9,teal,'bold');rule(188,x,x+254)
 write(x,y,f'{n:02}',10,teal,'Helvetica-Bold')
 write(x+22,y,d['title'],12,ink,'bold',limit=82)
 write(x+110,y,d['focus'],8.4,muted,limit=144)
 c.linkAbsolute('','lesson'+str(n),(x,H-y-9,x+254,H-y+16),thickness=0)
 rule(y+13,x,x+254,.25)
write(33,745,'试弹路线',11,teal,'bold')
write(98,745,'03  保持音     /     09  黑键     /     15  大跨度     /     23  声部     /     30  综合',10)
write(33,768,'左手跑动',11,teal,'bold')
for j,(num,txt) in enumerate([(6,'06 起步'),(14,'14 换位'),(19,'19 四拍'),(21,'21 降号'),(26,'26 八拍'),(30,'30 合手')]):
 xx=98+77*j
 write(xx,768,txt,10,teal,'bold')
 c.linkAbsolute('','lesson'+str(num),(xx,H-775,xx+62,H-755),thickness=0)
write(33,789,'大跨度可以先弹落点。八度够不到时，先保留上方旋律，不必勉强张手。',9,muted)
c.showPage()
gaps=[]
for n,d in enumerate(data,1):
 a,z,test,guide=goals[n-1]
 page(n);c.addOutlineEntry(f"{n:02}  "+d['title'],'lesson'+str(n))
 write(32,80,f'{n:02}',29,teal,'Times-Bold')
 write(73,80,d['title'],26,ink,'song')
 write(W-32,66,units[(n-1)//6]+'    /    '+d['focus'],10,ink,'bold','right')
 tempo='每分钟 48 个大拍' if n==16 else f"每分钟 {d['bpm']} 拍"
 write(W-32,84,sig(d)+'    ·    '+tempo+('    ·    '+d.get('pedal_note','每小节换踏板') if d.get('bar_pedal') else ''),9,teal,'text','right')
 r.args=Namespace(bpm=None,clean=False,print_rows=[])
 r.load_score(d);r.PAPER=(255,255,255)
 with contextlib.redirect_stdout(io.StringIO()):r.layout()
 step=min(116,636/r.rows);scale=(W-43)/1920
 for k,row in enumerate(r.args.print_rows):
  y=100+k*step+(step-68)/2
  x=lambda v:21.5+scale*v
  # Keep low ledger lines, beams and stems out of both fingering lanes.
  left,top,right,bottom=ImageOps.invert(row).getbbox()
  band=63 if r.rows==9 else 66
  high=11.0
  low=band-6.9
  sy=min(scale/2,(low-high)/(bottom-top))
  offset=max(high-sy*top,min(low-sy*bottom,(scale/2-sy)*row.height/2))
  assert offset+top*sy>=high-.001 and offset+bottom*sy<=low+.001
  if sy < scale*.44:print('Tight row',n,k,round(sy*2/scale,2))
  crop=row.crop((0,top,row.width,bottom))
  c.drawImage(ImageReader(crop),x(0),H-y-offset-bottom*sy,1920*scale,(bottom-top)*sy)
  m0=4*k+1
  write(25,y+36,m0,7,muted,'Helvetica','right')
  labels={}
  for m in range(m0,m0+4):
   if 'chords' in d:write(x(r.edges[m][0]+(8 if m!=m0 else 28)),y+2,d['chords'][m-1],7.4,teal,'Helvetica-Bold')
   for e in r.measures[m]:
    if e['mid'] and not e.get('continuation'):labels.setdefault((m,e['h'],round(e['q'],6)),[]).append(e)
  ends=[0,0]
  for (m,h,q),grp in sorted(labels.items()):
   xx=x(sum(e['x'] for e in grp)/len(grp))
   label='+'.join(e['fg'] for e in sorted(grp,key=lambda e:e['mid']))
   # Centre the digits by the key, regardless of the stem direction.
   size=6.8 if len(grp)==1 else 6.35
   width=fm.stringWidth(label,'Helvetica-Bold',size)
   gaps.append((round(xx-width/2-ends[h],1),n,m,h,label))
   ends[h]=xx+width/2
   write(xx,y+(9 if not h else (63 if r.rows==9 else 66)),label,size,blue if h else ochre,'Helvetica-Bold','center')
 rule(742)
 write(32,763,f'第 {a}–{z} 小节',9,teal,'bold');write(123,763,test,10,ink,'bold',limit=437)
 write(32,784,'练法',9,teal,'bold');write(123,784,guide,9,muted,limit=437)
 c.showPage()
c.save()
print(out,out.stat().st_size,sorted(gaps)[:8])

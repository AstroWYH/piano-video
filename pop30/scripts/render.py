"""Render two-staff beginner piano exercises. Times are quarter-note units."""
from pathlib import Path
import argparse, functools, io, json, math, os, re, subprocess as sp, tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont
from scipy.signal import resample_poly,butter,sosfilt
from scipy.io import wavfile
import verovio, resvg_py

ROOT=Path(__file__).resolve().parents[1]
SR=44100
W,H=1920,1080
TOP,ROW=74,246
VISIBLE=3
KY=TOP+ROW*VISIBLE
PAPER=(253,252,248)
INK=(30,43,54)
COL=[(200,82,34),(0,113,135)]
LIGHT=[(255,161,103),(79,209,224)]
CC='Salamander Grand Piano V2, Alexander Holm, CC BY 3.0 https://creativecommons.org/licenses/by/3.0/ https://github.com/Tonejs/audio/tree/master/salamander (trimmed, transposed and mixed)'
SIG={'C':('', ''),'F':('1f','B'),'G':('1s','F'),'D':('2s','FC'),'A':('3s','FCG'),'Bb':('2f','BE'),'Eb':('3f','BEA')}
def mid(s):
 m=re.fullmatch(r'([A-G])([#b]?)([0-8])',s)
 if not m:raise ValueError('Unknown pitch '+s)
 return 12*(int(m[3])+1)+'C D EF G A B'.index(m[1])+{'':0,'#':1,'b':-1}[m[2]]
def load_score(path):
 global score,beats,rows,per,count,allnotes,measures,sec,order,groups,phrased
 score=path if isinstance(path,dict) else json.loads(path.read_text(encoding='utf-8-sig'))
 beats=Fraction(4*score['meter'][0],score['meter'][1])
 per=score.get('per_row',8);count=len(score['bars'])
 rows=math.ceil(count/per)
 sec=60/(args.bpm or score['bpm'])
 measures={};allnotes=[];groups={}
 order=list(range(1,count+1))
 if 'repeat' in score:
  a,b=score['repeat']
  if not 1<=a<=b<=count:raise ValueError('Invalid repeat')
  order[b:b]=order[a-1:b]
 for m,hands in enumerate(score['bars'],1):
  if len(hands)!=2:raise ValueError('Expected two staves')
  measures[m]=[]
  for layer,s in enumerate(hands+([score['inner'][str(m)]] if str(m) in score.get('inner',{}) else [])):
   h=layer%2
   start=0
   for j,t in enumerate(s.split()):
    if layer==2:j+=100
    fields=t.split('/')
    pitches=fields[0].split('+')
    dur=fields[1] if fields[0]!='R' else '1'
    if dur.endswith('t'):
     if dur!='8t':raise ValueError(t)
     val=Fraction(1,3)
    else:val=beats if fields[0]=='R' else Fraction(4,int(dur.strip('.')))*(Fraction(3,2) if dur.endswith('.') else 1)
    fingers=fields[2].split('+') if len(fields)>2 else ['']*len(pitches)
    group=groups[m,h,j]=[]
    for k,(p,f) in enumerate(zip(pitches,fingers,strict=True)):
     if f and f not in list('12345'):raise ValueError(t)
     ident=f'n{m}h{h}i{j}'+(f'c{k}' if len(pitches)>1 else '')
     e=dict(m=m,h=h,id=ident,p=p,fg=f,mid=mid(p) if p not in ['r','R'] else None,d=dur,q=float(start),layer=layer,dur=float(val),j=j)
     group.append(e);measures[m].append(e)
     if e['mid'] is not None:allnotes.append(e)
    start+=val
   if start!=beats:raise ValueError(f'Measure {m}, hand {h}: {start} != {beats}')
 phrased=set()
 for h,a,j,b,k in score.get('phrases',[]):
  if (a,h,j) not in groups or (b,h,k) not in groups:raise ValueError((h,a,j,b,k))
  phrased.update(t for t in groups if t[1]==h and (a,j)<=(t[0],t[2])<(b,k))
 for e in allnotes:
  m,h,j=e['m'],e['h'],e['j']
  lead=max((a,b) for a,b in score.get('melody',[[1,0]]) if a<=m)[1] in (h,2)
  e['lead']=lead and e['layer']!=2
  dur=e['dur']*sec
  off=dur-min(.036,.055*dur) if lead or e['dur']>1 else dur*.81
  if (m,h,j) in phrased or h in score.get('legato',[]):off=dur-.007
  if any([m,h,j]==sl[:3] for sl in score.get('slurs',[])):off=dur+.012
  next_notes=groups.get((m,h,j+1),groups.get((m+1,h,0),[]))
  if any(x['mid']==e['mid'] for x in next_notes):off=dur-min(.12,.17*dur)
  if next_notes and any(x['fg']==e['fg'] and x['mid']!=e['mid'] for x in next_notes):off=min(off,dur*.84)
  if [m,h,j] in score.get('detached',[]):off=dur*.57
  e['off']=e['q']+off/sec
 # One attack for each tied pair. Keep both noteheads in the visual timeline.
 for h,m in score.get('ties',[]):
  j=len(score['bars'][m-1][h].split())-1
  src,=groups[m,h,j]
  dst,=groups[m+1,h,0]
  if (src['mid'] is None or src['mid']!=dst['mid'] or src['fg']!=dst['fg']
      or src.get('held') or src.get('continuation') or dst.get('held')
      or any((a==m)!=(b==m+1) for a,b in zip(order,order[1:]))):
   raise ValueError(f'Invalid single tie: hand {h}, bar {m}')
  src['off']=float(beats)
  src['held']=dst['off']
  dst['continuation']=True
@functools.lru_cache(None)
def sample(p):
 bank={60:'C4',63:'Ds4',66:'Fs4',69:'A4',72:'C5',75:'Ds5',78:'Fs5'}
 k=min(bank,key=lambda k:abs(k-p))
 if abs(k-p)>12 and not 33<=p<48:raise ValueError('Add a piano sample near MIDI '+str(p))
 a=sp.check_output(['ffmpeg','-v','error','-i',ROOT/'assets'/'piano'/(bank[k]+'.mp3'),'-ar',str(SR),'-ac','2','-f','f32le','-'])
 x=np.frombuffer(a,dtype='<f4').reshape(-1,2)
 x=x[max(0,np.argmax(abs(x).max(axis=1)>.004)-70):]
 x=resample_poly(x,1000,round(1000*2**((p-k)/12)),axis=0)
 x=sosfilt(butter(2,9000,fs=SR,output='sos'),x,axis=0)
 return (x*.072/np.sqrt((x[:13000]**2).mean())).astype('f')
def make_audio():
 length=float(len(order)*beats)*sec+.73
 y=np.zeros((round(length*SR),2),'f')
 for bar,e in ((i,e) for i,m in enumerate(order) for e in measures[m] if e['mid'] is not None):
  if e.get('continuation'):continue
  i=round((bar*float(beats)+e['q'])*sec*SR)
  length=(e['off']-e['q']+e.get('held',0))*sec
  v=(1 if e['lead'] else .535)*(.9 if e['q'] else 1.015)
  if e['h']==1 and e['dur']==.25 and not e['lead']:v*=.88
  v*=score.get('dynamics',{}).get(str(e['m']),1)
  if score.get('pop'):
   chord=groups[e['m'],e['h'],e['j']]
   if len(chord)>1:
    v*=.91 if e is chord[-1] and e['h']==0 else .59
   if score['meter']==[6,8] and e['q']==1.5:v*=1.13
   elif e['q']%1:v*=.91
   if score.get('inner',{}).get(str(e['m'])) and e['layer']==2:v*=.84
   if e['h']==0 and e['dur']>=1.5 and e['lead']:v*=1.04
   if e['mid']<48:v*=1.12
   if score.get('bar_pedal') and e['m'] not in score.get('dry_bars',[]):
    # Release the damper just before each new bass. Key lights show fingers only.
    length=max(length,(float(beats)-e['q'])*sec-.065)
  x=sample(e['mid'])[:min(len(y)-i,round((length+.51)*SR))].copy()
  x*=np.exp(-np.maximum(0,np.arange(len(x))/SR-length)/.067)[:,None]
  y[i:i+len(x)]+=x*v*(np.array([.94,1]) if e['h']==0 else np.array([1,.94]))
 z=y.copy()
 for dt,v in [(.024,.08),(.041,.046),(.084,.025),(.111,.015),(.159,.009)]:
  j=round(SR*dt);z[j:]+=y[:-j,::-1]*v
 z[-5000:]*=np.linspace(1,0,5000)[:,None]
 return np.int16(z*(score.get('peak',27500)/np.max(abs(z))))
def accidentals(m,h):
 # Track written accidentals in sounding order for all voices of this staff.
 signature,letters=SIG[score.get('key','C')]
 seen={};notation={}
 for e in sorted((n for n in measures[m] if n['h']==h and n['mid']),key=lambda n:(n['q'],n['layer'])):
  p=e['p'];pos=(p[0],p[-1])
  val={'#':'s','b':'f','':'n'}[p[1:-1]]
  default=signature[-1] if p[0] in letters else 'n'
  change=seen.get(pos,default)!=val
  notation[e['id']]=(' accid="'+val+'"') if change else (' accid.ges="'+val+'"' if val!='n' else '')
  seen[pos]=val
 return notation

def xmlrow(start,end):
 a,b=score['meter']
 s='<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0"><meiHead><fileDesc><titleStmt><title>Exercise</title></titleStmt><pubStmt/></fileDesc></meiHead><music><body><mdiv><score>'
 s+=f'<scoreDef meter.count="{a}" meter.unit="{b}"'+(' meter.visible="false"' if start>1 else '')+'><staffGrp symbol="brace" bar.thru="true">'
 if 'solo' in score:s=s.replace(' symbol="brace"','')
 for j,c in enumerate(score['clefs'],1):
  if score.get('solo',j-1)!=j-1:continue
  sig,letters=SIG[score.get('key','C')]
  key=f' keysig="{sig}"' if sig else ''
  s+=f'<staffDef n="{j}" lines="5" clef.shape="{c}" clef.line="{2 if c=="G" else 4}"{key}/>'
 s+='</staffGrp></scoreDef><section>'
 for m in range(start,end+1):
  a,b=score.get('repeat',[0,0])
  if m>1 and (m-1)%per==0:s+='<sb/>'
  boundary='rptend' if m==b else 'end' if m==count else 'dbl' if m in score.get('breaks',[]) else 'single'
  left=' left="rptstart"' if m==a and a>1 else ''
  s+=f'<measure n="{m}" xml:id="m{m}" right="{boundary}"{left}>'
  for h in range(2):
   if score.get('solo',h)!=h:continue
   s+=f'<staff n="{h+1}">'
   notation=accidentals(m,h)
   two=h==0 and str(m) in score.get('inner',{})
   for voice in range(1,3 if two else 2):
    base=100*(voice-1)
    size=len((score['inner'][str(m)] if base else score['bars'][m-1][h]).split())
    s+=f'<layer n="{voice}">'
    # In 4/4 keep beams within each beat. Do not beam across rests or the middle of a bar.
    def beam(j):
     if not score.get('pop') or not 0<=j<size:return None
     e=groups[m,h,j+base][0]
     if e['mid'] is not None and e['dur']<=.5:return int(e['q']/1.5) if score['meter']==[6,8] else int(e['q'])
    for j in range(size):

     notes=groups[m,h,j+base]
     p=notes[0]['p'];d=notes[0]['d']
     if d=='8t':
      if abs(notes[0]['q']-round(notes[0]['q']))<1e-6:s+='<tuplet num="3" numbase="2" bracket.visible="true">'
      d='8'
     attr=f' dur="{d.strip(".")}"'+(' dots="1"' if '.' in d else '')
     if beam(j)!=None and beam(j)!=beam(j-1) and beam(j)==beam(j+1):s+='<beam>'
     if [m,h,j] in score.get('detached',[]):attr+=' artic="stacc"'
     if p=='R':s+=f'<mRest xml:id="{notes[0]["id"]}"/>';continue
     if p=='r':s+=f'<rest xml:id="{notes[0]["id"]}"'+attr+'/>';continue
     if len(notes)>1:s+='<chord'+attr+'>';attr=''
     for e in notes:
      p=e['p']
      acc=notation[e['id']]
      s+=f'<note xml:id="{e["id"]}" pname="{p[0].lower()}" oct="{p[-1]}"{attr}{acc}/>'
     if len(notes)>1:s+='</chord>'
     if beam(j)!=None and beam(j)!=beam(j+1) and beam(j)==beam(j-1):s+='</beam>'
     if notes[0]['d']=='8t' and abs(notes[0]['q']+1/3-round(notes[0]['q']+1/3))<1e-6:s+='</tuplet>'
    s+='</layer>'
   s+='</staff>'

  for h,bar in score.get('ties',[]):
   if m!=bar or m>=end:continue
   j=len(score['bars'][m-1][h].split())-1
   direction='below' if h else 'above'
   s+=f'<tie startid="#n{m}h{h}i{j}" endid="#n{m+1}h{h}i0" staff="{h+1}" curvedir="{direction}"/>'
  for bar,hand,j,k in score.get('slurs',[]):
   if m==bar:s+=f'<slur startid="#n{m}h{hand}i{j}" endid="#n{m}h{hand}i{k}" staff="{hand+1}"/>'
  for h,a,j,b,k in score.get('phrases',[]):
   if m!=a or b>end:continue
   startid=groups[a,h,j][0]['id'];endid=groups[b,h,k][0]['id']
   direction=score.get('curve','below' if h else 'above')
   s+=f'<slur startid="#{startid}" endid="#{endid}" staff="{h+1}" curvedir="{direction}"/>'
  s+='</measure>'
 return s+'</section></score></mdiv></body></music></mei>'
@functools.lru_cache(None)
def font(size,weight):
 names={'num':'arialbd.ttf','cn':'msyh.ttc','bold':'msyhbd.ttc','title':'STKAITI.TTF'}
 folder=Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'
 for path in [folder/names[weight],os.getenv('PIANO_FONT'),folder/'msyh.ttc',folder/'simhei.ttf',
              '/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']:
  if path and Path(path).is_file():return ImageFont.truetype(str(path),size)
 raise FileNotFoundError('Set PIANO_FONT to a Chinese .ttf or .ttc file')
def text(d,x,y,s,sz,col=INK,key='cn',anchor='mm'):
 d.text((round(x),round(y)),str(s),fill=col,font=font(sz,key),anchor=anchor)
def layout():
 global plots,edges
 plots=[];edges={}
 tk=verovio.toolkit()
 tk.setOptions(dict(pageWidth=2400,pageHeight=1000,breaks='none',pageMarginLeft=0,pageMarginRight=0,pageMarginTop=0,pageMarginBottom=0,adjustPageHeight=True,spacingStaff=10,spacingLinear=.785,spacingNonLinear=.478,footer='none',header='none',font='Bravura',mnumInterval=0))
 encoded='phrases' in score
 if encoded:
  tk.setOptions(dict(pageWidth=score.get('page_width',2750),pageHeight=score.get('page_height',5000),breaks='encoded',minLastJustification=0.0,spacingLinear=.51,spacingStaff=6,slurCurveFactor=.75))
  if rows==1:tk.setOptions(dict(breaks='none'))
  if not tk.loadData(xmlrow(1,count)):raise ValueError('engraving error')
  svg=tk.renderToSVG(1)
  systems=ET.fromstring(svg).findall('.//*[@class="system"]')
  if len(systems)!=rows:raise ValueError('Missing systems')
  ET.register_namespace('', 'http://www.w3.org/2000/svg')
  ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
 for r in range(rows):
  first=r*per+1;last=min(count,first+per-1)
  if encoded:
   g=systems[r]
   system=ET.tostring(g,encoding='unicode')
  else:
   if not tk.loadData(xmlrow(first,last)):raise ValueError('engraving error')
   svg=tk.renderToSVG(1)
   tree=ET.fromstring(svg)
   g=tree.find('.//*[@class="page-margin"]')
   system=svg[svg.index('<g class="page-margin"'):svg.rindex('</g>')+4]
  staves=g.findall('.//*[@class="staff"]')
  def xy(st,idx=0):
   return [int(z) for z in re.findall(r'-?\d+',list(st)[idx].attrib['d'])]
  left,top,_,_=xy(staves[0]);_,bot,right,_=xy(staves[-1],4)
  span=64 if 'solo' in score else (110 if encoded else 147)
  if score.get('pop'):span=120
  y0=(ROW-span)//2
  sy=span/(bot-top)
  width=1762 if last-first+1==per else min(1762,round(1762*(last-first+1.45)/per))
  if encoded:width=1762
  sx=width/(right-left)
  if 'solo' in score:
   span=max(54,min(70,round(sx*(bot-top))))
   y0=(ROW-span)//2
   sy=span/(bot-top)
  # Map MEI staff geometry to a constant three-system canvas.

  xx=lambda x:round(90+(x-left)*sx)
  yy=lambda y:round(y0+(y-top)*sy)
  ratio=sx/sy
  deco=[]
  for m in range(first,last+1):
   st=g.find(f'.//*[@id="m{m}"]')
   x,_,X,_=xy(st.find('.//*[@class="staff"]'))
   edges[m]=(xx(x),xx(X))
   for e in measures[m]:
    if e['mid'] is None:
     if score.get('solo',e['h'])==e['h']:
      rest=g.find('.//*[@id="'+e['id']+'"]//{*}use')
      if rest is not None:e['x']=xx(int(re.findall(r'-?\d+',rest.get('transform'))[0])+90)
     continue
    note=g.find('.//*[@id="'+e['id']+'"]')
    obj=note.find('.//*[@class="notehead"]')[0]
    ax,ay=map(int,re.findall(r'-?\d+',obj.get('transform'))[:2])
    e['x']=xx(ax+(156 if e['d']=='1' else 106));e['y']=yy(ay)
    if e['fg'] and not e.get('continuation') and e is groups[m,e['h'],e['j']][0]:deco.append(e)
  # Use the Verovio system as vector artwork and supersample it.
  defs=re.search(r'<defs.*?</defs>',svg,re.S)[0]
  system=re.sub(r'<g [^>]*class="mNum[^"]*".*?</g>','',system,flags=re.S)
  system=re.sub(r'<g [^>]*class="[^"]*placeholder[^"]*".*?</g>','',system,flags=re.S)
  doc=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="3840" height="{ROW*2}" viewBox="0 0 1920 {ROW}" color="#192838">{defs}<g transform="translate(90,{y0}) scale({sx},{sy}) translate({-left},{-top})" stroke="#192838" fill="#192838">{system}</g></svg>'
  b=resvg_py.svg_to_bytes(svg_string=doc,skip_system_fonts=True)
  im=Image.new('RGB',(W*2,ROW*2),PAPER)
  ov=Image.open(io.BytesIO(b));im.paste(ov,(0,0),ov)
  if hasattr(args,'print_rows'):args.print_rows.append(im.convert('L'))
  im=im.resize((W,ROW),Image.Resampling.LANCZOS)
  d=ImageDraw.Draw(im)
  allfg={}
  for e in deco:
   allfg.setdefault((e['m'],e['h'],round(e['q'],5)),[]).append(e)
  for notes in allfg.values():
   e=notes[0]
   grp=sorted([x for k in notes for x in groups[k['m'],k['h'],k['j']]],key=lambda x:x['mid'])
   fg=' + '.join(n['fg'] for n in grp)
   if score.get('pop'):fg='+'.join(n['fg'] for n in grp)
   ypos=(14,233) if encoded else (17,228)
   if 'solo' in score:ypos=(22,220)
   text(d,round(sum(n['x'] for n in grp)/len(grp)),ypos[e['h']],fg,24 if 'solo' in score else (21 if encoded else 22),COL[e['h']],'num')
  for m in range(first,last+1):
   offset=20 if m==score.get('repeat',[0])[0] and m>1 else 6
   if m==first:offset=-52
   number_y=123
   if score.get('pop') and m!=first:offset=-8;number_y=41
   if 'solo' in score and m!=first:number_y=30 if score['solo'] else 211
   text(d,edges[m][0]+offset,number_y,str(m),15,(103,115,122),'num','lm')
  if 'solo' in score:
   text(d,46,22,score['label'],21,INK,'bold','lm')
   d.line((46,ROW-1,W-46,ROW-1),fill=(230,230,225),width=1)
  if score.get('pop'):d.line((52,ROW-1,W-52,ROW-1),fill=(231,231,225),width=1)
  plots.append(np.asarray(im).copy())
  print(first,last,'scale',round(ratio,2),flush=True)


def grad(height,stops):
 return np.stack([np.interp(np.arange(height),[v[0] for v in stops],[v[1][j] for v in stops]) for j in range(3)],axis=-1)[:,None,:].astype('f')
def keylayout():
 global whites,wd,xkey
 mn=min(x['mid'] for x in allnotes);mx=max(x['mid'] for x in allnotes)
 keys=[p for p in range(21,109) if p%12 in (0,2,4,5,7,9,11)]
 i=max(0,keys.index(max(p for p in keys if p<=mn))-2)
 j=min(len(keys),keys.index(min(p for p in keys if p>=mx))+3)
 while j-i<score.get('white_keys',21) and j-i<len(keys):
  if i and (j==len(keys) or mn-keys[i]<=keys[j-1]-mx):i-=1
  else:j+=1
 whites=keys[i:j];wd=W/len(whites)
 xkey={p:round((a+.5)*wd) for a,p in enumerate(whites)}
 for l,r in zip(whites,whites[1:]):
  if r-l==2:xkey[l+1]=round((xkey[l]+xkey[r])/2)
@functools.lru_cache(maxsize=90)
def klavier(held):
 C=H-KY
 im=np.zeros((C,W,3),np.uint8)
 im[:]=[31,31,36]
 im[:21]=grad(21,[(0,(47,46,51)),(6,(25,26,31)),(11,(8,10,14)),(12,(129,46,44)),(15,(172,63,56)),(19,(73,22,23)),(20,(20,20,22))])
 active={mid:(h,f) for mid,h,f in held}
 for a,p in enumerate(whites):
  x=round(a*wd)+1;X=round((a+1)*wd)-1
  pressed=p in active
  y=C-(7 if pressed else 14)
  col=(242,240,231) if not pressed else LIGHT[active[p][0]]
  slab=grad(y,[(20,(109,107,104)),(33,(206,206,199)),(82,(244,243,236)),(164,(255,255,250)),(y-10,col),(y-3,col),(y-1,(159,155,152))])
  if pressed:
   light=np.array(LIGHT[active[p][0]])
   slab=grad(y,[(20,light*.32),(43,light*.78),(y-10,light*1.05),(y-1,light*.83)])
  d=np.minimum(np.arange(X-x),np.arange(X-x)[::-1])
  slab=slab[20:]*(1-.26*np.exp(-d/1.1))[None,:,None]
  im[20:y,x:X]=np.clip(slab,0,255)
  im[y:C,x+1:X-1]=grad(C-y,[(0,np.array(col)*.8),(C-y-1,np.array(col)*.52)])
  im[y-4:y-2,x+3:X-3]=np.minimum(255,np.array(col)*1.065)
 black=[p for p in xkey if p not in whites]
 for p in black:
  x=xkey[p];a=round(wd*.304);y=155 if p in active else 149
  patch=im[20:y+24,x-a-16:x+a+17]
  dh,dw=patch.shape[:2]
  dist=np.sqrt(np.maximum(0,np.abs(np.arange(dw)-dw//2)-a)[None,:]**2+np.maximum(0,np.arange(dh)[:,None]-dh+20)**2)
  patch[:]=patch*(1-.36*np.exp(-dist/6.3))[:,:,None]
  slab=grad(y,[(20,(12,14,17)),(114,(36,38,43)),(y-25,(28,30,34)),(y-22,(70,71,74)),(y-18,(22,21,23)),(y-2,(5,6,9))])
  if p in active:slab=slab*.26+np.array(LIGHT[active[p][0]])*.77
  im[20:y,x-a:x+a+1]=slab[20:]
  for dx,col in [(0,7),(1,11),(2,19),(3,56),(4,45),(5,38)]:
   im[20:y-20,x-a+dx]=[col,col+1,col+3]
   im[20:y-20,x+a-dx]=[col//2,col//2,col//2+1]
  cv2.line(im,(x-a,y-1),(x+a,y-1),(15,15,18),2,cv2.LINE_AA)
 obj=Image.fromarray(im);dr=ImageDraw.Draw(obj)
 for p,(h,f) in active.items():
  x=xkey[p];y=193 if p in whites else 102
  radius=min(24,round(wd*(.35 if p in whites else .25)))
  dr.ellipse([x-radius,y-radius,x+radius,y+radius],fill=COL[h],outline='white',width=2)
  if f:text(dr,x,y-1,f,round(radius*1.3),(255,255,255),'num')
 for p in whites:
  if p==60:text(dr,xkey[p],236,'中央 C',17,(98,101,101) if p not in active else INK,'bold')
 return np.asarray(obj)
@functools.lru_cache(None)
def header(tip, harmony=''):
 im=Image.new('RGB',(W,TOP),PAPER);d=ImageDraw.Draw(im)
 text(d,60,34,score['title'],43,INK,'title','lm')
 text(d,64+len(score['title'])*45,35,score['book'],21,(87,99,106),'bold','lm')
 if harmony:text(d,505,35,harmony,24,(0,111,118),'bold','lm')
 if tip:text(d,W/2,34,tip,27,(56,76,87),'bold')
 for x,h,txt in [(1370,1,'左手指法'),(1520,0,'右手指法')]:
  d.ellipse((x-8,26,x+8,42),fill=COL[h]);text(d,x+20,35,txt,22,COL[h],'bold','lm')
 text(d,1850,35,('大拍 '+str(round(40/sec))+' / 分' if score['meter']==[6,8] else '每分钟 '+str(round(60/sec))+' 拍'),22,INK,'bold','rm')
 d.line((58,67,W-58,67),fill=(222,221,216),width=2)
 return np.asarray(im)
def render(t):
 qtime=t/sec+1e-8
 b=float(beats)
 idx=min(len(order)-1,int(qtime/b))
 m=order[idx];q=qtime-idx*b
 r=(m-1)//per+score.get('row_offset',0)
 live=[e for e in measures[m] if e['mid']!=None and e['q']-1e-6<=q<e['off']-1e-6]
 im=np.empty((H,W,3),np.uint8)

 tips=score.get('tips',{}) if not args.clean else {}
 tip=max([(int(k),v) for k,v in tips.items() if int(k)<=m],default=(0,''))[1]
 if 'repeat' in score and not args.clean:
  lo,hi=score['repeat']
  if lo<=m<=hi:
   tip=('第二遍  ·  ' if idx>=hi else '第一遍  ·  ')+tip
   if m==hi:tip=(f'下一小节回到第 {lo} 小节' if idx<hi else ('反复结束，接着往下弹' if hi<count else '第二遍结束，数满最后一拍'))
   if m==hi and idx>=hi and tips.get(str(hi)):tip=tips[str(hi)]
 im[:TOP]=header(tip,score.get('chords',['']*count)[m-1])
 # Keep systems anchored until the last bar of the third system ends.
 a=r//VISIBLE*VISIBLE
 end=min(rows,a+VISIBLE)
 if end-a<VISIBLE:im[TOP+(end-a)*ROW:KY]=PAPER
 for k in range(a,end):
  y=TOP+(k-a)*ROW;im[y:y+ROW]=plots[k]
 if q<b:
  y=TOP+(r-a)*ROW
  x,X=edges[m]
  sl=im[y+3:y+ROW-4,x+2:X-1]
  sl[:]=cv2.addWeighted(sl,.81,np.full_like(sl,(249,215,139)),.19,0)
  positions={e['q']:e['x'] for e in measures[m] if 'x' in e and e['mid'] is None}
  positions.update({e['q']:e['x'] for e in measures[m] if e['mid']!=None})
  if 0 not in positions:positions[0]=x+20
  positions[b]=X-5
  points=sorted(positions)
  cx=round(np.interp(q,points,[positions[pt] for pt in points]))
  zone=im[y+30:y+215,cx-4:cx+5]
  zone[:]=cv2.addWeighted(zone,.54,np.full_like(zone,(239,173,62)),.46,0)
  for e in live:
   h=e['h'];ex=e['x'];ey=e['y']+y
   area=im[ey-7:ey+8,ex-9:ex+10]
   area[area[:,:,0]<126]=COL[h]
   if len(groups[m,h,e['j']])==1:cv2.circle(im,(ex,ey),12,COL[h],2,cv2.LINE_AA)
   else:cv2.ellipse(im,(ex,ey),(11,7),0,0,360,COL[h],2,cv2.LINE_AA)
 im[KY:]=klavier(tuple((e['mid'],e['h'],e['fg']) for e in live))
 for z in score.get('prepare',[]):
  bar,hand,p,f,txt=z
  if m==bar and not args.clean and all(e['mid']!=mid(p) for e in live):
   x=xkey[mid(p)];y=KY+188
   cv2.circle(im,(x,y),25,COL[hand],3,cv2.LINE_AA)
   cv2.putText(im,str(f),(x-10,y+11),cv2.FONT_HERSHEY_SIMPLEX,1.0,COL[hand],3,cv2.LINE_AA)
   label=Image.fromarray(im[y+27:y+65,x-44:x+45])
   text(ImageDraw.Draw(label),44,17,txt,17,COL[hand],'bold')
   im[y+27:y+65,x-44:x+45]=np.asarray(label)
 return im
def prepare(path):
 """Engrave each variation at its own meter, then share a fixed keyboard and paginated score."""
 global allnotes
 base=json.loads(path.read_text(encoding='utf-8-sig'))
 sections=base.pop('sections',[{}])
 states=[];systems=[];cursor=0
 for part in sections:
  load_score({**base,**part})
  if 'label' in score:score['book']+='  ·  '+score['label']
  layout()
  score['row_offset']=len(systems)
  systems.extend(plots)
  state={key:globals()[key] for key in
         ('score','beats','per','count','measures','sec','order','groups','edges','phrased','allnotes')}
  length=round((float(len(order)*beats)*sec+.73)*SR)
  states.append((cursor,cursor+length,state))
  cursor+=length
 allnotes=[e for _,_,part in states for e in part['allnotes']]
 keylayout();klavier.cache_clear()
 for _,_,part in states:
  part.update(plots=systems,rows=len(systems))
 return states

def activate(state):
 globals().update(state)
 header.cache_clear()

def run():
 global args
 ap=argparse.ArgumentParser()
 ap.add_argument('score',type=Path)
 ap.add_argument('output',type=Path)
 ap.add_argument('--bpm',type=int)
 ap.add_argument('--fps',type=int,default=30)
 ap.add_argument('--frame',type=float)
 ap.add_argument('--clean',action='store_true')
 ap.add_argument('--gpu',action='store_true')
 ap.add_argument('--cover',type=Path,help='Use a 1920x1080 title page as frame zero')
 ap.add_argument('--no-cover',action='store_true',help='Render a score-only preview')
 args=ap.parse_args()
 states=prepare(args.score)
 cover=args.cover or ROOT/'covers'/'bilibili'/(args.score.stem+'-16x9.jpg')
 card=None
 if not args.no_cover and (args.cover or cover.exists()):
  with Image.open(cover) as page:
   if page.size!=(W,H):raise ValueError('Expected a 1920x1080 cover')
   card=np.asarray(page.convert('RGB'))
 if args.frame is not None:
  start,_,state=next(x for x in states if x[0]<=args.frame*SR<x[1])
  activate(state)
  frame=card if args.frame==0 and card is not None else render(args.frame-start/SR)
  Image.fromarray(frame).save(args.output);return
 with tempfile.TemporaryDirectory(dir='.') as tmp:
  y=np.empty((states[-1][1],2),dtype=np.int16)
  for start,end,state in states:
   activate(state)
   y[start:end]=make_audio()
  wav=Path(tmp)/'play.wav';wavfile.write(wav,SR,y)
  if args.output.suffix=='.mp4':
   sp.run(['ffmpeg','-v','error','-y','-i',wav,'-b:a','256k','-metadata','title='+score['title'],'-metadata','comment='+CC,ROOT/'audio'/(args.score.stem+'.mp3')],check=True)
  encoder=['-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq','16','-b:v','0'] if args.gpu else ['-c:v','libx264','-crf','16','-preset','veryfast','-threads','6']
  cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-s','1920x1080','-r',str(args.fps),'-i','-','-i',wav,*encoder,'-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','224k','-metadata','title='+score['title'],'-metadata','comment='+score['source']+' | '+CC,args.output]
  with sp.Popen(cmd,stdin=sp.PIPE) as proc:
   for start,end,state in states:
    activate(state)
    for j in range(math.ceil(start*args.fps/SR),math.ceil(end*args.fps/SR)):
     frame=card if j==0 and card is not None else render(j/args.fps-start/SR)
     proc.stdin.write(frame.data)
   proc.stdin.close()
   if proc.wait()!=0:raise RuntimeError('FFmpeg failed')
if __name__=='__main__':run()

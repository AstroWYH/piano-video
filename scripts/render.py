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
def mid(s):
 m=re.fullmatch(r'([A-G])([#b]?)([0-8])',s)
 if not m:raise ValueError('Unknown pitch '+s)
 return 12*(int(m[3])+1)+'C D EF G A B'.index(m[1])+{'':0,'#':1,'b':-1}[m[2]]
def load_score(path):
 global score,beats,rows,per,count,allnotes,measures,sec
 score=json.loads(path.read_text(encoding='utf-8-sig'))
 beats=Fraction(4*score['meter'][0],score['meter'][1])
 per=score.get('per_row',8);count=len(score['bars'])
 rows=math.ceil(count/per)
 sec=60/(args.bpm or score['bpm'])
 measures={};allnotes=[]
 for m,hands in enumerate(score['bars'],1):
  assert len(hands)==2
  measures[m]=[]
  for h,s in enumerate(hands):
   start=0
   for j,t in enumerate(s.split()):
    fields=t.split('/')
    p=fields[0]
    dur=fields[1] if p!='R' else '1'
    val=beats if p=='R' else Fraction(4,int(dur.strip('.')))*(Fraction(3,2) if dur.endswith('.') else 1)
    f=fields[2] if len(fields)>2 else ''
    if f:assert len(f)==1 and f in '12345'
    e=dict(m=m,h=h,id=f'n{m}h{h}i{j}',p=p,fg=f,mid=mid(p) if p not in ['r','R'] else None,d=dur,q=float(start),dur=float(val),at=float((m-1)*beats+start))
    measures[m].append(e);start+=val
    if e['mid'] is not None:allnotes.append(e)
   if start!=beats:raise ValueError(f'Measure {m}, hand {h}: {start} != {beats}')
 for e in allnotes:
  m,h=e['m'],e['h']
  lead=h==max((a,b) for a,b in score.get('melody',[[1,0]]) if a<=m)[1]
  e['lead']=lead
  dur=e['dur']*sec
  off=dur-min(.036,.055*dur) if lead else dur*(.81 if e['dur']<=1 else .94)
  if any(x['h']==h and x['mid']==e['mid'] and abs(x['at']-(e['at']+e['dur']))<.0001 for x in measures[m]+measures.get(m+1,[])):off=dur-min(.12,.17*dur)
  if any(a==m and b==h and e['id']==f'n{m}h{h}i{j}' for a,b,j,k in score.get('slurs',[])):off=dur+.012
  e['off']=e['at']+off/sec
@functools.lru_cache(None)
def sample(p):
 bank={60:'C4',63:'Ds4',66:'Fs4',69:'A4',72:'C5',75:'Ds5',78:'Fs5'}
 k=min(bank,key=lambda k:abs(k-p))
 if abs(k-p)>12:raise ValueError('Add a piano sample near MIDI '+str(p))
 a=sp.check_output(['ffmpeg','-v','error','-i',ROOT/'assets'/'piano'/(bank[k]+'.mp3'),'-ar',str(SR),'-ac','2','-f','f32le','-'])
 x=np.frombuffer(a,dtype='<f4').reshape(-1,2)
 x=x[max(0,np.argmax(abs(x).max(axis=1)>.004)-70):]
 x=resample_poly(x,1000,round(1000*2**((p-k)/12)),axis=0)
 x=sosfilt(butter(2,9000,fs=SR,output='sos'),x,axis=0)
 return (x*.072/np.sqrt((x[:13000]**2).mean())).astype('f')
def make_audio():
 length=float(count*beats)*sec+.73
 y=np.zeros((round(length*SR),2),'f')
 for e in allnotes:
  i=round(e['at']*sec*SR)
  length=(e['off']-e['at'])*sec
  v=(1 if e['lead'] else .535)*(.9 if e['q'] else 1.015)
  v*=score.get('dynamics',{}).get(str(e['m']),1)
  x=sample(e['mid'])[:min(len(y)-i,round((length+.51)*SR))].copy()
  x*=np.exp(-np.maximum(0,np.arange(len(x))/SR-length)/.067)[:,None]
  y[i:i+len(x)]+=x*v*(np.array([.94,1]) if e['h']==0 else np.array([1,.94]))
 z=y.copy()
 for dt,v in [(.024,.08),(.041,.046),(.084,.025),(.111,.015),(.159,.009)]:
  j=round(SR*dt);z[j:]+=y[:-j,::-1]*v
 z[-5000:]*=np.linspace(1,0,5000)[:,None]
 return np.int16(z*(27500/np.max(abs(z))))
def xmlrow(start,end):
 a,b=score['meter']
 s='<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0"><meiHead><fileDesc><titleStmt><title>Exercise</title></titleStmt><pubStmt/></fileDesc></meiHead><music><body><mdiv><score>'
 s+=f'<scoreDef meter.count="{a}" meter.unit="{b}"'+(' meter.visible="false"' if start>1 else '')+'><staffGrp symbol="brace" bar.thru="true">'
 for j,c in enumerate(score['clefs'],1):
  s+=f'<staffDef n="{j}" lines="5" clef.shape="{c}" clef.line="{2 if c=="G" else 4}"/>'
 s+='</staffGrp></scoreDef><section>'
 for m in range(start,end+1):
  boundary='end' if m==count else 'dbl' if m in score.get('breaks',[]) else 'single'
  s+=f'<measure n="{m}" xml:id="m{m}" right="{boundary}">'
  for h in range(2):
   s+=f'<staff n="{h+1}"><layer n="1">'
   for e in measures[m]:
    if e['h']!=h:continue
    p=e['p']; d=e['d']
    attr=f' xml:id="{e["id"]}" dur="{d.strip(".")}"'+(' dots="1"' if '.' in d else '')
    if p=='R':s+='<mRest/>'
    elif p=='r':s+='<rest'+attr+'/>'
    else:
     if len(p)==3:attr+=' accid="'+('s' if p[1]=='#' else 'f')+'"'
     s+=f'<note pname="{p[0].lower()}" oct="{p[-1]}"'+attr+'/>'
   s+='</layer></staff>'
  for bar,hand,j,k in score.get('slurs',[]):
   if m==bar:s+=f'<slur startid="#n{m}h{hand}i{j}" endid="#n{m}h{hand}i{k}" staff="{hand+1}"/>'
  s+='</measure>'
 return s+'</section></score></mdiv></body></music></mei>'
@functools.lru_cache(None)
def font(size,weight):
 names={'num':'arialbd.ttf','cn':'msyh.ttc','bold':'msyhbd.ttc','title':'STKAITI.TTF'}
 return ImageFont.truetype(str(Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'/names[weight]),size)
def text(d,x,y,s,sz,col=INK,key='cn',anchor='mm'):
 d.text((round(x),round(y)),str(s),fill=col,font=font(sz,key),anchor=anchor)
def layout():
 global plots,edges
 plots=[];edges={}
 tk=verovio.toolkit()
 tk.setOptions(dict(pageWidth=2400,pageHeight=1000,breaks='none',pageMarginLeft=0,pageMarginRight=0,pageMarginTop=0,pageMarginBottom=0,adjustPageHeight=True,spacingStaff=10,spacingLinear=.785,spacingNonLinear=.478,footer='none',header='none',font='Bravura',mnumInterval=0))
 for r in range(rows):
  first=r*per+1;last=min(count,first+per-1)
  if not tk.loadData(xmlrow(first,last)):raise ValueError('engraving error')
  svg=tk.renderToSVG(1)
  tree=ET.fromstring(svg)
  g=tree.find('.//*[@class="page-margin"]')
  staves=g.findall('.//*[@class="staff"]')
  def xy(st,idx=0):
   return [int(z) for z in re.findall(r'-?\d+',list(st)[idx].attrib['d'])]
  left,top,_,_=xy(staves[0]);_,bot,right,_=xy(staves[-1],4)
  sy=147/(bot-top)
  width=1762 if last-first+1==per else min(1762,round(1762*(last-first+1.45)/per))
  sx=width/(right-left)
  # Map MEI staff geometry to a constant three-system canvas.

  xx=lambda x:round(90+(x-left)*sx)
  yy=lambda y:round(49+(y-top)*sy)
  ratio=sx/sy
  deco=[]
  for m in range(first,last+1):
   st=g.find(f'.//*[@id="m{m}"]')
   x,_,X,_=xy(st.find('.//*[@class="staff"]'))
   edges[m]=(xx(x),xx(X))
   for e in measures[m]:
    if e['mid'] is None:continue
    note=g.find('.//*[@id="'+e['id']+'"]')
    obj=note.find('.//*[@class="notehead"]')[0]
    ax,ay=map(int,re.findall(r'-?\d+',obj.get('transform'))[:2])
    e['x']=xx(ax+106);e['y']=yy(ay)
    if e['fg']:deco.append(e)
  # Use the Verovio system as vector artwork and supersample it.
  defs=re.search(r'<defs.*?</defs>',svg,re.S)[0]
  system=svg[svg.index('<g class="page-margin"'):svg.rindex('</g>')+4]
  system=re.sub(r'<g [^>]*class="mNum".*?</g>','',system,flags=re.S)
  system=re.sub(r'<g [^>]*class="section placeholder[^"]*".*?</g>','',system,flags=re.S)
  doc=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="3840" height="{ROW*2}" viewBox="0 0 1920 {ROW}" color="#192838">{defs}<g transform="translate(90,49) scale({sx},{sy}) translate({-left},{-top})" stroke="#192838" fill="#192838">{system}</g></svg>'
  b=resvg_py.svg_to_bytes(svg_string=doc,skip_system_fonts=True)
  im=Image.new('RGB',(W*2,ROW*2),PAPER)
  ov=Image.open(io.BytesIO(b));im.paste(ov,(0,0),ov)
  im=im.resize((W,ROW),Image.Resampling.LANCZOS)
  d=ImageDraw.Draw(im)
  for e in deco:text(d,e['x'],17 if not e['h'] else 228,e['fg'],22,COL[e['h']],'num')
  for m in range(first,last+1):
   text(d,edges[m][0]+9,123,str(m),16,(103,115,122),'num','lm')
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
def header(tip):
 im=Image.new('RGB',(W,TOP),PAPER);d=ImageDraw.Draw(im)
 text(d,60,34,score['title'],43,INK,'title','lm')
 text(d,64+len(score['title'])*45,35,score.get('book',''),22,(87,99,106),'bold','lm')
 if tip:text(d,W/2,34,tip,27,(56,76,87),'bold')
 for x,h,txt in [(1420,1,'左手'),(1534,0,'右手')]:
  d.ellipse((x-8,26,x+8,42),fill=COL[h]);text(d,x+20,35,txt,22,COL[h],'bold','lm')
 text(d,1850,35,'每分钟 '+str(round(60/sec))+' 拍',22,INK,'bold','rm')
 d.line((58,67,W-58,67),fill=(222,221,216),width=2)
 return np.asarray(im)
def render(t):
 qtime=t/sec+1e-8
 b=float(beats)
 m=min(count,int(qtime/b)+1)
 q=qtime-(m-1)*b
 r=(m-1)//per
 live=[e for e in measures[m] if e['mid']!=None and e['at']-1e-6<=qtime<e['off']-1e-6]
 im=np.empty((H,W,3),np.uint8);im[:]=PAPER
 tips=score.get('tips',{}) if not args.clean else {}
 tip=max([(int(k),v) for k,v in tips.items() if int(k)<=m],default=(0,''))[1]
 im[:TOP]=header(tip)
 # Advance only after the next system has already been visible to the player.
 a=max(0,min(r,rows-VISIBLE))
 for k in range(a,min(rows,a+VISIBLE)):
  y=TOP+(k-a)*ROW;im[y:y+ROW]=plots[k]
 if q<b:
  y=TOP+(r-a)*ROW
  x,X=edges[m]
  sl=im[y+3:y+ROW-4,x+2:X-1]
  sl[:]=cv2.addWeighted(sl,.81,np.full_like(sl,(249,215,139)),.19,0)
  positions={e['q']:e['x'] for e in measures[m] if e['mid']!=None}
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
   cv2.circle(im,(ex,ey),12,COL[h],2,cv2.LINE_AA)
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
 args=ap.parse_args()
 load_score(args.score);layout();keylayout()
 if args.frame is not None:
  Image.fromarray(render(args.frame)).save(args.output);return
 with tempfile.TemporaryDirectory(dir='.') as tmp:
  y=make_audio();wav=Path(tmp)/'play.wav';wavfile.write(wav,SR,y)
  encoder=['-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq','16','-b:v','0'] if args.gpu else ['-c:v','libx264','-crf','16','-preset','veryfast','-threads','6']
  cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-s','1920x1080','-r',str(args.fps),'-i','-','-i',wav,*encoder,'-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','224k','-metadata','title='+score['title'],'-metadata','comment='+score['source']+' | '+CC,args.output]
  with sp.Popen(cmd,stdin=sp.PIPE) as proc:
   for j in range(math.ceil(len(y)*args.fps/SR)):
    proc.stdin.write(render(j/args.fps).data)
   proc.stdin.close()
   if proc.wait()!=0:raise RuntimeError('FFmpeg failed')
if __name__=='__main__':run()

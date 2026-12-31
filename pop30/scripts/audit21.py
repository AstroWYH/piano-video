"""Read only printed signs from the MEI and recover the pitch of every note."""
from pathlib import Path
from argparse import Namespace
from xml.etree import ElementTree as ET
import itertools, collections
import render as r

def test(n):
 r.args=Namespace(bpm=None,clean=False)
 r.load_score(Path(f'assets/pop-{n:03}.json'))
 d=r.score
 assert d['edition']==2.1
 xml=ET.fromstring(r.xmlrow(1,r.count))
 notes={x.get('{http://www.w3.org/XML/1998/namespace}id'):x for x in xml.findall('.//{*}note')}
 signatures=xml.findall('.//{*}staffDef')
 assert len(notes)==len(r.allnotes)
 symbols=[]
 for m,bar in r.measures.items():
  for h in (0,1):
   sig=signatures[h].get('keysig','')
   alter={}
   if sig:
    sharp=sig[-1]=='s'
    alter=dict.fromkeys(('FCGDAEB' if sharp else 'BEADGCF')[:int(sig[:-1])],1 if sharp else -1)
   state={}
   for e in sorted((v for v in bar if v['h']==h and v['mid']),key=lambda v:v['q']):
    node=notes[e['id']]
    pitch=node.get('pname').upper()
    pos=pitch+node.get('oct')
    if node.get('accid'):
     mark=node.get('accid')
     state[pos]={'s':1,'n':0,'f':-1}[mark]
     symbols.append((m,h,mark))
    got=r.mid(pos)+state.get(pos,alter.get(pitch,0))
    assert got==e['mid'],(n,m,h,e['p'],got)
 expected={20:[(23,0,'s')],21:[(16,0,'n'),(16,0,'f')],24:[(22,0,'f'),(22,1,'f')],27:[(31,0,'s')],29:[(19,0,'f')]}
 assert symbols==expected.get(n,[]),(n,symbols)
 if n==2:
  for h,start in [(0,5),(1,13)]:
   assert {e['fg'] for e in r.allnotes if e['h']==h and start<=e['m']<start+3}==set('345')
 if n==25:
  assert [r.groups[m,1,0][0]['p'] for m in range(1,5)]==['D3','C#3','B2','G2']
 if n==30:assert set(d['dry_bars'])=={9,10,25,26,27}
 if n==20:assert [e['p'] for e in r.measures[23] if e['h']==0 and e['p'][0]=='G']==['G#4','G#4']
 if n==29:assert any(e['p']=='B4' for e in r.measures[20])
 for h in [1,0]:
  items=[r.groups[m,h,j][0] for m,bar in enumerate(d['bars'],1) for j,_ in enumerate(bar[h].split())]
  longest=max((len(list(g)) for yes,g in itertools.groupby(items,lambda e:e['mid'] is not None and e['d']=='16') if yes),default=0)
  target=({6:8,8:4,14:8,19:24,21:16,26:32,30:32} if h else {29:32,30:16})
  if n in target:assert longest==target[n],(n,h,longest)
  for a,b in zip(items,items[1:]):
   if a['d']!='16' or not b['mid'] or not a['mid']:continue
   assert a['fg']!=b['fg'] or a['mid']==b['mid'],(a,b)
   if b['d']=='16':assert abs(b['mid']-a['mid'])<=5,(a,b)
 return len(notes),len(symbols)
if __name__=='__main__':
 counts=list(map(test,range(1,31)))
 print('PASS: 30 scores,',sum(a for a,b in counts),'written notes,',sum(b for a,b in counts),'local accidental signs; fingering, bass, pedal and continuous runs')

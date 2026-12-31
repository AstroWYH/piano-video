import render as r
from pathlib import Path
from argparse import Namespace
import sys,collections
r.args=Namespace(bpm=None,clean=False)
def review(n):
 p=Path(f'assets/pop-{n:03}.json')
 r.load_score(p)
 d=r.score
 sig,letters=r.SIG[d['key']]
 # Evaluate all key attacks, including concurrent voices and return notes.
 failures=[]
 leaps=[]
 for m,notes in r.measures.items():
  for q in sorted(set(e['q'] for e in notes)):
   anylive=[e for e in notes if e['mid'] and e['q']<=q<e['off']-1e-7]
   hands=[sorted([a for a in anylive if a['h']==h],key=lambda x:x['mid']) for h in [0,1]]
   if all(hands) and hands[0][0]['mid']<=hands[1][-1]['mid']:failures.append((m,q,'overlap'))
   for h,live in enumerate(hands):
    if live and live[-1]['mid']-live[0]['mid']>12:failures.append((m,q,'span'))
    for x,y in zip(live,live[1:]):
     if (int(y['fg'])-int(x['fg']))*(1-2*h)<=0:failures.append((m,q,'finger'))
 for h in [0,1]:
  prev=None
  for m,t in enumerate(d['bars'],1):
   for j,token in enumerate(t[h].split()):
    group=r.groups[m,h,j]
    e=group[0]
    if len(group)>1 or not e['mid']:prev=None;continue
    if prev and prev['fg']==e['fg'] and prev['p']!=e['p'] and prev['dur']<1:leaps.append((h,m,prev['p'],e['p'],e['fg']))
    prev=e
 assert len(d.get('chords',d['bars']))==len(d['bars'])
 assert not any(e['mid']<33 or e['mid']>90 for e in r.allnotes)
 xml=r.xmlrow(1,len(d['bars']))
 assert not failures,(n,failures)
 assert not leaps,(n,leaps)
 assert max(map(len,d['tips'].values()))<=28
 return [n,d['title'],d['key'],len([e for e in r.allnotes if len(e['p'])==3]),min(e['mid'] for e in r.allnotes),max(e['mid'] for e in r.allnotes)]
if __name__=='__main__':
 failed=[]
 for n in sys.argv[1:] or range(1,31):
  try:print(*review(int(n)))
  except Exception as e:print('FAIL',n,repr(e));failed.append(n)
 if failed:sys.exit(1)

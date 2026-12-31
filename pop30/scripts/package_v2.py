"""Assemble the offline practice page. Run in the edition directory."""
from argparse import Namespace
from pathlib import Path
from training import goals,units,sig
import hashlib,json,re,subprocess
import pymupdf
import numpy as np
import render as r

def digest(p):
 with p.open('rb') as f:
  return hashlib.file_digest(f,'sha256').hexdigest()
def assemble(n):
 stem=f'pop-{n:03}'
 asset=Path('assets',stem+'.json')
 video=Path('videos',stem+'.mp4')
 audio=Path('audio',stem+'.mp3')
 log=Path('checks',stem+'.log')
 assert Path('covers/bilibili',stem+'-16x9.jpg').exists()
 match=re.search(rf'PASS {stem}: (\d+) frames, (\d+) onsets, (\d+) attacks, ([\d.]+)s',log.read_text(encoding='utf8'))
 assert match,stem
 frames,onsets,attacks=map(int,match.groups()[:3])
 r.load_score(asset)
 d=r.score
 bars=len(d['bars'])
 span=float(r.beats)*r.sec
 duration=span*bars+.73
 assert len(r.order)==bars and d['edition']==2.1 and d['pop']==n
 assert abs(float(match[4])-duration)<.006 and abs(frames/30-duration)<.034
 notes=[e for e in r.allnotes if not e.get('continuation')]
 assert attacks==len(notes),(n,attacks,len(notes))
 black=sum(e['mid']%12 in (1,3,6,8,10) for e in notes)
 sixths=sum(len(g)==2 and abs(g[0]['mid']-g[1]['mid']) in (8,9) for (m,h,j),g in r.groups.items() if h==0)
 pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(audio),'-ac','1','-ar','12000','-f','f32le','-']),dtype='<f4')
 assert abs(len(pcm)/12000-duration)<.01 and .1 < abs(pcm).max() < 1,(n,len(pcm),abs(pcm).max())
 goal=goals[n-1]
 assert 1<=goal[0]<=goal[1]<=bars
 page=pdf[n]
 assert d['title'] in page.get_text() and len(page.get_links())==2
 assert all(x['page']==0 for x in page.get_links())
 assert len(page.get_images())==bars//4
 page.get_pixmap(matrix=pymupdf.Matrix(.45,.45))
 tempo='每分钟 48 个大拍' if n==16 else f"每分钟 {d['bpm']} 拍"
 lesson=dict(n=n,title=d['title'],key=sig(d),bpm=d['bpm'],tempo=tempo,bars=bars,secondsPerBar=span,unit=units[(n-1)//6],goal=goal,focus=d['focus'])
 sixteenths=[sum(e['h']==h and e['d']=='16' for e in notes) for h in (1,0)]
 entry=dict(**lesson,left16=sixteenths[0],right16=sixteenths[1],frames=frames,seconds=round(duration,3),onsets=onsets,attacks=attacks,blackKeys=black,rightHandSixths=sixths,sha256={p.as_posix():digest(p) for p in (asset,video,audio)})
 return lesson,entry
if __name__=='__main__':
 r.args=Namespace(bpm=None,clean=False)
 book=Path('scores/pop30-v2.1.pdf')
 pdf=pymupdf.open(book)
 assert len(pdf)==len(pdf.get_toc())==31
 assert sorted(set(x['page'] for x in pdf[0].get_links()))==list(range(1,31))
 lessons,entries=zip(*(assemble(n) for n in range(1,31)))
 page=Path('scripts/desk.html').read_text(encoding='utf-8-sig').replace('__LESSONS__',json.dumps(lessons,ensure_ascii=False))
 subprocess.run(['node','--check'],input=page.split('<script>')[1].split('</script>')[0].encode(),check=True)
 Path('index.html').write_text(page,encoding='utf-8')
 totals={k:round(sum(p[k] for p in entries),3) for k in ('bars','seconds','onsets','attacks','blackKeys','left16','right16')}
 totals['piecesWithBlackKeys']=sum(p['blackKeys']>0 for p in entries)
 print(totals,'#22 right hand sixths',entries[21]['rightHandSixths'])
 manifest=dict(edition=2.1,totals=totals,book=digest(book),lessons=entries)
 Path('manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

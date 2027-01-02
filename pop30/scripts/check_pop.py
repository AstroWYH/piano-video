"""Check the pop studies against their encoded MP4, including off-beat attacks."""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import render as r


def check(n, videos=None):
    stem = f'pop-{n:03}'
    path = (videos or r.ROOT / 'videos') / (stem + '.mp4')
    r.args = argparse.Namespace(bpm=None, clean=False)
    _, length, state = r.prepare(r.ROOT / 'assets' / (stem + '.json'))[0]
    r.activate(state)
    assert 1 <= n <= 30
    bars = {1:24, 26:28, 30:36}.get(n,20 if n<10 else 24 if n<=24 else 32)
    keys={4:'F',5:'D',9:'G',11:'F',12:'D',13:'G',14:'F',16:'G',18:'G',19:'D',21:'Bb',22:'F',24:'G',25:'D',26:'A',27:'G',28:'Eb',30:'G'}
    assert r.score['edition']==2.1 and r.score['pop']==n and r.score['focus']
    beats=3 if n==16 else 4
    assert len(r.order)==bars and r.beats==beats and r.rows==bars//4
    assert r.score['key']==keys.get(n,'C')
    sig,letters=r.SIG[r.score['key']]
    if sig:
        assert r.xmlrow(1,bars).count('keysig="'+sig+'"')==2
        assert any(len(e['p'])==3 for e in r.allnotes)
    for e in r.allnotes:
        assert bool(e['mid'] not in r.whites)==(len(e['p'])==3)
        assert r.edges[e['m']][0] <= e['x'] <= r.edges[e['m']][1]
        assert 22 < e['y'] < r.ROW-22
    if n in (3,23,28):assert len(r.score['inner'])>=8
    if n in (20,30):assert len(r.score['ties'])==sum(bool(e.get('continuation')) for e in r.allnotes)
    if n==22:
        pairs=[g for g in r.groups.values() if len(g)==2 and g[0]['h']==0]
        assert sum(8<=g[1]['mid']-g[0]['mid']<=9 for g in pairs)>=12
    for m,notes in r.measures.items():
        for q in sorted({e['q'] for e in notes}):
            for h in [0,1]:
                live=[e for e in notes if e['h']==h and e['mid'] and e['q']<=q<e['off']-1e-6]
                live.sort(key=lambda e:e['mid'])
                assert all((int(y['fg'])-int(x['fg']))*(1-2*h)>0 for x,y in zip(live,live[1:])),(m,q,live)
                assert not live or live[-1]['mid']-live[0]['mid']<=12
    for grp in r.groups.values():
        if grp[0]['mid'] is None:
            continue
        assert all(e['fg'] in ('1','2','3','4','5') and e['mid'] in r.xkey for e in grp)
        assert grp[-1]['mid'] - grp[0]['mid'] <= 12
        for a,b in zip(grp,grp[1:]):
            assert a['mid'] < b['mid'] and (int(b['fg'])-int(a['fg']))*(1-2*a['h']) > 0
    info = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',path]))
    v,a = info['streams']
    assert (v['codec_name'],v['width'],v['height'],v['avg_frame_rate'],a['codec_name'],a['channels']) == ('h264',1920,1080,'30/1','aac',2)
    assert abs(float(v['duration'])-length/r.SR) < 1/30
    assert abs(float(v['duration'])-float(a['duration'])) < 1/30
    for platform, ratios in [('bilibili',['16x9','4x3']),('douyin',['3x4','4x3']),('xiaohongshu',['3x4'])]:
        for ratio in ratios:
            image=cv2.imread(str(r.ROOT/'covers'/platform/f'{stem}-{ratio}.jpg'))
            assert image.shape[:2] == {'16x9':(1080,1920),'4x3':(1080,1440),'3x4':(1440,1080)}[ratio]
            if ratio=='16x9':card=image
    audio=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',path,'-ac','1','-ar','12000','-f','f32le','-']),dtype='<f4')
    assert .1 < abs(audio).max() < 1 and abs(audio[:700]).max() > .01
    tests={}
    for m,notes in r.measures.items():
        for q in sorted({e['q'] for e in notes}):
            t=(beats*(m-1)+q)*r.sec
            tests[round((t+.075)*30)] = (m,q,t)
    cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]) if hasattr(cv2,'CAP_PROP_N_THREADS') else cv2.VideoCapture(str(path))
    # Independent of render(): 4 bars/system, 3 systems/page. Check both
    # sides of every line boundary, including the mostly empty last page.
    from fractions import Fraction
    import math
    boundaries={1:1}
    for bar in range(5,bars+1,4):
        first=math.ceil(Fraction((bar-1)*beats*60*30,r.score['bpm']))
        boundaries[first-1]=bar-1
        boundaries[first]=bar
    boundaries[int(v['nb_frames'])-1]=bars
    frames=attacks=0
    while cap.grab():
        f=frames
        frames+=1
        if f not in tests and f not in boundaries and f>1:continue
        ok,im=cap.retrieve()
        assert ok
        if f==0:
            assert cv2.PSNR(im,card)>30
            continue
        if f in boundaries:
            bar=boundaries[f]
            for j in range(3):
                line=((bar-1)//12)*3+j
                top=r.TOP+j*r.ROW
                region=im[top:top+r.ROW]
                if line>=r.rows:
                    assert region[6:-6].min()>225,(stem,f,'uncleared row',j)
                else:
                    # Correlation tolerates shading and anti-aliased staff lines.
                    match=cv2.matchTemplate(region[:,:,1],r.plots[line][:,:,1],cv2.TM_CCOEFF_NORMED)[0,0]
                    assert match>.97,(stem,f,'wrong system',j,line,match)
            if f < int(v['nb_frames'])-1:
                y0=r.TOP+((bar-1)%12//4)*r.ROW
                l,u=r.edges[bar]
                band=im[y0+5:y0+9,l+6:u-6].astype(float)
                assert np.median(band[:,:,2]-band[:,:,0])>13,(stem,f,'wrong active row',bar)
        if f not in tests and f>1:continue
        if f==1:
            assert cv2.absdiff(im,cv2.cvtColor(r.render(1/30),cv2.COLOR_RGB2BGR)).mean()<6
            continue
        m,q,t=tests[f]
        notes=r.measures[m]
        y=r.TOP+((m-1)%12//4)*r.ROW
        x1,x2=r.edges[m]
        strip=im[y+5:y+9,x1+6:x2-6].astype(float)
        assert np.median(strip[:,:,2]-strip[:,:,0])>13,(m,q,'bar')
        keys={}
        for p,x in r.xkey.items():
            yy=r.KY+(161 if p in r.whites else 55)
            b,g,red=im[yy:yy+4,x-2:x+3].astype(float).mean(axis=(0,1))
            if abs(red-b)>60:keys[p]=int(b>red)
        live=[e for e in notes if e['mid'] and e['q']<=q<e['off']-1e-6]
        expected={e['mid']:e['h'] for e in live}
        assert len(expected)==len(live) and keys==expected,(m,q,keys,live)
        top_left=max((e['mid'] for e in live if e['h']==1),default=0)
        assert all(e['mid']>top_left for e in live if e['h']==0)
        start=round(t*12000)
        clip=audio[start:start+min(2500,round(12000*r.sec*.25))]
        spec=abs(np.fft.rfft(clip*np.hanning(len(clip)),12000))
        for e in live:
            nx,ny=e['x'],y+e['y']
            zone=im[ny-13:ny+14,nx-13:nx+14].astype(float)
            assert np.count_nonzero((zone[:,:,2]-zone[:,:,0])*(1-2*e['h'])>50)>18,(m,q,e)
            if e['q']!=q or e.get('continuation'):continue
            hz=round(440*2**((e['mid']-69)/12))
            assert max(spec[hz-6:hz+7]) > .022*max(spec),(m,q,e,'weak fundamental')
            attacks+=1
    cap.release()
    assert frames==int(v['nb_frames']) and frames>max(tests)
    print(f'PASS {stem}: {frames} frames, {len(tests)} onsets, {attacks} attacks, {length/r.SR:.2f}s')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('numbers',type=int,nargs='*')
    parser.add_argument('--videos',type=Path)
    args=parser.parse_args()
    for number in args.numbers or range(1,31):
        check(number,args.videos)

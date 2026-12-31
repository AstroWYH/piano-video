"""Check the pop studies against their encoded MP4, including off-beat attacks."""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import render as r


def check(n):
    stem = f'pop-{n:03}'
    path = r.ROOT / 'videos' / (stem + '.mp4')
    r.args = argparse.Namespace(bpm=None, clean=False)
    _, length, state = r.prepare(r.ROOT / 'assets' / (stem + '.json'))[0]
    r.activate(state)
    assert 1 <= n <= 30
    bars = {1:24, 26:28, 30:36}.get(n,20 if n<10 else 24 if n<=24 else 32)
    tempo = [96,92,88,84,98,76,82,94,84,80,92,76,84,88,80,
             72,78,86,86,90,80,78,80,82,76,96,78,84,90,92][n-1]
    beats = 3 if n==16 else 4
    assert r.score['pop'] == n and r.score['bpm'] == tempo
    assert r.order == list(range(1,bars+1)) and r.beats == beats and r.rows == bars//4
    assert r.score['clefs'] == ['G','F']
    assert r.score['meter']==([6,8] if n==16 else [4,4])
    assert r.score.get('key','C') == ('G' if n in (9,24,27,30) else 'F' if n==28 else 'C')
    assert all(e['fg'] and 22 < e['y'] < r.ROW-22 for e in r.allnotes)
    assert all(r.edges[e['m']][0] <= e['x'] <= r.edges[e['m']][1] for e in r.allnotes)
    if n in (9,24,27,28,30):
        letter, accidental, sig = ('B','b','1f') if n==28 else ('F','#','1s')
        altered=[e for e in r.allnotes if e['p'][0]==letter]
        assert altered and all(e['p'][1]==accidental and e['mid'] not in r.whites for e in altered)
        assert r.xmlrow(1,bars).count(f'keysig="{sig}"')==2
    if n in (7,8,9):
        for e in r.allnotes:
            root = 67 if n==9 else 60
            step = [0,2,4,5,7,9,11,12].index(e['mid']+12*e['h']-root)
            assert e['fg']==['12312345','54321321'][e['h']][step]
    if n in (6,21,27,29,30):
        assert any(e['dur']==.25 for e in r.allnotes)
    if n in (10,23,28):
        assert any(len(g)==3 for g in r.groups.values())
    if n==16:
        assert all(sum(e['h']==1 and e['dur']==.5 for e in bar)==6 for bar in r.measures.values())
    if n==20:
        assert r.score['ties']==[[0,i] for i in range(1,24,2)]
        assert sum(bool(e.get('continuation')) for e in r.allnotes)==12
    if n==29:
        octaves=[g for g in r.groups.values() if len(g)==2 and g[0]['h']==0 and g[-1]['mid']-g[0]['mid']==12]
        assert len(octaves)==9 and all([e['fg'] for e in g]==['1','5'] for g in octaves)
    if n == 30:
        assert r.score['key'] == 'G' and r.score['ties'] == [[0,13],[0,17]]
        assert r.xmlrow(1,bars).count('keysig="1s"') == 2
        assert any(e['p'].startswith('F#') and e['mid'] not in r.whites for e in r.allnotes)
    elif n == 15:
        assert all([e['fg'] for e in r.measures[m] if e['h']==1] == list('53212323')
                   for m in range(1,24))
    elif n<=6:
        for e in r.allnotes:
            index = 'CDEFG'.index(e['p'][0])
            assert int(e['fg']) == (5-index if e['h'] else 1+index)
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
    cap=cv2.VideoCapture(str(path))
    frames=attacks=0
    while cap.grab():
        f=frames
        frames+=1
        if f not in tests and f>1:continue
        ok,im=cap.retrieve()
        assert ok
        if f==0:
            assert cv2.PSNR(im,card)>30
            continue
        if f==1:
            assert cv2.absdiff(im,cv2.cvtColor(r.render(1/30),cv2.COLOR_RGB2BGR)).mean()<6
            continue
        m,q,t=tests[f]
        notes=r.measures[m]
        y=r.TOP+max(0,(m-1)//4-(r.rows-3))*r.ROW
        x1,x2=r.edges[m]
        strip=im[y+5:y+9,x1+6:x2-6].astype(float)
        assert np.median(strip[:,:,2]-strip[:,:,0])>13,(m,q,'bar')
        keys={}
        for p,x in r.xkey.items():
            yy=r.KY+(161 if p in r.whites else 55)
            b,g,red=im[yy:yy+4,x-2:x+3].astype(float).mean(axis=(0,1))
            if abs(red-b)>60:keys[p]=int(b>red)
        live=[e for e in notes if e['mid'] and e['q']<=q<e['q']+e['dur']]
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
    for number in parser.parse_args().numbers or range(1,31):
        check(number)

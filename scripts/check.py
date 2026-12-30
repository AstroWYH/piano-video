"""Validate the published Op. 101 videos against the local scores, beat by beat."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import cv2
import numpy as np
import render as r

ROOT = Path(__file__).resolve().parents[1]
# Printed bars, quarter notes per bar, repeated range (inclusive).
FORM = {
    3: (10, 4, (1, 8)),
    4: (8, 4, (1, 4)), 5: (8, 4, (1, 4)), 6: (12, 3, None),
    7: (8, 4, None), 8: (16, 4, (9, 16)), 9: (32, 3, (17, 32)),
    10: (16, 4, None),
    11: (24, 3, None), 12: (8, 4, None), 13: (8, 4, None),
    14: (8, 4, (1, 4)), 15: (16, 4, (9, 16)), 16: (16, 2, (9, 16)),
    17: (24, 4, None), 18: (16, 3, (9, 16)), 19: (16, 3, (9, 16)),
    20: (16, 4, (9, 16)),
    21: (16, 4, (9, 16)), 22: (16, 4, (9, 16)), 23: (16, 4, (9, 16)),
    24: (12, 4, None), 25: (16, 3, (9, 16)), 26: (16, 4, (9, 16)),
    27: (16, 4, (9, 16)), 28: (16, 4, None), 29: (16, 4, (9, 16)),
    30: (16, 4, (9, 16)),
}
VARIATIONS = {
    1: [(8, b, None) for b in (4,4,4,3,4,4,4,4,3,4,4,4,4)],
    2: [(16, b, (9,16) if i in (5,8) else None)
        for i,b in enumerate((4,4,4,3,2,3,4,4,3))],
}


def check(n, folder):
    stem = f'beyer-{n:03}'
    video = folder / (stem + '.mp4')
    def require(condition, message):
        if not condition:
            raise ValueError(f'{stem}: {message}')

    r.args = argparse.Namespace(bpm=None, clean=False)
    states = r.prepare(ROOT / 'assets' / (stem + '.json'))
    forms = VARIATIONS[n] if n in VARIATIONS else [FORM[n]]
    timeline = []
    for part, ((start, end, state), (bars, beats, repeat)) in enumerate(zip(states, forms, strict=True)):
        r.activate(state)
        order = list(range(1, bars + 1))
        if repeat:
            a, b = repeat
            order = order[:b] + list(range(a, b+1)) + order[b:]
        require(r.order == order and r.beats == beats, 'form or meter')
        require(r.rows == {1:13, 2:18, 9:4}.get(n,3), 'system count')
        if n == 29:
            joined = [(e['m'], e['h']) for e in r.allnotes if e.get('continuation')]
            require(joined == [(m, 1) if m%2==0 else (m, 0)
                               for m in range(2,17) if m%2==0 or m%4==3], 'tie targets')
            require(r.xmlrow(1,16).count('<tie ') == 12, 'tie engraving')
            for m,h in joined:
                attack, = r.groups[m-1,h,0]
                require(attack['off']==4 and .9 < attack['held'] <= 1, 'five-beat hold')
        if n == 30:
            require(r.groups[4,1,0][0]['p']=='r' and r.groups[4,1,1][0]['q']==1, 'rest')
        if 4 <= n <= 7:
            require(all(r.score['bars'][i][0].split()[0][0] == r.score['bars'][i][1].split()[0][0]
                        for i in range(4)), 'parallel opening')
        if n == 10:
            require([e['m'] for m in r.measures.values() for e in m if e['h']==1 and e['p']=='r']
                    == [10,12], 'left-hand rests')
        if n == 3:
            line = 'CDEFGFEDC'
            for m in range(1,11):
                require([e['p'] for e in r.measures[m]] ==
                        ([line[m-1]+octave for octave in '54'] if m<10 else ['R','R']), m)
        for e in r.allnotes:
            require(e['mid'] in r.whites and e['fg'] in list('12345'), e)
            require(0 <= e['y'] < r.ROW and r.edges[e['m']][0] <= e['x'] <= r.edges[e['m']][1], e)
            if n == 2:
                keys = ['G4','A4','B4'] + (['C5','D5'] if part>=6 else [])
                require(e['h']==1 and int(e['fg'])==len(keys)-keys.index(e['p']), e)
            elif n in (8,9,10) and e['h']==1:
                require(e['p']=='G4' and e['fg']==('2' if n==8 else '3'), e)
            elif n != 11:
                step = 'CDEFG'.index(e['p'][0])
                require(e['p'][1] == str(5 - e['h']) and (n!=1 or e['h']==0), e)
                require(int(e['fg']) == (5-step if e['h'] else 1+step), e)
        for i in range(len(order)*beats):
            timeline.append((start/r.SR+i*r.sec, part, order[i//beats], i%beats))

    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', video]))
    streams = {s['codec_type']: s for s in info['streams']}
    v, a = streams['video'], streams['audio']
    require((v['codec_name'], v['width'], v['height'], a['codec_name'], a['channels'])
            == ('h264', 1920, 1080, 'aac', 2), 'format')
    fps = float(Fraction(v['avg_frame_rate']))
    length = states[-1][1]/r.SR
    require(fps == 30 and abs(float(v['duration']) - length) < 1/fps, 'video duration')
    require(abs(float(a['duration']) - float(v['duration'])) < 1/fps, 'audio duration')
    sound = np.frombuffer(subprocess.check_output([
        'ffmpeg','-v','error','-xerror','-i',video,'-ac','1','-ar','12000',
        '-f','f32le','-']),dtype='<f4')
    require(.05 < np.max(np.abs(sound)) < 1 and np.max(np.abs(sound[:600])) > .01, 'audio level')
    cap = cv2.VideoCapture(str(video))
    card = None
    for platform,ratio,width,height in [
        ('bilibili','16x9',1920,1080), ('bilibili','4x3',1440,1080),
        ('douyin','3x4',1080,1440), ('douyin','4x3',1440,1080),
        ('xiaohongshu','3x4',1080,1440)]:
        path = ROOT/'covers'/platform/f'{stem}-{ratio}.jpg'
        jpg = cv2.imdecode(np.frombuffer(path.read_bytes(),dtype=np.uint8),cv2.IMREAD_COLOR)
        require(jpg is not None and jpg.shape == (height,width,3), str(path))
        if ratio=='16x9':
            card = jpg
    # Sample shortly after every beat, including both passes of repeats.
    checks = {round((time+.08)*fps): (time, part, m, q, i)
              for i,(time,part,m,q) in enumerate(timeline)}
    current = None
    hits = 0
    frames = 0
    while cap.grab():
        frame = frames
        frames += 1
        if frame in (0,1):
            ok, decoded = cap.retrieve()
            require(ok, 'opening frame')
            if frame==0:
                require(cv2.PSNR(decoded,card)>30, 'cover mismatch')
            else:
                r.activate(states[0][2])
                target = cv2.cvtColor(r.render(1/fps),cv2.COLOR_RGB2BGR)
                require(cv2.absdiff(decoded,target).mean()<6, 'score missing on frame 1')
        if frame not in checks:
            continue
        time, part, m, q, i = checks[frame]
        if part != current:
            r.activate(states[part][2])
            current = part
        ok, im = cap.retrieve()
        require(ok, f'decode frame {frame}')
        expected = {(e['mid'],e['h']) for e in r.measures[m]
                    if e['mid'] is not None and e['q'] <= q < e['q'] + e['dur']}
        actual = set()
        for p in r.whites:
            x = r.xkey[p] + 31
            b,g,red = im[1003:1010,x:x+4].mean(axis=(0,1))
            if abs(b-red) > 65:
                actual.add((p, int(b>red)))
        require(actual == expected, f'beat {i+1} keys {actual}, expected {expected}')
        x1,x2 = r.edges[m]
        row = (m-1)//r.per + r.score.get('row_offset',0)
        y = r.TOP + max(0,row-(r.rows-r.VISIBLE))*r.ROW
        strip = im[y+5:y+9,x1+4:x2-4].astype(float)
        require(np.median(strip[:,:,2]-strip[:,:,0]) > 13, f'bar {m} highlight')
        for note in r.measures[m]:
            if note['mid'] is None or not note['q'] <= q < note['q']+note['dur']:
                continue
            nx, ny = note['x'], y+note['y']
            region = im[ny-14:ny+15,nx-14:nx+15].astype(float)
            color = region[:,:,2] - region[:,:,0]
            require(np.count_nonzero(color * (1 if note['h']==0 else -1) > 65) > 20,
                    f'bar {m} beat {q+1} note highlight {note["p"]}')
        # Test the fundamental of each struck note in the decoded audio.
        start = round(time*12000)
        data = sound[start:start+3000]
        amp = abs(np.fft.rfft(data * np.hanning(len(data)),12000))
        for e in r.measures[m]:
            if e['mid'] is None or e['q']!=q or e.get('continuation'):
                continue
            hz = round(440 * 2**((e['mid']-69)/12))
            require(max(amp[hz-6:hz+7]) > max(amp)*.035,
                    f'beat {i+1} audio {e["p"]}')
            hits += 1
    cap.release()
    require(frames == int(v['nb_frames']) and frames > max(checks), 'missing frames')
    print(f'PASS {stem}: {len(checks)} beats, {hits} notes, {frames} frames, {length:.2f}s', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('numbers', type=int, nargs='*')
    parser.add_argument('--videos', type=Path, default=ROOT/'videos')
    opts = parser.parse_args()
    for number in opts.numbers or [*VARIATIONS, *FORM]:
        check(number, opts.videos)

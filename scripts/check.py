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
    11: (24, 3, None), 12: (8, 4, None), 13: (8, 4, None),
    14: (8, 4, (1, 4)), 15: (16, 4, (9, 16)), 16: (16, 2, (9, 16)),
    17: (24, 4, None), 18: (16, 3, (9, 16)), 19: (16, 3, (9, 16)),
    20: (16, 4, (9, 16)),
}


def check(n, folder):
    stem = f'beyer-{n:03}'
    video = folder / (stem + '.mp4')
    def require(condition, message):
        if not condition:
            raise ValueError(f'{stem}: {message}')

    r.args = argparse.Namespace(bpm=None, clean=False)
    r.load_score(ROOT / 'assets' / (stem + '.json'))
    r.klavier.cache_clear()
    r.header.cache_clear()
    r.layout()
    r.keylayout()
    bars, beats, repeat = FORM[n]
    order = list(range(1, bars + 1))
    if repeat:
        a, b = repeat
        order = order[:b] + list(range(a, b+1)) + order[b:]
    require(r.order == order and r.beats == beats and r.rows == 3, 'form or meter')
    for e in r.allnotes:
        require(e['mid'] in r.whites and e['fg'] in list('12345'), e)
        require(0 <= e['y'] < r.ROW and r.edges[e['m']][0] <= e['x'] <= r.edges[e['m']][1], e)
        if n != 11:
            step = 'CDEFG'.index(e['p'][0])
            require(e['p'][1] == str(5 - e['h']), e)
            require(int(e['fg']) == (5-step if e['h'] else 1+step), e)

    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', video]))
    streams = {s['codec_type']: s for s in info['streams']}
    v, a = streams['video'], streams['audio']
    require((v['codec_name'], v['width'], v['height'], a['codec_name'], a['channels'])
            == ('h264', 1920, 1080, 'aac', 2), 'format')
    fps = float(Fraction(v['avg_frame_rate']))
    length = len(order)*beats*r.sec + .73
    require(fps == 30 and abs(float(v['duration']) - length) < 1/fps, 'video duration')
    require(abs(float(a['duration']) - float(v['duration'])) < 1/fps, 'audio duration')
    sound = np.frombuffer(subprocess.check_output([
        'ffmpeg','-v','error','-xerror','-i',video,'-ac','1','-ar','12000',
        '-f','f32le','-']),dtype='<f4')
    require(.05 < np.max(np.abs(sound)) < 1 and np.max(np.abs(sound[:600])) > .01, 'audio level')
    cap = cv2.VideoCapture(str(video))
    # Sample shortly after every beat, including both passes of repeats.
    checks = {round((i*r.sec+.08)*fps): (order[i//beats], i%beats, i)
              for i in range(len(order)*beats)}
    hits = 0
    frames = 0
    while cap.grab():
        frame = frames
        frames += 1
        if frame not in checks:
            continue
        m, q, i = checks[frame]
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
        y = r.TOP + (m-1)//r.per*r.ROW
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
        start = round(i*r.sec*12000)
        data = sound[start:start+3000]
        amp = abs(np.fft.rfft(data * np.hanning(len(data)),12000))
        for e in r.measures[m]:
            if e['mid'] is None or e['q']!=q:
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
    for number in opts.numbers or FORM:
        check(number, opts.videos)

"""Engrave an opening excerpt for the lesson title page, in the same key as the video."""
import json, sys
from argparse import Namespace
from pathlib import Path
import render as r

def engrave(path,portrait=False):
    base=json.loads(path.read_text(encoding='utf-8-sig'))
    sections=base.pop('sections',[{}])
    data={**base,**sections[0]}
    end=min(len(data['bars']), (3 if portrait else 5) if 'solo' in data else (2 if portrait else 4))
    data['per_row']=end
    data['phrases']=[p for p in data.get('phrases',[]) if p[3]<=end]
    r.args=Namespace(bpm=None,clean=True)
    r.load_score(data)
    tk=r.verovio.toolkit()
    tk.setOptions(dict(pageWidth=2100,pageHeight=1000,pageMarginLeft=2,pageMarginRight=2,
                       pageMarginTop=5,pageMarginBottom=5,breaks='none',adjustPageHeight=True,
                       spacingStaff=7,spacingLinear=.86,spacingNonLinear=.5,scale=200,
                       footer='none',header='none',font='Bravura',mnumInterval=0))
    if not tk.loadData(r.xmlrow(1,end)):raise RuntimeError(path)
    svg=tk.renderToSVG(1).replace('currentColor','#192e37').replace('color="black"','color="#192e37"')
    return r.resvg_py.svg_to_bytes(svg_string=svg,skip_system_fonts=True)

if __name__=='__main__':
    sys.stdout.buffer.write(engrave(Path(sys.argv[1]),'--portrait' in sys.argv))

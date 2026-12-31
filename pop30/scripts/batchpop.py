import sys, subprocess as sp, json, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
for folder in ['videos','audio','checks','scores']:Path(folder).mkdir(exist_ok=True)
def make(n):
 stem=f'pop-{n:03}'
 log=Path('checks')/(stem+'.log')
 with log.open('w',encoding='utf8') as f:
  def run(*args):
   print(n,args[1],flush=True)
   sp.run(args,stdout=f,stderr=sp.STDOUT,check=True)
  try:
   run('node','scripts/covers.cjs','--pop',str(n))
   run(sys.executable,'scripts/render.py','assets/'+stem+'.json','videos/'+stem+'.mp4','--gpu')
   run(sys.executable,'scripts/check_pop.py',str(n))
   print('OK',n,flush=True)
  except Exception as e:print('FAIL',n,e,flush=True);raise
with ThreadPoolExecutor(3) as pool:list(pool.map(make,map(int,sys.argv[1:])))

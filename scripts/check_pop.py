"""Compatibility entry point for the standalone pop series."""
from pathlib import Path
import subprocess,sys
if __name__=='__main__':
    raise SystemExit(subprocess.call([sys.executable,'scripts/check_pop.py',*sys.argv[1:]],cwd=Path(__file__).resolve().parents[1]/'pop30'))

"""Render selected Beyer lessons, replacing a video only after successful encoding."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("numbers", nargs="+", type=int)
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "videos")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    for number in args.numbers:
        stem = f"beyer-{number:03}"
        score = ROOT / "assets" / (stem + ".json")
        print(stem, flush=True)
        with tempfile.TemporaryDirectory(dir=out) as temp:
            output = Path(temp) / (stem + ".mp4")
            command = [sys.executable, ROOT / "scripts/render.py", score, output]
            subprocess.run(command + (["--gpu"] if args.gpu else []), cwd=temp, check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", output,
                            "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
            output.replace(out / output.name)


if __name__ == "__main__":
    main()

"""Local performance review. Python 3.9+ and FFmpeg with ebur128 and showwavespic."""
import argparse
import math
from pathlib import Path
import re
import subprocess
import sys


def ffmpeg(*args, check=True):
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-n", *map(str, args)],
        capture_output=True, encoding="utf-8", errors="replace",
    )
    if check and result.returncode:
        raise ValueError(result.stderr.strip()[-900:] or "FFmpeg failed")
    return result.stdout, result.stderr


def inspect(path):
    # FFmpeg exits nonzero with no output requested. Read only the input header.
    _, info = ffmpeg("-i", path, check=False)
    streams = [s.strip() for s in info.splitlines()
               if re.search(r"Stream #0:\d+.*?: (Audio|Video):", s)]
    if not streams:
        raise ValueError(info.strip()[-400:] or "No readable tracks")
    return info, streams


def scan(path):
    info, streams = inspect(path)
    for line in info.splitlines():
        if "Duration:" in line or "rotation of" in line or line.strip() in streams:
            print("  " + line.strip())
    if not any(": Audio:" in s for s in streams):
        print("  无音轨，单独核实机位与外录音频")
        return
    _, log = ffmpeg("-xerror", "-i", path, "-map", "0:a:0", "-af",
                    "ebur128=peak=true:framelog=verbose", "-f", "null", "-")
    summary = log.rsplit("Summary:", 1)[-1]
    values = [re.search(rf"\b{k}:\s*(-?inf|[-+.\d]+)\s", summary)
              for k in ("I", "LRA", "Peak")]
    if not all(values):
        raise ValueError("无法读取 ebur128 摘要\n" + summary[-500:])
    loudness, span, peak = [float(v[1]) for v in values]
    print(f"  {loudness} LUFS | LRA {span} LU | {peak} dBTP")
    if peak <= -60:
        print("  疑似全静音或极低电平，请试听核实")


def window(path, at, out):
    if not math.isfinite(at) or at < 0:
        raise ValueError("时间须为非负秒数")
    info, streams = inspect(path)
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    if duration and at >= sum(float(n)*k for n, k in zip(duration.groups(), (3600, 60, 1))):
        raise ValueError("时间超出媒体长度")
    if not all(any(f": {kind}:" in s for s in streams) for kind in ("Audio", "Video")):
        raise ValueError("取样需同时有声音和画面")
    start = max(0, at - 2)
    out.mkdir(parents=True, exist_ok=False)
    wav = out / "context.wav"
    ffmpeg("-ss", start, "-i", path, "-t", at + 2 - start, "-map", "0:a:0",
           "-c:a", "pcm_f32le", wav)
    ffmpeg("-i", wav, "-filter_complex",
           "showwavespic=s=1600x400:split_channels=1:colors=0x69D4F5|0xFCB95A",
           "-frames:v", 1, "-update", 1, out / "wave.png")
    # Each cell samples 100 ms, with the central event normally in cell 5.
    first = max(0, at - .45)
    ffmpeg("-ss", first, "-i", path, "-map", "0:v:0", "-vf",
           "fps=10:round=near,scale=480:-2,tile=3x3:padding=2",
           "-frames:v", 1, "-update", 1, out / "motion.jpg")
    if not (out / "motion.jpg").is_file():
        raise ValueError("无法提取手部画面")
    print(f"  {out} | 音频目标位置 +{at-start:.3f}s | 九格从 {first:.3f}s 起，每格约 0.1s")


def packets(path, track):
    data, _ = ffmpeg("-v", "error", "-copyts", "-i", path, "-map", f"0:{track}:0",
                     "-c", "copy", "-copytb", "1", "-f", "framehash", "-hash", "sha256", "-")
    rows = [s for s in data.splitlines() if s and not s.startswith("#")]
    if not rows:
        raise ValueError(f"没有可比对的数据包 {track}")
    return [s for s in data.splitlines() if s.startswith(("#tb ", "#extradata "))], rows


def verify(path, same_audio, same_video):
    ffmpeg("-v", "error", "-xerror", "-i", path, "-map", "0:v:0", "-map", "0:a:0",
           "-f", "null", "-")
    print("  首条视频和音频轨完整解码通过")
    for kind, ref, label in (("a", same_audio, "音频"), ("v", same_video, "视频")):
        if ref is not None:
            if packets(path, kind) != packets(ref, kind):
                raise ValueError(f"{label}包、时间信息或编码配置有差异，需核对")
            print(f"  {label}逐包 SHA-256、时间基和时间戳与参照一致")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("scan", help="列出媒体信息并测量第一条音轨").add_argument(
        "files", nargs="+", type=Path)
    w = sub.add_parser("window", help="提取时间点附近的原声、波形和九格画面")
    w.add_argument("file", type=Path)
    w.add_argument("at", type=float, help="相对文件开头的秒数")
    w.add_argument("out", type=Path, help="新建目录")
    v = sub.add_parser("verify", help="全片解码，可指定需原样保留的参照轨道")
    v.add_argument("file", type=Path)
    v.add_argument("--same-audio-as", type=Path)
    v.add_argument("--same-video-as", type=Path)
    args = parser.parse_args()
    failed = False
    for path in (args.files if args.action == "scan" else [args.file]):
        print(path.name, flush=True)
        try:
            if args.action == "scan":
                scan(path.resolve(strict=True))
            elif args.action == "window":
                window(path.resolve(strict=True), args.at, args.out.resolve())
            else:
                verify(path.resolve(strict=True), args.same_audio_as, args.same_video_as)
        except (OSError, ValueError) as exc:
            print(f"  {exc}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

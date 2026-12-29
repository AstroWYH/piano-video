# 钢琴跟弹视频

[观看《布谷鸟》](videos/beyer-011.mp4) · 拜厄作品 101 第 11 条 · 108 拍/分钟 · 约 41 秒

![第 12 小节换手预备](videos/beyer-011.png)

每屏三行钢琴大谱表，底部固定键盘。青色表示左手，橙色表示右手。圈内数字对应指法，拇指为 1，小指为 5。空圈提示下一处手位，亮键时再弹。

## 在 Windows 上重新生成

在仓库根目录运行。需要 Python 3.11、可在命令行调用的 FFmpeg 和 FFprobe，以及微软雅黑、华文楷体和 Arial 字体。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json preview.png --frame 18.9
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json result.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,duration -of compact result.mp4
~~~

可加 --gpu 使用 NVIDIA NVENC，--clean 隐藏关键点与换位预备。--bpm 覆盖曲目速度。默认仅输出一份常速成片。

[曲目记录](assets/beyer-011.json) 将小节、左右手、指法和提示保存在一起。首 12 小节由右手演奏旋律，第 13 小节起交给左手。录入下一首时参照 [Skill 说明](SKILL.md) 的数据格式及适用范围。

## 来源

- 乐谱依据 [彼得斯版第 23 页](https://el-atril.com/partituras/Beyer/Op101%20Vorschule_im_Klavierspiel.pdf#page=23) 的学生声部。Ferdinand Beyer，Op. 101，Adolf Ruthardt 校订，Peters 8033，1895 年。依据书中手位补充指法。
- [Salamander Grand Piano V2](https://github.com/Tonejs/audio/tree/master/salamander) 琴键采样由 Alexander Holm 制作，采用 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 授权。渲染时对独立琴键采样裁切、移调、调整包络并混音。
- 谱面使用 [Verovio](https://github.com/rism-digital/verovio) 排版。

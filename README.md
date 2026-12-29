# 钢琴跟弹视频

**[第 11–20 条视频目录与练习进度](PROGRESS.md)**　·　[从《布谷鸟》开始](videos/beyer-011.mp4)　·　[制作 Skill](SKILL.md)

![第 12 小节换手预备](videos/beyer-011.png)

每条一个视频，整首三行同屏，底部固定键盘。青色表示左手，橙色表示右手。拇指为 1，小指为 5。空圈提示下一处手位，亮键时再弹。第 18 条的「3 + 1」表示中指和拇指同时按键。

## 换电脑继续

只跟弹时，登录有权限的 GitHub 账号，打开[视频目录](PROGRESS.md)下载 MP4 即可。也可以克隆仓库后直接打开 videos 文件夹，离线播放无需安装 Python。

需要在另一台电脑上使用 Codex 制作或更新视频时，可把仓库直接克隆到该配置的技能目录。以下是 Windows PowerShell 命令。已有同名技能时先检查其来源，保留本地改动。

~~~powershell
$base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME\.codex" }
$repo = Join-Path $base 'skills\piano-video'
git clone https://github.com/AstroWYH/piano-video.git "$repo"
~~~

打开这个目录并新建 Codex 会话，输入「用 $piano-video 读取进度，继续练拜厄」。以后每次换电脑，先在仓库根目录运行以下命令。若有本地改动，先保存并处理差异。另一台电脑上已经推送的进度、视频和 Skill 会一起更新。

~~~powershell
git status --short --branch
git pull --ff-only
~~~

## 在 Windows 上重新生成

在仓库根目录运行。需要 Python 3.11、可在命令行调用的 FFmpeg 和 FFprobe。默认采用微软雅黑、华文楷体和 Arial。缺少字体时可用 PIANO_FONT 指向支持中文的字体文件。普通电脑默认用 CPU 编码。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json preview.png --frame 18.9
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json result.mp4
.\.venv\Scripts\python.exe scripts\check.py
~~~

最后一行检查 videos 中的十条正式成片。只检查指定曲目可在命令末尾加编号，如 14 18。批量重做时可先输出到单独目录，再检查结果。

~~~powershell
.\.venv\Scripts\python.exe scripts\batch.py (11..20) --out review
.\.venv\Scripts\python.exe scripts\check.py --videos review
~~~

可加 --gpu 使用 NVIDIA NVENC。单曲渲染时 --clean 隐藏提示，--bpm 覆盖速度。正式成片以谱面中记录的速度为准。

[曲目记录](assets/beyer-011.json) 将小节、左右手、指法和提示保存在一起。首 12 小节由右手演奏旋律，第 13 小节起交给左手。录入下一首时参照 [Skill 说明](SKILL.md) 的数据格式及适用范围。

## 来源

- 乐谱依据 [彼得斯版第 23–26 页](https://el-atril.com/partituras/Beyer/Op101%20Vorschule_im_Klavierspiel.pdf#page=23)。Ferdinand Beyer，Op. 101，Adolf Ruthardt 校订，Peters 8033，1895 年。第 11 条取学生声部，第 12–20 条为双手练习。依据书中手位补充指法。
- [Salamander Grand Piano V2](https://github.com/Tonejs/audio/tree/master/salamander) 琴键采样由 Alexander Holm 制作，采用 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 授权。渲染时对独立琴键采样裁切、移调、调整包络并混音。
- 谱面使用 [Verovio](https://github.com/rism-digital/verovio) 排版。

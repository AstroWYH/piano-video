# 钢琴跟弹视频

**[流行钢琴30练 · 视频与练习目录](POP30.md)**　·　[拜厄 1–30 条与进度](PROGRESS.md)　·　[第一条谱面](assets/beyer-001.json)　·　[布谷鸟谱面](assets/beyer-011.json)　·　[制作 Skill](SKILL.md)

![第 12 小节换手预备](videos/beyer-011.png)

每条一个视频，上方三行谱，底部固定键盘。第 1、2 条随变奏推进换行。青色数字是左手指法，橙色数字是右手指法。拇指为 1，小指为 5。空圈提示下一处手位，亮键时再弹。第 18 条的「3 + 1」表示中指和拇指同时按键。

## 流行钢琴30练

从固定手位和双手交接开始，逐步加入音阶、转位、分解和弦、切分、双音与踏板，最后六首用完整小品串起来。点[目录](POP30.md)里的 BV 号看视频，点 JSON 查看谱面和逐音指法。已安装下方依赖时可以在本地重建任一首。

~~~powershell
python scripts/render.py assets/pop-015.json videos/pop-015.mp4
python scripts/check_pop.py 15
~~~

全套生成与检查见 [Skill](SKILL.md#流行钢琴30练)。拜厄与原创练习的编号彼此独立。

## 换电脑继续

当前成片只在本机 videos 文件夹保存。仓库同步谱面、封面、工具和进度。第 11–20 条的历史视频保留旧版。新电脑需要当前视频时，从原电脑复制对应 MP4，或按下文在本地生成带封面的版本。

需要在另一台电脑上使用 Codex 制作或更新视频时，可把仓库直接克隆到该配置的技能目录。以下是 Windows PowerShell 命令。已有同名技能时先检查其来源，保留本地改动。

~~~powershell
$base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME\.codex" }
$repo = Join-Path $base 'skills\piano-video'
git clone https://github.com/AstroWYH/piano-video.git "$repo"
~~~

打开这个目录并新建 Codex 会话，输入「用 $piano-video 读取进度，继续练拜厄」。以后每次换电脑，先在仓库根目录运行以下命令。若有本地改动，先保存并处理差异。另一台电脑上已经推送的进度、谱面、封面和 Skill 会一起更新。

~~~powershell
git status --short --branch
git pull --ff-only
~~~

## 制作封面

打开 [B 站](covers/bilibili)、[抖音](covers/douyin)、[小红书](covers/xiaohongshu) 目录，按三位编号取图。小红书由作者手动发布。视频使用 1920 × 1080 横版作为第一帧，第二帧恢复跟弹，音频从零秒开始。4:3 图为 1440 × 1080，3:4 图为 1080 × 1440。

已有封面可直接用于渲染。新曲或更改曲目、谱面后，先按下节安装 Python 依赖，再用 Node.js 和 npm 运行以下命令。示例只生成第 1–3 条，省略编号则重新生成拜厄系列全部封面。模板取自对应 JSON 的开头小节，可设置 cover_title 指定二至五字的副标题。默认使用华文宋体和微软雅黑。

~~~powershell
npm.cmd install --ignore-scripts --no-fund --no-audit
$env:PIANO_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
node scripts/covers.cjs 1 2 3
~~~

备用合集封面采用第 11 条《布谷鸟》的开头谱例。运行 `node scripts/collection.cjs` 可重新生成 [16∶9](covers/bilibili/beyer-collection-16x9.jpg)、[4∶3](covers/bilibili/beyer-collection-4x3.jpg) 和 [方形](covers/bilibili/beyer-collection-1x1.jpg) 三种尺寸。

## 在 Windows 上重新生成

在仓库根目录运行。需要 Python 3.11、可在命令行调用的 FFmpeg 和 FFprobe。默认采用微软雅黑、华文楷体和 Arial。缺少字体时可用 PIANO_FONT 指向支持中文的字体文件。普通电脑默认用 CPU 编码。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json preview.png --frame 18.9
.\.venv\Scripts\python.exe scripts\render.py assets\beyer-011.json result.mp4
.\.venv\Scripts\python.exe scripts\batch.py (1..30)
.\.venv\Scripts\python.exe scripts\check.py
~~~

最后一行检查 videos 中的全部成片。只检查指定曲目可在命令末尾加编号，如 1 2 3。批量重做时可先输出到单独目录，再检查结果。

~~~powershell
.\.venv\Scripts\python.exe scripts\batch.py (1..30) --out review
.\.venv\Scripts\python.exe scripts\check.py --videos review
~~~

可加 --gpu 使用 NVIDIA NVENC。单曲渲染时 --clean 隐藏提示，--bpm 覆盖速度。正式成片以谱面中记录的速度为准。

[曲目记录](assets/beyer-011.json) 将小节、左右手、指法和提示保存在一起。首 12 小节由右手演奏旋律，第 13 小节起交给左手。录入下一首时参照 [Skill 说明](SKILL.md) 的数据格式及适用范围。

## 来源

- 第 21–30 条采用同一彼得斯版第 26–29 页。第 24 条《小蜜蜂》每分钟 96 拍，第 25 条每分钟 100 拍，其余每分钟 88 拍。第 29 条的同音延音线跨小节保持。

- 第 4–10 条采用彼得斯版第 19、21、23 页学生声部，练习速度依次为每分钟 88、88、90、88、88、100、96 拍。
- 第 1–3 条采用同一[彼得斯版](https://el-atril.com/partituras/Beyer/Op101%20Vorschule_im_Klavierspiel.pdf#page=11)第 11、13、15、17、19 页，仅演奏学生声部。每分钟 88 拍是视频练习速度。

- 乐谱依据 [彼得斯版第 23–26 页](https://el-atril.com/partituras/Beyer/Op101%20Vorschule_im_Klavierspiel.pdf#page=23)。Ferdinand Beyer，Op. 101，Adolf Ruthardt 校订，Peters 8033，1895 年。第 11 条取学生声部，第 12–20 条为双手练习。依据书中手位补充指法。
- [Salamander Grand Piano V2](https://github.com/Tonejs/audio/tree/master/salamander) 琴键采样由 Alexander Holm 制作，采用 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 授权。渲染时对独立琴键采样裁切、移调、调整包络并混音。
- 谱面使用 [Verovio](https://github.com/rism-digital/verovio) 排版。

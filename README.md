# 美剧台词预读工具

这个文件夹里现在已经有一个本地脚本，可以把你之后下载的英文字幕整理成“每集一份”的英文句子清单，适合你在看剧前先通读一遍。

## 你最适合下载什么

优先下载英文字幕，不必先下载视频。

- 推荐格式：`.srt`
- 也支持：`.vtt`、`.ass`、`.ssa`
- 最好每一集一个字幕文件，例如：
  - `Stranger Things S01E01.srt`
  - `Stranger Things S01E02.srt`

## 使用方法

1. 在当前目录下新建一个 `subtitles` 文件夹。
2. 把每一集的英文字幕文件放进去。
3. 在这个目录打开终端后运行：

```powershell
python .\extract_subtitle_sentences.py
```

运行后，脚本会在 `output` 文件夹里生成结果，例如：

- `Stranger Things S01E01.sentences.txt`
- `Stranger Things S01E02.sentences.txt`

## 可选命令

如果你的字幕不在默认的 `subtitles` 文件夹里，可以指定输入目录：

```powershell
python .\extract_subtitle_sentences.py --input "D:\subs" --output ".\output"
```

如果你想过滤掉太短的碎片句，可以调大最少单词数：

```powershell
python .\extract_subtitle_sentences.py --min-words 3
```

## 输出长什么样

每一集会生成一个纯文本文件，内容类似：

```text
1. I don't want to go.
2. We should tell the police.
3. What happened to him?
```

## 下一步

你把英文字幕下载好放进来以后，我可以继续帮你：

- 直接跑一遍，帮你把每一集句子导出来
- 再按难度筛选，做成更适合预习的版本
- 或者把每集整理成“英文句子 + 生词提示”的学习版

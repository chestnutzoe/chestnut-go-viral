# Chestnut Go Viral

**Chestnut 出品 · 免费 YouTube 长视频研究 Skill · 支持 Codex 和 Claude Code**

一条 10 万播放的视频，放在平时只有 5,000 播放的频道里，就是 20 倍。这个 Skill 帮你找出这样的作品，看看它们讲了什么、怎么开场，以及观众在评论里追问了什么。

## 安装

需要 Git、Python 3.11 或更新版本和 pip。可让你的 AI 助手按下面这段话安装。

> 请从 https://github.com/chestnutzoe/chestnut-go-viral 安装 Chestnut Go Viral。先检查仓库代码，再把仓库放入当前客户端的个人 skills 目录，按 README 在仓库的 .deps 目录安装依赖并运行测试。已有同名目录时请保留原文件。

也可以在 macOS 或 Linux 终端手动安装。Codex 使用第一条目录设置，Claude Code 用户将第一行换成 `dest="$HOME/.claude/skills/chestnut-go-viral"`。

```sh
dest="$HOME/.agents/skills/chestnut-go-viral"
git clone https://github.com/chestnutzoe/chestnut-go-viral.git "$dest" &&
cd "$dest" &&
python3 -m pip install --target .deps -r requirements.txt &&
python3 -B scripts/test_research.py
```

重新打开客户端会话，试试这句话。

> 用 Chestnut Go Viral 查 @JeffSu 最近的 5–30 分钟视频。找出表现最突出的三条，与普通作品比较，附原片链接、播放量和计算依据。没有达到 10 倍的就直接告诉我。

## 可以怎么用

| 研究任务 | 模式 | 示例输入 |
| --- | --- | --- |
| 找异常视频 | trend-scout | AI workflows |
| 研究一个频道 | creator-deep-dive | @JeffSu |
| 比较多个频道 | niche-analysis | one person business |
| 比较前后两次查询 | genre-monitor | creator business |

也可以在安装目录直接运行命令。

```sh
python3 -B scripts/research.py creator-deep-dive @JeffSu
python3 -B scripts/research.py niche-analysis "one person business" --channels 8 --max-subs 20000
python3 -B scripts/research.py history
python3 -B scripts/research.py --help
```

## 怎么看结果

默认筛选 5–30 分钟的视频。用单片累计播放量除以同频道此前最多 20 条符合时长范围的视频播放量中位数。达到 10 倍标记为异常。对照不足 5 条或中位数为零时不评分。默认搜索先取 20 条候选，再筛时长，最多补查 5 个频道。可用 --limit 和 --channels 调整。

搜索只覆盖返回的样本。公开页面的数字和日期可能取整，旧片积累时间更长，付费推广也可能影响结果。看不到真实留存、观看来源或完整投流记录。首次查询只能建立基线，后续用相同条件查询才有机会看到变化。没有后台定时服务。

## 费用和数据

Chestnut 免费提供此 Skill，允许个人和团队免费下载、安装和使用。无需付费订阅 Chestnut 或购买插件。AI 客户端和外部服务可能有自己的费用与限制。

默认通过 yt-dlp 请求 YouTube 公开页面，网络或平台限制可能导致无法读取。可选环境变量 YOUTUBE_API_KEY 可启用 Google 官方接口并消耗对应配额。字幕仍依赖公开字幕轨道。请遵守平台规则和内容使用权。不要把密钥写进对话或仓库。

本地报告和追踪设置保存在 `~/.chestnut-go-viral/research.sqlite`。脚本不会把报告发给 Chestnut。AI 客户端如何处理对话和命令输出取决于你的客户端设置。

---
name: novel-translator
description: 《愿这双手捧起幸福》日译中 EPUB 自动化翻译工作流。用于解包日文 EPUB、依据 AGENTS.md 与 glossary.md 分批并发翻译、审校假名残留与翻译腔，并重新打包为中文 EPUB。
---

# Novel Translator 工作流指南

本技能定义《愿这双手捧起幸福》（`願わくばこの手に幸福を - ショーン田中.epub`）从日文原版 EPUB 到中文 EPUB 的标准自动化翻译流程。

## 前置检查

开始翻译前，确认工作区根目录存在以下文件：
- `AGENTS.md`（全局翻译规范与角色语气）
- `glossary.md`（专有名词术语表）
- `scripts/epub_tool.py`（纯标准库解包/打包脚本）

## 标准执行流程

### 第一步：解包原版 EPUB

运行解包命令，将原 EPUB 解压至 `work/raw_epub/`，并按章节顺序提取为 `work/ja/0000.json` 等文件：

```powershell
python scripts/epub_tool.py unpack "願わくばこの手に幸福を - ショーン田中.epub"
```

解包后每个 JSON 文件结构如下：
```json
{
  "index": 0,
  "source_file": "EPUB/0_1.xhtml",
  "title": "章节日文标题",
  "paragraphs": ["正文段落...", "", "＊", "..."]
}
```

### 第二步：按批次并发翻译至 `work/zh/`

1. 每次派发翻译任务前，必须完整读取 `AGENTS.md` 与 `glossary.md`。
2. 按章节顺序分批（建议每批 5–10 章，或通过子代理并发处理独立批次）读取 `work/ja/XXXX.json`，翻译 `title` 与 `paragraphs`，输出到同名的 `work/zh/XXXX.json`。
3. 翻译硬性要求：
   - **保留元信息**：`index` 与 `source_file` 必须与原 JSON 完全一致。
   - **段落一一对应**：`paragraphs` 数组长度必须与 `work/ja/XXXX.json` 严格相同。
   - **保留空行与分隔符**：原文为 `""` 的项保持为 `""`；原文为 `＊` 的场景分隔符原样保留。
   - **文风与语气**：补全第一人称“我”等隐含主语，合并日语过碎的逗号短句，严格贴合 `AGENTS.md` 中各角色的说话语气与 `glossary.md` 译名。
   - **动态更新术语表与通知审阅**：若遇到 `glossary.md` 尚未收录的新专有名词，先补充至 `glossary.md` 并在第一时间通知用户审阅译法是否达意，确认后再统一沿用。

### 第三步：质量审校（假名残留、漏译与翻译腔检查）

每完成一批翻译后，执行自动化检查与人工抽检：

1. **结构与假名残留检查**（检查段落数、空行、`＊` 分隔符及日文平/片假名残留）：

```powershell
python -c "import json, re, pathlib; ja_dir, zh_dir = pathlib.Path('work/ja'), pathlib.Path('work/zh'); kana = re.compile(r'[\u3040-\u309f\u30a0-\u30ff]'); issues = []; [issues.append((p.name, 'len mismatch')) if len(json.loads(p.read_text('utf-8'))['paragraphs']) != len(json.loads((ja_dir/p.name).read_text('utf-8'))['paragraphs']) else [issues.append((p.name, i, s[:30])) for i, s in enumerate([json.loads(p.read_text('utf-8'))['title']] + json.loads(p.read_text('utf-8'))['paragraphs']) if kana.search(s)] for p in sorted(zh_dir.glob('*.json'))]; print('Issues:', len(issues), issues[:20])"
```

2. **文风抽检**：重点审校对话与主角内心独白，消除“的/着/了/进行/被……所”等机翻腔，确认主角路基斯、阿琉艾诺、卡莉亚等角色语气准确自然。

### 第四步：打包输出中文 EPUB

确认 `work/zh/` 下目标章节全部通过审校后，执行打包命令生成中文 EPUB：

```powershell
python scripts/epub_tool.py pack "願わくばこの手に幸福を - ショーン田中.epub" "愿这双手捧起幸福.epub"
```

打包脚本会自动：
- 将 `work/zh/*.json` 的译文与标题回填至对应 `EPUB/*.xhtml`；
- 同步更新 `EPUB/nav.xhtml` 与 `*.ncx` 目录中的章节标题；
- 将 `mimetype` 置于 ZIP 首位且无压缩（`ZIP_STORED`），其余文件常规压缩输出为合规 EPUB。

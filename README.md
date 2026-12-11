# 愿这双手捧起幸福（願わくばこの手に幸福を）

<p align="center">
  <img src="cover.jpg" alt="愿这双手捧起幸福 封面" width="320" />
</p>

日本轻小说 **《願わくばこの手に幸福を》**（译名：**《愿这双手捧起幸福》**，作者：**ショーン田中**）的简体中文翻译与 EPUB 自动化构建仓库。

---

## 📖 作品简介

> 路基斯一直同行在救世之旅的队伍中。  
> 然而他在队里扮演的角色，却只是打杂和守夜。  
> 终日遭到女伴们的疏远，承受着她们冰冷的视线。  
>   
> 唯独青梅竹马阿琉艾诺的存在，勉强将他留在这支队伍里。  
> 哪怕她早已被那个被称为救世者的男人夺去了芳心。  
>   
> 失意与惯性交织的每一天。  
> 就在这样的日子里，一道造访而来的黑影对他宣告：  
>   
> **“我只给你这一次机会——将一切尽数涂抹，重新描绘名为‘人生’这幅画卷的机会！”**

- **日文原名**：願わくばこの手に幸福を
- **原作作者**：[ショーン田中](https://mypage.syosetu.com/1113657/)
- **连载平台**：[小説家になろう (n3170ed)](https://ncode.syosetu.com/n3170ed/)（2017-07-23 ～ 2021-09-09，全 664 话完结）
- **标签**：高度奇幻 / 时间回溯 / 黑暗 / 战记 / 复仇 / 救赎

---

## 📊 翻译进度

| 项目 | 进度 | 说明 |
| --- | --- | --- |
| **正文章节** | **236 / 664**（35.5%） | 已完成 `0000`（序章 楔子《死心度日与奇妙邂逅》）至 `0235`（第二百三十五话 终结） |
| **EPUB 成品** | 已同步构建 | 根目录 [`愿这双手捧起幸福.epub`](./愿这双手捧起幸福.epub) 已包含上述已译章节与封面、中文目录 |

---

## 📂 目录结构

```text
.
├── AGENTS.md                           # 全局翻译规范、叙事基调与核心角色语气锁定
├── glossary.md                         # 专有名词术语表（人物、组织、地名、术式与设定）
├── translation_notes.md                # 翻译注意事项、译名变更说明与译注备忘
├── reference_chapter.txt               # 文风参考基准章节
├── cover.jpg                           # 中文 EPUB 打包使用的封面图
├── 愿这双手捧起幸福.epub                 # 当前已构建的中文 EPUB 成品
├── 願わくばこの手に幸福を - ショーン田中.epub  # 原版日文 EPUB 源文件
├── scripts/
│   └── epub_tool.py                    # 纯 Python 标准库 EPUB 解包/打包工具
├── work/
│   ├── meta_zh.json                    # 中文书名、简介与详情页元数据
│   ├── ja/                             # 解包后的日文章节 JSON（0000.json ~ 0663.json）
│   └── zh/                             # 已翻译的中文章节 JSON（0000.json ~ 0181.json）
├── _illustrations/                     # 单行本官方封面归档与版权来源说明
└── .agent/skills/novel-translator/     # 自动化翻译工作流技能定义
```

---

## 🛠️ 使用指南

本项目打包脚本 [`scripts/epub_tool.py`](scripts/epub_tool.py) 仅依赖 **Python 3.10+ 标准库**，无需安装任何第三方依赖。

### 1. 直接阅读
直接下载根目录的 [`愿这双手捧起幸福.epub`](./愿这双手捧起幸福.epub)，导入任意支持 EPUB 格式的阅读器即可阅读已翻译章节。

### 2. 解包原版 EPUB（如需重新提取日文 JSON）
```bash
python scripts/epub_tool.py unpack "願わくばこの手に幸福を - ショーン田中.epub"
```
会在 `work/raw_epub/` 解压原始文件，并在 `work/ja/` 生成按章节编号的 JSON 文件。

### 3. 打包生成中文 EPUB
翻译并审校 `work/zh/XXXX.json` 后，执行：
```bash
python scripts/epub_tool.py pack "願わくばこの手に幸福を - ショーン田中.epub" "愿这双手捧起幸福.epub"
```
打包脚本会自动完成以下操作：
- 校验 `work/zh/*.json` 与 `work/ja/*.json` 的段落数量是否严格一致；
- 将译文与中文标题回填至对应 XHTML 章节；
- 读取 `work/meta_zh.json` 更新作品详情页与 OPF/NCX 元数据；
- 自动检测根目录 `cover.*` 并嵌入封面；
- 同步更新 `nav.xhtml` 与 `toc.ncx` 目录并输出合规 EPUB。

### 4. 质量检查（假名残留与段落对齐）
```bash
python -c "import json, re, pathlib; ja_dir, zh_dir = pathlib.Path('work/ja'), pathlib.Path('work/zh'); kana = re.compile(r'[\u3040-\u309f\u30a0-\u30ff]'); issues = []; [issues.append((p.name, 'len mismatch')) if len(json.loads(p.read_text('utf-8'))['paragraphs']) != len(json.loads((ja_dir/p.name).read_text('utf-8'))['paragraphs']) else [issues.append((p.name, i, s[:30])) for i, s in enumerate([json.loads(p.read_text('utf-8'))['title']] + json.loads(p.read_text('utf-8'))['paragraphs']) if kana.search(s)] for p in sorted(zh_dir.glob('*.json'))]; print('Issues:', len(issues), issues[:20])"
```

---

## ✍️ 翻译规范与质控

为保证长篇连载翻译的风格统一与阅读体验，所有章节均遵循以下约束：
- **文风与忠实度**：以 [`reference_chapter.txt`](reference_chapter.txt) 为基准，保持克制、沉郁、冷峻的自嘲叙事节奏；补全日语省略的主语，合并过碎短句，消除机翻腔。
- **角色语气锁定**：在 [`AGENTS.md`](AGENTS.md) 中明确限定了路基斯、阿琉艾诺、卡莉亚、理查德、赫尔特、菲亚拉特等主要角色在不同时期的说话语气。
- **术语统一**：全书人名、地名、教派、术式与设定词汇严格对照 [`glossary.md`](glossary.md) 执行。
- **结构对齐**：译文 JSON 与日文原文 JSON 保持严格的段落数量一一对应，保留空行与 `＊` 场景分隔符。

---

## ⚖️ 版权与免责声明

1. 本项目仅用于个人学习、日语翻译练习与同好交流，**严禁用于任何商业用途**。
2. 《願わくばこの手に幸福を》原作著作权归原作者 **ショーン田中** 及出版方 **TO BOOKS**（小説単行本第 1～3 卷）所有，插画著作权归插画师 **おちゃう** 所有。
3. 仓库内仅收录 Web 版开源公开文本的翻译与出版方商品页公开展示的封面图；若支持原作，请通过官方渠道购买日文单行本或电子版（详情见 [`_illustrations/README.md`](_illustrations/README.md)）。

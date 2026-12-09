#!/usr/bin/env python3
"""Pure standard-library EPUB unpack/pack tool for novel translation workflow."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

CHAPTER_RE = re.compile(r"^EPUB/(\d+)_(\d+)\.xhtml$")
ARC_EPISODE_RE = re.compile(
    r"^((?:第[一二三四五六七八九十百千万零两0-9]+章|最终章|最終章).*?)\s+(第[一二三四五六七八九十百千万零两0-9]+[話话].+)$"
)
SPECIAL_ARC_EPISODE_RE = re.compile(r"^(序章|次章|终章|終章)\s+(.+)$")
EPISODE_ONLY_RE = re.compile(r"^第[一二三四五六七八九十百千万零两0-9]+[話话]")
NAV_TOC_STYLE = """    <style type="text/css">
      nav#toc ol {
        list-style: none;
        padding-left: 0;
        margin: 0.4em 0;
      }
      nav#toc > ol > li {
        margin-top: 0.6em;
        font-weight: bold;
      }
      nav#toc ol ol {
        padding-left: 1.8em;
        margin-top: 0.25em;
      }
      nav#toc ol ol li {
        font-weight: normal;
        margin-top: 0.2em;
      }
    </style>"""
XHTML_NS = "http://www.w3.org/1999/xhtml"
NCX_NS = "http://www.daisy.org/z3986/2005/ncx/"


def _local_name(tag: str) -> str:
    """Return the local tag name without XML namespace."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _extract_plain_text(elem: ET.Element) -> str:
    """Extract text from an XHTML element, skipping <rt> and <rp> ruby annotations."""
    parts: list[str] = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        name = _local_name(child.tag)
        if name not in ("rt", "rp"):
            parts.append(_extract_plain_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def _chapter_sort_key(rel_path: str) -> tuple[int, int]:
    match = CHAPTER_RE.match(rel_path)
    if not match:
        return (sys.maxsize, sys.maxsize)
    return (int(match.group(1)), int(match.group(2)))


def _parse_chapter_xhtml(xhtml_bytes: bytes) -> tuple[str, list[str]]:
    """Parse chapter title and <p> paragraphs from an XHTML file."""
    root = ET.fromstring(xhtml_bytes)

    title = ""
    h1_elem = root.find(f".//{{{XHTML_NS}}}h1")
    if h1_elem is None:
        h1_elem = root.find(".//h1")
    if h1_elem is not None:
        title = _extract_plain_text(h1_elem).strip()

    if not title:
        title_elem = root.find(f".//{{{XHTML_NS}}}title")
        if title_elem is None:
            title_elem = root.find(".//title")
        if title_elem is not None:
            title = _extract_plain_text(title_elem).strip()

    paragraphs: list[str] = []
    body_elem = root.find(f".//{{{XHTML_NS}}}section[@class='chapter-body']")
    if body_elem is None:
        body_elem = root.find(f".//{{{XHTML_NS}}}body")
    if body_elem is None:
        body_elem = root

    for p_elem in body_elem.findall(f".//{{{XHTML_NS}}}p"):
        text = _extract_plain_text(p_elem).strip()
        paragraphs.append(text)

    return title, paragraphs


def unpack_epub(epub_path: Path, work_dir: Path) -> None:
    """Unpack EPUB to work/raw_epub and export chapters to work/ja/XXXX.json."""
    if not epub_path.is_file():
        raise FileNotFoundError(f"EPUB file not found: {epub_path}")

    raw_dir = work_dir / "raw_epub"
    ja_dir = work_dir / "ja"
    zh_dir = work_dir / "zh"

    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    ja_dir.mkdir(parents=True, exist_ok=True)
    zh_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(epub_path, "r") as zf:
        zf.extractall(raw_dir)
        chapter_files = sorted(
            [name for name in zf.namelist() if CHAPTER_RE.match(name)],
            key=_chapter_sort_key,
        )

    for idx, rel_path in enumerate(chapter_files):
        xhtml_path = raw_dir / rel_path
        title, paragraphs = _parse_chapter_xhtml(xhtml_path.read_bytes())
        payload = {
            "index": idx,
            "source_file": rel_path,
            "title": title,
            "paragraphs": paragraphs,
        }
        out_file = ja_dir / f"{idx:04d}.json"
        out_file.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    print(
        f"Unpacked {epub_path} -> {raw_dir}\n"
        f"Exported {len(chapter_files)} chapters -> {ja_dir}"
    )


def _normalize_chapter_title(title: str) -> str:
    """Remove 《》 around chapter/arc names and ensure a single space separator."""
    cleaned = re.sub(r"\s*《([^》]+)》\s*", r" \1 ", title)
    return re.sub(r"\s+", " ", cleaned).strip()


def _render_paragraphs_html(paragraphs: list[str]) -> str:
    """Render translated paragraphs into XHTML <p> elements."""
    rendered: list[str] = []
    for para in paragraphs:
        if para == "":
            rendered.append("<p><br/></p>")
        else:
            escaped = html.escape(para, quote=False)
            rendered.append(f"<p>{escaped}</p>")
    return "".join(rendered)


def _update_chapter_xhtml(xhtml_text: str, title: str, paragraphs: list[str]) -> str:
    """Replace <title>, <h1 ...>, and <section class="chapter-body"> in chapter XHTML."""
    escaped_title = html.escape(title, quote=False)

    updated = re.sub(
        r"<title>.*?</title>",
        lambda _: f"<title>{escaped_title}</title>",
        xhtml_text,
        count=1,
        flags=re.DOTALL,
    )
    updated = re.sub(
        r"(<h1\b[^>]*>).*?(</h1>)",
        lambda m: f"{m.group(1)}{escaped_title}{m.group(2)}",
        updated,
        count=1,
        flags=re.DOTALL,
    )

    body_html = _render_paragraphs_html(paragraphs)
    updated, count = re.subn(
        r'(<section\b[^>]*class="chapter-body"[^>]*>).*?(</section>)',
        lambda m: f"{m.group(1)}{body_html}{m.group(2)}",
        updated,
        count=1,
        flags=re.DOTALL,
    )
    if count == 0:
        raise ValueError("Could not find <section class=\"chapter-body\"> in XHTML")

    return updated


def _build_toc_tree(
    flat_items: list[tuple[str, str]],
) -> list[tuple[str, str, list[tuple[str, str]]]]:
    """Group flat (href, title) items into a 2-level tree: [(title, href, children)]."""
    tree: list[tuple[str, str, list[tuple[str, str]]]] = []
    current_arc: tuple[str, str, list[tuple[str, str]]] | None = None

    for href, title in flat_items:
        arc_match = ARC_EPISODE_RE.match(title)
        if arc_match:
            arc_title, ep_title = arc_match.group(1).strip(), arc_match.group(2).strip()
            current_arc = (arc_title, href, [(ep_title, href)])
            tree.append(current_arc)
        elif special_match := SPECIAL_ARC_EPISODE_RE.match(title):
            arc_title, ep_title = special_match.group(1).strip(), special_match.group(2).strip()
            current_arc = None
            tree.append((arc_title, href, [(ep_title, href)]))
        elif current_arc is not None and EPISODE_ONLY_RE.match(title):
            current_arc[2].append((title, href))
        else:
            current_arc = None
            tree.append((title, href, []))

    return tree


def _update_nav_xhtml(nav_path: Path, title_by_href: dict[str, str]) -> None:
    """Update chapter titles and build a 2-level TOC tree inside EPUB/nav.xhtml."""
    if not nav_path.is_file() or not title_by_href:
        return

    text = nav_path.read_text(encoding="utf-8")
    flat_items: list[tuple[str, str]] = []
    for href, old_title in re.findall(r'<a\s+href="([^"]+)">(.*?)</a>', text, flags=re.DOTALL):
        new_title = title_by_href.get(href, html.unescape(old_title).strip())
        flat_items.append((href, new_title))

    if not flat_items:
        return

    tree = _build_toc_tree(flat_items)
    lines: list[str] = ["      <ol>"]
    for title, href, children in tree:
        esc_title = html.escape(title, quote=False)
        esc_href = html.escape(href, quote=True)
        if children:
            lines.append("        <li>")
            lines.append(f'          <a href="{esc_href}">{esc_title}</a>')
            lines.append("          <ol>")
            for ep_title, ep_href in children:
                esc_ep_t = html.escape(ep_title, quote=False)
                esc_ep_h = html.escape(ep_href, quote=True)
                lines.append("            <li>")
                lines.append(f'              <a href="{esc_ep_h}">{esc_ep_t}</a>')
                lines.append("            </li>")
            lines.append("          </ol>")
            lines.append("        </li>")
        else:
            lines.append("        <li>")
            lines.append(f'          <a href="{esc_href}">{esc_title}</a>')
            lines.append("        </li>")
    lines.append("      </ol>")
    new_ol = "\n".join(lines)

    updated = re.sub(
        r"<title>.*?</title>",
        "<title>目录</title>",
        text,
        count=1,
        flags=re.DOTALL,
    )
    if "<style" not in updated:
        updated = re.sub(
            r"(</head>)",
            lambda m: f"{NAV_TOC_STYLE}\n  {m.group(1)}",
            updated,
            count=1,
        )
    updated = re.sub(
        r"(<h1\b[^>]*>).*?(</h1>)",
        r"\g<1>目录\2",
        updated,
        count=1,
        flags=re.DOTALL,
    )
    updated = re.sub(
        r"<ol>.*</ol>",
        lambda _: new_ol,
        updated,
        count=1,
        flags=re.DOTALL,
    )
    nav_path.write_text(updated, encoding="utf-8")


def _update_toc_ncx(ncx_path: Path, title_by_href: dict[str, str]) -> None:
    """Update chapter titles and build a 2-level navMap inside toc.ncx."""
    if not ncx_path.is_file() or not title_by_href:
        return

    text = ncx_path.read_text(encoding="utf-8")
    flat_items: list[tuple[str, str]] = []
    for block in re.findall(r"<navPoint\b.*?</navPoint>", text, flags=re.DOTALL):
        src_m = re.search(r'<content\s+src="([^"]+)"', block)
        lbl_m = re.search(r"<navLabel>\s*<text>(.*?)</text>\s*</navLabel>", block, flags=re.DOTALL)
        if not src_m or not lbl_m:
            continue
        href = src_m.group(1)
        old_title = html.unescape(lbl_m.group(1)).strip()
        flat_items.append((href, title_by_href.get(href, old_title)))

    if not flat_items:
        return

    tree = _build_toc_tree(flat_items)
    lines: list[str] = ["  <navMap>"]
    np_idx = 1
    for title, href, children in tree:
        esc_title = html.escape(title, quote=False)
        esc_href = html.escape(href, quote=True)
        lines.append(f'    <navPoint id="np_{np_idx}">')
        np_idx += 1
        lines.append("      <navLabel>")
        lines.append(f"        <text>{esc_title}</text>")
        lines.append("      </navLabel>")
        lines.append(f'      <content src="{esc_href}"/>')
        for ep_title, ep_href in children:
            esc_ep_t = html.escape(ep_title, quote=False)
            esc_ep_h = html.escape(ep_href, quote=True)
            lines.append(f'      <navPoint id="np_{np_idx}">')
            np_idx += 1
            lines.append("        <navLabel>")
            lines.append(f"          <text>{esc_ep_t}</text>")
            lines.append("        </navLabel>")
            lines.append(f'        <content src="{esc_ep_h}"/>')
            lines.append("      </navPoint>")
        lines.append("    </navPoint>")
    lines.append("  </navMap>")
    new_navmap = "\n".join(lines)

    updated = re.sub(
        r'<meta\s+content="[^"]*"\s+name="dtb:depth"\s*/>',
        '<meta content="2" name="dtb:depth"/>',
        text,
        count=1,
    )
    updated = re.sub(
        r"<navMap>.*</navMap>",
        lambda _: new_navmap,
        updated,
        count=1,
        flags=re.DOTALL,
    )
    ncx_path.write_text(updated, encoding="utf-8")


def _update_meta_files(staging_dir: Path, meta_file: Path, title_by_href: dict[str, str]) -> None:
    """Update details.xhtml, content.opf, and toc.ncx docTitle from work/meta_zh.json."""
    if not meta_file.is_file():
        return

    meta = json.loads(meta_file.read_text(encoding="utf-8"))

    if "details_nav_title" in meta:
        title_by_href["details.xhtml"] = meta["details_nav_title"]

    details_path = staging_dir / "EPUB" / "details.xhtml"
    if details_path.is_file() and "details_body_html" in meta:
        details_text = details_path.read_text(encoding="utf-8")
        if "details_nav_title" in meta:
            escaped_nav = html.escape(meta["details_nav_title"], quote=False)
            details_text = re.sub(
                r"<title>.*?</title>",
                lambda _: f"<title>{escaped_nav}</title>",
                details_text,
                count=1,
                flags=re.DOTALL,
            )
        details_text = re.sub(
            r"(<body>).*?(</body>)",
            lambda m: f"{m.group(1)}{meta['details_body_html']}{m.group(2)}",
            details_text,
            count=1,
            flags=re.DOTALL,
        )
        details_path.write_text(details_text, encoding="utf-8")

    opf_path = staging_dir / "EPUB" / "content.opf"
    if opf_path.is_file():
        opf_text = opf_path.read_text(encoding="utf-8")
        for tag, key in (
            ("dc:identifier", "identifier"),
            ("dc:title", "title"),
            ("dc:creator", "creator"),
            ("dc:language", "language"),
            ("dc:description", "description"),
        ):
            if key in meta:
                escaped_val = html.escape(meta[key], quote=False)
                opf_text = re.sub(
                    rf"(<{tag}\b[^>]*>).*?(</{tag}>)",
                    lambda m, v=escaped_val: f"{m.group(1)}{v}{m.group(2)}",
                    opf_text,
                    count=1,
                    flags=re.DOTALL,
                )
        if "subjects" in meta and isinstance(meta["subjects"], list):
            subject_lines = "\n".join(
                f"    <dc:subject>{html.escape(str(s), quote=False)}</dc:subject>"
                for s in meta["subjects"]
            )
            opf_text = re.sub(
                r"(?:\s*<dc:subject\b[^>]*>.*?</dc:subject>)+",
                f"\n{subject_lines}",
                opf_text,
                count=1,
                flags=re.DOTALL,
            )
        opf_path.write_text(opf_text, encoding="utf-8")

    if "title" in meta or "identifier" in meta:
        for ncx_file in staging_dir.rglob("*.ncx"):
            ncx_text = ncx_file.read_text(encoding="utf-8")
            if "title" in meta:
                escaped_title = html.escape(meta["title"], quote=False)
                ncx_text = re.sub(
                    r"(<docTitle>\s*<text>).*?(</text>\s*</docTitle>)",
                    lambda m: f"{m.group(1)}{escaped_title}{m.group(2)}",
                    ncx_text,
                    count=1,
                    flags=re.DOTALL,
                )
            if "identifier" in meta:
                escaped_uid = html.escape(meta["identifier"], quote=True)
                ncx_text = re.sub(
                    r'(<meta\s+content=")[^"]*("\s+name="dtb:uid"\s*/>)',
                    lambda m: f"{m.group(1)}{escaped_uid}{m.group(2)}",
                    ncx_text,
                    count=1,
                )
            ncx_file.write_text(ncx_text, encoding="utf-8")


IMAGE_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def _find_cover_file(work_dir: Path, cover_path: Path | None = None) -> Path | None:
    """Resolve explicit cover path or auto-detect cover.* in project root."""
    if cover_path is not None:
        if not cover_path.is_file():
            raise FileNotFoundError(f"Cover image not found: {cover_path}")
        return cover_path

    search_dirs = [work_dir.parent]
    cwd = Path.cwd()
    if cwd.resolve() != work_dir.parent.resolve():
        search_dirs.append(cwd)

    for directory in search_dirs:
        for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            candidate = directory / f"cover{ext}"
            if candidate.is_file():
                return candidate
    return None


def _apply_cover(staging_dir: Path, cover_file: Path) -> str:
    """Replace EPUB cover image and update content.opf and cover.xhtml."""
    epub_dir = staging_dir / "EPUB"
    ext = cover_file.suffix.lower()
    if ext not in IMAGE_MEDIA_TYPES:
        raise ValueError(f"Unsupported cover image format: {cover_file.suffix}")

    target_name = f"cover{ext}"
    media_type = IMAGE_MEDIA_TYPES[ext]

    for old_ext in IMAGE_MEDIA_TYPES:
        old_cover = epub_dir / f"cover{old_ext}"
        if old_cover.is_file():
            old_cover.unlink()

    shutil.copy2(cover_file, epub_dir / target_name)

    cover_xhtml = epub_dir / "cover.xhtml"
    if cover_xhtml.is_file():
        text = cover_xhtml.read_text(encoding="utf-8")
        text = re.sub(
            r'(<img\b[^>]*\bsrc=")cover\.[^"]+(")',
            lambda m: f"{m.group(1)}{target_name}{m.group(2)}",
            text,
            count=1,
        )
        cover_xhtml.write_text(text, encoding="utf-8")

    opf_path = epub_dir / "content.opf"
    if opf_path.is_file():
        opf_text = opf_path.read_text(encoding="utf-8")

        def _replace_cover_item(match: re.Match[str]) -> str:
            tag = match.group(0)
            tag = re.sub(r'(\bhref=")[^"]+(")', rf"\g<1>{target_name}\2", tag, count=1)
            tag = re.sub(r'(\bmedia-type=")[^"]+(")', rf"\g<1>{media_type}\2", tag, count=1)
            return tag

        opf_text = re.sub(
            r'<item\b[^>]*\bid="cover-img"[^>]*/>',
            _replace_cover_item,
            opf_text,
            count=1,
        )
        opf_path.write_text(opf_text, encoding="utf-8")

    return target_name


def _insert_cover_in_details(staging_dir: Path, cover_name: str) -> None:
    """Insert cover image between status and synopsis in EPUB/details.xhtml."""
    details_path = staging_dir / "EPUB" / "details.xhtml"
    if not details_path.is_file():
        return

    text = details_path.read_text(encoding="utf-8")
    if f'src="{cover_name}"' in text:
        return

    cover_block = (
        '<div style="text-align: center; margin: 1em 0;">'
        f'<img src="{html.escape(cover_name, quote=True)}" alt="封面" '
        'style="max-width: 100%; height: auto;"/>'
        "</div>"
    )

    updated, count = re.subn(
        r"(<p><strong>状态：</strong>.*?</p>\s*)(<h2>简介</h2>)",
        lambda m: f"{m.group(1)}{cover_block}{m.group(2)}",
        text,
        count=1,
        flags=re.DOTALL,
    )
    if count == 0:
        updated, count = re.subn(
            r"(<h2>简介</h2>)",
            lambda m: f"{cover_block}{m.group(1)}",
            text,
            count=1,
        )
    if count > 0:
        details_path.write_text(updated, encoding="utf-8")


def _write_epub_zip(staging_dir: Path, output_epub: Path) -> None:
    """Package staging_dir into an EPUB with uncompressed mimetype first."""
    output_epub.parent.mkdir(parents=True, exist_ok=True)
    mimetype_file = staging_dir / "mimetype"
    if not mimetype_file.is_file():
        raise FileNotFoundError(f"Missing mimetype file in {staging_dir}")

    with zipfile.ZipFile(output_epub, "w") as zf:
        zf.write(mimetype_file, "mimetype", compress_type=zipfile.ZIP_STORED)

        all_files: list[Path] = []
        for root, dirs, files in os.walk(staging_dir):
            dirs.sort()
            for filename in sorted(files):
                full_path = Path(root) / filename
                rel = full_path.relative_to(staging_dir).as_posix()
                if rel == "mimetype":
                    continue
                all_files.append(full_path)

        for full_path in all_files:
            rel = full_path.relative_to(staging_dir).as_posix()
            zf.write(full_path, rel, compress_type=zipfile.ZIP_DEFLATED)


def pack_epub(
    source_epub: Path,
    output_epub: Path,
    work_dir: Path,
    cover_path: Path | None = None,
) -> None:
    """Pack translated JSON files from work/zh/ into a new EPUB."""
    if not source_epub.is_file():
        raise FileNotFoundError(f"Source EPUB not found: {source_epub}")

    zh_dir = work_dir / "zh"
    ja_dir = work_dir / "ja"
    if not zh_dir.is_dir():
        raise FileNotFoundError(f"Translated directory not found: {zh_dir}")

    zh_files = sorted(zh_dir.glob("*.json"))
    if not zh_files:
        raise FileNotFoundError(f"No translated JSON files found in {zh_dir}")

    with tempfile.TemporaryDirectory(prefix="epub_pack_") as tmp_dir:
        staging_dir = Path(tmp_dir)
        with zipfile.ZipFile(source_epub, "r") as zf:
            zf.extractall(staging_dir)

        title_by_href: dict[str, str] = {}
        applied_count = 0

        for zh_file in zh_files:
            data = json.loads(zh_file.read_text(encoding="utf-8"))
            source_rel = data["source_file"]
            zh_title = _normalize_chapter_title(data["title"])
            zh_paragraphs = data["paragraphs"]

            ja_file = ja_dir / zh_file.name
            if ja_file.is_file():
                ja_data = json.loads(ja_file.read_text(encoding="utf-8"))
                if len(zh_paragraphs) != len(ja_data["paragraphs"]):
                    raise ValueError(
                        f"Paragraph count mismatch in {zh_file.name}: "
                        f"ja={len(ja_data['paragraphs'])}, zh={len(zh_paragraphs)}"
                    )

            target_xhtml = staging_dir / source_rel
            if not target_xhtml.is_file():
                raise FileNotFoundError(f"Target XHTML missing in EPUB: {source_rel}")

            orig_text = target_xhtml.read_text(encoding="utf-8")
            new_text = _update_chapter_xhtml(orig_text, zh_title, zh_paragraphs)
            target_xhtml.write_text(new_text, encoding="utf-8")

            href = Path(source_rel).name
            title_by_href[href] = zh_title
            applied_count += 1

        _update_meta_files(staging_dir, work_dir / "meta_zh.json", title_by_href)
        resolved_cover = _find_cover_file(work_dir, cover_path)
        if resolved_cover is not None:
            cover_name = _apply_cover(staging_dir, resolved_cover)
            _insert_cover_in_details(staging_dir, cover_name)
        _update_nav_xhtml(staging_dir / "EPUB" / "nav.xhtml", title_by_href)
        for ncx_file in staging_dir.rglob("*.ncx"):
            _update_toc_ncx(ncx_file, title_by_href)

        _write_epub_zip(staging_dir, output_epub)

    print(f"Packed {applied_count} translated chapters -> {output_epub}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Unpack and pack EPUB chapters for Japanese-to-Chinese translation."
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=Path("work"),
        help="Working directory (default: work)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    unpack_parser = subparsers.add_parser("unpack", help="Unpack EPUB to JSON chapters")
    unpack_parser.add_argument("epub_path", type=Path, help="Path to source EPUB")

    pack_parser = subparsers.add_parser("pack", help="Pack translated JSON into EPUB")
    pack_parser.add_argument("source_epub", type=Path, help="Path to original EPUB")
    pack_parser.add_argument("output_epub", type=Path, help="Path to output EPUB")
    pack_parser.add_argument(
        "--cover",
        type=Path,
        default=None,
        help="Optional cover image path (auto-detects cover.* if omitted)",
    )

    args = parser.parse_args()
    if args.command == "unpack":
        unpack_epub(args.epub_path, args.work_dir)
    elif args.command == "pack":
        pack_epub(args.source_epub, args.output_epub, args.work_dir, args.cover)


if __name__ == "__main__":
    main()

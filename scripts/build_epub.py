#!/usr/bin/env python3
"""Build a universal, E-Ink-friendly EPUB 3 (+ EPUB 2 NCX) from the MkDocs book."""

from __future__ import annotations

import argparse
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import markdown
import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFont

XHTML_NS = "http://www.w3.org/1999/xhtml"
EPUB_NS = "http://www.idpf.org/2007/ops"
ET.register_namespace("", XHTML_NS)
ET.register_namespace("epub", EPUB_NS)


class MkDocsSafeLoader(yaml.SafeLoader):
    """SafeLoader subclass that ignores MkDocs Python object tags (!!python/name:...)."""


MkDocsSafeLoader.add_multi_constructor(
    "tag:yaml.org,2002:python/",
    lambda loader, suffix, node: None,
)


@dataclass
class ChapterEntry:
    title: str
    md_rel: str
    xhtml_name: str
    item_id: str


@dataclass
class PartSection:
    part_id: str
    kicker: str
    title: str
    full_title: str
    xhtml_name: str
    chapters: list[ChapterEntry]


BOOK_CSS = """\
/* Universal E-Ink & Simple E-Reader Stylesheet */
body {
  font-family: serif;
  line-height: 1.5;
  margin: 0;
  padding: 0 0.4em;
}

h1, h2, h3, h4 {
  font-weight: bold;
  line-height: 1.25;
  page-break-after: avoid;
  break-after: avoid;
}

h1 {
  font-size: 1.6em;
  margin: 0.6em 0 0.8em 0;
  border-bottom: 1px solid #888888;
  padding-bottom: 0.3em;
}

h2 {
  font-size: 1.25em;
  margin: 1.5em 0 0.5em 0;
}

h3 {
  font-size: 1.08em;
  margin: 1.2em 0 0.4em 0;
}

p {
  margin: 0 0 0.75em 0;
}

hr {
  border: 0;
  border-top: 1px solid #999999;
  margin: 1.4em 0;
}

/* Cover & Part divider pages */
div.cover-page {
  text-align: center;
  margin: 0;
  padding: 0;
}

div.cover-page img {
  max-width: 100%;
  max-height: 98%;
  height: auto;
  width: auto;
}

div.part-page {
  margin-top: 2.5em;
}

p.part-kicker {
  font-size: 0.9em;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  margin-bottom: 0.3em;
}

ul.part-chapters {
  margin-top: 1.2em;
  padding-left: 1.3em;
}

ul.part-chapters li {
  margin-bottom: 0.5em;
}

/* Primary 4-Step Concept Ladder callouts */
div.admonition {
  border-left: 3px solid #777777;
  margin: 1.1em 0;
  padding: 0.4em 0.8em;
}

div.admonition p.admonition-title {
  font-weight: bold;
  margin: 0 0 0.4em 0;
  page-break-after: avoid;
  break-after: avoid;
}

div.admonition p:last-child {
  margin-bottom: 0;
}

/* Secondary expanded drawers (Tradition & Under the Hood) */
div.admonition.epub-drawer-info,
div.admonition.epub-drawer-note {
  border-left: 1px solid #888888;
  border-top: 1px solid #888888;
  border-bottom: 1px solid #888888;
  font-size: 0.94em;
  padding: 0.5em 0.8em;
}

div.admonition.epub-drawer-info p.admonition-title,
div.admonition.epub-drawer-note p.admonition-title {
  font-style: italic;
}

/* Rendered Mermaid diagrams */
figure.diagram {
  margin: 1.2em 0;
  text-align: center;
  page-break-inside: avoid;
  break-inside: avoid;
}

figure.diagram img {
  max-width: 100%;
  height: auto;
}

/* Quiet Experiment checkbox lists */
ul.experiment-list {
  list-style-type: none;
  padding-left: 1.4em;
  margin: 0.6em 0 1em 0;
}

ul.experiment-list li {
  text-indent: -1.4em;
  margin-bottom: 0.55em;
}

/* Glossary definition lists */
dl {
  margin: 0.6em 0 1.2em 0;
}

dl dt {
  font-weight: bold;
  margin-top: 0.9em;
  page-break-after: avoid;
  break-after: avoid;
}

dl dd {
  margin: 0.25em 0 0.6em 1.2em;
}

/* Inline glossary links */
a.glossary-ref {
  text-decoration: none;
  border-bottom: 1px dotted #777777;
}

/* Navigation document */
nav#toc ol {
  padding-left: 1.3em;
}

nav#toc li {
  margin: 0.3em 0;
}
"""


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug or "item"


def load_mkdocs_config(config_path: Path) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        data = yaml.load(fh, Loader=MkDocsSafeLoader)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {config_path}")
    return data


def detect_git_modified_timestamp(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%ct"],
            cwd=repo_root,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out.isdigit():
            dt = datetime.fromtimestamp(int(out), tz=timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (subprocess.SubprocessError, OSError):
        pass
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def find_mmdc(explicit_mmdc: str | None) -> str:
    if explicit_mmdc:
        p = Path(explicit_mmdc)
        if not p.is_file():
            raise FileNotFoundError(f"Specified mmdc binary not found: {explicit_mmdc}")
        return str(p)
    detected = shutil.which("mmdc")
    if detected:
        return detected
    local_candidate = Path("/tmp/mermaid-cli/node_modules/.bin/mmdc")
    if local_candidate.is_file():
        return str(local_candidate)
    raise FileNotFoundError(
        "mermaid-cli (mmdc) was not found. Pass --mmdc /path/to/mmdc or install @mermaid-js/mermaid-cli."
    )


def find_chrome_executable() -> str | None:
    env_path = os.environ.get("PUPPETEER_EXECUTABLE_PATH")
    if env_path and Path(env_path).is_file():
        return env_path
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def find_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_cover_image(asset_path: Path) -> bytes:
    width, height = 1200, 1920
    bg_color = (250, 248, 245)  # #FAF8F5
    border_color = (56, 54, 50)  # #383632
    ink_color = (36, 35, 32)  # #242320
    muted_color = (87, 83, 78)  # #57534E
    accent_color = (74, 107, 93)  # #4A6B5D

    canvas = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(canvas)

    # Outer editorial border
    inset = 56
    draw.rectangle(
        [inset, inset, width - inset - 1, height - inset - 1],
        outline=border_color,
        width=3,
    )

    bold_fonts = [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
    ]
    regular_fonts = [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    ]
    italic_fonts = [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf",
    ]
    sans_fonts = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]

    font_kicker = find_font(sans_fonts, 28)
    font_title = find_font(bold_fonts, 106)
    font_subtitle = find_font(italic_fonts, 46)
    font_footer = find_font(regular_fonts, 32)

    def draw_centered_text(y: int, text: str, font: ImageFont.ImageFont, fill: tuple[int, int, int]) -> int:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = (width - tw) // 2
        draw.text((x, y - bbox[1]), text, font=font, fill=fill)
        return y + th

    y = 175
    y = draw_centered_text(y, "A   P R A C T I C A L   P L A Y B O O K", font_kicker, accent_color)
    y += 58
    y = draw_centered_text(y, "Secular Zen OS", font_title, ink_color)
    y += 42
    y = draw_centered_text(y, "Everyday Clarity Without the Dogma", font_subtitle, muted_color)
    y += 66

    # Thin centered rule
    rule_half = 120
    draw.line(
        [(width // 2 - rule_half, y), (width // 2 + rule_half, y)],
        fill=accent_color,
        width=4,
    )
    y += 88

    # Tortoise manga ink artwork
    if not asset_path.is_file():
        raise FileNotFoundError(f"Cover art not found: {asset_path}")
    with Image.open(asset_path) as raw_art:
        art = raw_art.convert("RGB")
        target_w = 960
        target_h = round(art.height * (target_w / art.width))
        art_resized = art.resize((target_w, target_h), Image.Resampling.LANCZOS)

    art_x = (width - target_w) // 2
    art_y = y
    canvas.paste(art_resized, (art_x, art_y))
    draw.rectangle(
        [art_x - 2, art_y - 2, art_x + target_w + 1, art_y + target_h + 1],
        outline=ink_color,
        width=2,
    )

    # Bottom caption
    footer_y = height - 190
    draw_centered_text(footer_y, "Contemplative Practice  ·  Modern Psychology", font_footer, muted_color)

    from io import BytesIO

    buf = BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def diagram_alt_text(mermaid_code: str) -> str:
    labels = [re.sub(r"\s+", " ", lbl).strip() for lbl in re.findall(r'\["([^"]+)"\]', mermaid_code)]
    if not labels:
        return "Flow diagram illustrating reactive and grounded response loops"
    summary = " -> ".join(labels)
    if len(summary) > 240:
        summary = summary[:237].rsplit(" ", 1)[0].rstrip(" ->") + "..."
    return summary


def trim_and_pad_png(png_path: Path, pad: int = 16) -> bytes:
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        bg = Image.new("RGB", rgb.size, (255, 255, 255))
        diff = ImageChops.difference(rgb, bg)
        bbox = diff.getbbox()
        if bbox:
            rgb = rgb.crop(bbox)
        out = Image.new("RGB", (rgb.width + 2 * pad, rgb.height + 2 * pad), (255, 255, 255))
        out.paste(rgb, (pad, pad))

        from io import BytesIO

        buf = BytesIO()
        out.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def render_mermaid_diagram(
    mermaid_code: str,
    mmdc_path: str,
    mermaid_cfg_path: Path,
    puppeteer_cfg_path: Path,
    work_dir: Path,
    index: int,
) -> bytes:
    portrait_code = re.sub(r"^\s*flowchart\s+LR\b", "flowchart TD", mermaid_code)
    in_file = work_dir / f"diagram-{index:02d}.mmd"
    out_file = work_dir / f"diagram-{index:02d}.png"
    in_file.write_text(portrait_code + "\n", encoding="utf-8")

    cmd = [
        mmdc_path,
        "-i",
        str(in_file),
        "-o",
        str(out_file),
        "-b",
        "white",
        "-w",
        "760",
        "-s",
        "2",
        "-c",
        str(mermaid_cfg_path),
        "-p",
        str(puppeteer_cfg_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_file.is_file():
        raise RuntimeError(
            f"mmdc failed on diagram {index:02d} (exit {res.returncode}):\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return trim_and_pad_png(out_file, pad=16)


def parse_nav(
    nav: list[Any],
) -> tuple[str, list[PartSection], str, dict[str, str]]:
    intro_md = ""
    parts: list[PartSection] = []
    glossary_md = ""
    doc_to_xhtml: dict[str, str] = {}
    part_num = 0

    for item in nav:
        if not isinstance(item, dict) or len(item) != 1:
            raise ValueError(f"Unsupported nav entry: {item!r}")
        label, value = next(iter(item.items()))
        if isinstance(value, str):
            norm = posixpath.normpath(value)
            if norm == "index.md":
                intro_md = norm
                doc_to_xhtml[norm] = "index.xhtml"
            elif norm == "glossary.md":
                glossary_md = norm
                doc_to_xhtml[norm] = "glossary.xhtml"
            else:
                xhtml = Path(norm).with_suffix(".xhtml").name
                doc_to_xhtml[norm] = xhtml
        elif isinstance(value, list):
            part_num += 1
            if ":" in label:
                kicker, part_title = [s.strip() for s in label.split(":", 1)]
            else:
                kicker, part_title = f"Part {part_num}", label.strip()
            chapters: list[ChapterEntry] = []
            for sub in value:
                if not isinstance(sub, dict) or len(sub) != 1:
                    raise ValueError(f"Unsupported chapter nav entry: {sub!r}")
                ch_title, ch_path = next(iter(sub.items()))
                norm_ch = posixpath.normpath(str(ch_path))
                xhtml_name = Path(norm_ch).with_suffix(".xhtml").name
                item_id = slugify(Path(norm_ch).stem)
                doc_to_xhtml[norm_ch] = xhtml_name
                chapters.append(
                    ChapterEntry(
                        title=str(ch_title),
                        md_rel=norm_ch,
                        xhtml_name=xhtml_name,
                        item_id=item_id,
                    )
                )
            parts.append(
                PartSection(
                    part_id=f"part-{part_num}",
                    kicker=kicker,
                    title=part_title,
                    full_title=str(label),
                    xhtml_name=f"part-{part_num}.xhtml",
                    chapters=chapters,
                )
            )
        else:
            raise ValueError(f"Unexpected nav value for {label!r}: {value!r}")

    if not intro_md or not glossary_md or not parts:
        raise ValueError("mkdocs.yml nav must define Home (index.md), Parts, and Glossary (glossary.md)")
    return intro_md, parts, glossary_md, doc_to_xhtml


def preprocess_markdown(
    text: str,
    diagram_callback,
) -> tuple[str, dict[str, tuple[str, str]]]:
    # Strip web-only blocks
    cleaned = re.sub(
        r"<!--\s*epub-omit-start\s*-->.*?<!--\s*epub-omit-end\s*-->",
        "",
        text,
        flags=re.S,
    )

    # Extract mermaid blocks before markdown conversion
    placeholders: dict[str, tuple[str, str]] = {}

    def _replace_mermaid(match: re.Match[str]) -> str:
        code = match.group(1)
        img_name, alt = diagram_callback(code)
        token = f"EPUBDIAGRAMTOKEN{len(placeholders) + 1:02d}"
        placeholders[token] = (img_name, alt)
        return f"\n\n{token}\n\n"

    cleaned = re.sub(r"```mermaid\r?\n(.*?)\r?\n```", _replace_mermaid, cleaned, flags=re.S)

    # Convert collapsible drawers into visible secondary admonition boxes
    cleaned = re.sub(
        r'^\?\?\?\+?\s+(\w+)\s+"([^"]+)"',
        r'!!! epub-drawer-\1 "\2"',
        cleaned,
        flags=re.M,
    )

    # Replace checkbox markers with Unicode ballot box + non-breaking space
    cleaned = re.sub(r"^- \[ \] ", "- \u2610\u00a0", cleaned, flags=re.M)

    return cleaned, placeholders


def wrap_xhtml(title: str, body_inner_xml: str, css_href: str = "styles/book.css") -> str:
    escaped_title = html.escape(title, quote=False)
    doc = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="{XHTML_NS}" xmlns:epub="{EPUB_NS}" xml:lang="en" lang="en">\n'
        "<head>\n"
        '  <meta charset="UTF-8" />\n'
        f"  <title>{escaped_title}</title>\n"
        f'  <link rel="stylesheet" type="text/css" href="{html.escape(css_href, quote=True)}" />\n'
        "</head>\n"
        "<body>\n"
        f"{body_inner_xml}\n"
        "</body>\n"
        "</html>\n"
    )
    # Validate complete XHTML document well-formedness
    ET.fromstring(doc.encode("utf-8"))
    return doc


def serialize_children(wrapper: ET.Element) -> str:
    parts: list[str] = []
    for child in wrapper:
        parts.append(ET.tostring(child, encoding="unicode", method="xml"))
    return "\n".join(parts)


def rewrite_links(
    root: ET.Element,
    current_rel_md: str,
    doc_to_xhtml: dict[str, str],
) -> None:
    current_dir = posixpath.dirname(current_rel_md)
    for elem in root.iter("a"):
        href = elem.get("href")
        if not href:
            continue
        if href.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if "#" in href:
            path_part, frag = href.split("#", 1)
            frag_suffix = f"#{frag}"
        else:
            path_part, frag_suffix = href, ""
        resolved = posixpath.normpath(posixpath.join(current_dir, path_part))
        if resolved not in doc_to_xhtml:
            raise ValueError(
                f"Broken internal link in {current_rel_md}: {href!r} (resolved {resolved!r})"
            )
        elem.set("href", f"{doc_to_xhtml[resolved]}{frag_suffix}")


def replace_diagram_placeholders(
    root: ET.Element,
    placeholders: dict[str, tuple[str, str]],
) -> None:
    if not placeholders:
        return

    def _walk(parent: ET.Element) -> None:
        for idx, child in enumerate(list(parent)):
            if child.tag == "p" and len(child) == 0 and child.text:
                token = child.text.strip()
                if token in placeholders:
                    img_name, alt = placeholders[token]
                    fig = ET.Element("figure", {"class": "diagram"})
                    if child.tail:
                        fig.tail = child.tail
                    ET.SubElement(
                        fig,
                        "img",
                        {"src": f"images/{img_name}", "alt": alt},
                    )
                    parent[idx] = fig
                    continue
            _walk(child)

    _walk(root)


def mark_experiment_lists(root: ET.Element) -> None:
    for ul in root.iter("ul"):
        first_li = ul.find("li")
        if first_li is not None:
            text = "".join(first_li.itertext()).lstrip()
            if text.startswith("\u2610"):
                existing = ul.get("class", "")
                ul.set("class", f"{existing} experiment-list".strip())


def extract_glossary_terms(root: ET.Element) -> dict[str, str]:
    glossary_slugs: dict[str, str] = {}
    used_ids: set[str] = set()
    for dt in root.iter("dt"):
        strong = dt.find("strong")
        term_text = "".join(strong.itertext()).strip() if strong is not None else "".join(dt.itertext()).strip()
        if not term_text:
            continue
        base_id = f"term-{slugify(term_text)}"
        term_id = base_id
        suffix = 2
        while term_id in used_ids:
            term_id = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(term_id)
        dt.set("id", term_id)
        glossary_slugs[term_text.lower()] = term_id
    return glossary_slugs


def link_first_glossary_terms(
    root: ET.Element,
    glossary_slugs: dict[str, str],
) -> None:
    seen: set[str] = set()
    skip_tags = {"h1", "h2", "h3", "h4", "h5", "h6", "a"}

    def _walk(parent: ET.Element, in_skip: bool) -> None:
        for idx, child in enumerate(list(parent)):
            now_skip = in_skip or (child.tag in skip_tags)
            if not now_skip and child.tag == "strong" and len(child) == 0 and child.text:
                key = child.text.strip().lower()
                if key in glossary_slugs and key not in seen:
                    seen.add(key)
                    anchor = ET.Element(
                        "a",
                        {
                            "class": "glossary-ref",
                            "href": f"glossary.xhtml#{glossary_slugs[key]}",
                        },
                    )
                    anchor.tail = child.tail
                    child.tail = None
                    anchor.append(child)
                    parent[idx] = anchor
                    continue
            _walk(child, now_skip)

    _walk(root, False)


def markdown_to_fragment_root(md_text: str) -> ET.Element:
    converter = markdown.Markdown(extensions=["admonition", "def_list", "toc"])
    html_fragment = converter.convert(md_text)
    wrapped = f"<div>\n{html_fragment}\n</div>"
    return ET.fromstring(wrapped)


def build_titlepage_xhtml(site_name: str) -> str:
    alt = f"{site_name}: Everyday Clarity Without the Dogma"
    inner = (
        '<div class="cover-page">\n'
        f'  <img src="images/cover.png" alt="{html.escape(alt, quote=True)}" />\n'
        "</div>"
    )
    return wrap_xhtml(site_name, inner)


def build_part_xhtml(part: PartSection, site_name: str) -> str:
    items = "\n".join(
        f'    <li><a href="{html.escape(ch.xhtml_name, quote=True)}">{html.escape(ch.title)}</a></li>'
        for ch in part.chapters
    )
    inner = (
        '<div class="part-page">\n'
        f'  <p class="part-kicker">{html.escape(part.kicker)}</p>\n'
        f"  <h1>{html.escape(part.title)}</h1>\n"
        '  <ul class="part-chapters">\n'
        f"{items}\n"
        "  </ul>\n"
        "</div>"
    )
    return wrap_xhtml(f"{part.full_title} — {site_name}", inner)


def build_nav_xhtml(
    site_name: str,
    parts: list[PartSection],
) -> str:
    lines: list[str] = [
        f'<nav epub:type="toc" id="toc">',
        "  <h1>Contents</h1>",
        "  <ol>",
        '    <li><a href="index.xhtml">Introduction</a></li>',
    ]
    for part in parts:
        lines.append("    <li>")
        lines.append(
            f'      <a href="{html.escape(part.xhtml_name, quote=True)}">{html.escape(part.full_title)}</a>'
        )
        lines.append("      <ol>")
        for ch in part.chapters:
            lines.append(
                f'        <li><a href="{html.escape(ch.xhtml_name, quote=True)}">{html.escape(ch.title)}</a></li>'
            )
        lines.append("      </ol>")
        lines.append("    </li>")
    lines.append('    <li><a href="glossary.xhtml">Plain-Language Glossary</a></li>')
    lines.append("  </ol>")
    lines.append("</nav>")
    lines.append('<nav epub:type="landmarks" id="landmarks" hidden="hidden">')
    lines.append("  <h2>Landmarks</h2>")
    lines.append("  <ol>")
    lines.append('    <li><a epub:type="cover" href="titlepage.xhtml">Cover</a></li>')
    lines.append('    <li><a epub:type="bodymatter" href="index.xhtml">Start of Reading</a></li>')
    lines.append('    <li><a epub:type="glossary" href="glossary.xhtml">Plain-Language Glossary</a></li>')
    lines.append("  </ol>")
    lines.append("</nav>")
    return wrap_xhtml(f"Table of Contents — {site_name}", "\n".join(lines))


def build_toc_ncx(
    book_uuid: str,
    site_name: str,
    parts: list[PartSection],
) -> str:
    play_order = 0

    def next_order() -> int:
        nonlocal play_order
        play_order += 1
        return play_order

    nav_points: list[str] = []

    def add_point(nav_id: str, label: str, src: str, indent: str = "    ", children: str = "") -> str:
        order = next_order()
        escaped_label = html.escape(label, quote=False)
        escaped_src = html.escape(src, quote=True)
        if children:
            return (
                f'{indent}<navPoint id="{nav_id}" playOrder="{order}">\n'
                f"{indent}  <navLabel><text>{escaped_label}</text></navLabel>\n"
                f'{indent}  <content src="{escaped_src}" />\n'
                f"{children}\n"
                f"{indent}</navPoint>"
            )
        return (
            f'{indent}<navPoint id="{nav_id}" playOrder="{order}">\n'
            f"{indent}  <navLabel><text>{escaped_label}</text></navLabel>\n"
            f'{indent}  <content src="{escaped_src}" />\n'
            f"{indent}</navPoint>"
        )

    nav_points.append(add_point("nav-intro", "Introduction", "index.xhtml"))
    for part in parts:
        part_order = next_order()
        child_points: list[str] = []
        for ch in part.chapters:
            child_points.append(add_point(f"nav-{ch.item_id}", ch.title, ch.xhtml_name, indent="      "))
        nav_points.append(
            f'    <navPoint id="nav-{part.part_id}" playOrder="{part_order}">\n'
            f"      <navLabel><text>{html.escape(part.full_title, quote=False)}</text></navLabel>\n"
            f'      <content src="{html.escape(part.xhtml_name, quote=True)}" />\n'
            + "\n".join(child_points)
            + "\n    </navPoint>"
        )
    nav_points.append(add_point("nav-glossary", "Plain-Language Glossary", "glossary.xhtml"))

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        "  <head>\n"
        f'    <meta name="dtb:uid" content="{html.escape(book_uuid, quote=True)}" />\n'
        '    <meta name="dtb:depth" content="2" />\n'
        '    <meta name="dtb:totalPageCount" content="0" />\n'
        '    <meta name="dtb:maxPageNumber" content="0" />\n'
        "  </head>\n"
        f"  <docTitle><text>{html.escape(site_name, quote=False)}</text></docTitle>\n"
        "  <navMap>\n"
        + "\n".join(nav_points)
        + "\n  </navMap>\n"
        "</ncx>\n"
    )


def build_content_opf(
    book_uuid: str,
    site_name: str,
    site_description: str,
    modified_iso: str,
    spine_items: list[tuple[str, str]],
    diagram_files: list[str],
) -> str:
    manifest_lines = [
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav" />',
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml" />',
        '    <item id="book-css" href="styles/book.css" media-type="text/css" />',
        '    <item id="cover-image" href="images/cover.png" media-type="image/png" properties="cover-image" />',
    ]
    for img_name in diagram_files:
        img_id = Path(img_name).stem
        manifest_lines.append(
            f'    <item id="{html.escape(img_id, quote=True)}" href="images/{html.escape(img_name, quote=True)}" media-type="image/png" />'
        )
    for item_id, xhtml_name in spine_items:
        manifest_lines.append(
            f'    <item id="{html.escape(item_id, quote=True)}" href="{html.escape(xhtml_name, quote=True)}" media-type="application/xhtml+xml" />'
        )

    spine_lines = [
        f'    <itemref idref="{html.escape(item_id, quote=True)}" />'
        for item_id, _ in spine_items
    ]

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id" xml:lang="en">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="pub-id">{html.escape(book_uuid, quote=False)}</dc:identifier>\n'
        f"    <dc:title>{html.escape(site_name, quote=False)}</dc:title>\n"
        f"    <dc:creator>{html.escape(site_name, quote=False)}</dc:creator>\n"
        "    <dc:language>en</dc:language>\n"
        f"    <dc:description>{html.escape(site_description, quote=False)}</dc:description>\n"
        f'    <meta property="dcterms:modified">{html.escape(modified_iso, quote=False)}</meta>\n'
        '    <meta name="cover" content="cover-image" />\n'
        "  </metadata>\n"
        "  <manifest>\n"
        + "\n".join(manifest_lines)
        + "\n  </manifest>\n"
        '  <spine toc="ncx">\n'
        + "\n".join(spine_lines)
        + "\n  </spine>\n"
        "</package>\n"
    )


def build_epub(config_path: Path, output_path: Path, mmdc_explicit: str | None) -> None:
    repo_root = config_path.resolve().parent
    docs_dir = repo_root / "docs"
    config = load_mkdocs_config(config_path)

    site_name = str(config.get("site_name", "Secular Zen OS")).strip()
    site_description = str(config.get("site_description", "")).strip()
    site_url = str(config.get("site_url", "https://marijnio.github.io/tortoise-zen-playbook/")).strip()
    nav = config.get("nav", [])

    intro_md, parts, glossary_md, doc_to_xhtml = parse_nav(nav)
    book_uuid = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, site_url)}"
    modified_iso = detect_git_modified_timestamp(repo_root)
    mmdc_path = find_mmdc(mmdc_explicit)
    chrome_path = find_chrome_executable()

    cover_bytes = build_cover_image(docs_dir / "assets" / "tortoise-zen.png")

    rendered_diagrams: dict[str, bytes] = {}
    diagram_counter = 0

    with tempfile.TemporaryDirectory(prefix="zen-epub-") as tmp:
        tmp_dir = Path(tmp)
        mermaid_cfg_path = tmp_dir / "mermaid-config.json"
        puppeteer_cfg_path = tmp_dir / "puppeteer-config.json"

        mermaid_cfg = {
            "theme": "base",
            "themeVariables": {
                "background": "#FFFFFF",
                "primaryColor": "#F5F3EE",
                "primaryTextColor": "#1A1A1A",
                "primaryBorderColor": "#333333",
                "lineColor": "#333333",
                "secondaryColor": "#ECEAE4",
                "tertiaryColor": "#FFFFFF",
                "fontFamily": "Liberation Sans, DejaVu Sans, Arial, sans-serif",
                "fontSize": "18px",
            },
            "flowchart": {
                "htmlLabels": True,
                "curve": "basis",
                "nodeSpacing": 28,
                "rankSpacing": 34,
                "padding": 14,
                "wrappingWidth": 220,
            },
        }
        mermaid_cfg_path.write_text(json.dumps(mermaid_cfg, indent=2), encoding="utf-8")

        puppeteer_cfg: dict[str, Any] = {
            "args": ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        }
        if chrome_path:
            puppeteer_cfg["executablePath"] = chrome_path
        puppeteer_cfg_path.write_text(json.dumps(puppeteer_cfg, indent=2), encoding="utf-8")

        def handle_diagram(mermaid_code: str) -> tuple[str, str]:
            nonlocal diagram_counter
            diagram_counter += 1
            img_name = f"diagram-{diagram_counter:02d}.png"
            rendered_diagrams[img_name] = render_mermaid_diagram(
                mermaid_code,
                mmdc_path,
                mermaid_cfg_path,
                puppeteer_cfg_path,
                tmp_dir,
                diagram_counter,
            )
            return img_name, diagram_alt_text(mermaid_code)

        # 1. Process glossary first so we obtain canonical term IDs
        glossary_raw = (docs_dir / glossary_md).read_text(encoding="utf-8")
        glossary_pre, glossary_ph = preprocess_markdown(glossary_raw, handle_diagram)
        glossary_root = markdown_to_fragment_root(glossary_pre)
        replace_diagram_placeholders(glossary_root, glossary_ph)
        rewrite_links(glossary_root, glossary_md, doc_to_xhtml)
        mark_experiment_lists(glossary_root)
        glossary_slugs = extract_glossary_terms(glossary_root)
        glossary_xhtml = wrap_xhtml(
            f"Plain-Language Glossary — {site_name}",
            serialize_children(glossary_root),
        )

        # 2. Process introduction (index.md)
        intro_raw = (docs_dir / intro_md).read_text(encoding="utf-8")
        intro_pre, intro_ph = preprocess_markdown(intro_raw, handle_diagram)
        intro_root = markdown_to_fragment_root(intro_pre)
        replace_diagram_placeholders(intro_root, intro_ph)
        rewrite_links(intro_root, intro_md, doc_to_xhtml)
        mark_experiment_lists(intro_root)
        intro_xhtml = wrap_xhtml(
            f"Introduction — {site_name}",
            serialize_children(intro_root),
        )

        # 3. Process Parts & Chapters
        chapter_xhtmls: dict[str, str] = {}
        part_xhtmls: dict[str, str] = {}
        for part in parts:
            part_xhtmls[part.xhtml_name] = build_part_xhtml(part, site_name)
            for ch in part.chapters:
                ch_raw = (docs_dir / ch.md_rel).read_text(encoding="utf-8")
                ch_pre, ch_ph = preprocess_markdown(ch_raw, handle_diagram)
                ch_root = markdown_to_fragment_root(ch_pre)
                replace_diagram_placeholders(ch_root, ch_ph)
                rewrite_links(ch_root, ch.md_rel, doc_to_xhtml)
                mark_experiment_lists(ch_root)
                link_first_glossary_terms(ch_root, glossary_slugs)
                chapter_xhtmls[ch.xhtml_name] = wrap_xhtml(
                    f"{ch.title} — {site_name}",
                    serialize_children(ch_root),
                )

    spine_items: list[tuple[str, str]] = [
        ("titlepage", "titlepage.xhtml"),
        ("intro", "index.xhtml"),
    ]
    for part in parts:
        spine_items.append((part.part_id, part.xhtml_name))
        for ch in part.chapters:
            spine_items.append((ch.item_id, ch.xhtml_name))
    spine_items.append(("glossary", "glossary.xhtml"))

    titlepage_xhtml = build_titlepage_xhtml(site_name)
    nav_xhtml = build_nav_xhtml(site_name, parts)
    toc_ncx = build_toc_ncx(book_uuid, site_name, parts)
    diagram_files = sorted(rendered_diagrams.keys())
    content_opf = build_content_opf(
        book_uuid=book_uuid,
        site_name=site_name,
        site_description=site_description,
        modified_iso=modified_iso,
        spine_items=spine_items,
        diagram_files=diagram_files,
    )

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml" />\n'
        "  </rootfiles>\n"
        "</container>\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w") as zf:
        # EPUB specification requires mimetype first and uncompressed
        zf.writestr("mimetype", b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", content_opf.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/toc.ncx", toc_ncx.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/styles/book.css", BOOK_CSS.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/images/cover.png", cover_bytes, compress_type=zipfile.ZIP_DEFLATED)
        for img_name in diagram_files:
            zf.writestr(
                f"OEBPS/images/{img_name}",
                rendered_diagrams[img_name],
                compress_type=zipfile.ZIP_DEFLATED,
            )
        zf.writestr("OEBPS/titlepage.xhtml", titlepage_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/index.xhtml", intro_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for xhtml_name, content in part_xhtmls.items():
            zf.writestr(f"OEBPS/{xhtml_name}", content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for xhtml_name, content in chapter_xhtmls.items():
            zf.writestr(f"OEBPS/{xhtml_name}", content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/glossary.xhtml", glossary_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

    print(
        f"Built EPUB: {output_path} "
        f"({output_path.stat().st_size:,} bytes, {len(diagram_files)} diagrams, {len(glossary_slugs)} glossary terms)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build universal EPUB from MkDocs repository.")
    parser.add_argument("--config", default="mkdocs.yml", help="Path to mkdocs.yml")
    parser.add_argument("--output", default="site/downloads/secular-zen-os.epub", help="Output EPUB file path")
    parser.add_argument("--mmdc", default=None, help="Optional path to mermaid-cli (mmdc) binary")
    args = parser.parse_args()

    build_epub(
        config_path=Path(args.config),
        output_path=Path(args.output),
        mmdc_explicit=args.mmdc,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

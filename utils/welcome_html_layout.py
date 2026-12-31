# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
import logging
import re


logger = logging.getLogger(__name__)
ELEMENTS = {
    "Heading": "<h2>Heading</h2>",
    "Text": "<p>Text</p>",
    "Image": '<img src="{source}" alt="{alt}" style="max-width: 100%">',
    "Anchor (<a>)": '<a style="display: block">Link</a>',
    "Button": ('<a role="button" style="background-color: #286ba2; color: white; '
               'padding: 8px; border-radius: 6px">Button</a>'),
    "Divider": "<hr>",
    "Container": '<div style="padding: 12px; border: 1px solid #808080"><p>Container</p></div>',
    **{f"Heading {level}": f"<h{level}>Heading</h{level}>" for level in (1, 3, 4, 5, 6)},
    "Section": "<section><h2>Section</h2><p>Text</p></section>",
    "Article": "<article><h2>Article</h2><p>Text</p></article>",
    "Header": "<header><h2>Header</h2></header>",
    "Footer": "<footer><p>Footer</p></footer>",
    "Main": "<main><p>Main content</p></main>",
    "Navigation": "<nav><a>Navigation link</a></nav>",
    "Aside": "<aside><p>Aside</p></aside>",
    "Quote": "<blockquote><p>Quote</p></blockquote>",
    "Inline quote": "<q>Quote</q>",
    "Preformatted text": "<pre>Preformatted text</pre>",
    "Code": "<code>Code</code>",
    "Span": "<span>Text</span>",
    "Strong": "<strong>Important text</strong>",
    "Emphasis": "<em>Emphasized text</em>",
    "Highlight": "<mark>Highlighted text</mark>",
    "Small text": "<small>Small text</small>",
    "Subscript": "<sub>Subscript</sub>",
    "Superscript": "<sup>Superscript</sup>",
    "Line break": "<br>",
    "Unordered list": "<ul><li>List item</li></ul>",
    "Ordered list": "<ol><li>List item</li></ol>",
    "Description list": "<dl><dt>Term</dt><dd>Description</dd></dl>",
    "Table": "<table><thead><tr><th>Heading</th></tr></thead><tbody><tr><td>Cell</td></tr></tbody></table>",
    "Figure": "<figure><div>Figure content</div><figcaption>Caption</figcaption></figure>",
    "Details": "<details><summary>Summary</summary><p>Details</p></details>",
    "Address": "<address>Address</address>",
    "Time": "<time>Time</time>",
    "Form": '<form><label>Field <input type="text"></label></form>',
    "Label": "<label>Label</label>",
    "Text input": '<input type="text" aria-label="Text input">',
    "Checkbox": '<label><input type="checkbox"> Option</label>',
    "Radio button": '<label><input type="radio"> Option</label>',
    "Text area": '<textarea aria-label="Text area">Text</textarea>',
    "Select": '<select aria-label="Select"><option>Option</option></select>',
    "Audio": "<audio controls></audio>",
    "Video": "<video controls></video>",
    "Picture": '<picture><img alt="Image"></picture>',
}
SCOPED_ELEMENTS = {
    "html": {},
    "head": {"Page title": "<title>Page title</title>", "Metadata": '<meta name="description" content="">',
             "Stylesheet": "<style></style>"},
    "colgroup": {"Column": "<col>"},
    "picture": {"Image": ELEMENTS["Image"], "Image source": '<source srcset="">'},
    "select": {"Option": "<option>Option</option>", "Option group": '<optgroup label="Group"></optgroup>'},
    "optgroup": {"Option": "<option>Option</option>"},
    "audio": {"Media source": '<source src="">'},
    "video": {"Media source": '<source src="">', "Text track": '<track kind="captions" src="">'},
}
VOID_TAGS = frozenset(("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
                      "source", "track", "wbr"))
DOCUMENT_TAGS = frozenset(("html", "head", "body"))
HEAD_CONTENT_TAGS = frozenset(("base", "link", "meta", "noscript", "script", "style", "template", "title"))
TEXT_ONLY_TAGS = frozenset(("script", "style", "title", "textarea", "iframe", "xmp", "noembed", "noframes"))
NON_RENDERED_TAGS = DOCUMENT_TAGS | {"title", "base", "meta", "link", "style", "script", "template"}
TABLE_SECTIONS = frozenset(("thead", "tbody", "tfoot"))
TABLE_CELLS = frozenset(("td", "th"))
PARAGRAPH_BREAKS = frozenset(("address", "article", "aside", "blockquote", "div", "dl", "fieldset", "footer", "form",
                              "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "main", "nav", "ol",
                              "p", "pre", "section", "table", "ul"))
STYLE_TOKENS = re.compile(r'''/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[();]''', re.DOTALL)


def style_parts(style: str) -> list[str]:
    parts = []
    start = depth = 0
    for token in STYLE_TOKENS.finditer(style):
        symbol = token[0]
        if symbol == "(":
            depth += 1
        elif symbol == ")":
            depth = max(0, depth - 1)
        elif symbol == ";" and depth == 0:
            parts.append(style[start:token.start()].strip())
            start = token.end()
    parts.append(style[start:].strip())
    return [part for part in parts if part]


@dataclass(frozen=True)
class HtmlBlock:
    tag: str
    attributes: tuple[tuple[str, str | None], ...]
    start: int
    open_end: int
    close_start: int
    end: int
    has_children: bool

    def attribute(self, key: str) -> str:
        return dict(self.attributes).get(key) or ""

    def style(self, key: str) -> str:
        for rule in reversed(style_parts(self.attribute("style"))):
            name, _, value = rule.partition(":")
            if name.strip().lower() == key:
                return value.strip()
        return ""

    def dimension(self, key: str) -> str:
        value = self.attribute(key)
        return self.style(key) or (f"{value}px" if re.fullmatch(r"[0-9]+", value) else value)

    def preview_fragment(self, source: str, parent_tag: str) -> str:
        fragment = source[self.start:self.end]
        if self.tag == "tr" or self.tag in TABLE_SECTIONS:
            return f"<table>{fragment}</table>"
        if self.tag in TABLE_CELLS:
            return f"<table><tr>{fragment}</tr></table>"
        if self.tag == "li":
            tag = parent_tag if parent_tag in ("ol", "ul") else "ul"
            return f"<{tag}>{fragment}</{tag}>"
        if self.tag in ("dt", "dd"):
            return f"<dl>{fragment}</dl>"
        return fragment

    def opening_tag(self, source: str, attributes: dict[str, str] | None = None,
                    styles: dict[str, str] | None = None) -> str:
        attrs = dict(self.attributes)
        if attributes:
            for name, value in attributes.items():
                if value:
                    attrs[name] = value
                else:
                    attrs.pop(name, None)
        if styles:
            rules = [part for part in style_parts(self.attribute("style"))
                     if part.partition(":")[0].strip().lower() not in styles]
            rules.extend(f"{name}: {value}" for name, value in styles.items() if value)
            if rules:
                attrs["style"] = "; ".join(rules)
            else:
                attrs.pop("style", None)
        opening = source[self.start:self.open_end]
        if attributes or styles:
            values = "".join(f' {name}="{escape(value, quote=True)}"' if value is not None else f" {name}"
                             for name, value in attrs.items())
            closing = " />" if opening.endswith("/>") else ">"
            opening = f"<{self.tag}{values}{closing}"
        return opening

    def edit(self, source: str, attributes: dict[str, str] | None = None,
             styles: dict[str, str] | None = None, inner_html: str | None = None) -> str:
        inner = source[self.open_end:self.close_start] if inner_html is None else inner_html
        return source[:self.start] + self.opening_tag(source, attributes, styles) + inner + source[self.close_start:]


@dataclass
class OpenBlock:
    tag: str
    attributes: tuple[tuple[str, str | None], ...]
    start: int
    end: int
    has_children: bool = False


class HtmlLayout(HTMLParser):
    """Track editable top-level element spans without serializing the rest of the source."""

    CDATA_CONTENT_ELEMENTS = tuple(TEXT_ONLY_TAGS)

    def __init__(self, source: str, parent_tag: str = ""):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.parent_tag = parent_tag
        self.blocks: list[HtmlBlock] = []
        self.sized_blocks: list[HtmlBlock] = []
        self.stack: list[OpenBlock] = []
        self.lines = [0, *(match.end() for match in re.finditer("\n", source))]
        self.insert_at = len(source)
        self.can_edit = True
        try:
            self.feed(source)
            self.close()
            self.close_descendants(0, len(source))
        except (AssertionError, ValueError):
            # HTMLParser rejects some malformed declarations and character references.
            self.can_edit = False
            self.blocks.clear()
            self.sized_blocks.clear()

    def source_offset(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        self.open_tag(tag, attrs, tag in VOID_TAGS)

    def handle_startendtag(self, tag, attrs):
        self.open_tag(tag, attrs, True)

    def open_tag(self, tag, attrs, closed):
        start = self.source_offset()
        if self.stack and self.stack[-1].tag == "head" and tag not in HEAD_CONTENT_TAGS:
            self.finish(self.stack.pop(), start, start)
        if tag in PARAGRAPH_BREAKS:
            self.close_implicit({"p"}, PARAGRAPH_BREAKS - {"p"}, start)
        if tag == "li":
            self.close_implicit({"li"}, {"ol", "ul", "menu"}, start)
        elif tag in ("dt", "dd"):
            self.close_implicit({"dt", "dd"}, {"dl"}, start)
        elif tag in TABLE_CELLS:
            self.close_implicit(TABLE_CELLS, {"tr", "table"}, start)
        elif tag == "tr":
            self.close_implicit({"tr"}, TABLE_SECTIONS | {"table"}, start)
        elif tag in TABLE_SECTIONS:
            self.close_implicit(TABLE_SECTIONS, {"table"}, start)
        elif tag in ("option", "optgroup"):
            self.close_implicit({"option"}, {"select", "datalist", "optgroup"}, start)
            if tag == "optgroup":
                self.close_implicit({"optgroup"}, {"select"}, start)
        end = start + len(self.get_starttag_text())
        block = OpenBlock(tag, tuple(attrs), start, end)
        if closed:
            self.finish(block, end, end)
        else:
            self.stack.append(block)

    def handle_endtag(self, tag):
        start = self.source_offset()
        end = self.source.index(">", start) + 1
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].tag == tag:
                self.close_descendants(index + 1, start)
                self.finish(self.stack.pop(), start, end)
                break

    def close_descendants(self, first: int, offset: int):
        while len(self.stack) > first:
            self.finish(self.stack.pop(), offset, offset)

    def close_implicit(self, tags, boundaries, offset):
        for index in range(len(self.stack) - 1, -1, -1):
            tag = self.stack[index].tag
            if tag in tags:
                self.close_descendants(index, offset)
                break
            if tag in boundaries:
                break

    def finish(self, block: OpenBlock, start: int, end: int):
        complete = HtmlBlock(block.tag, block.attributes, block.start, block.end, start, end, block.has_children)
        if self.stack:
            self.stack[-1].has_children = True
        else:
            self.blocks.append(complete)
        if complete.attribute("data-subspace-size") == "1":
            self.sized_blocks.append(complete)

    @property
    def available_elements(self) -> dict[str, str]:
        if not self.can_edit or any(block.tag in DOCUMENT_TAGS for block in self.blocks):
            return {}
        return SCOPED_ELEMENTS.get(self.parent_tag, ELEMENTS)

    def insertion_offset(self, row: int) -> int:
        return self.blocks[row].start if row < len(self.blocks) else len(self.source)

    def insert(self, row: int, html: str) -> str:
        offset = self.insertion_offset(row)
        if self.parent_tag == "table" or self.parent_tag in TABLE_SECTIONS:
            html = f"<tr><td>{html}</td></tr>"
        elif self.parent_tag == "tr":
            html = f"<td>{html}</td>"
        elif self.parent_tag in ("ol", "ul", "menu"):
            html = f"<li>{html}</li>"
        elif self.parent_tag == "dl":
            html = f"<dd>{html}</dd>"
        return self.source[:offset] + html + "\n" + self.source[offset:]

    def move(self, row: int, destination: int) -> str:
        block = self.blocks[row]
        if any(item.tag in DOCUMENT_TAGS for item in self.blocks):
            return self.source
        offset = self.insertion_offset(destination)
        if block.start <= offset <= block.end:
            return self.source
        html = self.source[block.start:block.end]
        if block.close_start == block.end and block.tag not in VOID_TAGS and not html.endswith("/>"):
            html += f"</{block.tag}>"
        without = self.source[:block.start] + self.source[block.end:]
        if offset > block.end:
            offset -= block.end - block.start
        return without[:offset] + html + "\n" + without[offset:]


def welcome_layout_html(source: str) -> str:
    """Translate graphical sizes to the table and image dimensions supported by Qt rich text."""
    if "data-subspace-size" not in source:
        return source
    layout = HtmlLayout(source)
    if not layout.can_edit:
        logger.warning("Could not apply visual sizing to invalid Welcome HTML")
        return source
    edits = []
    for block in layout.sized_blocks:
        if block.tag in NON_RENDERED_TAGS:
            continue
        width_css, height_css = block.dimension("width"), block.dimension("height")
        width_match = re.fullmatch(r"(\d{1,4})(%|px)", width_css)
        height_match = re.fullmatch(r"(\d{1,4})px", height_css)
        width = width_match[1] + ("%" if width_match[2] == "%" else "") if width_match else ""
        height = height_match[1] if height_match else ""
        if block.tag in TABLE_CELLS or block.tag in ("img", "col", "colgroup"):
            opening = block.opening_tag(source, {"width": width, "height": height})
            edits.append((block.start, 0, block.open_end, opening))
        elif block.tag in TABLE_SECTIONS or block.tag == "tr":
            # A table row or group must remain a direct child of the owning table.
            opening = block.opening_tag(source, {"height": height})
            edits.append((block.start, 0, block.open_end, opening))
        elif width or height:
            alignment = block.style("text-align")
            align = f' align="{alignment}"' if alignment in ("left", "center", "right") else ""
            spacer = (f'<td width="1"><img width="1" height="{height}" '
                      'src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"></td>'
                      if height else "")
            start = f'<table{align} width="{width or "100%"}" cellspacing="0" cellpadding="0"><tr><td>'
            edits.extend(((block.start, 0, block.start, start), (block.end, -1, block.end, f"</td>{spacer}</tr></table>")))
    parts = []
    offset = 0
    for start, _, end, fragment in sorted(edits, key=lambda edit: edit[:2]):
        parts.extend((source[offset:start], fragment))
        offset = end
    parts.append(source[offset:])
    return "".join(parts)

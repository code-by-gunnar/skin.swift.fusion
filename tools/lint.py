#!/usr/bin/env python3
"""Static lint for the Swift Fusion Kodi skin.

Usage: python3 tools/lint.py [--strict-only] [skin_dir]
Prints `file:line: rule: message`; exit 0 when clean.
"""
import re
import sys
import xml.etree.ElementTree as ET
from xml.parsers import expat
from pathlib import Path
from typing import NamedTuple

LOCALIZE_RE = re.compile(r"\$LOCALIZE\[(\d+)\]")
COLOR_TAG_RE = re.compile(r"\[COLOR ([0-9A-Fa-f]{8})\]")
HEX8_RE = re.compile(r"[0-9A-Fa-f]{8}")
TEXTURE_TAG_RE = re.compile(r"^(alt|border)?texture")
DEFINITION_TAGS = ("include", "variable", "constant", "expression")
# 33000+ are Kodi core strings (e.g. 33060 'Power'), which the skin's po does not define.
SKIN_STRING_RANGE = range(31000, 33000)
STRICT_ALWAYS = {"Includes_Fusion.xml"}


class Finding(NamedTuple):
    file: str
    line: int
    rule: str
    message: str


class _Element(ET.Element):
    lineno = 0


def _parse(path: Path):
    """Parse with expat, building ElementTrees whose elements carry `.lineno`."""
    stack: list[ET.Element] = []
    root: list[ET.Element] = []
    parser = expat.ParserCreate()

    def start(tag, attrs):
        el = _Element(tag, attrs)
        el.lineno = parser.CurrentLineNumber
        if stack:
            stack[-1].append(el)
        else:
            root.append(el)
        stack.append(el)

    def text(data):
        el = stack[-1]
        el.text = (el.text or "") + data

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda tag: stack.pop()
    parser.CharacterDataHandler = text
    try:
        parser.Parse(path.read_bytes(), True)
    except expat.ExpatError as e:
        raise _ParseError(str(e), e.lineno) from e
    return root[0]


class _ParseError(Exception):
    def __init__(self, message, line):
        super().__init__(message)
        self.line = line


def _texts(el):
    """Yield every text/attribute value held directly by an element."""
    if el.text and el.text.strip():
        yield el.text.strip()
    yield from el.attrib.values()


def _skin_files(skin: Path):
    files = sorted((skin / "xml").glob("*.xml")) + sorted((skin / "colors").glob("*.xml"))
    addon = skin / "addon.xml"
    return ([addon] if addon.exists() else []) + files


def _defined_strings(skin: Path) -> set[int]:
    po = skin / "language" / "resource.language.en_gb" / "strings.po"
    if not po.exists():
        return set()
    return {int(m) for m in re.findall(r'^msgctxt "#(\d+)"', po.read_text(encoding="utf-8"), re.M)}


def _font_names(trees) -> set[str]:
    font_xml = trees.get("Font.xml")
    if font_xml is None:
        return set()
    return {n.text.strip() for n in font_xml.iter("name") if n.text}


def _is_external(value: str) -> bool:
    return "$" in value or value.startswith(("special://", "/", "http://", "https://", "resource://"))


def run(skin_dir: Path, strict_files: set[str], strict_only: bool = False) -> list[Finding]:
    skin = Path(skin_dir)
    findings: list[Finding] = []
    trees: dict[str, ET.Element] = {}
    paths: dict[str, Path] = {}

    def add(path, el, rule, msg):
        findings.append(Finding(str(path.relative_to(skin)), getattr(el, "lineno", 0), rule, msg))

    for path in _skin_files(skin):
        try:
            trees[path.name] = _parse(path)
            paths[path.name] = path
        except _ParseError as e:
            findings.append(Finding(str(path.relative_to(skin)), e.line, "xml-wellformed", str(e)))

    strict_names = (strict_files | STRICT_ALWAYS) & trees.keys()
    if not strict_only:
        _check_general(skin, trees, paths, add)
    _check_strict(trees, paths, strict_names, add)
    return findings


def _check_general(skin, trees, paths, add):
    xml_trees = {n: t for n, t in trees.items() if paths[n].parent.name == "xml"}
    defined = {
        el.get("name")
        for tree in xml_trees.values()
        for tag in DEFINITION_TAGS
        for el in tree.iter(tag)
        if el.get("name")
    }
    known_files = {p.name for p in paths.values()}
    strings = _defined_strings(skin)
    media = skin / "media"

    # Kodi keeps the first definition of an include name and silently ignores later ones.
    first: dict[str, str] = {}
    for name, tree in xml_trees.items():
        for el in tree.iter("include"):
            inc = el.get("name")
            if not inc:
                continue
            if inc in first:
                add(paths[name], el, "include-unique", f"include '{inc}' already defined in {first[inc]}")
            else:
                first[inc] = name

    # An include definition nothing references is dead code (e.g. inherited views the skin dropped).
    # References: <include>Name</include>, <include content="Name">, or a param passing the name on.
    referenced = {
        el.get("content") or (el.text or "").strip()
        for tree in xml_trees.values() for el in tree.iter("include") if not el.get("name")
    } | {
        el.get("value") or (el.text or "").strip() for tree in xml_trees.values() for el in tree.iter("param")
    }
    for inc, name in first.items():
        if "$" not in inc and inc not in referenced:
            el = next(e for e in xml_trees[name].iter("include") if e.get("name") == inc)
            add(paths[name], el, "include-used", f"include '{inc}' is never used")

    for name, tree in xml_trees.items():
        path = paths[name]
        for el in tree.iter():
            if el.tag == "include" and not el.get("name"):
                ref = el.get("content") or (el.text or "").strip()
                if el.get("file"):
                    if el.get("file") not in known_files:
                        add(path, el, "include-defined", f"include file '{el.get('file')}' not found")
                elif ref and "$" not in ref and ref not in defined:
                    add(path, el, "include-defined", f"include '{ref}' is not defined")
            if TEXTURE_TAG_RE.match(el.tag) and el.text and el.text.strip():
                tex = el.text.strip()
                if not _is_external(tex) and not (media / tex).exists():
                    add(path, el, "texture-exists", f"texture '{tex}' not found under media/")
            for value in _texts(el):
                for m in LOCALIZE_RE.findall(value):
                    if int(m) in SKIN_STRING_RANGE and int(m) not in strings:
                        add(path, el, "string-defined", f"$LOCALIZE[{m}] missing from strings.po")


def _check_strict(trees, paths, strict_names, add):
    fonts = _font_names(trees)
    for name in sorted(strict_names):
        path = paths[name]
        for el in trees[name].iter():
            for value in _texts(el):
                if HEX8_RE.fullmatch(value) or COLOR_TAG_RE.search(value):
                    add(path, el, "no-color-literal", f"color literal '{value}'; use a color name")
            if el.tag == "font" and el.text and el.text.strip():
                font = el.text.strip()
                if "$" not in font and (font not in fonts or re.match(r"font\d", font)):
                    add(path, el, "no-raw-font", f"font '{font}' is not a role name defined in Font.xml")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    skin = Path(args[0]) if args else Path(__file__).resolve().parent.parent
    bespoke = skin / "tools" / "bespoke.txt"
    strict = set()
    if bespoke.exists():
        strict = {l.strip() for l in bespoke.read_text().splitlines() if l.strip() and not l.strip().startswith("#")}
    findings = run(skin, strict, strict_only="--strict-only" in argv)
    for f in findings:
        print(f"{f.file}:{f.line}: {f.rule}: {f.message}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

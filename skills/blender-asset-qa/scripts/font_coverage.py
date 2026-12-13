"""Check TTF/OTF glyph coverage for text objects, plain text or a language preset.

Reads the cmap table of TrueType/OpenType fonts and reports every requested
character whose glyph is missing (glyph id 0). Text is normalized to NFC and
control characters (Unicode category Cc) are dropped before checking.
WOFF, WOFF2 and TTC collections are not supported.
Usage:
  blender -b f.blend -P font_coverage.py -- [--font //fonts/Arial.ttf] [--text "Hello"]
      [--text-file labels.txt] [--preset vietnamese|latin] [--objects Label Subtitle]
      [--no-object-scan] [--max-missing 50]
  MCP: import font_coverage; font_coverage.run(font="//fonts/Arial.ttf", preset="vietnamese")
Returns {"ok": bool, "pass": bool, "fonts": [...], "objects": [...], "warnings": [...], "errors": [...]}.
"""
import os
import struct
import sys
import unicodedata

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import _bpyx as bx  # noqa: E402

VIETNAMESE = ("ĂÂĐÊÔƠƯăâđêôơưÁÀẢÃẠẮẰẲẴẶẤẦẨẪẬÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ"
              "áàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ")
PRESETS = {"vietnamese": VIETNAMESE, "latin": "".join(chr(c) for c in range(0x20, 0x7F))}


class _Cmap:
    """Union of every Unicode cmap subtable: explicit glyph ids plus mapped ranges."""

    def __init__(self):
        self.explicit = {}
        self.ranges = []  # (start, end, startGlyphId)

    def add(self, cp, glyph):
        if glyph:
            self.explicit[cp] = glyph

    def glyph(self, cp):
        gid = self.explicit.get(cp, 0)
        if gid:
            return gid
        for start, end, base in self.ranges:
            if start <= cp <= end:
                return base + cp - start
        return 0

    def codepoint_count(self):
        """Distinct codepoints with a non-zero glyph (ranges merged across subtables)."""
        spans = [(s, e) for s, e, _ in self.ranges] + [(cp, cp) for cp in self.explicit]
        total, lo, hi = 0, None, None
        for start, end in sorted(spans):
            if lo is None:
                lo, hi = start, end
            elif start <= hi + 1:
                hi = max(hi, end)
            else:
                total += hi - lo + 1
                lo, hi = start, end
        if lo is not None:
            total += hi - lo + 1
        return total


def _subtable(data, base, cmap):
    """Add one cmap subtable (formats 0, 4, 6 and 12) to `cmap`."""
    if base + 2 > len(data):
        raise ValueError("truncated cmap subtable")
    fmt = struct.unpack_from(">H", data, base)[0]
    if fmt == 0:
        if base + 6 + 256 > len(data):
            raise ValueError("truncated cmap format 0")
        for cp, gid in enumerate(data[base + 6:base + 6 + 256]):
            cmap.add(cp, gid)
    elif fmt == 4:
        seg_x2 = struct.unpack_from(">H", data, base + 6)[0]
        seg = seg_x2 // 2
        end_off = base + 14
        start_off = end_off + seg_x2 + 2
        delta_off = start_off + seg_x2
        range_off = delta_off + seg_x2
        if range_off + seg_x2 > len(data):
            raise ValueError("truncated cmap format 4")
        for i in range(seg):
            start = struct.unpack_from(">H", data, start_off + 2 * i)[0]
            end = struct.unpack_from(">H", data, end_off + 2 * i)[0]
            delta = struct.unpack_from(">h", data, delta_off + 2 * i)[0] & 0xFFFF
            ro = struct.unpack_from(">H", data, range_off + 2 * i)[0]
            if start > end:
                continue
            for cp in range(start, end + 1):
                if ro == 0:
                    gid = (cp + delta) & 0xFFFF
                else:
                    addr = range_off + 2 * i + ro + 2 * (cp - start)
                    if addr + 2 > len(data):
                        continue
                    gid = struct.unpack_from(">H", data, addr)[0]
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                cmap.add(cp, gid)
    elif fmt == 6:
        first = struct.unpack_from(">H", data, base + 6)[0]
        count = struct.unpack_from(">H", data, base + 8)[0]
        if base + 10 + 2 * count > len(data):
            raise ValueError("truncated cmap format 6")
        for i in range(count):
            cmap.add(first + i, struct.unpack_from(">H", data, base + 10 + 2 * i)[0])
    elif fmt == 12:
        if base + 16 > len(data):
            raise ValueError("truncated cmap format 12")
        groups = struct.unpack_from(">I", data, base + 12)[0]
        if base + 16 + 12 * groups > len(data):
            raise ValueError("truncated cmap format 12 groups")
        for i in range(groups):
            start, end, base_gid = struct.unpack_from(">III", data, base + 16 + 12 * i)
            end = min(end, 0x10FFFF)
            if start <= end:
                cmap.ranges.append((start, end, base_gid))


def _load_cmap(data):
    """Build the merged cmap of a TTF/OTF; raise ValueError for unsupported or broken files."""
    magic = data[:4]
    if magic == b"wOF2":
        raise ValueError("WOFF2 is not supported: only TTF/OTF are accepted")
    if magic == b"wOFF":
        raise ValueError("WOFF is not supported: only TTF/OTF are accepted")
    if magic == b"ttcf":
        raise ValueError("TTC font collections are not supported")
    if not data:
        raise ValueError("font file is empty")
    if magic not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        raise ValueError("not a TTF/OTF font")
    if len(data) < 12:
        raise ValueError("truncated font header")
    count = struct.unpack_from(">H", data, 4)[0]
    tables = {}
    for i in range(count):
        record = 12 + 16 * i
        if record + 16 > len(data):
            raise ValueError("truncated table directory")
        tag, _checksum, offset, length = struct.unpack_from(">4sIII", data, record)
        if offset + length > len(data):
            raise ValueError(f"table {tag!r} exceeds the file")
        tables[tag] = (offset, length)
    if b"cmap" not in tables:
        raise ValueError("font has no cmap table")
    offset, length = tables[b"cmap"]
    if length < 4:
        raise ValueError("truncated cmap table")
    count = struct.unpack_from(">H", data, offset + 2)[0]
    seen, cmap = set(), _Cmap()
    for i in range(count):
        record = offset + 4 + 8 * i
        if record + 8 > offset + length:
            break
        platform, encoding, sub = struct.unpack_from(">HHI", data, record)
        if platform == 0 or (platform == 3 and encoding in (1, 10)):
            seen.add(sub)
    if not seen:
        raise ValueError("font has no Unicode cmap subtable")
    for sub in sorted(seen):
        _subtable(data, offset + sub, cmap)
    if not cmap.explicit and not cmap.ranges:
        raise ValueError("cmap has no mappings")
    return cmap


def _read_font(path):
    if not path:
        raise ValueError("font path is empty")
    if not os.path.isfile(path):
        raise ValueError(f"font file not found: {path}")
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError as exc:
        raise ValueError(f"could not read font {path}: {exc.strerror or exc}") from None


def _chars(text):
    """NFC + drop control characters, returned as a set of single characters."""
    text = unicodedata.normalize("NFC", text or "")
    return {ch for ch in text if unicodedata.category(ch) != "Cc"}


def _scope_objects(objects, no_object_scan, warnings):
    if no_object_scan:
        return []
    if objects is None:
        return [ob for ob in bpy.context.scene.objects if ob.type == "FONT"]
    names = [objects] if isinstance(objects, str) else list(dict.fromkeys(objects))
    scope = []
    for name in names:
        ob = bpy.data.objects.get(name)
        if ob is None:
            warnings.append(f"object not found: {name}")
        elif ob.type != "FONT":
            warnings.append(f"not a text object: {name}")
        else:
            scope.append(ob)
    return scope


def _object_font(font):
    """(label, path, data) for a text object's font, preferring packed bytes."""
    if font is None:
        return None, "", None
    if font.packed_file is not None:
        return f"<packed:{font.name}>", "", font.packed_file.data
    path = bpy.path.abspath(font.filepath) if font.filepath else ""
    return path or font.name, path, None


def run(font="", text="", text_file="", preset="", objects=None, no_object_scan=False, max_missing=50):
    """Check glyph coverage for a font file and text, or for each text object's own font.

    With `font`, checks `text`, `text_file`, `preset` and the body of every text
    object in scope against that font. Without `font`, each text object's font is
    loaded and its own body is checked. `pass` is true only when at least one font
    was checked and no checked font misses a glyph.
    """
    warnings, errors = [], []
    scope = _scope_objects(objects, no_object_scan, warnings)
    entries = []

    if font:
        path = bpy.path.abspath(font)
        entry = {"font": path, "path": path, "data": None, "chars": set()}
        entry["chars"] |= _chars(text)
        if text_file:
            file_path = bpy.path.abspath(text_file)
            try:
                with open(file_path, "r", encoding="utf-8", newline="") as handle:
                    entry["chars"] |= _chars(handle.read())
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"text file {file_path}: {exc}")
        if preset:
            entry["chars"] |= _chars(PRESETS[preset])
        for ob in scope:
            entry["chars"] |= _chars(ob.data.body)
        entries.append(entry)
    else:
        groups = {}
        for ob in scope:
            label, path, data = _object_font(ob.data.font)
            if ob.data.font is None:
                warnings.append(f"{ob.name}: text object has no font")
                continue
            # Group packed fonts by the font datablock, not a temporary packed_file wrapper
            # (its id() can be reused after collection, merging unrelated fonts).
            key = ("packed", ob.data.font.as_pointer()) if data is not None else ("path", path)
            entry = groups.get(key)
            if entry is None:
                entry = {"font": label, "path": path, "data": data, "chars": set()}
                groups[key] = entry
                entries.append(entry)
            entry["chars"] |= _chars(ob.data.body)

    if not entries:
        warnings.append("no font to check: pass --font, or add a text object to the scene")
    wanted = set().union(*(entry["chars"] for entry in entries)) if entries else set()
    if entries and not wanted:
        warnings.append("no characters to check: pass text, a preset or a non-empty text object body")

    fonts, checked_any, missing_any = [], False, False
    for entry in entries:
        try:
            data = entry["data"] if entry["data"] is not None else _read_font(entry["path"])
            cmap = _load_cmap(data)
        except ValueError as exc:
            errors.append(f"{entry['font']}: {exc}")
            continue
        except Exception as exc:  # malformed binary must not surface a traceback
            errors.append(f"{entry['font']}: {type(exc).__name__}: {exc}")
            continue
        chars = sorted(entry["chars"], key=ord)
        missing = [{"char": ch, "codepoint": f"U+{ord(ch):04X}"}
                   for ch in chars if not cmap.glyph(ord(ch))]
        limit = max(0, int(max_missing))
        fonts.append({"font": entry["font"], "codepoints": cmap.codepoint_count(),
                      "checked": len(chars), "missing": missing[:limit]})
        checked_any = True
        missing_any = missing_any or bool(missing)

    ok = not errors
    passed = ok and checked_any and bool(wanted) and not missing_any
    return {"ok": ok, "pass": passed, "fonts": fonts, "objects": [ob.name for ob in scope],
            "warnings": warnings, "errors": errors}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--objects", nargs="+", default=None,
                   help="exact text object names (omit to check every text object in the scene)")
    p.add_argument("--font", default="", help="TTF/OTF file (omit to use each text object's font)")
    p.add_argument("--text", default="", help="text to check")
    p.add_argument("--text-file", default="", help="UTF-8 file whose text is checked")
    p.add_argument("--preset", default="", choices=["vietnamese", "latin"], help="built-in character set")
    p.add_argument("--no-object-scan", action="store_true", help="ignore text objects entirely")
    p.add_argument("--max-missing", type=int, default=50, help="cap the reported missing list")
    bx.cli(run, p)

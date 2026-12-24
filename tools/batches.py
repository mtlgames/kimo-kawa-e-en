"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 3500]   work/tl/bNNN.tsv and build/terms_bNNN.txt for untranslated JP
    python -X utf8 tools/batches.py check [bNNN ...] [--overflow-out FILE]   a batch's output; with no batch, all
                                                          shipped English; FILE: only the lines over their box, for
                                                          a fit agent to shorten and `fix` to apply
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS] [--wrap]   review fixes, id<TAB>English rows from
                                                          any batches: check, then overwrite (--dry: check only);
                                                          --wrap auto-wraps dialogue entries before checking
    python -X utf8 tools/batches.py lint                  whole script: check, and every JP line has English or a
                                                          script/keep_jp.txt line "id reason" (the one-command check)
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE [--lang2 FIELD]   reviewer pairs file, +-2 context lines;
                                                          --lang2 also lists each entry's FIELD (the existing translation)
    python -X utf8 tools/batches.py chapters [--synopsis docs/synopsis.md] [--out work/qa/story/chapters]
                                                          one story-pass file per chapter, in story order
    python -X utf8 tools/batches.py fit "text" [--box GROUP | --id ID]   width per line against that box's limit;
                                                          --id: that entry's limit and every check, as check runs them
    python -X utf8 tools/batches.py terms                 names and term families in 2+ batches missing from glossary.md

Adapted from the skill's assets/batches.py for Kimo Kawa E! (NDS):
  - Exact 11px VWF pixel widths from fonts/vwf_11px.png + LC12.NFTR symbols (tools/wrap.py).
  - Measured box budgets from docs/boxes.tsv:
      speaker:  <=100 px, 1 line, <=60 bytes
      dialogue: <=224 px, <=3 lines, <=255 bytes
      choice:   <=220 px, exact choice_count+1 lines, <=255 bytes
  - Honorifics enforced per docs/decisions.md D1 (including Doris's katakana honorifics).
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tbl as tbl_mod  # noqa: E402
import wrap as wrap_mod  # noqa: E402

TL = ROOT / "work/tl"
SCRIPT = ROOT / "script"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 150
STUB = 6  # a multi-line entry's last line shorter than this is an orphaned word
JAPANESE = re.compile(r"[぀-ヿ一-鿿]")
FULLWIDTH_JP_PUNCT = re.compile(r"[！？　「」『』【】、。ー〜～]")
BLANK = " 　"

# ---- ADAPTER: Kimo Kawa E! (NDS) text format ----
# No inline control codes other than \n (0x0A), which is handled via NEWLINE.
TOKEN = re.compile(r"(?!)")
FREE = set()
VARIABLE = r"(?!)"
PRINTF = re.compile(r"(?!)")
# Per docs/decisions.md D1: keep honorifics hyphenated (including Doris's katakana forms).
HONORIFICS = {
    "さん": "-san",
    "サン": "-san",
    "くん": "-kun",
    "クン": "-kun",
    "ちゃん": "-chan",
    "チャン": "-chan",
    "さま": "-sama",
    "様": "-sama",
    "サマ": "-sama",
    "先生": "-sensei",
    "せんせい": "-sensei",
    "先輩": "-senpai",
    "せんぱい": "-senpai",
}
NEWLINE = "\\n"
PADS = set()
WIDTH_UNIT = "px"
LISTS = {"choice"}
COLUMNS = {"id": "id", "jp": "jp", "en": "en", "max": "max", "speaker": "speaker", "box": "box", "dup": "dup"}
ENTRIES = "entries"

BOX_MAX_PX = {"speaker": 100, "dialogue": 224, "choice": 220}
BOX_MAX_LINES = {"speaker": 1, "dialogue": 3}
BOX_MAX_BYTES = {"speaker": 60, "dialogue": 255, "choice": 255}
TABLES = ["tbl/en.tbl"]

_KEY = {}
_glyphs = None
_en_table = None
_speaker_en_map = None


def _get_en_table():
    global _en_table
    if _en_table is None:
        _en_table = tbl_mod.Table.load(ROOT / "tbl/en.tbl")
    return _en_table


def _speaker_label(entry):
    """Human-readable speaker name for batch TSVs (EN if translated, else JP)."""
    sp = entry.get("speaker", "")
    if not sp:
        return ""
    global _speaker_en_map
    if _speaker_en_map is None:
        _speaker_en_map = {}
        spk_path = SCRIPT / "speakers.json"
        if spk_path.exists():
            for e in json.loads(spk_path.read_text(encoding="utf-8"))["entries"]:
                if e.get("jp") and e.get("en"):
                    _speaker_en_map[e["jp"]] = e["en"]
    return _speaker_en_map.get(sp, sp)


def docs():
    """(path, doc, entries) for script/speakers.json and script/adv/*.json."""
    loaded = []
    paths = []
    spk = SCRIPT / "speakers.json"
    if spk.exists():
        paths.append(spk)
    adv_dir = SCRIPT / "adv"
    if adv_dir.is_dir():
        paths.extend(sorted(adv_dir.glob("*.json")))
    for path in paths:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and ENTRIES not in doc:
            continue
        entries = doc[ENTRIES] if isinstance(doc, dict) else doc
        loaded.append((path, doc, entries))
    files = Counter(i for _, i in {(p.stem, e["id"]) for p, _, es in loaded for e in es})
    for path, doc, entries in loaded:
        for e in entries:
            _KEY[id(e)] = (e, f"{path.stem}:{e['id']}" if files[e["id"]] > 1 else e["id"])
    yield from loaded


def dialect(path):
    return dict(delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None) if path.suffix == ".tsv" else dict(delimiter=",")


def write_doc(path, doc):
    if path.suffix == ".json":
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, doc["fields"], lineterminator="\n", **dialect(path))
        w.writeheader()
        w.writerows(doc["rows"])


def needs_english(entry):
    """Every non-keep entry with non-empty JP (including fullwidth punctuation like '？'/'…………') needs English."""
    if entry.get("status") == "keep":
        return False
    return bool((entry.get("jp") or "").strip()) and not entry.get("en")


def group_of(entry):
    return entry.get("dup") or entry["id"]


def entry_key(entry):
    if "addr" in entry:
        return f"{entry['id']}@{entry['addr']}"
    known = _KEY.get(id(entry))
    return known[1] if known and known[0] is entry else entry["id"]


def limit_label(entry):
    box = entry.get("box", "dialogue")
    px = BOX_MAX_PX.get(box, 224)
    if box == "choice":
        n = int(entry.get("choice_count", 2)) + 1
        return f"{px}px/{n}L"
    return f"{px}px/{BOX_MAX_LINES.get(box, 3)}L"


def lines(en):
    """The English as the box shows it, one string per line."""
    return en.replace(NEWLINE, "\n").split("\n")


def width(line, entry):
    """Exact rendered pixel width in our 11px VWF font (hSpace=0)."""
    return wrap_mod.px_width(line)


def width_problems(entry, en):
    """Check exact pixel width per line, line count, and encoded u8 byte limit."""
    out = []
    box = entry.get("box", "dialogue")
    max_px = BOX_MAX_PX.get(box, 224)
    rows = lines(en)
    if box == "choice":
        want = int(entry.get("choice_count", 2)) + 1
        if len(rows) != want:
            out.append(f"choice has {len(rows)} lines, expected {want}")
    else:
        max_l = BOX_MAX_LINES.get(box, 3)
        if len(rows) > max_l:
            out.append(f"{len(rows)} lines > max {max_l} ({box})")
    for li, ln in enumerate(rows):
        px = width(ln, entry)
        if px > max_px:
            out.append(f"L{li + 1} is {px}px > {max_px}px ({box})")
    try:
        raw = _get_en_table().encode(en)
        max_b = BOX_MAX_BYTES.get(box, 255)
        if len(raw) > max_b:
            out.append(f"{len(raw)} bytes > {max_b} bytes ({box})")
    except Exception as exc:
        out.append(f"encode error: {exc}")
    return out


def story(synopsis):
    """[(chapter, [entries in story order])] from `## heading` + `scripts: GLOB ..` in docs/synopsis.md."""
    out = []
    for line in synopsis.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            out.append((line[3:].strip(), []))
        elif out and line.lower().startswith("scripts:"):
            for g in line.split(":", 1)[1].split():
                for path in sorted(SCRIPT.glob(g)):
                    doc = json.loads(path.read_text(encoding="utf-8"))
                    out[-1][1].extend(doc[ENTRIES] if isinstance(doc, dict) else doc)
    return [(name, entries) for name, entries in out if entries]


def encodable(char):
    """Characters present in tbl/en.tbl (ASCII except backslash + 10 native LC12.NFTR symbols)."""
    global _glyphs
    if _glyphs is None:
        _glyphs = set()
        for t in TABLES:
            for line in (ROOT / t).read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.startswith("#"):
                    val = line.split("=", 1)[1]
                    if val == "\\s":
                        _glyphs.add(" ")
                    elif val == "\\n":
                        continue
                    else:
                        _glyphs.add(val)
    return char in _glyphs
# ---- end of ADAPTER ----


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ":
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    jp = jp.replace(" / ", "").replace("\\n", "")
    for m in re.finditer(re.escape(term), jp):
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


def glossary():
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables."""
    rows = []
    if not GLOSSARY.exists():
        return rows
    phrasing = False
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            phrasing = line.strip() == "## Phrasing (from play)"
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if phrasing:
            if line.startswith("|") and cells[0] not in ("Avoid", "") and not set(cells[0]) <= set("-: "):
                rows.append(([], [cells[1]] if len(cells) > 1 and cells[1] else [],
                             [x.strip() for x in cells[0].split("/") if x.strip()]))
            continue
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: "):
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def problems(entry, en, terms):
    """Every rule, on one line of English."""
    jp = entry["jp"]
    if entry.get("status") == "keep":
        return []
    if not en.strip():
        return ["empty English"] if jp.strip(BLANK) else []
    out = []
    plain = en.replace(NEWLINE, "\n")
    if JAPANESE.search(plain) or FULLWIDTH_JP_PUNCT.search(plain):
        out.append("Japanese or fullwidth punctuation left in the English")
    if bad := sorted({c for c in plain if not encodable(c) and c != "\n" and not JAPANESE.match(c)}):
        out.append(f"unencodable characters {bad}")
    # Leading blank check only (JP script has 8 stray trailing fullwidth spaces that are not layout padding)
    if jp.lstrip(BLANK) != jp and en.lstrip(BLANK) == en:
        out.append("leading blank differs from the JP")
    if re.search(r"\\u[0-9a-fA-F]{4}", en) or "\t" in en:
        out.append("escape sequence or tab in the English")
    if re.search(r" {3,}", plain.strip(BLANK)):
        out.append("run of spaces inside the English (use \\n for line breaks)")
    # Check stray literal backslash not followed by n
    if re.search(r"\\(?!n)", en):
        out.append("stray backslash in English (only \\n is valid)")
    jp_plain = jp.replace(NEWLINE, "")
    en_terms = " ".join(plain.replace("\n", " ").split()).lower()
    for jps, ens, avoid in terms:
        hit = any(has_term(jp_plain, j) for j in jps)
        if hit and not any(" ".join(e.split()).lower() in en_terms for e in ens):
            out.append(f"glossary: {jps[0]} -> {ens[0]}")
        if not jps:
            out += [f"phrasing Avoid: {a}" + (f" (prefer {ens[0]})" if ens else "") for a in avoid
                    if re.search(rf"(?<!\w){re.escape(a)}(?!\w)", en, re.I)]
            continue
        out += [f"glossary Avoid: {a}" for a in avoid if (hit or not any(jps)) and re.search(rf"\b{re.escape(a)}\b", en, re.I)]
    names = [j for jps, _, _ in terms for j in jps]
    for jp_form, en_form in HONORIFICS.items():
        if any(n + jp_form in jp_plain and n + jp_form not in names for n in names) and en_form.lower() not in en.lower():
            out.append(f"honorific {jp_form} needs {en_form}")
    if entry.get("box") in LISTS:
        return out + width_problems(entry, en)
    return out + width_problems(entry, en) + stub(en, jp)


def stub(en, jp=""):
    """An orphaned last word of a wrapped paragraph."""
    shown = [line.strip() for line in lines(en) if line.strip()]
    if len(shown) < 2 or len(shown[-1]) >= STUB:
        return []
    jp_shown = [line.strip(BLANK) for line in lines(jp) if line.strip(BLANK)]
    if len(jp_shown) > 1 and len(jp_shown[-1]) <= STUB:
        return []
    last, prev = shown[-1], shown[-2]
    if not re.search(r"\w", last) or prev[-1] in ".!?…‼:" or not last[0].islower():
        return []
    return [f"stub last line {last!r}"]


def index():
    result = {}
    for _, _, entries in docs():
        for e in entries:
            key = entry_key(e)
            if key in result:
                raise ValueError(f"duplicate batch key {key!r}")
            result[key] = e
    return result


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def existing():
    return sorted(TL.glob("b[0-9][0-9][0-9].tsv"))


def split(size):
    """Numbers on from the last batch and leaves out ids already batched, so a repeat run can't duplicate work."""
    index()
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    groups = {}
    for _, _, entries in docs():
        for e in entries:
            if needs_english(e) and entry_key(e) not in taken:
                groups.setdefault(group_of(e), []).append(e)
    batches, cur, chars = [], [], 0
    for group in groups.values():
        c = sum(len(e["jp"]) for e in group)
        if cur and (chars + c > size or len(cur) + len(group) > MAX_ENTRIES):
            batches.append(cur)
            cur, chars = [], 0
        cur += group
        chars += c
    if cur:
        batches.append(cur)
    terms_list = glossary()
    for batch in batches:
        n += 1
        name = f"b{n:03d}"
        path = TL / f"{name}.tsv"
        if path.exists():
            sys.exit(f"{path} already exists")
        rows = [f"{entry_key(e)}\t{_speaker_label(e)}\t{e.get('box', '')}\t{limit_label(e)}\t{e['jp']}" for e in batch]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        jps = " ".join(e["jp"] for e in batch)
        used = [(j, ens[0]) for jpl, ens, _ in terms_list for j in jpl if has_term(jps, j)]
        never = [f"never write\t{a}" + (f"  (write: {ens[0]})" if ens else "") for jpl, ens, av in terms_list if not jpl
                 for a in av]
        (ROOT / f"build/terms_{name}.txt").write_text(
            "".join(f"{j}\t{e}\n" for j, e in used)
            + "".join(f"{x}\n" for x in never)
            or "(no glossary terms in this batch)\n",
            encoding="utf-8",
            newline="\n",
        )
    print(f"{len(batches)} new batches in {TL}, {len(taken)} ids already batched")


def read_out(batch):
    tsv, js = TL / f"{batch}.out.tsv", TL / f"{batch}.out.json"
    if tsv.exists():
        return [(r[0], "\t".join(r[1:])) for r in read_tsv(tsv)]
    if not js.exists():
        return []
    rows = list(json.loads(js.read_text(encoding="utf-8")).items())
    if bad := [k for k, v in rows if not isinstance(v, str)]:
        sys.exit(f"{js}: values must be strings: {bad[:8]}")
    return rows


def check_batch(batch, entries, terms_list):
    want = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
    rows = read_out(batch)
    bad = []
    if [r[0] for r in rows] != want:
        got = [r[0] for r in rows]
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"ids differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    for eid, en in rows:
        if eid in entries:
            bad += [f"{eid}: {p}: {en!r}" for p in problems(entries[eid], en, terms_list)]
    return bad, dict(rows)


def merge(new, overwrite):
    if not overwrite:
        for _, _, entries in docs():
            for e in entries:
                if entry_key(e) in new and e.get("en") and e["en"] != new[entry_key(e)]:
                    sys.exit(f"{e['id']} would lose {e['en']!r}: pass --overwrite if that is meant")
    changed = 0
    for path, doc, entries in docs():
        touched = False
        for e in entries:
            if entry_key(e) in new and e.get("en") != new[entry_key(e)]:
                e["en"] = new[entry_key(e)]
                if "status" in e:
                    e["status"] = "done"
                touched = True
                changed += 1
        if touched:
            write_doc(path, doc)
    print(f"merged: {changed} entries changed")


def check_all(entries, terms_list, strict):
    bad = [f"{i}: {p}: {e['en']!r}" for i, e in entries.items() if e.get("en") for p in problems(e, e["en"], terms_list)]
    if strict:
        path = SCRIPT / "keep_jp.txt"
        rows = [line.split(None, 1) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        keep = {r[0] for r in rows if r and not r[0].startswith("#")}
        bad += [f"keep_jp.txt: {r[0]}: no reason" for r in rows if len(r) == 1 and not r[0].startswith("#")]
        bad += [f"{i}: no English (if meant, add `{i} <reason>` to script/keep_jp.txt)" for i, e in entries.items()
                if needs_english(e) and i not in keep and e["id"] not in keep]
    print(f"{len(entries)} entries, {len(bad)} problems")
    if bad:
        print("\n".join(bad[:200]))
    return 1 if bad else 0


def overflow(path, rows, entries):
    out = [f"{i}\t{limit_label(entries[i])}\t{'; '.join(w)}\t{entries[i]['jp']}\t{en}" for i, en in rows
           if i in entries and en and (w := width_problems(entries[i], en))]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} lines over their box to {path}")


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def stale(rows, since):
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = {k: v for p in existing() for k, v in read_out(p.stem)}
    now.update((k, e["en"]) for k, e in index().items() if e.get("en"))
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out, lang2=None):
    want, new = set(), {}
    for b in names:
        want |= {r[0] for r in read_tsv(TL / f"{b}.tsv")}
        new.update(read_out(b))
    text, entries_by_key = [], {}
    for path, _, entries in docs():
        keys = [entry_key(e) for e in entries]
        entries_by_key.update((k, e.get("en", "")) for k, e in zip(keys, entries))
        show = sorted({j for n, k in enumerate(keys) if k in want for j in range(max(0, n - 2), min(len(keys), n + 3))})
        if show:
            text.append(f"## {path.relative_to(SCRIPT).as_posix()}")
        for j, n in enumerate(show):
            if j and n != show[j - 1] + 1:
                text.append("   ...")
            e, k = entries[n], keys[n]
            sp = _speaker_label(e)
            sp_tag = f" [{sp}]" if sp else ""
            text.append(f"{'>>' if k in want else '  '} {k}{sp_tag} | {e['jp']}")
            text.append(f"   {new.get(k, e.get('en', ''))}")
            if lang2:
                text.append(f"   [{lang2}] {e.get(lang2, '')}")
    text.append(f"## END - {len(want)} entries")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    shown = {k: new.get(k, entries_by_key.get(k, "")) for k in want}
    (out.parent / f"{out.name}.hashes").write_text("".join(f"{k}\t{digest(v)}\n" for k, v in sorted(shown.items())),
                                                   encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(synopsis, out):
    out.mkdir(parents=True, exist_ok=True)
    placed, written = set(), set()
    for n, (name, entries) in enumerate(story(synopsis), 1):
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "chapter"
        path = out / f"{n:02d}_{slug}.txt"
        rows = [f">> {entry_key(e)} | {_speaker_label(e)} | {e['jp']}\n   {e.get('en', '')}\n" for e in entries if e.get("jp")]
        path.write_text("".join(rows) + f"## END - {len(rows)} entries\n", encoding="utf-8", newline="\n")
        placed |= {entry_key(e) for e in entries}
        written.add(path.name)
    lost = [k for k, e in index().items() if e.get("jp") and k not in placed]
    stray = sorted(p.name for p in out.glob("*.txt") if p.name not in written)
    print(f"{len(written)} chapters in {out}")
    if stray:
        print(f"warning: old chapter files not written this run: {stray[:8]}")
    if lost:
        print(f"{len(lost)} entries in no chapter (add `scripts:` globs to {synopsis}): {lost[:8]}")
    return 1 if lost or not written else 0


def fit(text, box=None, key=None):
    entry = index().get(key) if key else next((e for e in index().values() if e.get("box") == box), None) if box else {"box": "dialogue"}
    if entry is None:
        sys.exit(f"no entry {key!r}" if key else f"no entry has box {box!r}")
    for line in lines(text):
        print(f"{width(line, entry):4}px  {line}")
    bad = problems(entry, text, glossary()) if key else width_problems(entry, text) + stub(text)
    print(f"limit {limit_label(entry)}: " + ("; ".join(bad) or "OK"))
    return 1 if bad else 0


def terms():
    known = {j for jps, _, _ in glossary() for j in jps}
    seen, tiers = {}, {}
    for p in existing():
        jp = "\n".join(r[-1] for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|「([^」。、！？…\n]{1,12})」", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
        for stem, tier in re.findall(r"([ァ-ヺー]{2,}|[一-鿿]{2,})([弱中強小大])", jp):
            tiers.setdefault(stem, {}).setdefault(tier, set()).add(p.stem)
    for stem, by in tiers.items():
        for family in ("弱中強", "小中大"):
            got = [t for t in family if t in by]
            if len(got) > 1 and not any(stem in j for j in known):
                seen[f"{stem}{'/'.join(got)}"] = set().union(*(by[t] for t in got))
    rows = sorted(((len(b), t, sorted(b)) for t, b in seen.items() if len(b) > 1), key=lambda r: (-r[0], r[1]))
    for n, t, b in rows:
        print(f"{t}\t{n} batches\t{' '.join(b[:6])}")
    print(f"{len(rows)} terms in 2+ batches missing from {GLOSSARY.name}")
    return 0


def opt(args, flag, default=None):
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        return split(int(args[args.index("--size") + 1]) if "--size" in args else 3500)
    if cmd == "terms":
        return terms()
    if cmd == "fit":
        box, key = opt(args, "--box"), opt(args, "--id")
        return fit(" ".join(args), box, key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--synopsis", "docs/synopsis.md"), ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out, lang2 = opt(args, "--out"), opt(args, "--lang2")
        if not out or not args:
            sys.exit(__doc__)
        return pairs(args, ROOT / out, lang2)
    if cmd == "fix":
        dry, do_wrap, since = "--dry" in args, "--wrap" in args, opt(args, "--since")
        names = [a for a in args if a not in ("--dry", "--wrap")]
        if len(names) != 1:
            sys.exit(__doc__)
        rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / names[0])]
        entries, terms_ = index(), glossary()
        if do_wrap:
            rows = [(i, wrap_mod.wrap_dialogue(en) if i in entries and entries[i].get("box") == "dialogue" else en)
                    for i, en in rows]
        since = since or reviewed(names[0])
        if since and since != "none":
            old, rows = stale(rows, since)
            if old:
                print(f"{len(old)} rows skipped, English changed since {since} was reviewed (review them again; "
                      "--since none writes them anyway):")
                print("\n".join(f"  {i}" for i, _ in old))
        bad = [f"{i}: {p}: {en!r}" for i, en in rows
               for p in (problems(entries[i], en, terms_) if i in entries else ["unknown id"])]
        print(f"{names[0]}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if not bad and not dry:
            merge(dict(rows), True)
        return 1 if bad else 0
    overwrite = "--overwrite" in args
    over = opt(args, "--overflow-out")
    names = [a for a in args if a != "--overwrite"]
    entries, terms_ = index(), glossary()
    if over:
        overflow(ROOT / over, [r for b in names for r in read_out(b)] if names else
                 [(i, e.get("en", "")) for i, e in entries.items()], entries)
    if cmd == "lint" or cmd == "check" and not names:
        return check_all(entries, terms_, cmd == "lint")
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed = 0
    for batch in names:
        bad, rows = check_batch(batch, entries, terms_)
        failed += bool(bad)
        print(f"{batch}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad[:50]:
            print("  " + line)
        if len(bad) > 50:
            print(f"  ... +{len(bad) - 50} more")
        if cmd == "merge" and not bad:
            merge(rows, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))

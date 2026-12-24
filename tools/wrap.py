"""wrap.py: pixel-accurate DP line wrapper for Kimo Kawa E! (NDS) dialogue boxes.

The game's NitroSystem G2D renderer does not auto-wrap text: every line break must be an explicit
\\n (0x0A). Dialogue boxes hold up to 3 lines of <=224 px (220 px comfortable target) in our
11x11 proportional ASCII font (fonts/vwf_11px.png).

Usage:
    python -X utf8 tools/wrap.py work/tl/b001.out.tsv [b002.out.tsv ...]
    python -X utf8 tools/wrap.py --text "Long dialogue sentence here..."

Rules:
  - Only wraps `dialogue` entries; `speaker` (1 line) and `choice` (exact choice_count+1 lines)
    are preserved verbatim.
  - Preserves explicit \\n breaks in a dialogue entry when every existing line already fits within
    `target_px` (220 px), total lines <= 3, and there is no stub last line.
  - Otherwise unfolds the paragraph and uses dynamic programming to pick the most balanced 1..3
    line split within `target_px` (falling back to `hard_px` = 224 px only if needed), penalizing
    uneven lines and short stub last lines (< 6 chars).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import font_en  # noqa: E402

# Exact advance widths of the 10 native LC12.NFTR symbols in tbl/en.tbl (verified from LC12.NFTR)
EXTRA_SYMBOL_WIDTHS: dict[str, int] = {
    "…": 12,
    "―": 12,
    "♪": 12,
    "★": 12,
    "☆": 12,
    "×": 12,
    "→": 12,
    "←": 12,
    "↑": 12,
    "↓": 12,
}

_WIDTHS_CACHE: dict[str, int] | None = None


def get_widths(sheet_path: Path = font_en.FONT_PNG) -> dict[str, int]:
    """Return char -> advance_px without opening the 256 MiB ROM."""
    global _WIDTHS_CACHE
    if _WIDTHS_CACHE is None or sheet_path != font_en.FONT_PNG:
        sheet = font_en.load_sheet(sheet_path)
        w = {chr(code): metrics[2] for code, (_cell, metrics) in sheet.items()}
        w.update(EXTRA_SYMBOL_WIDTHS)
        if sheet_path == font_en.FONT_PNG:
            _WIDTHS_CACHE = w
        return w
    return _WIDTHS_CACHE


def px_width(text: str, widths: dict[str, int] | None = None) -> int:
    w = widths if widths is not None else get_widths()
    return sum(w.get(ch, 12) for ch in text)


def _is_stub(lines: list[str], stub_len: int = 6) -> bool:
    shown = [ln.strip() for ln in lines if ln.strip()]
    if len(shown) < 2 or len(shown[-1]) >= stub_len:
        return False
    last, prev = shown[-1], shown[-2]
    if not re.search(r"\w", last) or prev[-1] in ".!?…‼:" or not last[0].islower():
        return False
    return True


def _dp_wrap_words(words: list[str], max_px: int, max_lines: int, widths: dict[str, int]) -> list[str] | None:
    """Partition `words` into <= max_lines balanced lines, each <= max_px wide. Returns None if impossible."""
    n = len(words)
    if n == 0:
        return [""]
    space_w = widths[" "]
    word_w = [px_width(w, widths) for w in words]
    if any(w > max_px for w in word_w):
        return None

    # Precompute line pixel width for words[i:j]
    line_w = [[0] * (n + 1) for _ in range(n)]
    for i in range(n):
        acc = 0
        for j in range(i + 1, n + 1):
            acc = word_w[i] if j == i + 1 else acc + space_w + word_w[j - 1]
            line_w[i][j] = acc

    # Single line fits directly
    if line_w[0][n] <= max_px:
        return [" ".join(words)]

    # DP over (line_count, word_index) -> (best_cost, prev_index)
    INF = 10**18
    # Prefer the fewest lines that avoid a stub and keep balanced raggedness
    for k in range(2, max_lines + 1):
        # dp[lines_used][end_idx] = (cost, prev_idx)
        dp: list[list[tuple[int, int]]] = [[(INF, -1)] * (n + 1) for _ in range(k + 1)]
        dp[0][0] = (0, -1)
        avg = line_w[0][n] / k
        for ln in range(1, k + 1):
            for j in range(ln, n + 1):
                best = (INF, -1)
                for i in range(ln - 1, j):
                    prev_cost = dp[ln - 1][i][0]
                    if prev_cost >= INF:
                        continue
                    w_px = line_w[i][j]
                    if w_px > max_px:
                        continue
                    # Raggedness cost relative to ideal average line width
                    diff = w_px - avg
                    cost = prev_cost + int(diff * diff)
                    # Penalize stub last line heavily
                    if ln == k and j == n:
                        last_str = " ".join(words[i:j])
                        prev_str = " ".join(words[dp[ln - 1][i][1]:i]) if dp[ln - 1][i][1] >= 0 else ""
                        if len(last_str) < 6 and last_str and last_str[0].islower() and (not prev_str or prev_str[-1] not in ".!?…‼:"):
                            cost += 10**9
                    # Mild penalty for ending a non-final line with a tiny article/conjunction
                    elif words[j - 1].lower() in ("a", "an", "the", "to", "of", "in", "at", "my", "i"):
                        cost += 250
                    if cost < best[0]:
                        best = (cost, i)
                dp[ln][j] = best
        if dp[k][n][0] < INF:
            # Reconstruct
            parts: list[str] = []
            cur = n
            for ln in range(k, 0, -1):
                prev = dp[ln][cur][1]
                parts.append(" ".join(words[prev:cur]))
                cur = prev
            parts.reverse()
            return parts
    return None


def wrap_dialogue(
    text: str,
    *,
    target_px: int = 220,
    hard_px: int = 224,
    max_lines: int = 3,
    keep_valid_breaks: bool = True,
    widths: dict[str, int] | None = None,
) -> str:
    """Wrap a dialogue entry into <=3 lines of <=target_px (or <=hard_px) using \\n separators."""
    w = widths if widths is not None else get_widths()
    raw = text.strip()
    if not raw:
        return raw

    if keep_valid_breaks and "\\n" in raw:
        existing = [ln.strip() for ln in raw.split("\\n")]
        if (
            1 <= len(existing) <= max_lines
            and all(ln and px_width(ln, w) <= target_px for ln in existing)
            and not _is_stub(existing)
        ):
            return "\\n".join(existing)

    unfolded = re.sub(r"\s+", " ", raw.replace("\\n", " ")).strip()
    words = unfolded.split(" ")
    for limit in (target_px, hard_px):
        res = _dp_wrap_words(words, limit, max_lines, w)
        if res is not None:
            return "\\n".join(res)
    # Still overflows even at hard_px / max_lines: greedily pack so batches.py check flags it clearly
    lines_out: list[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if cur and px_width(cand, w) > hard_px:
            lines_out.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines_out.append(cur)
    return "\\n".join(lines_out)


def _load_box_map() -> dict[str, str]:
    boxes: dict[str, str] = {}
    spk = ROOT / "script" / "speakers.json"
    if spk.exists():
        for e in json.loads(spk.read_text(encoding="utf-8"))["entries"]:
            boxes[e["id"]] = e["box"]
    adv = ROOT / "script" / "adv"
    if adv.is_dir():
        for p in sorted(adv.glob("*.json")):
            for e in json.loads(p.read_text(encoding="utf-8"))["entries"]:
                boxes[e["id"]] = e["box"]
    return boxes


def wrap_tsv(path: Path, *, force_rewrap: bool = False) -> tuple[int, int]:
    """Wrap dialogue lines in an id<TAB>English TSV file in-place. Returns (total, changed)."""
    boxes = _load_box_map()
    widths = get_widths()
    lines_in = path.read_text(encoding="utf-8").splitlines()
    out_lines: list[str] = []
    changed = 0
    total = 0
    for raw in lines_in:
        if not raw.strip():
            continue
        parts = raw.split("\t")
        eid = parts[0]
        en = "\t".join(parts[1:]) if len(parts) > 1 else ""
        total += 1
        if boxes.get(eid) == "dialogue":
            wrapped = wrap_dialogue(en, keep_valid_breaks=not force_rewrap, widths=widths)
            if wrapped != en:
                changed += 1
            en = wrapped
        out_lines.append(f"{eid}\t{en}")
    path.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
    return total, changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=Path, help="TSV files (id<TAB>English) to wrap in place.")
    ap.add_argument("--text", help="Wrap a single dialogue string and print lines with pixel widths.")
    ap.add_argument("--rewrap", action="store_true", help="Ignore existing \\n breaks and re-wrap dialogue.")
    args = ap.parse_args(argv)

    widths = get_widths()
    if args.text is not None:
        res = wrap_dialogue(args.text, keep_valid_breaks=not args.rewrap, widths=widths)
        for ln in res.split("\\n"):
            print(f"{px_width(ln, widths):3d}px  {ln}")
        return 0

    if not args.files:
        ap.error("pass one or more TSV files or --text")

    for p in args.files:
        total, changed = wrap_tsv(p, force_rewrap=args.rewrap)
        print(f"{p}: {total} rows, {changed} wrapped")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

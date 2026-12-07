#!/usr/bin/env python3
"""dec2glag: convert decimal numbers to Glagolitic numerals and back.

Glagolitic numerals are alphabetic. Letters are taken in alphabetical order:
1-9, 10-90, 100-900 and, for the thousands, Ⱍ Ⱎ Ⱏ Ⱑ Ⱓ (1000-5000).
Numbers from 1 to 5999 can be written. Between 11 and 19 the ones come
before the ten (16 is Ⰵ Ⰺ, "six and ten").

Command line:
    dec2glag.py 2026                 ->  ⰎⰋⰅ  (written with Glagolitic letters)
    dec2glag.py ⰎⰋⰅ                  ->  2026
    dec2glag.py -t -d 1280           ->  ·ⰝⰔ҃Ⱁ·

As a module:
    from dec2glag import to_glagolitic, from_glagolitic
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from typing import Iterable, Iterator

__all__ = ["MAX_VALUE", "to_glagolitic", "from_glagolitic", "convert"]

MAX_VALUE = 5999
TITLO = "\u0483"  # COMBINING CYRILLIC TITLO, the mark used over Glagolitic numerals
DOT = "\u00b7"    # MIDDLE DOT


def _letters(start: int, count: int) -> str:
    """`count` consecutive capital Glagolitic letters from U+2C00 + start."""
    return "".join(chr(0x2C00 + start + i) for i in range(count))


ONES = _letters(0x00, 9)                        # Ⰰ..Ⰸ        1..9
TENS = _letters(0x0A, 9)                        # Ⰺ..Ⱂ       10..90
HUNDREDS = _letters(0x13, 7) + _letters(0x1B, 2)  # Ⱃ..Ⱉ Ⱋ Ⱌ  100..900 (PE, U+2C1A, has no value)
THOUSANDS = _letters(0x1D, 3) + "\u2C21\u2C23"    # Ⱍ Ⱎ Ⱏ Ⱑ Ⱓ  1000..5000

_TABLES = ((ONES, 1), (TENS, 10), (HUNDREDS, 100), (THOUSANDS, 1000))
_VALUES = {
    letter: (i + 1) * scale
    for table, scale in _TABLES
    for i, letter in enumerate(table)
}

IZHE = "\u2C09"  # Ⰹ is accepted as an alternative to Ⰺ for 10
_IGNORED = re.compile(r"[\s.\u0483\u00b7\u2022\u22c5\u2219]")


def _normalize(text: str) -> str:
    """Upper-case, drop spaces, dots and titlo, read Ⰹ as Ⰺ."""
    return _IGNORED.sub("", text).upper().replace(IZHE, TENS[0])


def _signs(n: int) -> list[str]:
    k, h, t, o = n // 1000, n % 1000 // 100, n % 100 // 10, n % 10
    signs = []
    if k:
        signs.append(THOUSANDS[k - 1])
    if h:
        signs.append(HUNDREDS[h - 1])
    if t == 1 and o:                 # 11..19: ones before the ten
        signs += [ONES[o - 1], TENS[0]]
    else:
        if t:
            signs.append(TENS[t - 1])
        if o:
            signs.append(ONES[o - 1])
    return signs


def to_glagolitic(n: int, titlo: bool = False, dots: bool = False) -> str:
    """Write `n` (1..5999) with Glagolitic letters.

    titlo: put a single titlo before the last letter (over the letter before it),
           or after the letter if the numeral is one letter long.
    dots:  put a dot on each side of the numeral. Can be combined with titlo.
    """
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an int")
    if n < 1:
        raise ValueError("there is no zero in the Glagolitic system; use 1 or more")
    if n > MAX_VALUE:
        raise ValueError(
            f"{n} is too large: Glagolitic numerals are limited to {MAX_VALUE}"
        )
    signs = _signs(n)
    if titlo:
        if len(signs) == 1:
            signs[0] += TITLO
        else:
            signs[-1] = TITLO + signs[-1]
    text = "".join(signs)
    return f"{DOT}{text}{DOT}" if dots else text


def from_glagolitic(text: str) -> int:
    """Read a Glagolitic numeral.

    Case does not matter; spaces, dots and titlo are ignored; Ⰹ means 10.
    Letters are simply added, so non-canonical spellings are accepted
    (ⰀⰀⰀ is 3). Use to_glagolitic(from_glagolitic(x)) to get the canonical form.
    """
    s = _normalize(text)
    if not s:
        raise ValueError("empty input")
    total = 0
    for ch in s:
        if ch not in _VALUES:
            raise ValueError(f"\u201c{_original_char(text, ch)}\u201d is not a Glagolitic numeral")
        total += _VALUES[ch]
    if total > MAX_VALUE:
        raise ValueError(
            f"{total} is too large: Glagolitic numerals are limited to {MAX_VALUE}"
        )
    return total


def _original_char(text: str, normalized: str) -> str:
    """The character as the user typed it (before upper-casing)."""
    return next((c for c in text if _normalize(c) == normalized), normalized)


def convert(text: str, titlo: bool = False, dots: bool = False) -> tuple[str, str]:
    """Convert one input; the direction is detected like on the website.

    Returns (result, direction) where direction is "to-glagolitic" or "to-number".
    Input with at least one digit is a decimal number (separators ',', '_', '.'
    and spaces are allowed); anything else is read as a Glagolitic numeral.
    """
    s = _normalize(text)
    if re.search(r"[0-9]", s):
        digits = s.replace(",", "").replace("_", "")
        if not re.fullmatch(r"[0-9]+", digits):
            bad = re.sub(r"[0-9,_]", "", s)[0]
            raise ValueError(f"\u201c{_original_char(text, bad)}\u201d is not a digit")
        return to_glagolitic(int(digits), titlo=titlo, dots=dots), "to-glagolitic"
    return str(from_glagolitic(text)), "to-number"


def _table() -> str:
    lines = [f"{'value':>5}  {'letter':<6}  {'code':<7}  name"]
    for letters, scale in _TABLES:
        for i, letter in enumerate(letters):
            name = unicodedata.name(letter).replace("GLAGOLITIC CAPITAL LETTER ", "")
            lines.append(
                f"{(i + 1) * scale:>5}  {letter:<6}  U+{ord(letter):04X}  {name.title()}"
            )
    lines.append("")
    lines.append(f"{IZHE} (Izhe) is read as an alternative to {TENS[0]} for 10.")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dec2glag",
        description=(
            f"Convert decimal numbers (1-{MAX_VALUE}) to Glagolitic numerals and back. "
            "The direction is detected automatically."
        ),
        epilog=(
            "examples:\n"
            "  dec2glag 2026               write 2026 with Glagolitic letters\n"
            "  dec2glag ⰎⰋⰅ                read a Glagolitic numeral\n"
            "  dec2glag -t 1280            with a titlo\n"
            "  dec2glag -d 1280            with dots on both sides\n"
            "  dec2glag -v 16 1999         show 'input = result' for each item\n"
            "  seq 1 12 | dec2glag         one input per line from standard input\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("numbers", nargs="*", metavar="NUMBER",
                   help="decimal numbers or Glagolitic numerals; with none given, "
                        "read one per line from standard input")
    p.add_argument("-t", "--titlo", action="store_true",
                   help="add a single titlo (only when writing Glagolitic)")
    p.add_argument("-d", "--dots", action="store_true",
                   help="put a dot on each side of the numeral (only when writing Glagolitic)")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="print 'input = result' instead of the result alone")
    p.add_argument("--table", action="store_true",
                   help="print the table of letters and values, then exit")
    return p


def _inputs(args: argparse.Namespace, parser: argparse.ArgumentParser) -> Iterator[str]:
    if args.numbers:
        yield from args.numbers
        return
    if sys.stdin.isatty():
        parser.print_usage(sys.stderr)
        parser.exit(2, "dec2glag: error: give at least one number or pipe some in\n")
    for line in sys.stdin:
        line = line.strip()
        if line:
            yield line


def _use_utf8(streams: Iterable) -> None:
    for stream in streams:
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _use_utf8((sys.stdin, sys.stdout, sys.stderr))
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.table:
        print(_table())
        return 0

    failed = False
    for item in _inputs(args, parser):
        try:
            result, _ = convert(item, titlo=args.titlo, dots=args.dots)
        except ValueError as e:
            print(f"dec2glag: {item!r}: {e}", file=sys.stderr)
            failed = True
            continue
        print(f"{item} = {result}" if args.verbose else result)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:   # e.g. `dec2glag ... | head`
        sys.exit(0)

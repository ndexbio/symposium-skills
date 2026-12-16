"""The reducers the rehearsal's checks share: a text's canonical form, a cell as a number, a
column found by its words, and a table keyed by one column. extract_record.py and compare.py
import them. Standard library only.
"""

import re
import unicodedata

DASHES = re.compile("[\u2010-\u2015\u2212]")


def canon(text):
    """A text's logical form, for comparing two texts by meaning, not by their bytes: Unicode
    normalised (NFKC), lowercase, every dash a hyphen, `&` as `and`, every run of whitespace one
    space."""
    t = DASHES.sub("-", unicodedata.normalize("NFKC", str(text)).lower()).replace("&", " and ")
    return " ".join(t.split())


def num(x):
    """A cell as a number where it is one, thousands separators and spaces aside; else as given."""
    try:
        v = float(str(x).replace(",", "").strip()) if isinstance(x, str) else float(x)
        return int(v) if v == int(v) and abs(v) < 1e15 else v
    except (TypeError, ValueError):
        return x


def col(row, *names):
    """First column present whose lowercased name contains every word of one of `names`."""
    low = {k.lower(): k for k in row}
    for n in names:
        words = n.lower().split()
        for lk, k in low.items():
            if all(w in lk for w in words):
                return k
    return None


def keyed(table, key_col, value_cols=None):
    if table is None:
        return None
    out = {}
    for r in table:
        k = r.get(key_col)
        if k is None:
            k = next(iter(r.values()))
        vals = {c: num(v) for c, v in r.items() if c != key_col and (value_cols is None or c in value_cols)}
        out[str(k)] = vals if len(vals) != 1 else next(iter(vals.values()))
    return out

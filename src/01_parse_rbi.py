"""Parse RBI's monthly bank-wise card files into one bank-month panel (credit cards).

RBI changed layout twice and units three times, so columns are found through RBI's own
column-number row (1,2,3...) and units are read from each file's header.
All values are converted to Rs crore. Every month is reconciled to RBI's Total row.
"""
import glob, os, re, sys
import warnings
import pandas as pd
warnings.filterwarnings('ignore', module='openpyxl')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ["cards", "atm_vol", "atm_val", "pos_vol", "pos_val", "onl_vol", "onl_val", "oth_vol", "oth_val"]
LAYOUT = {  # number of numbered columns -> RBI column number of each field
    14: dict(cards=5, atm_vol=6, pos_vol=7, atm_val=8, pos_val=9),
    16: dict(cards=7, atm_vol=8, pos_vol=9, atm_val=10, pos_val=11),
    26: dict(cards=7, pos_vol=9, pos_val=10, onl_vol=11, onl_val=12, oth_vol=13, oth_val=14, atm_vol=15, atm_val=16),
}
TO_CRORE = {"million": 0.1, "lakh": 0.01, "thousand": 1e-4}

def num(x):
    if isinstance(x, str):
        x = x.replace(",", "").strip()
    v = pd.to_numeric(x, errors="coerce")
    return 0.0 if pd.isna(v) else float(v)

def parse(path):
    ym = os.path.basename(path)[:7]
    raw = pd.read_excel(path, header=None, sheet_name=0)
    # numbering row
    for r in range(0, 14):
        cells = {}
        for c in range(raw.shape[1]):
            v = pd.to_numeric(raw.iat[r, c], errors="coerce")
            if pd.notna(v) and v == int(v): cells[int(v)] = c
        if all(k in cells for k in range(1, 13)): break
    else:
        raise ValueError(f"{ym}: numbering row not found")
    n = max(k for k in cells if k < 40)
    layout = LAYOUT[n]
    head = " ".join(str(x) for x in raw.iloc[:r].values.ravel()).lower()
    unit = "thousand" if "'000" in head or "’000" in head or "thousand" in head else "lakh" if "lakh" in head else "million" if "million" in head else None
    if unit is None: raise ValueError(f"{ym}: unit not found")
    first = cells[1]
    # headers of the mapped columns must describe the expected thing
    col_head = lambda k: " ".join(str(x) for x in raw.iloc[:r, cells[k]] if pd.notna(x)).lower()
    h = col_head(layout["cards"])
    assert ("outstanding cards" in h) or ("credit cards" in h and "debit" not in h), (ym, h)
    # merged headings: walk left to the nearest filled cell and check meaning
    def near(k, row):
        c = cells[k]
        while c > 0 and pd.isna(raw.iat[row, c]): c -= 1
        return str(raw.iat[row, c]).lower()
    if n == 26:
        assert "pos" in near(9, r - 2) and "online" in near(11, r - 2) and "atm" in near(15, r - 2), ym
        assert "volume" in near(9, r - 1) and "value" in near(10, r - 1), ym
        assert "debit cards" in col_head(8), ym
    else:
        assert "atm" in near(layout["atm_vol"], r - 1) and "pos" in near(layout["pos_vol"], r - 1), ym
    rows, total = [], None
    for i in range(r + 1, len(raw)):
        texts = [str(x).strip() for x in raw.iloc[i, :first] if pd.notna(x) and re.search("[A-Za-z]", str(x))]
        if not texts: continue
        name = re.sub(r"\s+", " ", texts[-1]).upper()
        nums = pd.to_numeric(raw.iloc[i, first:].astype(str).str.replace(",", ""), errors="coerce")
        if nums.notna().sum() < 5: continue
        rec = {f: num(raw.iat[i, cells[k]]) for f, k in layout.items()}
        if re.match(r"(GRAND )?TOTAL", name): total = rec; break
        rows.append(dict(month=ym, bank_raw=name, **rec))
    k = TO_CRORE[unit]
    df = pd.DataFrame(rows).reindex(columns=["month", "bank_raw"] + FIELDS)
    vals = [f for f in FIELDS if f.endswith("_val")]
    df[vals] = df[vals] * k
    if total: total = {f: v * (k if f in vals else 1) for f, v in total.items()}
    return df, dict(month=ym, layout=n, unit=unit, banks=len(df), total=total)

def main():
    dfs, log = [], []
    for p in sorted(glob.glob(f"{ROOT}/data/raw/*.xls*")):
        df, m = parse(p)
        t = m.pop("total")
        m["has_total"] = t is not None
        for f in ["cards", "pos_val", "onl_val"]:
            if t and f in t:
                m[f"{f}_total_rbi"] = t[f]
                m[f"{f}_diff_pct"] = 100 * (df[f].sum() / t[f] - 1) if t[f] else 0
        dfs.append(df); log.append(m)
    d = pd.concat(dfs, ignore_index=True)
    d.to_csv(f"{ROOT}/data/processed/panel_raw_names.csv", index=False)
    pd.DataFrame(log).to_csv(f"{ROOT}/data/processed/reconciliation.csv", index=False)
    return d, pd.DataFrame(log)

if __name__ == "__main__":
    d, log = main()
    print(log.groupby(["layout", "unit"]).month.agg(["min", "max", "count"]))
    print("no total:", list(log[~log.has_total].month))
    bad = log[(log.filter(like="diff_pct").abs() > 0.05).any(axis=1)]
    print("mismatch >0.05%:\n", bad.to_string())
    print(d.month.nunique(), "months", len(d), "rows")

"""Load the panel into PostgreSQL, build views, export the result tables used by the dashboards.
Usage: python src/05_load_postgres.py "dbname=cards"   (uses the psql client)"""
import io, os, subprocess, sys, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DSN = sys.argv[1] if len(sys.argv) > 1 else "dbname=cards"
def psql(sql, **k):
    r = subprocess.run(["psql", DSN, "-v", "ON_ERROR_STOP=1", "-q", "--csv"], input=sql, text=True, capture_output=True)
    if r.returncode: sys.exit(r.stderr)
    return r.stdout
rd = lambda f: open(f"{ROOT}/sql/{f}").read()
def load(t, df): psql(f"SET search_path=rbi;\nCOPY {t} ({','.join(df.columns)}) FROM STDIN WITH (FORMAT csv);\n" + df.to_csv(index=False, header=False) + "\\.\n")
p = pd.read_csv(f"{ROOT}/data/processed/panel.csv")
psql(rd("01_schema.sql"))
m = pd.DataFrame({"month_key": sorted(p.month.unique())}); m["month_date"] = m.month_key + "-01"
y, q = m.month_key.str[:4].astype(int), m.month_key.str[5:].astype(int); s = y - (q < 4); m["fiscal_year"] = "FY" + s.astype(str) + "-" + (s + 1).astype(str).str[2:]
load("dim_month", m)
G = {"HDFC Bank":"Large private","ICICI Bank":"Large private","Axis + Citi":"Large private","SBI Card":"Public sector","Kotak Mahindra":"Mid-size private","IndusInd Bank":"Mid-size private","RBL Bank":"Mid-size private","Yes Bank":"Mid-size private","IDFC First":"Mid-size private","Federal Bank":"Mid-size private","South Indian Bank":"Mid-size private","American Express":"Foreign","HSBC":"Foreign","Standard Chartered":"Foreign","DBS India":"Foreign","SBM India":"Foreign","AU Small Finance":"Small finance","Slice SFB":"Small finance"}
b = pd.DataFrame({"bank": sorted(p.bank.unique())}); b["bank_group"] = b.bank.map(G).fillna("Public sector"); b.loc[b.bank.isin(["Others", "IDBI Bank", "J&K Bank"]), "bank_group"] = "Other"
load("dim_bank", b); load("dim_ban", pd.read_csv(f"{ROOT}/data/bans.csv"))
f = p.rename(columns={"month": "month_key"})[["month_key","bank","cards","spend_cr","txns","pos_cr","online_cr","cash_cr"]].copy()
f[["cards","txns"]] = f[["cards","txns"]].round().astype("int64"); load("fact_cards", f)
psql(rd("02_views.sql"))
for v in ["v_kpi", "v_market", "v_winners", "v_phases"]:
    open(f"{ROOT}/outputs/sql_{v[2:]}.csv", "w").write(psql(f"SELECT * FROM rbi.{v} ORDER BY 1, 2;"))
print(psql("SELECT * FROM rbi.v_phases ORDER BY 1,2")); print(psql("SELECT banned_bank,bank,round(share_change_pp,2) pp,round(fair_share_pp,2) fair,cards_added FROM rbi.v_winners WHERE abs(share_change_pp)>0.2 ORDER BY 1,3 DESC"))

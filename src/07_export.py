"""Build the tables for the web dashboard (dash/) and for Power BI (powerbi/data)."""
import os, json, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); r = lambda n: pd.read_csv(f"{ROOT}/outputs/{n}.csv")
os.makedirs(f"{ROOT}/powerbi/data", exist_ok=True); os.makedirs(f"{ROOT}/dash", exist_ok=True)
SRC = "RBI bank-wise ATM/POS/Card Statistics, monthly files Jan 2017 - Oct 2026"
def out(n, df, code=None):
    rows = json.loads(df.to_json(orient="records", double_precision=6)); meta = [dict(label="Input", value=SRC)]
    if code: meta.insert(0, dict(label=code, value=open(f"{ROOT}/src/{code}").read(), type="code", lang="python"))
    json.dump(dict(rows=rows, meta=meta), open(f"{ROOT}/dash/{n}.json", "w"))
e = r("estimates"); h = e[e.headline].copy(); h["key"] = h.event + "|" + h.outcome
x = r("robustness"); g = x.groupby(["event", "outcome"]).effect_pct.agg(["min", "max", "count"]).reset_index()
b = r("backtests").groupby(["event", "outcome"]).effect_pct.agg(["mean", "min", "max", "count"]).reset_index().rename(columns=dict(mean="fake_avg", min="fake_min", max="fake_max", count="fake_n"))
n = e[e.method.str.startswith("Naive")][["event", "outcome", "effect_pct"]].rename(columns=dict(effect_pct="naive_pct"))
h = h.merge(g.rename(columns=dict(min="rob_min", max="rob_max", count="rob_n")), on=["event", "outcome"]).merge(b, on=["event", "outcome"], how="left").merge(n, on=["event", "outcome"])
h["loss_display"] = np.where(h.outcome == "cards", h.loss_level / 1e5, h.loss_level); h["loss_lo_display"] = np.where(h.outcome == "cards", h.loss_lo / 1e5, h.loss_lo); h["loss_hi_display"] = np.where(h.outcome == "cards", h.loss_hi / 1e5, h.loss_hi)
out("impact", h.drop(columns=["headline"]), "03_model.py")
p = r("paths"); s = np.where(p.outcome == "cards", 1e5, 1); p["actual"] /= s; p["counterfactual"] /= s; out("paths", p, "03_model.py")
rec = r("recovery"); out("recovery", rec, "06_recovery.py")
pl = r("placebos").merge(h[["event", "outcome", "method"]]); pl["kind"] = "Never banned"
t = h[["event", "outcome", "effect_pct"]].assign(placebo_bank=h.event, kind="Banned"); out("placebo", pd.concat([pl, t])[["event", "outcome", "placebo_bank", "effect_pct", "kind"]], "03_model.py")
x["effect_pct"] = x.effect_pct; out("robust", x)
w = pd.read_csv(f"{ROOT}/outputs/sql_winners.csv").dropna(subset=["share_before"]); w["cards_added_lakh"] = w.cards_added / 1e5; w["excess_pp"] = w.share_change_pp - w.fair_share_pp; out("winners", w)
k = pd.read_csv(f"{ROOT}/outputs/sql_kpi.csv"); keep = ["HDFC Bank","SBI Card","ICICI Bank","Axis + Citi","Kotak Mahindra","American Express","RBL Bank","IDFC First","IndusInd Bank","Yes Bank","Bank of Baroda","Federal Bank"]
kk = k[k.bank.isin(keep)].copy(); kk["cards_lakh"] = kk.cards / 1e5; kk["key"] = kk.month_key + "|" + kk.bank
out("kpi", kk[["key","month_key","bank","cards_lakh","spend_cr","card_share_pct","spend_share_pct","spend_per_card","avg_ticket","txns_per_card","online_pct","net_adds","spend_rank"]])
m = pd.read_csv(f"{ROOT}/outputs/sql_market.csv"); m["cards_crore"] = m.cards / 1e7; out("market", m)
# Power BI star schema
f = pd.read_csv(f"{ROOT}/data/processed/panel.csv").rename(columns={"month": "month_key"}); f["month_date"] = f.month_key + "-01"
f[["month_date","bank","cards","spend_cr","txns","pos_cr","online_cr","cash_cr"]].to_csv(f"{ROOT}/powerbi/data/fact_cards.csv", index=False)
d = pd.DataFrame({"month_date": pd.to_datetime(sorted(f.month_date.unique()))}); d["year"] = d.month_date.dt.year; d["month_name"] = d.month_date.dt.strftime("%b %Y"); d["month_sort"] = d.year * 100 + d.month_date.dt.month; fy = d.year - (d.month_date.dt.month < 4); d["fiscal_year"] = "FY" + (fy + 1).astype(str).str[2:]; d.to_csv(f"{ROOT}/powerbi/data/dim_month.csv", index=False)
pd.DataFrame({"bank": sorted(f.bank.unique())}).to_csv(f"{ROOT}/powerbi/data/dim_bank.csv", index=False); pd.read_csv(f"{ROOT}/data/bans.csv").to_csv(f"{ROOT}/powerbi/data/dim_ban.csv", index=False)
p.rename(columns=dict(event="bank")).assign(month_date=p.month + "-01").drop(columns="month").to_csv(f"{ROOT}/powerbi/data/fact_no_ban_path.csv", index=False)
h.rename(columns=dict(event="bank")).to_csv(f"{ROOT}/powerbi/data/fact_impact.csv", index=False); w.to_csv(f"{ROOT}/powerbi/data/fact_winners.csv", index=False)

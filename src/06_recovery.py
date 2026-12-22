"""How far each bank is from its no-ban path after the ban ends, with placebo error at the same horizon."""
import importlib.util, os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location("m", f"{ROOT}/src/03_model.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
est = pd.read_csv(f"{ROOT}/outputs/estimates.csv"); est = est[est.headline]; paths = pd.read_csv(f"{ROOT}/outputs/paths.csv"); rows = []
for bank in ["HDFC Bank", "Kotak Mahindra"]:
    ev = m.EVENTS[bank]
    for out in ["cards", "spend"]:
        meth = est[(est.event == bank) & (est.outcome == out)].method.iloc[0]; assert meth == "SDID"
        pool, _ = m.donor_pool(bank, ev, out); L = np.log(m.W[out].loc[ev["pre"]:ev["end"], pool]); n = int((L.index < ev["first"]).sum()); h = int((L.index <= ev["last_full"]).sum())
        G = {}
        for b in pool:
            d = [x for x in pool if x != b]; g, w = m.gap(L[d].values[:h], L[b].values[:h], n, "SDID")
            r = L[b] - L[d] @ w; G[b] = r - (r.iloc[0] - g[0])
        sd = np.sqrt((pd.DataFrame(G) ** 2).mean(axis=1)); p = paths[(paths.event == bank) & (paths.outcome == out)].set_index("month")
        for t in L.index[n:]:
            lg = np.log1p(p.gap_pct[t] / 100)
            rows.append(dict(event=bank, outcome=out, month=t, gap_pct=p.gap_pct[t], lo90=100*(np.exp(lg-1.645*sd[t])-1), hi90=100*(np.exp(lg+1.645*sd[t])-1),
                             gap_3m=100*(np.exp(np.log1p(p.gap_pct/100).rolling(3).mean()[t])-1), placebo_rank=int((pd.DataFrame(G).loc[t] <= lg).sum())+1, of=len(pool)+1))
r = pd.DataFrame(rows); r.to_csv(f"{ROOT}/outputs/recovery.csv", index=False)
if __name__ == "__main__":
    print(r[(r.event=="HDFC Bank")&(r.month>="2021-07")].round(1).to_string(index=False)); print(r[(r.event!="HDFC Bank")&r.month.isin(["2025-01","2025-06","2025-10","2026-04","2026-10"])].round(1).to_string(index=False))

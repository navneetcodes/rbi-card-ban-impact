"""(a) On/off timing test for HDFC  (b) correction for customers who switched to comparison banks."""
import importlib.util, os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location("m", f"{ROOT}/src/03_model.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
est = pd.read_csv(f"{ROOT}/outputs/estimates.csv"); W = m.W["cards"]; out = []
# (a) If the ban is the cause, growth relative to peers should drop when it starts AND return when it ends.
ev = m.EVENTS["HDFC Bank"]; pool, _ = m.donor_pool("HDFC Bank", ev, "cards")
g = np.log(W.loc["2018-01":"2022-07", ["HDFC Bank"] + pool]).diff() * 100
def onoff(b):
    rel = g[b] - g[[x for x in pool if x != b]].median(axis=1)
    on = rel.loc["2020-12":"2021-07"].mean(); bef = rel.loc["2020-04":"2020-11"].mean(); aft = rel.loc["2021-09":"2022-04"].mean()
    return dict(bank=b, before=bef, during=on, after=aft, dip=on - (bef + aft) / 2, v_shape=on < min(bef, aft))
t = pd.DataFrame([onoff(b) for b in ["HDFC Bank"] + pool]).sort_values("dip"); t["p_value"] = (t.dip.rank()).iloc[(t.bank.values == "HDFC Bank").argmax()] / len(t)
t.to_csv(f"{ROOT}/outputs/onoff_test.csv", index=False)
# (b) Lost cards may have been issued by comparison banks, which inflates the counterfactual.
rows = []
for bank in ["HDFC Bank", "Kotak Mahindra"]:
    e = m.EVENTS[bank]; r = est[(est.event == bank) & (est.outcome == "cards") & est.headline].iloc[0]
    a = W.loc[e["last_full"], bank]; tot = m.P[m.P.month == e["last_full"]].cards.sum() - a
    for th in [0, .5, 1]:
        L = r.loss_level
        for _ in range(200): L = a / np.exp(np.log1p(r.effect_pct / 100) - np.log(1 - th * L / tot)) - a
        rows.append(dict(event=bank, share_switched=th, lost_cards=L, effect_pct=100 * (a / (a + L) - 1)))
pd.DataFrame(rows).to_csv(f"{ROOT}/outputs/switching_correction.csv", index=False)
print(t.round(2).to_string(index=False)); print(pd.DataFrame(rows).round(2))
h = W["HDFC Bank"].diff(); print("HDFC falling months 2018-2022-07:", list(h.loc["2018-01":"2022-07"][h.loc["2018-01":"2022-07"] < 0].index))

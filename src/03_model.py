"""Causal estimates of RBI card-issuance bans.

Three estimators (DiD, demeaned synthetic control, synthetic DiD) on log outcomes.
Each is first run on banks that were NOT banned, where the true effect is zero.
The estimator with the smallest placebo error is used for the headline, and those same
placebo errors give the uncertainty interval.
"""
import os, json, warnings, itertools
import numpy as np, pandas as pd
from scipy.optimize import minimize
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = pd.read_csv(f"{ROOT}/data/processed/panel.csv")
MIN_CARDS, MAX_JUMP = 5e5, 0.15

EVENTS = {
 "HDFC Bank": dict(pre="2018-01", first="2020-12", last_full="2021-07", lifted="2021-08", end="2022-07",
     excl={"American Express":"Own RBI ban from May 2021"}, rivals=["ICICI Bank","SBI Card","Axis + Citi"]),
 "Kotak Mahindra": dict(pre="2022-11", first="2024-05", last_full="2025-01", lifted="2025-02", end="2026-10",
     excl={"Federal Bank":"RBI stopped its co-brand cards, Mar 2024","South Indian Bank":"RBI stopped its co-brand cards, Mar 2024"},
     rivals=["HDFC Bank","SBI Card","ICICI Bank","Axis + Citi"]),
 "American Express": dict(pre="2018-01", first="2021-05", last_full="2022-07", lifted="2022-08", end="2022-07",
     excl={"HDFC Bank":"Own RBI ban Dec 2020 - Aug 2021","RBL Bank":"Mastercard-only issuer; Mastercard ban from Jul 2021","Yes Bank":"Mastercard-only issuer; Mastercard ban from Jul 2021"},
     rivals=["ICICI Bank","SBI Card","Axis + Citi"]),
}
def wide(col):
    w = P.pivot(index="month", columns="bank", values=col).drop(columns="Others")
    return w.where(w > 0)
W = {"cards": wide("cards"), "spend": wide("spend_cr")}

def donor_pool(bank, ev, out, extra_excl=(), min_cards=MIN_CARDS):
    c = W["cards"]; t0 = c.index[c.index.get_loc(ev["first"]) - 1]
    keep, log = [], []
    for b in c.columns:
        if b == bank: continue
        pre = c.loc[ev["pre"]:t0, b]
        jump = pre.pct_change().abs().max()
        y = W[out].loc[ev["pre"]:ev["end"], b]
        why = None
        if b in ev["excl"]: why = ev["excl"][b]
        elif b in extra_excl: why = "Excluded in this robustness run"
        elif not (c.loc[t0, b] >= min_cards): why = "Under 5 lakh cards when the ban began"
        elif jump > MAX_JUMP: why = f"Card count jumped {jump:.0%} in one month before the ban"
        elif y.isna().any(): why = "Missing data in the window"
        log.append(dict(event=bank, outcome=out, bank=b, cards_at_ban=c.loc[t0, b], used=why is None, reason=why or "Used as comparison bank"))
        if why is None: keep.append(b)
    return keep, log

def simplex(A, b, ridge=0.0, intercept=True):
    """min ||b - a0 - A w||^2 + ridge*||w||^2,  w>=0, sum w = 1"""
    if intercept: A = A - A.mean(0); b = b - b.mean()
    n = A.shape[1]; Q = A.T @ A + ridge * np.eye(n); q = A.T @ b
    f = lambda w: w @ Q @ w - 2 * q @ w; g = lambda w: 2 * (Q @ w - q)
    best = None
    for w0 in [np.full(n, 1 / n)] + [np.eye(n)[i] * .9 + .1 / n for i in np.argsort(((A - b[:, None])**2).sum(0))[:2]]:
        s = 1 / max(abs(f(w0)), 1e-9)
        r = minimize(lambda w: s*f(w), w0, jac=lambda w: s*g(w), bounds=[(0, 1)] * n, constraints={"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}, method="SLSQP", options=dict(maxiter=500, ftol=1e-12))
        if best is None or f(r.x) < f(best): best = r.x
    w = np.clip(best, 0, None); return w / w.sum()

def gap(Y, y, n_pre, method):
    """log gap path (actual - counterfactual), unit weights. Y: T x J donors, y: T"""
    J = Y.shape[1]
    if method == "Trend DiD":  # remove each bank's own pre-ban growth trend, then compare with peers
        t = np.arange(len(y)); D = lambda v: v - np.polyval(np.polyfit(t[:n_pre], v[:n_pre], 1), t)
        w = np.full(J, 1 / J)
        return D(y) - np.column_stack([D(Y[:, j]) for j in range(J)]) @ w, w
    if method == "DiD":
        w = np.full(J, 1 / J); lam = np.full(n_pre, 1 / n_pre)
    elif method == "SC":
        w = simplex(Y[:n_pre], y[:n_pre]); lam = np.full(n_pre, 1 / n_pre)
    elif method == "SDID":   # Arkhangelsky et al. (2021)
        n_post = len(y) - n_pre
        sig = np.diff(Y[:n_pre], axis=0).std()
        zeta2 = (n_post ** 0.25 * sig) ** 2
        w = simplex(Y[:n_pre], y[:n_pre], ridge=zeta2 * n_pre)
        lam = simplex(Y[:n_pre].T, Y[n_pre:].mean(0), ridge=(1e-6 * sig) ** 2 * J)
    d = y - Y @ w
    return d - lam @ d[:n_pre], w

METHODS = ["DiD", "SC", "SDID", "Trend DiD"]
def run(bank, out, ev, end=None, donors=None, extra_excl=(), methods=METHODS, min_cards=MIN_CARDS):
    end = end or ev["last_full"]
    pool, log = donor_pool(bank, {**ev, "end": max(end, ev["last_full"])}, out, extra_excl, min_cards)
    if donors is not None: pool = donors
    L = np.log(W[out].loc[ev["pre"]:end, [bank] + pool])
    n_pre = int((L.index < ev["first"]).sum())
    res = {}
    for m in methods:
        g, w = gap(L[pool].values, L[bank].values, n_pre, m)
        res[m] = dict(gap=pd.Series(g, L.index), w=pd.Series(w, pool))
    return res, L, n_pre, pool, log

def summarise(g, actual, first, last):
    """g: log gap; returns % effect at end, average % effect, level loss at end, cumulative loss"""
    cf = actual / np.exp(g); s = slice(first, last)
    return dict(end_pct=100 * (np.exp(g.loc[last]) - 1), avg_pct=100 * (actual.loc[s].sum() / cf.loc[s].sum() - 1),
                end_loss=(cf - actual).loc[last], cum_loss=(cf - actual).loc[s].sum())

def main():
    est, plc, weights, paths, dlog, rob, back = [], [], [], [], [], [], []
    for bank, ev in EVENTS.items():
        for out in ["cards", "spend"]:
            res, L, n_pre, pool, log = run(bank, out, ev); dlog += log
            key = "end_pct" if out == "cards" else "avg_pct"    # cards = stock (end of ban); spend = flow (average over ban)
            # placebo-in-space: pretend each comparison bank was banned
            pl = {m: {} for m in METHODS}
            for b in pool:
                r, *_ = run(b, out, ev, donors=[x for x in pool if x != b])
                for m in METHODS:
                    s = summarise(r[m]["gap"], W[out][b].loc[L.index], ev["first"], ev["last_full"])
                    pl[m][b] = s[key]
                    plc.append(dict(event=bank, outcome=out, method=m, placebo_bank=b, effect_pct=s[key],
                                    pre_rmse=100 * np.sqrt((r[m]["gap"].iloc[:n_pre] ** 2).mean())))
            rm = {m: np.sqrt(np.mean([np.log1p(v / 100) ** 2 for v in pl[m].values()])) for m in METHODS}
            best = min(rm, key=rm.get)
            for m in METHODS:
                a = W[out][bank].loc[L.index]; s = summarise(res[m]["gap"], a, ev["first"], ev["last_full"])
                le = np.log1p(s[key] / 100); t = 1.645 * rm[m]
                lo, hi = 100 * (np.exp(le - t) - 1), 100 * (np.exp(le + t) - 1)
                # translate % interval into levels
                base = a.loc[ev["last_full"]] if out == "cards" else a.loc[ev["first"]:ev["last_full"]].sum()
                lvl = lambda e: base / (1 + e / 100) - base
                vol = lambda b: np.log(W[out][b].loc[ev["pre"]:L.index[n_pre-1]]).diff().sub(np.log(W[out][pool].loc[ev["pre"]:L.index[n_pre-1]]).diff().mean(axis=1)).std()
                tt = le / vol(bank); z = {b: np.log1p(v / 100) / vol(b) for b, v in pl[m].items()}
                p_stud = (sum(v <= tt for v in z.values()) + 1) / (len(pool) + 1)
                rank = sum(v <= s[key] for v in pl[m].values())
                est.append(dict(event=bank, outcome=out, method=m, headline=(m == best), effect_pct=s[key], lo90=lo, hi90=hi,
                    loss_level=lvl(s[key]), loss_lo=lvl(hi), loss_hi=lvl(lo), avg_pct=s["avg_pct"], end_pct=s["end_pct"],
                    placebo_rmse_pct=100 * rm[m], p_rank=(rank + 1) / (len(pool) + 1), p_stud=p_stud, n_donors=len(pool), n_pre=n_pre,
                    pre_rmse_pct=100 * np.sqrt((res[m]["gap"].iloc[:n_pre] ** 2).mean())))
                for b, w in res[m]["w"].items(): weights.append(dict(event=bank, outcome=out, method=m, bank=b, weight=w))
            # naive before/after
            a = W[out][bank]; t0 = L.index[n_pre - 1]
            naive = 100 * (a[ev["last_full"]] / a[t0] - 1) if out == "cards" else 100 * (a.loc[ev["first"]:ev["last_full"]].mean() / a.loc[:t0].iloc[-(len(L) - n_pre):].mean() - 1)
            est.append(dict(event=bank, outcome=out, method="Naive before/after", headline=False, effect_pct=naive, n_pre=n_pre))
            # robustness on the selected estimator
            def add(label, **k):
                ev2 = {**ev, **k.pop("ev", {})}
                r, L2, np2, pool2, _ = run(bank, out, ev2, methods=[best], **k)
                s = summarise(r[best]["gap"], W[out][bank].loc[L2.index], ev2["first"], ev2["last_full"])
                rob.append(dict(event=bank, outcome=out, method=best, check=label, effect_pct=s[key], n_donors=len(pool2)))
            add("Main estimate")
            add("Drop the biggest rivals", extra_excl=ev["rivals"])
            for b in pool: add(f"Leave out {b}", extra_excl=[b])
            pi = list(W["cards"].index)
            add("Shorter pre-period (12 months)", ev=dict(pre=pi[pi.index(ev["first"]) - 12]))
            add("Only banks above 10 lakh cards", min_cards=1e6)
            if bank == "Kotak Mahindra": add("Count April 2024 as treated", ev=dict(first="2024-04"))
            # placebo-in-time: fake bans on the treated bank before the real one
            h = len(L) - n_pre
            for lag in range(h, min(n_pre - 10, 24) + 1, 1):
                f = pi.index(ev["first"]) - lag
                e2 = {**ev, "first": pi[f], "last_full": pi[f + h - 1], "end": pi[f + h - 1]}
                if pi[f + h - 1] >= ev["first"]: continue
                r, L2, *_ = run(bank, out, e2, donors=pool, methods=[best])
                s = summarise(r[best]["gap"], W[out][bank].loc[L2.index], e2["first"], e2["last_full"])
                back.append(dict(event=bank, outcome=out, fake_ban=pi[f], effect_pct=s[key]))
            # full path incl. recovery with weights fixed from the pre-period (SC/SDID weights do use pre only)
            rr = run(bank, out, ev, end=ev["end"], donors=pool, methods=METHODS)[0]
            LL = np.log(W[out].loc[ev["pre"]:ev["end"], [bank] + pool])
            if best == "Trend DiD":
                tt = np.arange(len(LL)); npre = n_pre
                D = lambda v: v - np.polyval(np.polyfit(tt[:npre], v[:npre], 1), tt)
                g = pd.Series(D(LL[bank].values) - np.mean([D(LL[b].values) for b in pool], axis=0), LL.index)
            w = res[best]["w"]; d = LL[bank] - LL[pool] @ w
            off = (LL[bank] - LL[pool] @ w - res[best]["gap"]).iloc[0]
            if best != "Trend DiD": g = d - off
            for mth in LL.index:
                paths.append(dict(event=bank, outcome=out, month=mth, actual=np.exp(LL.loc[mth, bank]), counterfactual=np.exp(LL.loc[mth, bank] - g[mth]),
                    gap_pct=100 * (np.exp(g[mth]) - 1), phase="before" if mth < ev["first"] else "ban" if mth <= ev["last_full"] else "after"))
    D = f"{ROOT}/outputs/"
    for n, x in dict(estimates=est, placebos=plc, weights=weights, paths=paths, donors=dlog, robustness=rob, backtests=back).items():
        pd.DataFrame(x).to_csv(D + n + ".csv", index=False)
if __name__ == "__main__":
    main()
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    r = lambda n: pd.read_csv(f"{ROOT}/outputs/{n}.csv")
    print(r("estimates").round(2).to_string())
    w = r("weights"); e = r("estimates"); m = w.merge(e[e.headline][["event","outcome","method"]])
    print(m[m.weight > .02].round(2).to_string(index=False))
    x=r("robustness"); print(x[~x.check.str.startswith("Leave")].round(2).to_string(index=False))
    l=x[x.check.str.startswith("Leave")]; print(l.groupby(["event","outcome"]).effect_pct.agg(["min","max"]).round(2))
    b=r("backtests"); print(b.groupby(["event","outcome"]).effect_pct.agg(["min","mean","max","count"]).round(2))
    pp=r("placebos").merge(e[e.headline][["event","outcome","method"]]); print(pp.pivot_table(index="placebo_bank",columns=["event","outcome"],values="effect_pct").round(1).to_string())
    print(r("donors").query("outcome=='cards' and not used and cards_at_ban>2e5").to_string())

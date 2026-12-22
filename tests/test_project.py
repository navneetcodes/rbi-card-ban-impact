"""python -m pytest -q     Checks the data against RBI and press figures, and the maths against known answers."""
import importlib.util, os, numpy as np, pandas as pd, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def mod(n):
    s = importlib.util.spec_from_file_location(n, f"{ROOT}/src/{n}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
P = pd.read_csv(f"{ROOT}/data/processed/panel.csv").set_index(["month", "bank"]); R = pd.read_csv(f"{ROOT}/data/processed/reconciliation.csv"); M = mod("03_model")
def test_every_month_present():
    assert sorted(R.month) == [str(p) for p in pd.period_range("2017-01", "2026-10", freq="M")]
def test_reconciles_to_rbi_total():
    d = R.set_index("month").filter(like="diff_pct").abs().fillna(0)
    assert (d.drop(index="2017-10") < 0.05).all().all()          # Oct 2017 card column differs by 0.32% in RBI's own file
def test_against_rbi_web_page_march_2026():                        # read separately from rbi.org.in, atmid=181
    for b, c, pos, onl in [("HDFC Bank", 26312515, 221199191, 432178343), ("Kotak Mahindra", 4664877, 29444266, 35559396), ("American Express", 1310967, 17433558, 48363322), ("ICICI Bank", 19051092, 99144515, 266074345)]:
        r = P.loc[("2026-03", b)]; assert r.cards == c and r.pos_cr == pytest.approx(pos / 1e4) and r.online_cr == pytest.approx(onl / 1e4)
def test_against_press():
    s = lambda m, b: 100 * P.loc[(m, b)].spend_cr / P.xs(m).spend_cr.sum()
    assert P.loc[("2022-07", "HDFC Bank")].cards / 1e6 == pytest.approx(17.94, abs=.02)      # Business Standard, 27 Sep 2022
    assert P.loc[("2024-12", "Kotak Mahindra")].cards / 1e6 == pytest.approx(5.02, abs=.01)  # Business Standard, 12 Feb 2025
    assert s("2022-07", "HDFC Bank") == pytest.approx(28.4, abs=.15)                         # Business Standard, 31 Aug 2022
def test_no_duplicates(): assert not P.index.duplicated().any()
def test_estimators_find_known_effect():
    """Plant a 10% loss in simulated data: every estimator must recover it."""
    rng = np.random.default_rng(1); T, J, n = 44, 10, 35; f = np.cumsum(rng.normal(.01, .004, T)); Y = rng.normal(0, 1, J) + f[:, None] + rng.normal(0, .003, (T, J))
    y = 2 + f + rng.normal(0, .003, T); y[n:] += np.log(.9)
    for m in M.METHODS: assert 100 * (np.exp(M.gap(Y, y, n, m)[0][n:].mean()) - 1) == pytest.approx(-10, abs=1.5), m
def test_no_effect_gives_zero():
    rng = np.random.default_rng(2); T, J, n = 44, 10, 35; f = np.cumsum(rng.normal(.01, .004, T)); Y = f[:, None] + rng.normal(0, .003, (T, J)); y = f + rng.normal(0, .003, T)
    for m in M.METHODS: assert abs(M.gap(Y, y, n, m)[0][n:].mean()) < .015, m
def test_weights_valid():
    w = pd.read_csv(f"{ROOT}/outputs/weights.csv"); assert (w.weight >= 0).all() and np.allclose(w.groupby(["event", "outcome", "method"]).weight.sum(), 1)
def test_banned_banks_never_used_as_controls():
    d = pd.read_csv(f"{ROOT}/outputs/donors.csv"); u = d[d.used]
    assert not ((u.event == "HDFC Bank") & (u.bank == "American Express")).any() and not ((u.event == "American Express") & (u.bank == "HDFC Bank")).any() and not ((u.event == "Kotak Mahindra") & u.bank.isin(["Federal Bank", "South Indian Bank"])).any()
def test_sql_matches_python():
    k = pd.read_csv(f"{ROOT}/outputs/sql_kpi.csv").set_index(["month_key", "bank"]); tot = P.groupby("month").cards.sum()
    a = 100 * P.cards / P.index.get_level_values(0).map(tot); assert np.allclose(k.card_share_pct.sort_index(), a.sort_index(), atol=1e-6)
def test_loss_arithmetic():
    p = pd.read_csv(f"{ROOT}/outputs/paths.csv"); e = pd.read_csv(f"{ROOT}/outputs/estimates.csv"); e = e[e.headline]
    for b in ["HDFC Bank", "Kotak Mahindra"]:
        q = p[(p.event == b) & (p.outcome == "spend") & (p.phase == "ban")]; assert (q.counterfactual - q.actual).sum() == pytest.approx(e[(e.event == b) & (e.outcome == "spend")].loss_level.iloc[0], rel=1e-3)

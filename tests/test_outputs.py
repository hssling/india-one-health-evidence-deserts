"""Checks of the released data and outputs. Quantities are recomputed here from data/, without importing src/06_analysis.py,
and compared with outputs/.   Run: python -m pytest -q
"""
import ast
import json
import os

import numpy as np
import pandas as pd
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(*p, **kw):
    return pd.read_csv(os.path.join(REPO, *p), **kw)


@pytest.fixture(scope="module")
def rec():
    return rd("data", "record_locations.csv", dtype=str, keep_default_na=False)      # arm code 'NA' is text, not missing


@pytest.fixture(scope="module")
def tab():
    return rd("outputs", "state_table.csv").set_index("unit")


@pytest.fixture(scope="module")
def burden():
    b = os.path.join("data", "burden")
    share = lambda s: s / s.sum()                                                     # noqa: E731
    prod = rd(b, "production_2022_23.csv").set_index("unit")
    out = pd.DataFrame({"H": share(rd(b, "population_2021.csv").set_index("unit")["pop_2021_thousands"]),
                        "A": share(rd(b, "livestock_2019.csv").set_index("unit")["livestock_units"])})
    num = prod.select_dtypes("number")
    cols = [next(c for c in num.columns if k in c.lower()) for k in ("milk", "egg", "meat")]
    out["F"] = sum(share(num[c]) for c in cols) / 3
    out["C"] = out[["H", "A", "F"]].mean(axis=1)
    return out


def fractional(r, col, cap=None):
    w = {}
    for v in r[col]:
        u = [x.strip() for x in v.split(";") if x.strip()]
        if u and (cap is None or len(u) <= cap):
            for x in u:
                w[x] = w.get(x, 0) + 1 / len(u)
    return pd.Series(w)


def test_record_set(rec):
    assert len(rec) == 1008 and rec["dedup_key"].is_unique
    assert (rec["source"] == "parent").sum() == 911
    assert (rec["amr_linked"] == "yes").sum() == 986


def test_no_abstracts_or_titles_released(rec):
    assert not {"title", "abstract", "authors"} & set(rec.columns)


def test_arms_agree_with_amr_flag(rec):
    linked = rec["arms"].str.contains("ZA|NA|NZA", regex=True)
    assert (linked == (rec["amr_linked"] == "yes")).all()


def test_units_known(rec, tab):
    assert len(tab) == 35
    for col in ("l1_units", "l2_units"):
        assert set(fractional(rec, col).index) <= set(tab.index)


def test_burden_shares(tab, burden):
    for k, c in (("H", "burden_H"), ("A", "burden_A"), ("F", "burden_F"), ("C", "burden_composite")):
        assert tab[c].sum() == pytest.approx(1)
        assert np.allclose(burden[k].reindex(tab.index), tab[c], atol=1e-9), k


@pytest.mark.parametrize("col,cap,out", [("l1_units", None, "records_L1"), ("l2_units", 5, "records_L2")])   # plan s3: the
def test_fractional_counts(rec, tab, col, cap, out):                 # five-State rule is for study sites only
    w = fractional(rec[rec["amr_linked"] == "yes"], col, cap).reindex(tab.index).fillna(0)
    assert np.allclose(w, tab[out], atol=1e-9)


def test_rri_and_classes(tab):
    rri = tab["research_share_L1"] / tab["burden_composite"]
    assert np.allclose(rri, tab["RRI_L1"])
    desert = (tab["burden_composite"] >= 1 / 35) & (rri < 0.5)
    assert set(tab.index[desert]) == {"Andhra Pradesh", "Bihar", "Madhya Pradesh", "Rajasthan"}
    assert (desert == tab["desert"]).all()
    assert ((rri > 2) == tab["hub"]).all()


def test_gini_and_concentration(tab):
    x = np.sort(tab["research_share_L1"].to_numpy())
    n = len(x)
    gini = 2 * (np.arange(1, n + 1) * x).sum() / (n * x.sum()) - (n + 1) / n
    o = tab.sort_values("burden_composite")
    p, q = (np.concatenate([[0], np.cumsum(o[c])]) for c in ("burden_composite", "research_share_L1"))
    conc = 1 - ((p[1:] - p[:-1]) * (q[1:] + q[:-1])).sum()
    c = rd("outputs", "concentration.csv").iloc[0]
    assert conc == pytest.approx(c["conc_index_L1"], abs=1e-9)
    s = json.load(open(os.path.join(REPO, "outputs", "summary.json"), encoding="utf-8"))
    g = next(v for k, v in s.items() if k.lower().startswith("gini") and isinstance(v, float))
    assert gini == pytest.approx(g, abs=1e-9)
    lo, hi = ast.literal_eval(str(c["conc_index_L1_ci"]))
    assert lo < conc < hi


def test_adjusted_elasticities(tab):
    """Poisson point estimates by iteratively reweighted least squares, against the reported quasi-Poisson model."""
    s = json.load(open(os.path.join(REPO, "outputs", "summary.json"), encoding="utf-8"))
    t = tab[tab["capacity_share"] > 0]
    X = np.column_stack([np.ones(len(t)), np.log(t["burden_composite"]), np.log(t["capacity_share"])])
    y = t["records_L1"].to_numpy()
    mu = y + 0.5
    for _ in range(200):
        z = np.log(mu) + (y - mu) / mu
        b = np.linalg.solve(X.T @ (mu[:, None] * X), X.T @ (mu * z))
        mu = np.exp(X @ b)
    assert b[1] == pytest.approx(s["elasticity_burden_adj_capacity"], abs=1e-4)
    assert b[2] == pytest.approx(s["elasticity_capacity"], abs=1e-4)

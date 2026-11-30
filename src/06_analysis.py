"""Pre-specified analysis (docs/ANALYSIS_PLAN.md section 5, with deviations D1-D6).

Inputs : data_local/locations/record_locations.csv, data/burden/*.csv
Outputs: outputs/state_table.csv, outputs/classification.csv, outputs/concentration.csv, outputs/association.csv,
         outputs/flows_summary.csv, outputs/flow_matrix.csv, outputs/time.csv, outputs/sensitivity.csv,
         outputs/location_quotient.csv, outputs/summary.json
Usage  : python -X utf8 -I src/06_analysis.py
"""
import json
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
B = os.path.join(REPO, "data", "burden")
OUT = os.path.join(REPO, "outputs")
SEED, NBOOT = 20261129, 2000
NE = ["Arunachal Pradesh", "Assam", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Sikkim", "Tripura"]


def split(s):
    return [t.strip() for t in str(s).split(";") if t.strip()]


def burden():
    pop = pd.read_csv(os.path.join(B, "population_2021.csv")).set_index("unit")["pop_2021_thousands"]
    lu = pd.read_csv(os.path.join(B, "livestock_2019.csv")).set_index("unit")["livestock_units"]
    P = pd.read_csv(os.path.join(B, "production_2022_23.csv")).set_index("unit")
    nf = pd.read_csv(os.path.join(B, "nfhs5_state.csv")).set_index("unit")
    cap = pd.read_csv(os.path.join(B, "capacity_openalex.csv")).set_index("unit")["works_2010_2026"]
    units = sorted(pop.index)
    sh = lambda x: (x / x.sum()).reindex(units)                                          # noqa: E731
    F = (sh(P["milk_000t"]) + sh(P["eggs_lakh"]) + sh(P["meat_000t"])) / 3
    Bd = pd.DataFrame({"H": sh(pop), "A": sh(lu), "F": F, "H_abx": sh(nf["diarrhoea_abx_count_thousands"]),
                       "H_diar": sh(nf["diarrhoea_count_thousands"]), "capacity": sh(cap)})
    Bd["composite"] = Bd[["H", "A", "F"]].mean(axis=1)
    assert np.allclose(Bd[["H", "A", "F", "composite"]].sum(), 1) and Bd.notna().all().all()
    return Bd, units


def weight_matrix(recs, col, units, whole=False, max_units=None, first=False):
    """Rows = records, columns = units; fractional (1/k) or whole (1) counting."""
    idx = {u: i for i, u in enumerate(units)}
    M = np.zeros((len(recs), len(units)))
    for r, s in enumerate(recs[col]):
        us = split(s)
        if first:
            us = us[:1]
        if not us or (max_units and len(us) > max_units):
            continue
        for u in us:
            M[r, idx[u]] = 1.0 if whole else 1.0 / len(us)
    return M


def shares(M):
    tot = M.sum()
    return M.sum(0) / tot if tot else M.sum(0)


def gini(x):
    x = np.sort(np.asarray(x, float))
    n = len(x)
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum())) if x.sum() else np.nan


def conc_index(research, burden_share):
    """Burden-weighted concentration index of research per unit burden, units ranked by burden (ascending);
    equals 1 - 2 x area under the curve of cumulative research against cumulative burden. > 0: research concentrates
    in high-burden units; < 0: in low-burden units."""
    o = np.argsort(burden_share)
    w = burden_share[o] / burden_share.sum()
    r = research[o] / research.sum()
    y = r / w                                                                              # research per unit burden
    rank = np.cumsum(w) - w / 2
    mu = (w * y).sum()
    return float(2 * (w * (y - mu) * (rank - (w * rank).sum())).sum() / mu)


def classify(rs, bs, rs2=None, n_units=35):
    rri = np.divide(rs, bs)
    out = {"desert": (bs >= 1 / n_units) & (rri < 0.5), "hub": rri > 2}
    if rs2 is not None:
        rri2 = np.divide(rs2, bs)
        out["doubly_neglected"] = out["desert"] & (rri2 < 0.5)                 # D8: a desert whose L2 RRI is also < 0.5
        out["doubly_neglected_literal"] = (rri < 0.5) & (rri2 < 0.5)           # literal plan wording, no burden floor
    return rri, out


def qpoisson(y, X):
    m = sm.GLM(y, sm.add_constant(X), family=sm.families.Poisson()).fit(scale="X2")
    return m


def measures(recs, units, Bd, col="l1_units", l2_max=None, **kw):
    if l2_max is not None:                                                     # drop records naming > l2_max study-site units
        recs = recs[recs["l2_units"].apply(lambda x: len(split(x)) <= l2_max)].reset_index(drop=True)
    M = weight_matrix(recs, col, units, **kw)
    rs = shares(M)
    bs = Bd["composite"].to_numpy()
    top5 = np.argsort(-rs)[:5]
    return {"records_located": int((M.sum(1) > 0).sum()), "gini": gini(rs), "conc_index": conc_index(rs, bs),
            "top5_research_share": float(rs[top5].sum()), "top5_burden_share": float(bs[top5].sum()),
            "spearman_rho": float(spearmanr(M.sum(0), bs).correlation),
            "deserts": [units[i] for i in np.where(classify(rs, bs, n_units=len(units))[1]["desert"])[0]]}


def main():
    os.makedirs(OUT, exist_ok=True)
    Bd, units = burden()
    R = pd.read_csv(os.path.join(REPO, "data_local", "locations", "record_locations.csv"), dtype=str, keep_default_na=False).fillna("")
    P = R[R["amr_linked"] == "yes"].reset_index(drop=True)                                 # primary analysis set
    bs = Bd["composite"].to_numpy()
    M1 = weight_matrix(P, "l1_units", units)
    M2 = weight_matrix(P, "l2_units", units, max_units=5)
    r1, r2 = shares(M1), shares(M2)
    rri1, cls = classify(r1, bs, r2)

    # compartment-matched RRI (records charted to each compartment, L1)
    comp = {}
    for c, dom in (("human", "H"), ("animal", "A"), ("food", "F")):
        sub = P[P["compartments"].str.contains(c)]
        comp[c] = shares(weight_matrix(sub, "l1_units", units)) / Bd[dom].to_numpy()

    # bootstrap over records: probability of each classification; CIs for concentration measures
    rng = np.random.default_rng(SEED)
    boot = {"gini": [], "conc_index": [], "top5_research_share": []}
    n = len(P)
    cnt = {k: np.zeros(len(units)) for k in ("desert", "hub", "doubly_neglected", "doubly_neglected_literal")}
    boot["gini_L2"], boot["conc_index_L2"] = [], []
    for _ in range(NBOOT):
        ix = rng.integers(0, n, n)
        b1, b2 = shares(M1[ix]), shares(M2[ix])
        _, c = classify(b1, bs, b2)
        for k in cnt:
            cnt[k] += c[k]
        boot["gini"].append(gini(b1))
        boot["conc_index"].append(conc_index(b1, bs))
        boot["top5_research_share"].append(b1[np.argsort(-b1)[:5]].sum())
        boot["gini_L2"].append(gini(b2))
        boot["conc_index_L2"].append(conc_index(b2, bs))

    T = pd.DataFrame({"unit": units, "research_share_L1": r1, "research_share_L2": r2, "records_L1": M1.sum(0),
                      "records_L2": M2.sum(0), **{f"burden_{k}": Bd[k].to_numpy() for k in ("H", "A", "F", "composite")},
                      "RRI_L1": rri1, "RRI_L2": r2 / bs, "RRI_H": r1 / Bd["H"].to_numpy(), "RRI_A": r1 / Bd["A"].to_numpy(),
                      "RRI_F": r1 / Bd["F"].to_numpy(), "RRI_human_vs_H": comp["human"], "RRI_animal_vs_A": comp["animal"],
                      "RRI_food_vs_F": comp["food"], "desert": cls["desert"], "hub": cls["hub"],
                      "doubly_neglected": cls["doubly_neglected"], "doubly_neglected_literal": cls["doubly_neglected_literal"],
                      "burden_H_abx": Bd["H_abx"].to_numpy(), "burden_H_diar": Bd["H_diar"].to_numpy(),
                      "capacity_share": Bd["capacity"].to_numpy(),
                      **{f"p_{k}": cnt[k] / NBOOT for k in cnt}})
    T.sort_values("burden_composite", ascending=False).to_csv(os.path.join(OUT, "state_table.csv"), index=False)
    T["hub_burden_floor_posthoc"] = T["hub"] & (T["burden_composite"] >= 0.005)          # post hoc (audit): small units
    T[["unit", "burden_composite", "RRI_L1", "RRI_L2", "desert", "p_desert", "hub", "p_hub", "hub_burden_floor_posthoc",
       "doubly_neglected", "p_doubly_neglected", "doubly_neglected_literal", "p_doubly_neglected_literal"]].to_csv(
        os.path.join(OUT, "classification.csv"), index=False)

    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]          # noqa: E731
    top5 = np.argsort(-r1)[:5]
    conc = {"gini_L1": gini(r1), "gini_L1_ci": ci(boot["gini"]), "conc_index_L1": conc_index(r1, bs),
            "conc_index_L1_ci": ci(boot["conc_index"]), "top5_units": [units[i] for i in top5],
            "top5_research_share": float(r1[top5].sum()), "top5_research_share_ci": ci(boot["top5_research_share"]),
            "top5_burden_share": float(bs[top5].sum()), "gini_L2": gini(r2), "gini_L2_ci": ci(boot["gini_L2"]),
            "conc_index_L2": conc_index(r2, bs), "conc_index_L2_ci": ci(boot["conc_index_L2"]),
            "top5_ci_note": "the top five are re-selected in each resample, so this interval is biased upward"}
    pd.DataFrame([conc]).to_csv(os.path.join(OUT, "concentration.csv"), index=False)

    # association
    y = M1.sum(0)
    capv = Bd["capacity"].to_numpy()
    rho = spearmanr(y, bs)
    m1 = qpoisson(y, np.log(bs))
    m2 = qpoisson(y, np.column_stack([np.log(bs), np.log(capv)]))
    assoc = pd.DataFrame([
        {"model": "spearman", "term": "composite burden", "estimate": rho.correlation, "p": rho.pvalue},
        {"model": "quasi-Poisson", "term": "log burden", "estimate": m1.params[1], "lo": m1.conf_int()[1][0],
         "hi": m1.conf_int()[1][1], "p": m1.pvalues[1]},
        {"model": "quasi-Poisson + capacity", "term": "log burden", "estimate": m2.params[1], "lo": m2.conf_int()[1][0],
         "hi": m2.conf_int()[1][1], "p": m2.pvalues[1]},
        {"model": "quasi-Poisson + capacity", "term": "log capacity", "estimate": m2.params[2], "lo": m2.conf_int()[2][0],
         "hi": m2.conf_int()[2][1], "p": m2.pvalues[2]}])
    infl = []
    for lab_, keep in (("units with composite burden >= 0.5%", bs >= 0.005),
                       ("excluding Delhi", np.array([u != "Delhi" for u in units])),
                       ("excluding Lakshadweep and DNH&DD", np.array([u not in ("Lakshadweep",
                        "Dadra and Nagar Haveli and Daman and Diu") for u in units]))):
        a_ = qpoisson(y[keep], np.log(bs[keep]))
        b_ = qpoisson(y[keep], np.column_stack([np.log(bs[keep]), np.log(capv[keep])]))
        infl.append({"model": "quasi-Poisson [" + lab_ + "]", "term": "log burden", "estimate": a_.params[1],
                     "lo": a_.conf_int()[1][0], "hi": a_.conf_int()[1][1], "p": a_.pvalues[1]})
        infl.append({"model": "quasi-Poisson + capacity [" + lab_ + "]", "term": "log burden", "estimate": b_.params[1],
                     "lo": b_.conf_int()[1][0], "hi": b_.conf_int()[1][1], "p": b_.pvalues[1]})
    loo = [qpoisson(np.delete(y, i), np.log(np.delete(bs, i))).params[1] for i in range(len(units))]
    infl.append({"model": "quasi-Poisson leave-one-unit-out (range)", "term": "log burden", "lo": min(loo), "hi": max(loo)})
    loo2 = [qpoisson(np.delete(y, i), np.column_stack([np.log(np.delete(bs, i)), np.log(np.delete(capv, i))])).params[1]
            for i in range(len(units))]
    infl.append({"model": "quasi-Poisson + capacity leave-one-unit-out (range)", "term": "log burden", "lo": min(loo2),
                 "hi": max(loo2)})
    assoc = pd.concat([assoc, pd.DataFrame(infl)], ignore_index=True)
    assoc.to_csv(os.path.join(OUT, "association.csv"), index=False)

    # flows: records with both L1 and L2 located
    both = P[(P["l1_units"] != "") & (P["l2_status"] == "located")]
    outside = both.apply(lambda r: not set(split(r["l1_units"])) & set(split(r["l2_units"])), axis=1)
    F = pd.DataFrame(0.0, index=units, columns=units)                                      # rows: L1 (who), cols: L2 (where)
    for _, r in both.iterrows():
        a, b = split(r["l1_units"]), split(r["l2_units"])
        for u in a:
            for v in b:
                F.loc[u, v] += 1 / (len(a) * len(b))
    F.to_csv(os.path.join(OUT, "flow_matrix.csv"))
    about = {}
    for u in units:
        s = both[both["l2_units"].apply(lambda x: u in split(x))]
        if len(s):
            about[u] = {"records_about": len(s), "share_done_only_elsewhere":
                        float(s["l1_units"].apply(lambda x: u not in split(x)).mean())}
    fl = pd.DataFrame(about).T.reset_index().rename(columns={"index": "unit"})
    fl.to_csv(os.path.join(OUT, "flows_summary.csv"), index=False)

    # time
    tm, tshare = [], {"unit": units}
    for era, g in P.groupby("era"):
        g = g.reset_index(drop=True)
        Me = weight_matrix(g, "l1_units", units)
        re_ = shares(Me)
        tshare[f"share_{era}"] = re_
        bg, bc = [], []
        for _ in range(NBOOT):
            ix = rng.integers(0, len(g), len(g))
            be = shares(Me[ix])
            bg.append(gini(be))
            bc.append(conc_index(be, bs))
        mm = measures(g, units, Bd)
        tm.append({"era": era, **{k: v for k, v in mm.items() if k != "deserts"}, "deserts": ", ".join(mm["deserts"]),
                   "gini_ci": ci(bg), "conc_index_ci": ci(bc)})
    pd.DataFrame(tm).to_csv(os.path.join(OUT, "time.csv"), index=False)
    pd.DataFrame(tshare).to_csv(os.path.join(OUT, "time_state_shares.csv"), index=False)

    # sensitivity analyses (plan section 5)
    def alt(Bcol):
        Bx = Bd.copy()
        Bx["composite"] = Bx[Bcol] if Bcol in ("A", "F", "H") else Bx[[Bcol, "A", "F"]].mean(axis=1)
        return Bx
    S = [("primary", measures(P, units, Bd)),
         ("whole counting", measures(P, units, Bd, whole=True)),
         ("first Indian-affiliated author only", measures(P, units, Bd, col="l1_first_unit")),
         ("H = NFHS-5 antibiotics for diarrhoea (D4)", measures(P, units, alt("H_abx"))),
         ("H = NFHS-5 diarrhoea", measures(P, units, alt("H_diar"))),
         ("animal burden only", measures(P, units, alt("A"))),
         ("human burden only (post hoc, D10)", measures(P, units, alt("H"))),
         ("food burden only (post hoc, D10)", measures(P, units, alt("F"))),
         ("excluding records naming more than two States (study site, L2; as specified)", measures(P, units, Bd, l2_max=2)),
         ("excluding records with more than two affiliation States (L1; additional)", measures(P, units, Bd, max_units=2)),
         ("parent set only (no update records)", measures(P[P["source"] == "parent"].reset_index(drop=True), units, Bd)),
         ("secondary set (all records)", measures(R, units, Bd))]
    keep = [i for i, u in enumerate(units) if u != "Delhi"]                               # excluding Delhi
    Bx = Bd.drop(index="Delhi")
    Bx[["H", "A", "F"]] = Bx[["H", "A", "F"]] / Bx[["H", "A", "F"]].sum()
    Bx["composite"] = Bx[["H", "A", "F"]].mean(axis=1)
    Pn = P.copy()
    Pn["l1_units"] = Pn["l1_units"].apply(lambda s: "; ".join(u for u in split(s) if u != "Delhi"))
    S.append(("excluding Delhi", measures(Pn, [units[i] for i in keep], Bx)))
    ne = "Northeast (pooled)"
    pool = lambda s: "; ".join(sorted({ne if u in NE else u for u in split(s)}))           # noqa: E731
    Pp = P.copy()
    Pp["l1_units"] = Pp["l1_units"].apply(pool)
    Bp = Bd.copy()
    Bp["g"] = [ne if u in NE else u for u in Bp.index]
    Bp = Bp.groupby("g")[["H", "A", "F", "composite", "capacity"]].sum()
    S.append(("Northeastern States pooled", measures(Pp, list(Bp.index), Bp)))
    Sd = pd.DataFrame([{"analysis": k, **{a: (", ".join(b) if isinstance(b, list) else b) for a, b in v.items()}} for k, v in S])
    Sd.to_csv(os.path.join(OUT, "sensitivity.csv"), index=False)

    # exploratory: location quotient (research share / share of all research output)
    pd.DataFrame({"unit": units, "research_share_L1": r1, "capacity_share": capv,
                  "location_quotient": r1 / capv}).sort_values("location_quotient").to_csv(
        os.path.join(OUT, "location_quotient.csv"), index=False)

    summ = {"L1_status_primary": P["l1_status"].value_counts().to_dict(),
            "L2_status_primary": P["l2_status"].value_counts().to_dict(),
            "records_primary": len(P), "records_all": len(R), "located_L1": int((M1.sum(1) > 0).sum()),
            "located_L2": int((M2.sum(1) > 0).sum()), "units": len(units),
            "deserts": T.loc[T["desert"], "unit"].tolist(), "hubs": T.loc[T["hub"], "unit"].tolist(),
            "doubly_neglected": T.loc[T["doubly_neglected"], "unit"].tolist(),
            "doubly_neglected_literal": T.loc[T["doubly_neglected_literal"], "unit"].tolist(),
            "hubs_burden_floor_posthoc": T.loc[T["hub_burden_floor_posthoc"], "unit"].tolist(), **conc,
            "spearman_rho": float(rho.correlation), "spearman_p": float(rho.pvalue),
            "elasticity_burden": float(m1.params[1]), "elasticity_burden_ci": list(map(float, m1.conf_int()[1])),
            "elasticity_burden_adj_capacity": float(m2.params[1]),
            "elasticity_burden_adj_capacity_ci": list(map(float, m2.conf_int()[1])),
            "elasticity_capacity": float(m2.params[2]), "elasticity_capacity_ci": list(map(float, m2.conf_int()[2])),
            "flows_records_both": len(both), "flows_share_outside": float(outside.mean())}
    json.dump(summ, open(os.path.join(OUT, "summary.json"), "w"), indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()

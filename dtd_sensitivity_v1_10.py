"""Decarbonization through decommissioning - sensitivity cases added in manuscript v1.10.

Imports dtd_calculations.py from the same (flat) folder without changing it, and writes:
    DtD_T7d_incremental_value_v1_10.csv      Supplementary Table 7d: what the disarmament components add
    DtD_T9b_correlated_sensitivity_v1_10.csv Supplementary Table 9c: coupled draws with correlated transport results

Run:  python dtd_sensitivity_v1_10.py
"""
import csv
import os
import sys
from statistics import NormalDist

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the repository is flat
import dtd_calculations as M  # noqa: E402

R = 0.05
SHARE = 0.25


def summary(name, pos):
    npv0, _, _ = M.bargain_terms(pos, R)
    be = M.breakeven(pos, R)
    after = M.npv_at(pos, R, SHARE)
    return dict(case=name, breakeven=None if be is None else round(be, 4),
                before_Un=round(npv0["United States"], 2), before_Ru=round(npv0["Russia"], 2), before_Ch=round(npv0["China"], 2),
                after25_Un=round(after["United States"], 2), after25_Ru=round(after["Russia"], 2), after25_Ch=round(after["China"], 2))


def incremental_value():
    mat, fl = M.material(), M.fleet_numbers()
    _, seed = M.chronology(mat, fl)
    zero = {y: 0.0 for y in M.YEARS}
    return [
        summary("central", M.positions(seed)[0]),
        summary("no seed-fuel trade", M.positions(zero)[0]),
        summary("no weapons-budget saving", M.positions(seed, dict(w_share=0.0))[0]),
        summary("transport only (no disarmament, verification or seed trade)",
                M.positions(zero, dict(w_share=0.0, dism_m=0.0, verif_bn=0.0))[0]),
    ]


def tri_ppf(u, lo, mode, hi):
    if hi <= lo:
        return mode
    fc = (mode - lo) / (hi - lo)
    return lo + np.sqrt(u * (hi - lo) * (mode - lo)) if u < fc else hi - np.sqrt((1 - u) * (hi - lo) * (hi - mode))


def coupled_draws(rho=None):
    """Same draws as economic_monte_carlo in dtd_calculations.py. rho=None keeps its independent
    triangular transport draws; otherwise the three national transport results share a Gaussian copula."""
    nd = NormalDist()
    rng = np.random.default_rng(M.SEED)
    _, draws = M.material_monte_carlo(rng)
    fl = M.fleet_numbers()
    chol = None if rho is None or rho >= 1 else np.linalg.cholesky(np.full((3, 3), rho) + np.eye(3) * (1 - rho))
    pstar, ru, allg, usneg = [], 0, 0, 0
    for m in draws:
        fab = rng.uniform(0.5, 1.5)
        bstart = int(rng.integers(2030, 2034))
        ad = bstart + int(rng.integers(0, 4))
        if rho is None:
            tr = {c: M.tri(rng, M.TRANSPORT[c]["low"], M.TRANSPORT[c]["central"], M.TRANSPORT[c]["high"]) for c in M.C3}
        else:
            z = rng.standard_normal(3)
            z = chol @ z if chol is not None else np.repeat(z[0], 3)
            tr = {c: tri_ppf(nd.cdf(z[i]), M.TRANSPORT[c]["low"], M.TRANSPORT[c]["central"], M.TRANSPORT[c]["high"])
                  for i, c in enumerate(M.C3)}
        case = dict(transport=tr, w_share=rng.uniform(0, 0.4), dism_m=rng.uniform(0.2, 2.0), verif_bn=rng.uniform(0.2, 1.0),
                    adopt=(ad, ad + 20), price_mult=rng.uniform(1.0, 1.5), handling=rng.uniform(1000.0, 6000.0))
        _, sd = M.chronology(m, fl, fab, bstart)
        pos, _ = M.positions(sd, case)
        npv0, ku, kc = M.bargain_terms(pos, R)
        p = M.breakeven(pos, R)
        pstar.append(np.nan if p is None else p)
        v = {"United States": npv0["United States"] - SHARE * ku, "China": npv0["China"] - SHARE * kc,
             "Russia": npv0["Russia"] + SHARE * (ku + kc)}
        ru += v["Russia"] > 0
        allg += all(x > 0 for x in v.values())
        usneg += npv0["United States"] <= 0
    n, ps = len(draws), np.array(pstar)
    return dict(russia_gains_25=round(100 * ru / n, 2), all_three_gain_25=round(100 * allg / n, 2),
                us_negative_before=round(100 * usneg / n, 2),
                breakeven_p50=round(100 * float(np.nanpercentile(ps, 50)), 2),
                breakeven_p95=round(100 * float(np.nanpercentile(ps, 95)), 2))


def write(name, rows):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    inc = incremental_value()
    write("DtD_T7d_incremental_value_v1_10.csv", inc)
    mc = [dict(case="independent (script)", **coupled_draws(None))]
    # the script's own independent draws must reproduce the published frequencies
    assert abs(mc[0]["russia_gains_25"] - 85.47) < 0.01 and abs(mc[0]["all_three_gain_25"] - 65.82) < 0.01, mc[0]
    for rho in (0.5, 1.0):
        mc.append(dict(case=f"correlated rho={rho}", **coupled_draws(rho)))
    write("DtD_T9b_correlated_sensitivity_v1_10.csv", mc)
    for r in inc + mc:
        print(r)


if __name__ == "__main__":
    main()

"""Decarbonization through decommissioning - calculation script.

Repository: https://github.com/bcjohnjr/Decarbonization-by-Decommissioning

Flat, single-file screening model for the fourth manuscript of a four-paper program
(United States, China, Russia, synthesis). It reproduces every number, table and
figure in the main text and Supplementary Materials. Run:

    python dtd_calculations.py

One annual scenario couples, for 2027-2050:
  warhead reductions -> weapons uranium released -> fuel fabrication limits ->
  reactor construction (first cores, reloads) -> seed-fuel deliveries to China ->
  transport benefits, weapons-budget savings -> trilateral transfers -> NPV.
The same coupled scenario is rerun in 10,000 seeded uncertainty draws.

Outputs (current directory, no sub-folders):
    DtD_T1_arsenals.csv            warhead inventories and phase ceilings
    DtD_T2_material_categories.csv previously declared, dismantlement-recovered and newly designated material
    DtD_T3_fleet_fuel.csv          fleets, annual fuel use and first-core inventories
    DtD_T4_blast_and_famine.csv    blast-area and famine-scenario screen
    DtD_T5_harmonized.csv          reconciled national transport results
    DtD_T6_ledger.csv              trilateral transaction ledger (payer, recipient, item)
    DtD_T7_npv.csv                 discounted positions and break-even shares by case
    DtD_T8_chronology.csv          coupled annual material, fuel and seed balance
    DtD_T9_montecarlo.csv          material and economic uncertainty percentiles
    DtD_T10_exports.csv            export-displacement emission bounds
    DtD_T11_provenance.csv         source of every inherited national result
    DtD_summary.json               every headline number
    Fig1-Fig5 (.png, 300 dpi; .tif, 600 dpi)

The model is an annual screening calculation, not a treaty design, fuel-cycle design,
construction plan or forecast. Consistency checks run at the end and stop the script
if a material or money balance fails.
"""
import csv
import json
import math

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

C3 = ["United States", "Russia", "China"]
YEARS = list(range(2027, 2051))
BASE_YEAR = 2026
SEED = 20261128

# =============================================================================
# 1. Warhead inventories, January 2026 (SIPRI Yearbook 2026; FAS 2026)
# =============================================================================
WORLD_TOTAL, WORLD_STOCKPILE = 12187, 9745
ARSENAL = {
    "United States": dict(deployed=1770, stored=1930, stockpile=3700, retired=1342, total=5042),
    "Russia":        dict(deployed=1796, stored=2604, stockpile=4400, retired=1020, total=5420),
    "China":         dict(deployed=34,   stored=586,  stockpile=620,  retired=0,    total=620),
}
PHASE1_YEAR, PHASE2_YEAR, START_YEAR = 2035, 2045, 2027
PHASES = {"Phase I (2035)": {"United States": 2000, "Russia": 2000, "China": 620},
          "Phase II (2045)": {"United States": 1000, "Russia": 1000, "China": 620}}
P1, P2 = "Phase I (2035)", "Phase II (2045)"

# =============================================================================
# 2. Fissile material, beginning of 2025 (IPFM 2026 update; SIPRI YB2026 App. 8A)
# =============================================================================
HEU_WEAPONS = {"United States": 361.0, "Russia": 672.0, "China": 14.0}
HEU_UNC = {"United States": 0.0, "Russia": 120.0, "China": 3.0}
PU_WEAPONS = {"United States": 38.4, "Russia": 88.0, "China": 2.9}
EXISTING_HEU = {"United States": 16.1, "Russia": 0.0, "China": 0.0}       # U.S. downblending queue
EXISTING_PU = {"United States": 49.4, "Russia": 40.0, "China": 0.0}       # U.S. 46.4+3; Russia 25 PMDA + 15 monitored
HEU_ENR = {"United States": 0.90, "Russia": 0.90, "China": 0.90}
HEU_PER_WH, PU_PER_WH = 25.0, 4.0
HEDGE = {"United States": 2.0, "Russia": 2.0, "China": 1.0}

# =============================================================================
# 3. Reactor fleets of the national models
# =============================================================================
FLEET = {
    "United States": dict(gwt=557.0392 * 0.2, cf=0.93, enr=0.155, gwd_per_kg235=168.5 / 155.0,
                          core_kg_per_mwt=220000 * 7.0e-3 * 0.155 / 200.0, design="Xe-100 (15.5%)"),
    "China":         dict(gwt=331.5, cf=0.93, enr=0.085, gwd_per_kg235=90.0 / 85.0,
                          core_kg_per_mwt=420000 * 7.0e-3 * 0.085 / 250.0, design="HTR-PM (8.5%)"),
    "Russia":        dict(gwt=166.20, cf=0.90, enr=0.155, gwd_per_kg235=1.06,
                          core_kg_per_mwt=1.0, design="HTGR, 200 MWt class (assumed yield)"),
}
RUSSIA_ENVELOPE_GWT = 29.299 / 0.40
PU_GWD_PER_KG = {"low": 0.45, "central": 0.57, "high": 0.90}
HEU_GWD_PER_KG = 1.06
FAST_STARTUP_T_PU_PER_GWE = 10.0
CHINA_THORIUM_STARTUP_T = 380.0
# Coupled chronology (assumptions)
BUILD_START, BUILD_END = 2030, 2050                     # linear fleet construction
FAB_START, FAB_RAMP_END = 2030, 2035
FAB_CAP_T = {"United States": 20.0, "Russia": 40.0}    # t U-235/yr of qualified fuel from weapons material

# =============================================================================
# 4. Fuel-cycle prices (assumed round values, not quotations)
# =============================================================================
U3O8_USD_LB, CONV_USD_KGU, SWU_USD = 80.0, 60.0, 190.0
TAILS, FEED = 0.0025, 0.00711
DOWNBLEND_USD_PER_KG_HEU = 1000.0          # borne by seller
SEED_HANDLING_USD_PER_KG235 = 3000.0       # transport, qualification, safeguards; borne by seller
CN_FUEL_CYCLE_USD_MWHTH = 9.0              # China model HTR-PM fuel-cycle charge, applied to heat produced

# =============================================================================
# 5. Economics: harmonized national results (US$ bn/yr, 2050 screening year)
# =============================================================================
US_PETROLEUM = {"low": 475.04, "late2025": 676.27, "high": 1007.70}
US_COST = {"reference": 667.12, "transport_only": 663.81, "agri_net": 3.31, "target": 445.45}
CN_PETROLEUM = {"late2025": 400.20, "high": 547.03}
CN_COST = {"central": 322.28, "conservative": 400.20 - 10.89, "agri_separate": 7.77}
RU_PETROLEUM = 62.59
RU_COST = {"central": 82.77, "foak": 100.21, "p5": 55.99}
RU_EQUIPMENT_BN = 14.33
TRANSPORT = {
    "United States": dict(central=US_PETROLEUM["late2025"] - US_COST["reference"],
                          low=US_PETROLEUM["low"] - US_COST["reference"],
                          high=US_PETROLEUM["late2025"] - US_COST["target"],
                          ref_mt=3292.20, alt_mt=269.94,
                          basis="reference-cost pathway at late-2025 prices incl. US$3.31bn net agricultural methane program; cost target as upper case"),
    "China":         dict(central=CN_PETROLEUM["late2025"] - CN_COST["central"],
                          low=CN_PETROLEUM["late2025"] - CN_COST["conservative"],
                          high=CN_PETROLEUM["late2025"] - CN_COST["central"],
                          ref_mt=2074.35, alt_mt=131.17,
                          basis="evidence-constrained transport solution incl. vehicle ownership; separate agricultural program excluded; conservative case as lower case"),
    "Russia":        dict(central=RU_PETROLEUM - RU_COST["central"],
                          low=RU_PETROLEUM - RU_COST["foak"],
                          high=RU_PETROLEUM - RU_COST["p5"],
                          ref_mt=324.16, alt_mt=81.05,
                          basis="V17 owner-inclusive selected mix; first-of-a-kind HTGR as lower case"),
}
NUKE_SPEND = {"United States": 69.2, "China": 13.5, "Russia": 9.5}    # ICAN, 2025
WEAPON_SAVING_SHARE = {"none": 0.0, "central": 0.20, "high": 0.40}    # of 2025 spending at full reduction
DISMANTLE_COST_M_PER_WH = {"low": 0.2, "central": 0.5, "high": 2.0}
VERIFICATION_BN_YR = {"low": 0.2, "central": 0.5, "high": 1.0}
DISCOUNT = [0.03, 0.05, 0.07]
ADOPT = {"aligned": (2030, 2050), "delayed": (2035, 2055)}
HORIZON_EXT = list(range(2027, 2056))      # equal-horizon test for the delayed case

# =============================================================================
# 6. Petroleum exports (bounding proxies)
# =============================================================================
BRENT = {"2025 average": 69.0, "2026 average (EIA)": 97.0}
RU_EXPORT_COMBUSTION_MT = 269.02          # Russia V13/V17 export inventory, combustion only
RU_FREED_FALLBACK_MBD = 1.666
CHINA_CRUDE_IMPORTS_MBD = 11.6
PETROLEUM_SHARE = {"United States": 0.876, "China": 0.917}   # petroleum / (petroleum + gas) transport energy
COMBUSTION_SHARE_OF_WTW = 0.80            # tank-to-wheel share of well-to-wheel petroleum emissions (assumed)
DISPLACEMENT = {"full displacement": 0.0, "partial (50%)": 0.5, "additional consumption": 1.0}

# =============================================================================
# 7. Blast and famine screen
# =============================================================================
R5PSI_1MT_KM = 7.1
EARTH_LAND_KM2 = 148.9e6
BUILT_UP_KM2 = 0.0065 * (148.9e6 - 14.0e6 - 2.17e6)
MEAN_YIELD_KT = {"low": 100.0, "central": 200.0, "high": 400.0}
XIA_150TG_WEAPONS, XIA_5TG_WEAPONS = 4400, 100

# =============================================================================
# 8. Bargain design
# =============================================================================
BARGAIN_YEARS = (2027, 2050)     # payments start with the first verified reductions
SHARE_GRID = [0.15, 0.20, 0.25, 0.30, 0.35]
CONTRIBUTION_SHARE = 0.25     # headline: Russia gains in the central case with a margin for delays and costs
FUEL_PRICE_MULT = {"cost": 1.0, "scarcity": 1.5}
MC_DRAWS = 10000

# =============================================================================
# 9. Provenance of inherited national results
# =============================================================================
PROVENANCE = [
    dict(country="United States", study="U.S. transport decarbonization and agricultural methane mitigation: cost targets and resource constraints",
         repository="https://github.com/bcjohnjr/United-States-Nuclear-Renewable-Transportation-Decarbonization",
         commit="e450726111199d1f06bc307a5df0db01a16ca8bf", model_version="V9.17",
         file="US917_Evidence_Results.json", record="scenario central; late_2025 reference",
         value="combined_cost_bn 667.12 (transport 663.81 + agricultural net 3.31); petroleum 676.27; emissions 3,292.20 -> 269.94 Mt",
         boundary="nine 2050 service demands; partial lifecycle transport emissions; agricultural methane cost included, its emissions excluded",
         adjustment="reference-cost pathway used as central; 75% cost-progress target (445.45) as upper case; lowest petroleum price (475.04) as lower case"),
    dict(country="China", study="Petroleum-free transportation in China: costs, emissions and resource constraints",
         repository="https://github.com/bcjohnjr/China-Transportation-Decarbonization",
         commit="c16dde6010134379d513d0937c050205d31fb781", model_version="CN v1.7",
         file="cn17_cases.csv", record="case evidence_central (row 2); conservative (row 3)",
         value="transport_cost_bn 322.28 (energy 301.44 + vehicles 20.84); petroleum_late2025_bn 400.20; emissions 2,074.35 -> 131.17 Mt",
         boundary="all transport incl. bunkers; partial lifecycle; separate agricultural program (7.77) excluded",
         adjustment="none for central; conservative case (389.31 -> saving 10.89) as lower case"),
    dict(country="Russia", study="Petroleum-free transportation in Russia: chronological energy supply, carbon constraints and costs",
         repository="https://github.com/bcjohnjr/Russia-Decarbonization-Transportation",
         commit="a824947fb5e67c4a77d8a2f013770b7a3cf0083f", model_version="V17",
         file="README.md (V17 summary); owner_chronology_v15.csv; export_fuel_inventory_v12.csv",
         record="selected owner-inclusive mix",
         value="68.44 energy and delivery + 14.33 ownership = 82.77; petroleum 62.59; emissions 324.16 -> 81.05 Mt",
         boundary="domestic transport; partial lifecycle; owner-inclusive",
         adjustment="none for central; FOAK HTGR stress (100.21) as lower case; 5th-percentile cost (55.99) as upper case"),
]


# -----------------------------------------------------------------------------
def swu_value(x):
    return (2 * x - 1) * math.log(x / (1 - x))


def enriched_cost_per_kg(xp):
    f = (xp - TAILS) / (FEED - TAILS)
    swu = swu_value(xp) + (f - 1) * swu_value(TAILS) - f * swu_value(FEED)
    return f * (U3O8_USD_LB * 2.20462 * 1.17924 + CONV_USD_KGU) + swu * SWU_USD, f, swu


def value_per_kg235(xp):
    return enriched_cost_per_kg(xp)[0] / xp


def write_csv(name, rows):
    with open(name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def warheads(year, c):
    t0, t1, t2 = ARSENAL[c]["total"], PHASES[P1][c], PHASES[P2][c]
    if year < START_YEAR:
        return t0
    if year <= PHASE1_YEAR:
        return t0 + (t1 - t0) * (year - START_YEAR + 1) / (PHASE1_YEAR - START_YEAR + 1)
    if year <= PHASE2_YEAR:
        return t1 + (t2 - t1) * (year - PHASE1_YEAR) / (PHASE2_YEAR - PHASE1_YEAR)
    return t2


def reduction_fraction(year, c):
    """Share of the country's planned reduction completed by end of year; 0 if it makes no reduction."""
    t0, t2 = ARSENAL[c]["total"], PHASES[P2][c]
    if t0 == t2:
        return 0.0
    return (t0 - warheads(year, c)) / (t0 - t2)


def ramp(year, start, end):
    return min(1.0, max(0.0, (year - start + 1) / (end - start + 1)))


# -----------------------------------------------------------------------------
def material(heu=HEU_WEAPONS, pu=PU_WEAPONS, heu_wh=HEU_PER_WH, pu_wh=PU_PER_WH, hedge=HEDGE, enr=HEU_ENR):
    rows = []
    for c in C3:
        keep = PHASES[P2][c]
        elim = ARSENAL[c]["total"] - keep
        heu_new = max(0.0, heu[c] - keep * heu_wh * hedge[c] / 1000.0)
        pu_new = max(0.0, pu[c] - keep * pu_wh * hedge[c] / 1000.0)
        rows.append(dict(country=c, warheads_kept=keep, warheads_eliminated=elim,
                         heu_existing_t=EXISTING_HEU[c], heu_new_designated_t=heu_new,
                         heu_of_which_from_dismantlement_t=min(heu_new, elim * heu_wh / 1000.0),
                         heu_total_t=EXISTING_HEU[c] + heu_new,
                         u235_existing_t=EXISTING_HEU[c] * enr[c], u235_new_t=heu_new * enr[c],
                         u235_total_t=(EXISTING_HEU[c] + heu_new) * enr[c],
                         pu_existing_t=EXISTING_PU[c], pu_new_designated_t=pu_new,
                         pu_of_which_from_dismantlement_t=min(pu_new, elim * pu_wh / 1000.0),
                         pu_total_t=EXISTING_PU[c] + pu_new))
    return rows


def fleet_numbers():
    out = {}
    for c in C3:
        f = FLEET[c]
        gwd = f["gwt"] * f["cf"] * 365.0
        out[c] = dict(gwt=f["gwt"], gwd=gwd, u235_t_yr=gwd / f["gwd_per_kg235"] / 1000.0,
                      first_core_t=f["gwt"] * f["core_kg_per_mwt"])
    return out


# -----------------------------------------------------------------------------
def chronology(mat, fl, fab_scale=1.0, build_start=BUILD_START):
    """Coupled annual material balance.

    Each country's weapons U-235 is released as its warheads are retired (previously declared
    material in 2027). Fuel from weapons material is limited by national fabrication capacity.
    Priority: own first cores; for Russia, then China's first cores (seed sale); then own reloads.
    China holds no surplus; demand not met from weapons material is met from mined uranium.
    Returns annual rows and the seed deliveries to China (t U-235 by year).
    """
    m = {r["country"]: r for r in mat}
    pool = {c: 0.0 for c in C3}
    released_prev = {c: 0.0 for c in C3}
    rows, seed = [], {}
    tot_rel = tot_use = 0.0
    for y in YEARS:
        b, b0 = ramp(y, build_start, BUILD_END), ramp(y - 1, build_start, BUILD_END)
        core_dem = {c: (b - b0) * fl[c]["first_core_t"] for c in C3}
        rel_dem = {c: b0 * fl[c]["u235_t_yr"] for c in C3}
        row = {"year": y}
        use = {c: dict(core=0.0, reload=0.0) for c in C3}
        seed_y = 0.0
        for c in C3:
            rel = m[c]["u235_existing_t"] + m[c]["u235_new_t"] * reduction_fraction(y, c) if y >= START_YEAR else 0.0
            pool[c] += rel - released_prev[c]
            tot_rel += rel - released_prev[c]
            released_prev[c] = rel
            cap = FAB_CAP_T.get(c, 0.0) * fab_scale * (0.0 if y < FAB_START else ramp(y, FAB_START, FAB_RAMP_END))
            avail = min(pool[c], cap)
            q = min(avail, core_dem[c]); use[c]["core"] += q; avail -= q
            if c == "Russia":
                seed_y = min(avail, core_dem["China"]); avail -= seed_y
            q = min(avail, rel_dem[c]); use[c]["reload"] += q; avail -= q
            pool[c] -= use[c]["core"] + use[c]["reload"] + (seed_y if c == "Russia" else 0.0)
        use["China"]["core"] += seed_y
        seed[y] = seed_y
        tot_use += sum(use[c]["core"] + use[c]["reload"] for c in C3)
        for c in C3:
            row[f"warheads_{c}"] = round(warheads(y, c))
        row.update(dict(
            u235_released_cum_t=round(sum(released_prev.values()), 3),
            first_core_demand_t=round(sum(core_dem.values()), 3),
            first_core_from_weapons_t=round(sum(use[c]["core"] for c in C3), 3),
            reload_demand_t=round(sum(rel_dem.values()), 3),
            reload_from_weapons_t=round(sum(use[c]["reload"] for c in C3), 3),
            seed_to_china_t=round(seed_y, 3),
            russia_own_core_t=round(use["Russia"]["core"], 3),
            us_own_core_t=round(use["United States"]["core"], 3),
            mined_t=round(sum(core_dem.values()) + sum(rel_dem.values())
                          - sum(use[c]["core"] + use[c]["reload"] for c in C3), 3),
            unused_pool_t=round(sum(pool.values()), 3)))
        rows.append(row)
    assert abs(tot_rel - tot_use - sum(pool.values())) < 1e-6, "material balance does not close"
    return rows, seed


# -----------------------------------------------------------------------------
def positions(seed, case=None, years=None):
    """Annual pre-bargain positions (US$ bn): transport benefit + net weapons saving + seed trade.

    case keys: transport (dict country -> 2050 value), w_share, dism_m, verif_bn, adopt (start, end),
    price_mult, handling. Transport benefits are discounted annualized benefits of the national
    2050 screens, phased in with reactor construction; they are not investment cash flows.
    """
    k = dict(transport={c: TRANSPORT[c]["central"] for c in C3}, w_share=0.20, dism_m=0.5, verif_bn=0.5,
             adopt=ADOPT["aligned"], price_mult=1.0, handling=SEED_HANDLING_USD_PER_KG235, cn_credit=True)
    k.update(case or {})
    years = years or YEARS
    v_cn = value_per_kg235(FLEET["China"]["enr"])
    db = DOWNBLEND_USD_PER_KG_HEU / HEU_ENR["Russia"]
    out, trade = {}, {}
    for y in years:
        a = ramp(y, *k["adopt"])
        out[y] = {}
        for c in C3:
            frac = reduction_fraction(y, c)
            dism = (warheads(y - 1, c) - warheads(y, c)) * k["dism_m"] / 1000.0
            w = NUKE_SPEND[c] * k["w_share"] * frac - dism - k["verif_bn"] / 3.0
            out[y][c] = k["transport"][c] * a + w
        q = seed.get(y, 0.0) * 1000.0                            # kg U-235
        tr = dict(t=seed.get(y, 0.0), cn_avoided=(q * v_cn / 1e9 if k["cn_credit"] else 0.0), price=q * v_cn * k["price_mult"] / 1e9,
                  ru_cost=q * (db + k["handling"]) / 1e9, equip_cap=RU_EQUIPMENT_BN * a)
        out[y]["China"] += tr["cn_avoided"] - tr["price"]
        out[y]["Russia"] += tr["price"] - tr["ru_cost"]
        trade[y] = tr
    return out, trade


def disc(y, r):
    return 1.0 / (1 + r) ** (y - BASE_YEAR)


def bargain_terms(pos, r):
    """NPV without contributions and the discounted contribution base K (linear in share p).
    Contributions run over every year present in pos: 2027-2050, or 2027-2055 in the horizon tests,
    where the agreement itself is extended through 2055. Pre-contribution positions already include
    the seed-fuel trade, so "before" means before compensatory transfers, not before any agreement."""
    yrs = sorted(pos)
    npv0 = {c: sum(pos[y][c] * disc(y, r) for y in yrs) for c in C3}
    k_us = sum(max(0.0, pos[y]["United States"]) * disc(y, r) for y in yrs if y >= BARGAIN_YEARS[0])
    k_cn = sum(max(0.0, pos[y]["China"]) * disc(y, r) for y in yrs if y >= BARGAIN_YEARS[0])
    return npv0, k_us, k_cn


def npv_at(pos, r, p):
    npv0, k_us, k_cn = bargain_terms(pos, r)
    return {"United States": npv0["United States"] - p * k_us, "China": npv0["China"] - p * k_cn,
            "Russia": npv0["Russia"] + p * (k_us + k_cn)}


def breakeven(pos, r):
    npv0, k_us, k_cn = bargain_terms(pos, r)
    if npv0["Russia"] >= 0:
        return 0.0
    if k_us + k_cn <= 0:
        return None
    p = -npv0["Russia"] / (k_us + k_cn)
    return p if p <= 1.0 else None


def ledger(pos, trade, p):
    rows, after = [], {y: dict(pos[y]) for y in YEARS}
    for y in YEARS:
        if BARGAIN_YEARS[0] <= y <= BARGAIN_YEARS[1]:
            pay_us = p * max(0.0, pos[y]["United States"])
            pay_cn = p * max(0.0, pos[y]["China"])
            equip = min(pay_cn, trade[y]["equip_cap"])
            after[y]["United States"] -= pay_us
            after[y]["China"] -= pay_cn
            after[y]["Russia"] += pay_us + pay_cn
            rows += [dict(year=y, payer="United States", recipient="Russia", item="payment for verified reductions",
                          usd_bn=pay_us, kind="transfer"),
                     dict(year=y, payer="China", recipient="Russia", item="equipment price discount (export subsidy)",
                          usd_bn=equip, kind="transfer"),
                     dict(year=y, payer="China", recipient="Russia", item="cash credit beyond equipment premium",
                          usd_bn=pay_cn - equip, kind="transfer")]
        t = trade[y]
        if t["t"] > 0:
            rows += [dict(year=y, payer="China", recipient="Russia", item="seed fuel purchase", usd_bn=t["price"], kind="transfer"),
                     dict(year=y, payer="(outside)", recipient="China", item="avoided first-core feedstock purchase",
                          usd_bn=t["cn_avoided"], kind="real resource saving"),
                     dict(year=y, payer="Russia", recipient="(outside)", item="downblending, handling and safeguards",
                          usd_bn=t["ru_cost"], kind="real resource cost")]
    return rows, after


# -----------------------------------------------------------------------------
def material_monte_carlo(rng, n=MC_DRAWS):
    res = {k: [] for k in ["heu_total_t", "u235_total_t", "pu_total_t", "first_core_share",
                           "years_operation", "ru_tradable_share_cn_cores"]}
    fl = fleet_numbers()
    first = sum(fl[c]["first_core_t"] for c in C3)
    gwd = sum(fl[c]["gwd"] for c in C3)
    draws = []
    for _ in range(n):
        heu = {"United States": 361.0, "Russia": rng.uniform(552, 792), "China": rng.uniform(11, 17)}
        pu = {"United States": 38.4, "Russia": rng.uniform(80, 96), "China": rng.uniform(2.3, 3.5)}
        enr = {"United States": rng.uniform(0.60, 0.93), "Russia": rng.uniform(0.85, 0.93), "China": rng.uniform(0.85, 0.93)}
        hedge = {"United States": rng.uniform(1, 2), "Russia": rng.uniform(1, 2), "China": 1.0}
        m = material(heu, pu, rng.uniform(15, 35), rng.uniform(3, 5), hedge, enr)
        u = sum(r["u235_total_t"] for r in m)
        p = sum(r["pu_total_t"] for r in m)
        e = u * 1000 * rng.uniform(1.0, 1.1) + p * 1000 * rng.uniform(0.45, 0.90)
        ru = [r for r in m if r["country"] == "Russia"][0]["u235_total_t"]
        res["heu_total_t"].append(sum(r["heu_total_t"] for r in m))
        res["u235_total_t"].append(u)
        res["pu_total_t"].append(p)
        res["first_core_share"].append(first / u)
        res["years_operation"].append(e / gwd)
        res["ru_tradable_share_cn_cores"].append(max(0, ru - fl["Russia"]["first_core_t"]) / fl["China"]["first_core_t"])
        draws.append(m)
    return res, draws


def tri(rng, lo, mode, hi):
    return float(rng.triangular(lo, mode, hi)) if hi > lo else float(mode)


def economic_monte_carlo(rng, mat_draws, fl, r=0.05):
    """Coupled uncertainty: each draw reruns the chronology and economics."""
    out = {"p_star": [], "ru_npv": {p: [] for p in SHARE_GRID}, "all_gain": {p: 0 for p in SHARE_GRID},
           "ru_npv0": [], "seed_t": [], "first_core_cov": [], "us_neg": 0, "cn_neg": 0}
    for m in mat_draws:
        fab = rng.uniform(0.5, 1.5)
        bstart = int(rng.integers(2030, 2034))
        adopt_start = bstart + int(rng.integers(0, 4))
        case = dict(transport={c: tri(rng, TRANSPORT[c]["low"], TRANSPORT[c]["central"], TRANSPORT[c]["high"]) for c in C3},
                    w_share=rng.uniform(0.0, 0.4), dism_m=rng.uniform(0.2, 2.0), verif_bn=rng.uniform(0.2, 1.0),
                    adopt=(adopt_start, adopt_start + 20), price_mult=rng.uniform(1.0, 1.5),
                    handling=rng.uniform(1000.0, 6000.0))
        ch, seed = chronology(m, fl, fab, bstart)
        pos, _ = positions(seed, case)
        npv0, k_us, k_cn = bargain_terms(pos, r)
        p = breakeven(pos, r)
        out["p_star"].append(np.nan if p is None else p)
        out["ru_npv0"].append(npv0["Russia"])
        out["us_neg"] += int(npv0["United States"] <= 0)
        out["cn_neg"] += int(npv0["China"] <= 0)
        out["seed_t"].append(sum(seed.values()))
        out["first_core_cov"].append(sum(x["first_core_from_weapons_t"] for x in ch) / sum(x["first_core_demand_t"] for x in ch))
        for s in SHARE_GRID:
            v = {"United States": npv0["United States"] - s * k_us, "China": npv0["China"] - s * k_cn,
                 "Russia": npv0["Russia"] + s * (k_us + k_cn)}
            out["ru_npv"][s].append(v["Russia"])
            out["all_gain"][s] += int(all(v[c] > 0 for c in C3))
    return out


# -----------------------------------------------------------------------------
def russia_freed():
    try:
        mbd = val = 0.0
        with open("export_fuel_inventory_v12.csv") as fh:
            for r in csv.DictReader(fh):
                mbd += float(r["freed_million_bbl_day"])
                val += float(r["freed_million_bbl"]) * float(r["FOB_Sep2025_USD_bbl"]) / 1000.0
        return mbd, val
    except FileNotFoundError:
        return RU_FREED_FALLBACK_MBD, None


def main():
    S = {}
    rng = np.random.default_rng(SEED)

    # ---- arsenals ----
    write_csv("DtD_T1_arsenals.csv", [{"country": c, **ARSENAL[c], **{p: PHASES[p][c] for p in PHASES}} for c in C3])
    tot = sum(ARSENAL[c]["total"] for c in C3)
    S["share_inventory"] = tot / WORLD_TOTAL
    S["share_stockpile"] = sum(ARSENAL[c]["stockpile"] for c in C3) / WORLD_STOCKPILE
    for p in PHASES:
        S[p] = {"total": sum(PHASES[p].values()), "cut": 1 - sum(PHASES[p].values()) / tot,
                "eliminated": tot - sum(PHASES[p].values())}
    S["dismantle_rate_needed"] = {c: {"phase1_per_yr": (ARSENAL[c]["total"] - PHASES[P1][c]) / (PHASE1_YEAR - START_YEAR + 1),
                                      "phase2_per_yr": (PHASES[P1][c] - PHASES[P2][c]) / (PHASE2_YEAR - PHASE1_YEAR)} for c in C3}

    # ---- material ----
    mat = material()
    write_csv("DtD_T2_material_categories.csv", [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in mat])
    S["material"] = {k: sum(r[k] for r in mat) for k in mat[0] if k != "country"}
    ru = [r for r in mat if r["country"] == "Russia"][0]
    S["material_russia_share"] = {"heu": ru["heu_total_t"] / S["material"]["heu_total_t"],
                                  "pu": ru["pu_total_t"] / S["material"]["pu_total_t"],
                                  "warheads_eliminated": (ARSENAL["Russia"]["total"] - PHASES[P2]["Russia"]) / S[P2]["eliminated"]}

    # ---- fleets and energy ----
    fl = fleet_numbers()
    u235 = S["material"]["u235_total_t"] * 1000
    pu = S["material"]["pu_total_t"] * 1000
    gwd = sum(fl[c]["gwd"] for c in C3)
    S["fleet"] = {"gwt": sum(fl[c]["gwt"] for c in C3), "gwd_yr": gwd, "twh_th_yr": gwd * 24 / 1000,
                  "u235_t_yr": sum(fl[c]["u235_t_yr"] for c in C3), "first_core_t": sum(fl[c]["first_core_t"] for c in C3),
                  "first_core_by_country": {c: fl[c]["first_core_t"] for c in C3}}
    e_heu = u235 * HEU_GWD_PER_KG
    e_pu = {k: pu * v for k, v in PU_GWD_PER_KG.items()}
    S["energy"] = {"heu_twh_th": e_heu * 24 / 1000, "heu_twh_e_40pct": e_heu * 24 / 1000 * 0.40,
                   "pu_twh_th": {k: v * 24 / 1000 for k, v in e_pu.items()}}
    S["years_operation_at_cf"] = {k: (e_heu + v) / gwd for k, v in e_pu.items()}
    S["years_operation_russia_capped"] = (e_heu + e_pu["central"]) / (gwd - fl["Russia"]["gwd"] + RUSSIA_ENVELOPE_GWT * 0.90 * 365)
    S["first_core_share_of_u235"] = S["fleet"]["first_core_t"] * 1000 / u235
    S["thorium_alt"] = {"china_startup_t": CHINA_THORIUM_STARTUP_T, "share_of_u235": CHINA_THORIUM_STARTUP_T * 1000 / u235,
                        "fast_gwe_from_pu": pu / 1000 / FAST_STARTUP_T_PU_PER_GWE}
    write_csv("DtD_T3_fleet_fuel.csv", [dict(country=c, design=FLEET[c]["design"], gwt=round(fl[c]["gwt"], 2), cf=FLEET[c]["cf"],
                                             gwd_yr=round(fl[c]["gwd"]), u235_t_yr=round(fl[c]["u235_t_yr"], 2),
                                             first_core_t=round(fl[c]["first_core_t"], 1)) for c in C3])
    S["fuel_value_usd_per_kg235"] = {f"{x*100:.2f}%": value_per_kg235(x) for x in (0.085, 0.155, 0.1975)}
    hk, hf, hs = enriched_cost_per_kg(0.1975)
    S["haleu"] = {"usd_per_kg": hk, "haleu_t": u235 / 1000 / 0.1975, "value_bn": u235 / 0.1975 * hk / 1e9,
                  "natu_t": u235 / 0.1975 * hf / 1000, "swu_million": u235 / 0.1975 * hs / 1e6}
    S["cn_fuel_cycle_usd_per_kg235_equiv"] = CN_FUEL_CYCLE_USD_MWHTH * FLEET["China"]["gwd_per_kg235"] * 24000

    # ---- coupled chronology and economics: central ----
    chron, seed = chronology(mat, fl)
    write_csv("DtD_T8_chronology.csv", chron)
    S["chronology"] = {
        "first_core_demand_t": sum(r["first_core_demand_t"] for r in chron),
        "first_core_from_weapons_t": sum(r["first_core_from_weapons_t"] for r in chron),
        "reload_from_weapons_t": sum(r["reload_from_weapons_t"] for r in chron),
        "seed_to_china_t": sum(seed.values()),
        "china_first_core_coverage": sum(seed.values()) / fl["China"]["first_core_t"],
        "russia_own_core_t": sum(r["russia_own_core_t"] for r in chron),
        "us_own_core_t": sum(r["us_own_core_t"] for r in chron),
        "mined_t": sum(r["mined_t"] for r in chron),
        "unused_2050_t": chron[-1]["unused_pool_t"]}
    S["chronology"]["first_core_coverage"] = S["chronology"]["first_core_from_weapons_t"] / S["chronology"]["first_core_demand_t"]

    # ---- harmonized transport ----
    write_csv("DtD_T5_harmonized.csv", [dict(country=c, central_bn=round(TRANSPORT[c]["central"], 2), low_bn=round(TRANSPORT[c]["low"], 2),
                                             high_bn=round(TRANSPORT[c]["high"], 2), ref_mt=TRANSPORT[c]["ref_mt"],
                                             alt_mt=TRANSPORT[c]["alt_mt"],
                                             avoided_mt=round(TRANSPORT[c]["ref_mt"] - TRANSPORT[c]["alt_mt"], 2),
                                             basis=TRANSPORT[c]["basis"]) for c in C3])
    S["transport"] = {c: {k: TRANSPORT[c][k] for k in ("central", "low", "high")} for c in C3}
    S["transport_total"] = {k: sum(TRANSPORT[c][k] for c in C3) for k in ("central", "low", "high")}
    S["avoided_mt"] = {c: TRANSPORT[c]["ref_mt"] - TRANSPORT[c]["alt_mt"] for c in C3}
    S["avoided_total_mt"] = sum(S["avoided_mt"].values())
    pos_c, trade_c = positions(seed)
    S["weapons_2050"] = {}
    for k in WEAPON_SAVING_SHARE:
        p_, _ = positions({y: 0.0 for y in YEARS}, dict(w_share=WEAPON_SAVING_SHARE[k], transport={c: 0.0 for c in C3}))
        S["weapons_2050"][k] = p_[2050]

    # ---- cases ----
    tr_c = {c: TRANSPORT[c]["central"] for c in C3}
    cases = {
        "central": (dict(), {}),
        "scarcity_price": (dict(price_mult=1.5), {}),
        "us_cost_target": (dict(transport={**tr_c, "United States": TRANSPORT["United States"]["high"]}), {}),
        "no_weapons_saving": (dict(w_share=0.0), {}),
        "russia_foak": (dict(transport={**tr_c, "Russia": TRANSPORT["Russia"]["low"]}), {}),
        "delayed_adoption": (dict(adopt=ADOPT["delayed"]), {"build_start": 2033}),
        "half_fabrication": (dict(), {"fab_scale": 0.5}),
        "china_conservative": (dict(transport={**tr_c, "China": TRANSPORT["China"]["low"]}), {}),
        "adverse": (dict(transport={c: TRANSPORT[c]["low"] for c in C3}, w_share=0.0, dism_m=2.0, verif_bn=1.0,
                         adopt=ADOPT["delayed"]), {"build_start": 2033, "fab_scale": 0.5}),
        "china_no_fuel_credit": (dict(cn_credit=False), {}),
        "transport_only_boundary": (dict(transport={**tr_c, "United States": US_PETROLEUM["late2025"] - US_COST["transport_only"]}), {}),
        "integrated_boundary": (dict(transport={**tr_c, "China": CN_PETROLEUM["late2025"] - CN_COST["central"] - CN_COST["agri_separate"]}), {}),
        "central_to_2055": (dict(), {"years": HORIZON_EXT}),
        "delayed_to_2055": (dict(adopt=ADOPT["delayed"]), {"build_start": 2033, "years": HORIZON_EXT}),
    }
    S["cases"], rows7, grids = {}, [], {}
    for name, (kw, chkw) in cases.items():
        chkw = dict(chkw)
        yrs = chkw.pop("years", None)
        _, sd = chronology(mat, fl, **chkw)
        pos, _ = positions(sd, kw, yrs)
        S["cases"][name] = {}
        for r in DISCOUNT:
            npv0, k_us, k_cn = bargain_terms(pos, r)
            be = breakeven(pos, r)
            ent = {"npv_before": npv0, "breakeven": be, "seed_t": sum(sd.values()),
                   "npv_after": {f"{s:.2f}": npv_at(pos, r, s) for s in SHARE_GRID}}
            S["cases"][name][f"r{int(r*100)}"] = ent
            for s in SHARE_GRID:
                a = ent["npv_after"][f"{s:.2f}"]
                rows7.append(dict(case=name, discount=r, share=s, **{f"npv_before_{c}": round(npv0[c], 2) for c in C3},
                                  **{f"npv_after_{c}": round(a[c], 2) for c in C3},
                                  breakeven_share=None if be is None else round(be, 4)))
        grids[name] = [(s, npv_at(pos, 0.05, s)["Russia"]) for s in np.linspace(0, 0.40, 41)]
    write_csv("DtD_T7_npv.csv", rows7)
    S["grids"] = {k: grids[k] for k in ("central", "russia_foak", "no_weapons_saving", "delayed_adoption", "us_cost_target")}

    # ---- ledger at headline share ----
    led, after = ledger(pos_c, trade_c, CONTRIBUTION_SHARE)
    write_csv("DtD_T6_ledger.csv", [{**l, "usd_bn": round(l["usd_bn"], 4)} for l in led])
    S["ledger_totals_bn"] = {}
    for l in led:
        k = f'{l["payer"]} -> {l["recipient"]}: {l["item"]}'
        S["ledger_totals_bn"][k] = S["ledger_totals_bn"].get(k, 0.0) + l["usd_bn"]
    S["annual_2050"] = {"before": pos_c[2050], "after": after[2050]}
    S["russia_negative_years_after"] = [y for y in YEARS if after[y]["Russia"] < -1e-9]
    S["russia_cum_before"] = {y: sum(pos_c[k]["Russia"] for k in YEARS if k <= y) for y in YEARS}
    S["russia_cum_after"] = {y: sum(after[k]["Russia"] for k in YEARS if k <= y) for y in YEARS}
    S["seed_revenue_bn"] = {"price": sum(t["price"] for t in trade_c.values()),
                            "ru_cost": sum(t["ru_cost"] for t in trade_c.values())}
    for y in YEARS:                     # money balance: transfers net to zero
        tr = [l for l in led if l["year"] == y and l["kind"] != "transfer"]
        real = sum(l["usd_bn"] for l in tr if l["recipient"] == "China") - sum(l["usd_bn"] for l in tr if l["payer"] == "Russia")
        no_trade = trade_c[y]["cn_avoided"] - trade_c[y]["price"] + trade_c[y]["price"] - trade_c[y]["ru_cost"]
        assert abs(sum(after[y].values()) - sum(pos_c[y].values())) < 1e-9, f"transfers do not net to zero in {y}"
        assert abs(real - no_trade) < 1e-9, f"real resource terms inconsistent in {y}"
    assert abs(S["share_inventory"] - 11082 / 12187) < 1e-12
    assert S["chronology"]["seed_to_china_t"] <= ru["u235_total_t"] - S["chronology"]["russia_own_core_t"] + 1e-9

    # ---- Monte Carlo: material, then coupled economics ----
    res, draws = material_monte_carlo(rng)
    S["montecarlo"] = {k: {"p5": float(np.percentile(v, 5)), "p50": float(np.percentile(v, 50)),
                           "p95": float(np.percentile(v, 95))} for k, v in res.items()}
    emc = economic_monte_carlo(rng, draws, fl)
    ps = np.array(emc["p_star"])
    S["mc_econ"] = {
        "p_star_feasible_share": float(np.mean(~np.isnan(ps))),
        "p_star": {q: float(np.nanpercentile(ps, q)) for q in (5, 25, 50, 75, 95)},
        "ru_npv0": {q: float(np.percentile(emc["ru_npv0"], q)) for q in (5, 50, 95)},
        "ru_npv": {f"{s:.2f}": {q: float(np.percentile(emc["ru_npv"][s], q)) for q in (5, 50, 95)} for s in SHARE_GRID},
        "ru_gain_share": {f"{s:.2f}": float(np.mean(np.array(emc["ru_npv"][s]) > 0)) for s in SHARE_GRID},
        "all_gain_share": {f"{s:.2f}": emc["all_gain"][s] / MC_DRAWS for s in SHARE_GRID},
        "seed_t": {q: float(np.percentile(emc["seed_t"], q)) for q in (5, 50, 95)},
        "us_loses_share": emc["us_neg"] / MC_DRAWS, "cn_loses_share": emc["cn_neg"] / MC_DRAWS,
        "first_core_cov": {q: float(np.percentile(emc["first_core_cov"], q)) for q in (5, 50, 95)}}
    mc_rows = [dict(quantity=k, p5=round(v["p5"], 3), p50=round(v["p50"], 3), p95=round(v["p95"], 3)) for k, v in S["montecarlo"].items()]
    mc_rows += [dict(quantity="breakeven_share", p5=round(S["mc_econ"]["p_star"][5], 4), p50=round(S["mc_econ"]["p_star"][50], 4),
                     p95=round(S["mc_econ"]["p_star"][95], 4)),
                dict(quantity="seed_to_china_t", p5=round(S["mc_econ"]["seed_t"][5], 2), p50=round(S["mc_econ"]["seed_t"][50], 2),
                     p95=round(S["mc_econ"]["seed_t"][95], 2)),
                dict(quantity="first_core_coverage", p5=round(S["mc_econ"]["first_core_cov"][5], 3),
                     p50=round(S["mc_econ"]["first_core_cov"][50], 3), p95=round(S["mc_econ"]["first_core_cov"][95], 3))]
    for s in SHARE_GRID:
        q = S["mc_econ"]["ru_npv"][f"{s:.2f}"]
        mc_rows.append(dict(quantity=f"russia_npv_at_{int(s*100)}pct", p5=round(q[5], 2), p50=round(q[50], 2), p95=round(q[95], 2)))
    write_csv("DtD_T9_montecarlo.csv", mc_rows)

    # ---- exports (bounding) ----
    ex = []
    S["export_E_mt"], S["export_breakeven"] = {}, {}
    for c in C3:
        A = S["avoided_mt"][c]
        E = RU_EXPORT_COMBUSTION_MT if c == "Russia" else TRANSPORT[c]["ref_mt"] * PETROLEUM_SHARE[c] * COMBUSTION_SHARE_OF_WTW
        S["export_E_mt"][c] = E
        S["export_breakeven"][c] = min(1.0, A / E)
        for nm, f in DISPLACEMENT.items():
            for x in (0.25, 0.5, 1.0):
                ex.append(dict(country=c, scenario=nm, exported_share=x, avoided_domestic_mt=round(A, 1),
                               export_combustion_bound_mt=round(E, 1), global_net_avoided_mt=round(A - f * x * E, 1)))
    write_csv("DtD_T10_exports.csv", ex)
    mbd, fob = russia_freed()
    S["oil"] = {"value_per_mbd_bn": {k: v * 365 / 1000 for k, v in BRENT.items()},
                "china_import_bill_bn": {k: CHINA_CRUDE_IMPORTS_MBD * v * 365 / 1000 for k, v in BRENT.items()},
                "russia_freed_mbd": mbd, "russia_fob_value_bn": fob}

    # ---- blast and famine ----
    t4 = []
    for name, n in (("2026 military stockpiles", sum(ARSENAL[c]["stockpile"] for c in C3)),
                    ("Phase I", S[P1]["total"]), ("Phase II", S[P2]["total"])):
        for k, yk in MEAN_YIELD_KT.items():
            rr = R5PSI_1MT_KM * (yk / 1000) ** (1 / 3)
            a = n * math.pi * rr * rr
            t4.append(dict(scenario=name, warheads=n, mean_yield_kt=yk, area_km2=round(a),
                           share_earth_land=round(a / EARTH_LAND_KM2, 5), multiple_built_up=round(a / BUILT_UP_KM2, 2),
                           weapons_vs_5Tg_scenario=round(n / XIA_5TG_WEAPONS, 1),
                           weapons_vs_150Tg_scenario=round(n / XIA_150TG_WEAPONS, 2)))
    write_csv("DtD_T4_blast_and_famine.csv", t4)
    write_csv("DtD_T11_provenance.csv", PROVENANCE)

    with open("DtD_summary.json", "w") as fh:
        json.dump(S, fh, indent=1, default=float)
    figures(S, mat, chron)
    print(json.dumps({k: S[k] for k in ("chronology", "annual_2050", "mc_econ", "seed_revenue_bn")}, indent=1, default=float))
    print({n: {k: v["breakeven"] for k, v in S["cases"][n].items()} for n in S["cases"]})


# =============================================================================
# Figures - no text drawn on data marks; legends outside or in empty space
# =============================================================================
COL = {"United States": "#257de0", "Russia": "#f47230", "China": "#00b894"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#666666", "axes.grid": True,
                     "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "svg.hashsalt": "dtd", "path.simplify": True})


def save(fig, stem):
    fig.savefig(stem + ".png", dpi=300, bbox_inches="tight", metadata={"Software": None})
    fig.savefig(stem + ".tif", dpi=600, bbox_inches="tight", pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def figures(S, mat, chron):
    # Fig 1
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    bottoms = np.zeros(3)
    for c in C3:
        v = np.array([ARSENAL[c]["total"], PHASES[P1][c], PHASES[P2][c]], float)
        ax.bar(range(3), v, bottom=bottoms, width=0.55, color=COL[c], label=c, edgecolor="white", linewidth=1)
        bottoms += v
    ax.axhline(XIA_150TG_WEAPONS, color="#191919", lw=1, ls="--", label="Weapons in modeled U.S.-Russia war scenario (150 Tg soot)")
    ax.axhline(XIA_5TG_WEAPONS, color="#666666", lw=1, ls=":", label="Weapons in modeled regional war scenario (5 Tg soot)")
    ax.set_xticks(range(3)); ax.set_xticklabels(["Jan 2026", "Phase I\n(2035)", "Phase II\n(2045)"])
    ax.set_ylabel("Warheads, three nations combined")
    ax.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1))
    save(fig, "Fig1_Arsenals")

    # Fig 2
    mc = S["montecarlo"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 3.1), gridspec_kw={"width_ratios": [1.1, 1]})
    xs = np.arange(3)
    bot_h, bot_p = np.zeros(3), np.zeros(3)
    for key, lab, col in [("existing", "Previously declared excess", "#444444"),
                          ("dism", "Recovered from dismantled warheads", "#8a8a8a"),
                          ("other", "Other newly designated stock", "#c8c8c8")]:
        vh, vp = [], []
        for c in C3:
            r = [m for m in mat if m["country"] == c][0]
            if key == "existing":
                vh.append(r["heu_existing_t"]); vp.append(r["pu_existing_t"])
            elif key == "dism":
                vh.append(r["heu_of_which_from_dismantlement_t"]); vp.append(r["pu_of_which_from_dismantlement_t"])
            else:
                vh.append(r["heu_new_designated_t"] - r["heu_of_which_from_dismantlement_t"])
                vp.append(r["pu_new_designated_t"] - r["pu_of_which_from_dismantlement_t"])
        a.bar(xs - 0.2, vh, 0.36, bottom=bot_h, color=col, label=lab, edgecolor="white", linewidth=0.8)
        a.bar(xs + 0.2, vp, 0.36, bottom=bot_p, color=col, edgecolor="white", linewidth=0.8, hatch="///")
        bot_h += vh; bot_p += vp
    a.errorbar(xs[1] - 0.2, bot_h[1], yerr=HEU_UNC["Russia"], color="#191919", lw=0.8, capsize=2)
    a.set_xticks(xs); a.set_xticklabels(C3)
    a.set_ylabel("t (left bar HEU, hatched bar plutonium)")
    a.set_title("A  Material categories after Phase II", loc="left", fontsize=8)
    a.legend(frameon=False, fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    e = S["energy"]
    vals = [e["heu_twh_th"], e["pu_twh_th"]["central"], S["fleet"]["twh_th_yr"]]
    b.barh(range(3), vals, color=["#6a4ce2", "#ee7fac", "#666666"], height=0.6)
    u = mc["u235_total_t"]
    k = HEU_GWD_PER_KG * 24
    b.errorbar(vals[0], 0, xerr=[[vals[0] - u["p5"] * k], [u["p95"] * k - vals[0]]], color="#191919", lw=0.8, capsize=2)
    b.errorbar(vals[1], 1, xerr=[[vals[1] - e["pu_twh_th"]["low"]], [e["pu_twh_th"]["high"] - vals[1]]], color="#191919", lw=0.8, capsize=2)
    b.set_yticks(range(3)); b.set_yticklabels(["Surplus HEU\n(downblended)", "Surplus plutonium\n(MOX)", "Annual fleet\nheat demand"], fontsize=7)
    b.invert_yaxis()
    b.set_xlabel("Thermal energy (TWh$_{th}$); whiskers 5-95% or yield range")
    b.set_title("B  Potential energy, before fuel qualification", loc="left", fontsize=8)
    fig.tight_layout(); save(fig, "Fig2_Fissile_Fuel")

    # Fig 3
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 3.0))
    for i, c in enumerate(C3):
        t = TRANSPORT[c]
        a.bar(i, t["central"], 0.5, color=COL[c])
        a.errorbar(i, t["central"], yerr=[[t["central"] - t["low"]], [t["high"] - t["central"]]], color="#191919", lw=0.8, capsize=3)
    a.axhline(0, color="#666666", lw=0.6)
    a.set_xticks(range(3)); a.set_xticklabels(C3)
    a.set_ylabel("Transport saving vs petroleum, US$ bn/yr (2050)")
    a.set_title("A  Harmonized basis: reference costs", loc="left", fontsize=8)
    for i, c in enumerate(C3):
        b.bar(i - 0.2, TRANSPORT[c]["ref_mt"], 0.38, color=COL[c], alpha=0.45)
        b.bar(i + 0.2, TRANSPORT[c]["alt_mt"], 0.38, color=COL[c])
    b.set_xticks(range(3)); b.set_xticklabels(C3)
    b.set_ylabel("Mt CO$_2$e/yr (transport, partial lifecycle)")
    b.set_title("B  Transport emissions, 2050 screens", loc="left", fontsize=8)
    b.legend(handles=[Patch(color="#888888", alpha=0.45, label="Continued petroleum"),
                      Patch(color="#888888", label="Petroleum-free system")], frameon=False, fontsize=7)
    fig.tight_layout(); save(fig, "Fig3_Economics")

    # Fig 4
    bc = S["cases"]["central"]["r5"]
    aft = bc["npv_after"][f"{CONTRIBUTION_SHARE:.2f}"]
    fig, (a, b, c3) = plt.subplots(1, 3, figsize=(7.8, 2.9), gridspec_kw={"width_ratios": [1, 1.15, 1]})
    for i, c in enumerate(C3):
        a.bar(i - 0.2, bc["npv_before"][c], 0.38, color=COL[c], alpha=0.45)
        a.bar(i + 0.2, aft[c], 0.38, color=COL[c])
    a.axhline(0, color="#666666", lw=0.6)
    a.set_xticks(range(3)); a.set_xticklabels(["U.S.", "Russia", "China"])
    a.set_ylabel("NPV 2027-2050 at 5%, US$ bn")
    a.set_title(f"A  Positions, {CONTRIBUTION_SHARE:.0%} share", loc="left", fontsize=8)
    a.legend(handles=[Patch(color="#888888", alpha=0.45, label="Before compensatory transfers"), Patch(color="#888888", label="After compensatory transfers")],
             frameon=False, fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1)
    styles = {"central": ("-", "Central"),
              "no_weapons_saving": (":", "No weapons saving"), "delayed_adoption": ((0, (5, 1, 1, 1)), "Delayed build"),
              "russia_foak": ("--", "Russian FOAK reactors")}
    for nm, (ls, lab) in styles.items():
        g = S["grids"][nm]
        b.plot([s * 100 for s, _ in g], [v for _, v in g], ls=ls, color=COL["Russia"], lw=1.4, label=lab)
    b.axhline(0, color="#666666", lw=0.6)
    b.set_xlim(0, 40); b.set_ylim(-180, 160)
    b.set_xlabel("Equal contribution share (%)")
    b.set_ylabel("Russian NPV at 5%, US$ bn")
    b.set_title("B  Russian break-even", loc="left", fontsize=8)
    b.legend(frameon=False, fontsize=6.2, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    sh = [s * 100 for s in SHARE_GRID]
    c3.plot(sh, [S["mc_econ"]["ru_gain_share"][f"{s:.2f}"] * 100 for s in SHARE_GRID], color=COL["Russia"], lw=1.6, marker="o", ms=3,
            label="Russia gains")
    c3.plot(sh, [S["mc_econ"]["all_gain_share"][f"{s:.2f}"] * 100 for s in SHARE_GRID], color="#191919", lw=1.6, marker="s", ms=3,
            label="All three gain")
    c3.set_ylim(0, 100); c3.set_xticks(sh)
    c3.set_xlabel("Equal contribution share (%)")
    c3.set_ylabel("Share of 10,000 draws (%)")
    c3.set_title("C  Under uncertainty", loc="left", fontsize=8)
    c3.legend(frameon=False, fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)
    fig.tight_layout(); save(fig, "Fig4_Bargain")

    # Fig 5
    yrs = [r["year"] for r in chron]
    fig, (a, b, c3) = plt.subplots(1, 3, figsize=(7.6, 2.8))
    a.plot(yrs, [sum(r[f"warheads_{c}"] for c in C3) for r in chron], color="#191919", lw=1.6)
    a.set_ylabel("Warheads, three nations")
    a.set_title("A  Disarmament", loc="left", fontsize=8)
    b.plot(yrs, np.cumsum([r["first_core_demand_t"] for r in chron]), color="#666666", lw=1.4, label="First-core demand")
    b.plot(yrs, np.cumsum([r["first_core_from_weapons_t"] for r in chron]), color="#6a4ce2", lw=1.8, label="First cores from weapons material")
    b.plot(yrs, np.cumsum([r["seed_to_china_t"] for r in chron]), color=COL["China"], lw=1.4, ls="--", label="of which Russian seed to China")
    b.plot(yrs, np.cumsum([r["reload_from_weapons_t"] for r in chron]), color="#6a4ce2", lw=1.2, ls=":", label="Reloads from weapons material")
    b.set_ylabel("U-235 (t, cumulative)")
    b.set_title("B  Fuel and reactor build", loc="left", fontsize=8)
    b.legend(frameon=False, fontsize=6.3, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1)
    c3.plot(yrs, [S["russia_cum_before"][y] for y in yrs], color=COL["Russia"], lw=1.4, alpha=0.5, label="Before compensatory transfers")
    c3.plot(yrs, [S["russia_cum_after"][y] for y in yrs], color=COL["Russia"], lw=1.8, label=f"After transfers ({CONTRIBUTION_SHARE:.0%} share)")
    c3.axhline(0, color="#666666", lw=0.6)
    c3.set_ylabel("Russia, cumulative US$ bn (undiscounted)")
    c3.set_title("C  Russian finances", loc="left", fontsize=8)
    c3.legend(frameon=False, fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1)
    for ax_ in (a, b, c3):
        ax_.set_xticks([2030, 2040, 2050])
    fig.tight_layout(); save(fig, "Fig5_Roadmap")


if __name__ == "__main__":
    main()

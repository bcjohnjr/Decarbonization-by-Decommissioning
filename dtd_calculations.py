"""Decarbonization through decommissioning - calculation script (release DtD v1.3).

Repository: https://github.com/bcjohnjr/Decarbonization-by-Decommissioning

Flat, single-file screening calculation for the fourth manuscript of the
four-part programme. Reproduces every number in the main text and the
Supplementary Materials from the declared inputs below. Run:

    python dtd_calculations.py

Outputs (written to the current directory, no sub-folders):
    DtD_T1_arsenals.csv, DtD_T2_fissile_surplus.csv, DtD_T3_fleet_fuel.csv,
    DtD_T4_blast_and_famine.csv, DtD_T5_economics.csv, DtD_summary.json,
    Fig1_Arsenals, Fig2_Fissile_Fuel, Fig3_Economics, Fig4_Bargain (.png/.tif),
    DtD_T6_bargain.csv

All inputs are public estimates (sources in the Supplementary Materials).
This is an annual screening calculation, not a verification protocol,
fuel-cycle design or forecast.
"""
import csv
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

VERSION = "DtD v1.3"

# --------------------------------------------------------------------------
# 1. Warhead inventories, January 2026 (SIPRI Yearbook 2026 / FAS 2026)
# --------------------------------------------------------------------------
WORLD_TOTAL = 12187
WORLD_STOCKPILE = 9745
ARSENAL = {  # deployed, stored (reserve), military stockpile, retired, total
    "United States": dict(deployed=1770, stored=1930, stockpile=3700, retired=1342, total=5042),
    "Russia":        dict(deployed=1796, stored=2604, stockpile=4400, retired=1020, total=5420),
    "China":         dict(deployed=34,   stored=586,  stockpile=620,  retired=0,    total=620),
}
COUNTRIES = list(ARSENAL)

# Reasonable decommissioning (verified, reciprocal). Totals include no retired queue.
PHASES = {
    "Phase I (2035)":  {"United States": 2000, "Russia": 2000, "China": 620},
    "Phase II (2045)": {"United States": 1000, "Russia": 1000, "China": 620},
}

# --------------------------------------------------------------------------
# 2. Fissile material stocks, beginning of 2025 (IPFM / SIPRI YB2026 App. 8A)
# --------------------------------------------------------------------------
HEU_WEAPONS = {"United States": 361.0, "Russia": 672.0, "China": 14.0}      # t, in/available for weapons
HEU_WEAPONS_UNC = {"United States": 0.0, "Russia": 120.0, "China": 3.0}
HEU_DOWNBLEND_QUEUE = {"United States": 16.1, "Russia": 0.0, "China": 0.0}  # t, already excess
PU_WEAPONS = {"United States": 38.4, "Russia": 88.0, "China": 2.9}          # t
PU_WEAPONS_UNC = {"United States": 0.0, "Russia": 8.0, "China": 0.6}
PU_EXCESS_WEAPON_ORIGIN = {"United States": 49.4, "Russia": 40.0, "China": 0.0}  # US 46.4+3; RU 25 PMDA + 15 monitored
HEU_ENRICHMENT = 0.90          # weapon-grade, 90% U-235 equivalent (central)

# Retention rule for the arsenal that is kept
HEU_PER_WARHEAD_KG = 25.0      # Megatons-to-Megawatts ratio: 500 t / 20,000 warheads
PU_PER_WARHEAD_KG = 4.0        # typical pit
HEDGE_FACTOR = 2.0             # material for one full replacement of the retained arsenal

# --------------------------------------------------------------------------
# 3. Civil reactor fleets from the national transport models
# --------------------------------------------------------------------------
FLEET = {
    # GWt, capacity factor, energy yield per kg initial U-235 (GWd_th/kg), first-core kg U-235 per MWt
    "United States": dict(gwt=557.0392 * 0.2, cf=0.93, design="Xe-100 (15.5%, ~168 GWd/t)",
                          gwd_per_kg235=168.5 / 155.0, core_kg235_per_mwt=220000 * 7.0e-3 * 0.155 / 200.0),
    "China":         dict(gwt=331.5, cf=0.93, design="HTR-PM (8.5%, 90 GWd/t)",
                          gwd_per_kg235=90.0 / 85.0, core_kg235_per_mwt=420000 * 7.0e-3 * 0.085 / 250.0),
    "Russia":        dict(gwt=166.20, cf=0.90, design="V17 selected HTGR build (200 MWth class; availability assumed 0.90)",
                          gwd_per_kg235=1.06, core_kg235_per_mwt=1.0),
}
RUSSIA_ENVELOPE_GWT = 29.299 / 0.40   # Russian planned new nuclear to 2042 (29.299 GWe) at 40% conversion
PU_GWD_PER_KG = {"low": 0.45, "central": 0.57, "high": 0.90}   # thermal MOX ... fast spectrum
FAST_STARTUP_T_PU_PER_GWE = 10.0      # China SM assumption
MSR_STARTUP_T_FISSILE_PER_GWE = 1.5   # China SM assumption
CHINA_THORIUM_FLEET_STARTUP_T = 380.0 # China SM (254 GWe closed thorium fleet)

# --------------------------------------------------------------------------
# 4. Blast area and nuclear-winter screen
# --------------------------------------------------------------------------
R5PSI_1MT_KM = 7.1            # optimum-height airburst, 5 psi (Glasstone & Dolan scaling)
EARTH_LAND_KM2 = 148.9e6
BUILT_UP_FRACTION = 0.0065    # built-up share of land excl. Antarctica/Greenland (Liu et al. 2014)
LAND_EX_ANT_GRL_KM2 = 148.9e6 - 14.0e6 - 2.17e6
URBAN_ADMIN_FRACTION = 0.03
MEAN_YIELD_KT = {"low": 100.0, "central": 200.0, "high": 400.0}
XIA_FULL_WAR_WEAPONS = 4400   # 150 Tg soot, >5 billion famine deaths
XIA_SMALL_WAR_WEAPONS = 100   # 5 Tg soot, 255 million famine deaths

# --------------------------------------------------------------------------
# 5. Economics
# --------------------------------------------------------------------------
NUKE_SPEND_2025_BN = {"United States": 69.2, "China": 13.5, "Russia": 9.5}   # ICAN 2026
SPEND_SAVING_FRACTION = {"low": 0.25, "central": 0.40, "high": 0.55}
# National transport models (annual 2050 screening results; positive = cheaper than petroleum)
TRANSPORT = {
    "United States": dict(cost_saving_bn=230.82, low_case_bn=29.59, ref_mt=3292.20, alt_mt=269.94,
                          note="full-crop target vs continued petroleum, late-2025 prices; low = lowest price case"),
    "China":         dict(cost_saving_bn=400.20 - 322.28, low_case_bn=None, ref_mt=2074.35, alt_mt=131.17,
                          note="incl. vehicle ownership, late-2025 price reference"),
    "Russia":        dict(cost_saving_bn=62.59 - 82.77, low_case_bn=62.59 - 100.21, ref_mt=324.16, alt_mt=81.05,
                          note="V17 owner-inclusive selected mix: energy and delivery 68.44 + equipment 14.33; "
                               "low = FOAK HTGR at $4,000/kWth"),
}
BRENT = {"2025 average": 69.0, "2026 average (EIA Nov 2026)": 97.0}
CHINA_CRUDE_IMPORTS_MBD_2025 = 11.6
RUSSIA_FREED_FALLBACK_MBD = 1.666           # V13 export inventory: gasoline 1.046 + diesel 0.620 mb/d (2050)
RUSSIA_FOB_SEP2025 = {"MOTOR_GASOLINE": 82.27, "DISTILLATE": 80.21}
RUSSIA_EXPORT_COMBUSTION_MT = 269.02          # V13/V17 export inventory: partial emissions of freed fuel if all burned abroad
RUSSIA_ENERGY_DELIVERY_BN = 68.44             # V17 chronological energy + delivery account
RUSSIA_EQUIPMENT_BN = 14.33                   # V17 incremental nonfuel equipment ownership
# Fuel-cycle value of HEU-derived U-235 (assumed round prices)
U3O8_USD_LB = 80.0; CONVERSION_USD_KGU = 60.0; SWU_USD = 190.0
TAILS = 0.0025; FEED = 0.00711


def swu_value(x):
    return (2 * x - 1) * math.log(x / (1 - x))


def enrichment_cost_per_kg_product(xp):
    feed_per_p = (xp - TAILS) / (FEED - TAILS)
    tails_per_p = feed_per_p - 1
    swu = swu_value(xp) + tails_per_p * swu_value(TAILS) - feed_per_p * swu_value(FEED)
    natu_cost = feed_per_p * (U3O8_USD_LB * 2.20462 * 1.17924 + CONVERSION_USD_KGU)
    return natu_cost + swu * SWU_USD, feed_per_p, swu


def main():
    out = {"version": VERSION}

    # ---- arsenals ----
    tot3 = sum(ARSENAL[c]["total"] for c in COUNTRIES)
    stk3 = sum(ARSENAL[c]["stockpile"] for c in COUNTRIES)
    out["share_total_inventory"] = tot3 / WORLD_TOTAL
    out["share_military_stockpile"] = stk3 / WORLD_STOCKPILE
    out["three_total"] = tot3
    rows = []
    for c in COUNTRIES:
        r = {"country": c, **ARSENAL[c]}
        for p, d in PHASES.items():
            r[p] = d[c]
        rows.append(r)
    for p, d in PHASES.items():
        out[p + " total"] = sum(d.values())
        out[p + " cut vs 2026 total"] = 1 - sum(d.values()) / tot3
        out[p + " warheads eliminated"] = tot3 - sum(d.values())
    write_csv("DtD_T1_arsenals.csv", rows)

    # ---- fissile surplus ----
    frows = []
    for p, d in PHASES.items():
        for c in COUNTRIES:
            keep = d[c]
            heu_need = keep * HEU_PER_WARHEAD_KG * HEDGE_FACTOR / 1000.0
            pu_need = keep * PU_PER_WARHEAD_KG * HEDGE_FACTOR / 1000.0
            if c == "China":  # no hedge: stock already near requirement
                heu_need = keep * HEU_PER_WARHEAD_KG / 1000.0
                pu_need = keep * PU_PER_WARHEAD_KG / 1000.0
            heu_s = max(0.0, HEU_WEAPONS[c] - heu_need) + HEU_DOWNBLEND_QUEUE[c]
            pu_s = max(0.0, PU_WEAPONS[c] - pu_need) + PU_EXCESS_WEAPON_ORIGIN[c]
            frows.append(dict(phase=p, country=c, warheads_kept=keep, heu_need_t=round(heu_need, 2),
                              heu_surplus_t=round(heu_s, 2), heu_surplus_unc_t=HEU_WEAPONS_UNC[c],
                              u235_surplus_t=round(heu_s * HEU_ENRICHMENT, 2),
                              pu_need_t=round(pu_need, 2), pu_surplus_t=round(pu_s, 2),
                              pu_surplus_unc_t=PU_WEAPONS_UNC[c]))
    write_csv("DtD_T2_fissile_surplus.csv", frows)
    for p in PHASES:
        sel = [r for r in frows if r["phase"] == p]
        out[p + " HEU surplus t"] = sum(r["heu_surplus_t"] for r in sel)
        out[p + " U235 surplus t"] = sum(r["u235_surplus_t"] for r in sel)
        out[p + " Pu surplus t"] = sum(r["pu_surplus_t"] for r in sel)
        out[p + " HEU surplus unc t"] = math.sqrt(sum(r["heu_surplus_unc_t"] ** 2 for r in sel))

    # ---- fleet fuel ----
    P2 = "Phase II (2045)"
    u235 = out[P2 + " U235 surplus t"] * 1000.0      # kg
    pu = out[P2 + " Pu surplus t"] * 1000.0
    trows = []
    tot_gwd, tot_core = 0.0, 0.0
    for c in COUNTRIES:
        f = FLEET[c]
        gwd = f["gwt"] * f["cf"] * 365.0
        kg235 = gwd / f["gwd_per_kg235"]
        core = f["gwt"] * 1000.0 * f["core_kg235_per_mwt"]
        tot_gwd += gwd; tot_core += core
        trows.append(dict(country=c, design=f["design"], gwt=round(f["gwt"], 2), cf=f["cf"],
                          gwd_th_per_yr=round(gwd), u235_t_per_yr=round(kg235 / 1000.0, 2),
                          first_core_u235_t=round(core / 1000.0, 1),
                          years_on_national_share=None))
    energy_heu = u235 * 1.06
    energy_pu = {k: pu * v for k, v in PU_GWD_PER_KG.items()}
    out["fleet_gwt_central"] = sum(FLEET[c]["gwt"] for c in COUNTRIES)
    out["fleet_gwd_per_yr"] = tot_gwd
    out["fleet_u235_t_per_yr"] = sum(r["u235_t_per_yr"] for r in trows)
    out["first_cores_u235_t"] = tot_core / 1000.0
    out["energy_heu_gwd"] = energy_heu
    out["energy_heu_twh_th"] = energy_heu * 24 / 1000.0
    out["energy_pu_gwd"] = energy_pu
    out["fleet_years_central"] = (energy_heu + energy_pu["central"]) / tot_gwd
    out["fleet_years_low"] = (energy_heu + energy_pu["low"]) / tot_gwd
    out["fleet_years_high"] = (energy_heu + energy_pu["high"]) / tot_gwd
    # Russia high-nuclear weather case
    g_w = tot_gwd - FLEET["Russia"]["gwt"] * 0.9 * 365 + RUSSIA_ENVELOPE_GWT * 0.9 * 365
    out["fleet_years_russia_envelope_case"] = (energy_heu + energy_pu["central"]) / g_w
    out["fleet_gwt_russia_envelope_case"] = out["fleet_gwt_central"] - FLEET["Russia"]["gwt"] + RUSSIA_ENVELOPE_GWT
    out["first_core_fraction_russia_envelope"] = (tot_core - FLEET["Russia"]["gwt"] * 1000 * FLEET["Russia"]["core_kg235_per_mwt"]
                                                  + RUSSIA_ENVELOPE_GWT * 1000 * FLEET["Russia"]["core_kg235_per_mwt"]) / u235
    out["first_core_fraction_of_surplus_u235"] = tot_core / u235
    out["msr_startup_gwe_from_u235"] = u235 / 1000.0 / MSR_STARTUP_T_FISSILE_PER_GWE
    out["fast_startup_gwe_from_pu"] = pu / 1000.0 / FAST_STARTUP_T_PU_PER_GWE
    out["china_thorium_startup_fraction"] = CHINA_THORIUM_FLEET_STARTUP_T / (u235 / 1000.0)
    # Electricity-equivalent at 40% efficiency
    out["electricity_equiv_twh_e"] = (energy_heu + energy_pu["central"]) * 24 / 1000.0 * 0.40
    write_csv("DtD_T3_fleet_fuel.csv", trows)

    # ---- value of HEU-derived U-235 ----
    cost_haleu, feed, swu = enrichment_cost_per_kg_product(0.1975)
    out["haleu_cost_usd_per_kg"] = cost_haleu
    out["haleu_natu_kg_per_kg"] = feed
    out["haleu_swu_per_kg"] = swu
    haleu_kg = u235 / 0.1975
    out["haleu_from_surplus_t"] = haleu_kg / 1000.0
    out["value_avoided_natu_swu_bn"] = haleu_kg * cost_haleu / 1e9
    out["natu_avoided_t"] = haleu_kg * feed / 1000.0

    # ---- blast and famine ----
    brows = []
    stock_now = stk3
    scen = {"2026 military stockpiles": stock_now,
            "Phase I": sum(PHASES["Phase I (2035)"].values()),
            "Phase II": sum(PHASES["Phase II (2045)"].values())}
    built_up = BUILT_UP_FRACTION * LAND_EX_ANT_GRL_KM2
    for name, n in scen.items():
        for k, y in MEAN_YIELD_KT.items():
            r = R5PSI_1MT_KM * (y / 1000.0) ** (1 / 3)
            area = n * math.pi * r * r
            brows.append(dict(scenario=name, warheads=n, mean_yield_kt=y, r5psi_km=round(r, 2),
                              area_km2=round(area), frac_earth_land=round(area / EARTH_LAND_KM2, 5),
                              times_built_up_area=round(area / built_up, 2),
                              times_urban_admin_area=round(area / (URBAN_ADMIN_FRACTION * LAND_EX_ANT_GRL_KM2), 3),
                              multiples_of_5Tg_war=round(n / XIA_SMALL_WAR_WEAPONS, 1),
                              multiples_of_150Tg_war=round(n / XIA_FULL_WAR_WEAPONS, 2)))
    write_csv("DtD_T4_blast_and_famine.csv", brows)
    out["blast"] = brows

    # ---- economics ----
    erows = []
    spend3 = sum(NUKE_SPEND_2025_BN.values())
    out["nuke_spend_3_bn"] = spend3
    for c in COUNTRIES:
        t = TRANSPORT[c]
        erows.append(dict(country=c, nuke_spend_2025_bn=NUKE_SPEND_2025_BN[c],
                          nuke_saving_low_bn=round(NUKE_SPEND_2025_BN[c] * SPEND_SAVING_FRACTION["low"], 1),
                          nuke_saving_central_bn=round(NUKE_SPEND_2025_BN[c] * SPEND_SAVING_FRACTION["central"], 1),
                          nuke_saving_high_bn=round(NUKE_SPEND_2025_BN[c] * SPEND_SAVING_FRACTION["high"], 1),
                          transport_saving_bn=round(t["cost_saving_bn"], 2),
                          transport_saving_low_bn=None if t["low_case_bn"] is None else round(t["low_case_bn"], 2),
                          ref_mt=t["ref_mt"], alt_mt=t["alt_mt"], avoided_mt=round(t["ref_mt"] - t["alt_mt"], 2),
                          note=t["note"]))
    write_csv("DtD_T5_economics.csv", erows)
    out["avoided_mt_total"] = sum(r["avoided_mt"] for r in erows)
    out["transport_saving_total_bn"] = sum(r["transport_saving_bn"] for r in erows)
    out["nuke_saving_total"] = {k: spend3 * v for k, v in SPEND_SAVING_FRACTION.items()}
    out["value_per_mbd_bn"] = {k: v * 365.0 / 1000.0 for k, v in BRENT.items()}  # $bn per (mb/d) per year
    out["china_import_bill_bn"] = {k: CHINA_CRUDE_IMPORTS_MBD_2025 * v * 365.0 / 1000.0 for k, v in BRENT.items()}
    ru_mbd, ru_fob_bn = russia_freed_petroleum()
    out["russia_freed_petroleum_mbd_2050"] = ru_mbd
    out["russia_export_value_brent_bn"] = {k: ru_mbd * v * 365.0 / 1000.0 for k, v in BRENT.items()}
    out["russia_export_value_fob_sep2025_bn"] = ru_fob_bn
    ru_avoid = TRANSPORT["Russia"]["ref_mt"] - TRANSPORT["Russia"]["alt_mt"]
    out["russia_leakage_break_even_share"] = ru_avoid / RUSSIA_EXPORT_COMBUSTION_MT
    out["russia_full_leakage_increase_mt"] = RUSSIA_EXPORT_COMBUSTION_MT - ru_avoid
    out["deal"] = fuel_for_equipment(frows, erows)

    with open("DtD_summary.json", "w") as fh:
        json.dump(out, fh, indent=2, default=float)
    make_figures(rows, frows, erows)
    print(json.dumps({k: v for k, v in out.items() if k != "blast"}, indent=1, default=float))


def russia_freed_petroleum():
    """Gasoline and diesel freed in the Russia V13 model (2050 domestic boundary)."""
    try:
        mbd, val = 0.0, 0.0
        with open("export_fuel_inventory_v12.csv") as fh:
            for r in csv.DictReader(fh):
                mbd += float(r["freed_million_bbl_day"])
                val += float(r["freed_million_bbl"]) * float(r["FOB_Sep2025_USD_bbl"]) / 1000.0
        return mbd, val
    except FileNotFoundError:
        return RUSSIA_FREED_FALLBACK_MBD, None

# --------------------------------------------------------------------------
# 6. "Fuel for Equipment" trilateral bargain (illustrative, 20-year program)
# --------------------------------------------------------------------------
DEAL_YEARS = 20
DEAL_BURDEN_SHARE = 0.05        # equal share of each winner's annual gain contributed
DEAL_FUEL_PRICE_MULT = {"base": 1.0, "scarcity": 1.5}
CHINA_THORIUM_STARTUP_T = CHINA_THORIUM_FLEET_STARTUP_T


def fuel_for_equipment(frows, erows):
    """Annual positions (US$ bn/yr) before and after the illustrative bargain."""
    p2 = [r for r in frows if r["phase"] == "Phase II (2045)"]
    ru235 = [r for r in p2 if r["country"] == "Russia"][0]["u235_surplus_t"]
    us235 = [r for r in p2 if r["country"] == "United States"][0]["u235_surplus_t"]
    cost_kg, _, _ = enrichment_cost_per_kg_product(0.1975)
    ru_first = FLEET["Russia"]["gwt"] * FLEET["Russia"]["core_kg235_per_mwt"]          # t U-235
    us_first = FLEET["United States"]["gwt"] * FLEET["United States"]["core_kg235_per_mwt"]
    tradable = ru235 - ru_first
    val = lambda t, m=1.0: t / 0.1975 * cost_kg * m / 1e6 / DEAL_YEARS           # $bn/yr
    e = {r["country"]: r for r in erows}
    before = {c: e[c]["transport_saving_bn"] + e[c]["nuke_saving_central_bn"] for c in COUNTRIES}
    contrib_us = DEAL_BURDEN_SHARE * before["United States"]
    contrib_cn = DEAL_BURDEN_SHARE * before["China"]
    out = {"russia_u235_surplus_t": ru235, "russia_first_cores_t": ru_first, "russia_tradable_u235_t": tradable,
           "china_thorium_startup_t": CHINA_THORIUM_STARTUP_T,
           "tradable_share_of_china_thorium_need": tradable / CHINA_THORIUM_STARTUP_T,
           "us_surplus_u235_t": us235, "us_first_cores_t": us_first,
           "russia_share_heu_surplus": [r for r in p2 if r["country"] == "Russia"][0]["heu_surplus_t"] /
                                       sum(r["heu_surplus_t"] for r in p2),
           "russia_share_pu_surplus": [r for r in p2 if r["country"] == "Russia"][0]["pu_surplus_t"] /
                                      sum(r["pu_surplus_t"] for r in p2),
           "russia_share_warheads_cut": (ARSENAL["Russia"]["total"] - PHASES["Phase II (2045)"]["Russia"]) /
                                        (sum(ARSENAL[c]["total"] for c in COUNTRIES) - sum(PHASES["Phase II (2045)"].values())),
           "russia_gap_bn": -e["Russia"]["transport_saving_bn"],
           "russia_equipment_share_of_gap": RUSSIA_EQUIPMENT_BN / -e["Russia"]["transport_saving_bn"],
           "before_bn": before, "us_contribution_bn": contrib_us, "china_contribution_bn": contrib_cn,
           "us_contribution_per_t_bn": contrib_us / (TRANSPORT["Russia"]["ref_mt"] - TRANSPORT["Russia"]["alt_mt"]),
           "us_contribution_share_weapons_budget": contrib_us / NUKE_SPEND_2025_BN["United States"],
           "china_contribution_share_equipment": contrib_cn / RUSSIA_EQUIPMENT_BN}
    for k, m in DEAL_FUEL_PRICE_MULT.items():
        own = val(ru_first)                 # avoided fuel purchases for Russia's own first cores
        sale = val(tradable, m)             # seed sold to China's thorium fleet
        ru_after = before["Russia"] + own + sale + contrib_us + contrib_cn
        out[k] = {"russia_own_cores_bn": own, "russia_seed_sale_bn": sale,
                  "after_bn": {"United States": before["United States"] - contrib_us,
                               "China": before["China"] - contrib_cn, "Russia": ru_after}}
    # adverse Russian case (FOAK reactors): payments indexed, show residual
    adverse_before = e["Russia"]["transport_saving_low_bn"] + e["Russia"]["nuke_saving_central_bn"]
    out["russia_after_foak_bn"] = adverse_before + out["base"]["russia_own_cores_bn"] + \
        out["base"]["russia_seed_sale_bn"] + contrib_us + contrib_cn
    rows = []
    for c in COUNTRIES:
        rows.append(dict(country=c, before_bn=round(before[c], 2),
                         after_base_bn=round(out["base"]["after_bn"][c], 2),
                         after_scarcity_bn=round(out["scarcity"]["after_bn"][c], 2)))
    write_csv("DtD_T6_bargain.csv", rows)
    return out


def write_csv(name, rows):
    with open(name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


# ---------------------------------------------------------------------------
# Figures - no text is drawn on bars, lines or other data marks.
# ---------------------------------------------------------------------------
COL = {"United States": "#257de0", "Russia": "#f47230", "China": "#00b894"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
                     "xtick.color": "#444444", "ytick.color": "#444444", "axes.grid": True,
                     "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.axisbelow": True})


def save(fig, stem):
    fig.savefig(stem + ".png", dpi=300, bbox_inches="tight")
    fig.savefig(stem + ".tif", dpi=600, bbox_inches="tight", pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def make_figures(rows, frows, erows):
    # Fig 1 - inventories
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    labels = ["Jan 2026\ninventory", "Phase I\n(2035)", "Phase II\n(2045)"]
    x = range(len(labels)); w = 0.26
    for i, c in enumerate(COUNTRIES):
        vals = [ARSENAL[c]["total"], PHASES["Phase I (2035)"][c], PHASES["Phase II (2045)"][c]]
        ax.bar([xi + (i - 1) * (w + 0.01) for xi in x], vals, width=w, color=COL[c], label=c)
    ax.axhline(XIA_FULL_WAR_WEAPONS, color="#191919", lw=1.0, ls="--",
               label="Weapons in modeled 150 Tg war (>5 billion famine deaths)")
    ax.axhline(XIA_SMALL_WAR_WEAPONS, color="#666666", lw=1.0, ls=":",
               label="Weapons in modeled 5 Tg war (255 million famine deaths)")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels)
    ax.set_ylabel("Nuclear warheads")
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7)
    save(fig, "Fig1_Arsenals")

    # Fig 2 - fissile surplus (A) and fuel coverage (B)
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw={"width_ratios": [1.1, 1]})
    sel = [r for r in frows if r["phase"] == "Phase II (2045)"]
    cats = ["HEU", "Plutonium"]
    for i, c in enumerate(COUNTRIES):
        r = [s for s in sel if s["country"] == c][0]
        a.bar([j + (i - 1) * 0.27 for j in range(2)], [r["heu_surplus_t"], r["pu_surplus_t"]],
              width=0.26, color=COL[c], label=c)
    a.set_xticks([0, 1]); a.set_xticklabels(cats); a.set_ylabel("Surplus after Phase II (t)")
    a.set_title("A  Weapon material released", loc="left", fontsize=8)
    a.legend(frameon=False, fontsize=7, loc="upper right")
    u235 = sum(r["u235_surplus_t"] for r in sel) * 1000
    pu = sum(r["pu_surplus_t"] for r in sel) * 1000
    tot = sum(FLEET[c]["gwt"] * FLEET[c]["cf"] * 365 for c in COUNTRIES)
    tot_w = tot - FLEET["Russia"]["gwt"] * 0.9 * 365 + RUSSIA_ENVELOPE_GWT * 0.9 * 365
    labs = ["Surplus HEU (as HALEU)", "Surplus plutonium (MOX)",
            "Annual fleet demand,\ncentral", "Annual fleet demand,\nreactor-capped Russia"]
    vals = [u235 * 1.06 * 24 / 1000, pu * PU_GWD_PER_KG["central"] * 24 / 1000, tot * 24 / 1000, tot_w * 24 / 1000]
    colors = ["#6a4ce2", "#ee7fac", "#666666", "#999999"]
    b.barh(range(4), vals, color=colors, height=0.6)
    b.errorbar(vals[1], 1, xerr=[[vals[1] - pu * PU_GWD_PER_KG["low"] * 24 / 1000],
               [pu * PU_GWD_PER_KG["high"] * 24 / 1000 - vals[1]]], color="#191919", lw=0.8, capsize=2)
    b.set_yticks(range(4)); b.set_yticklabels(labs, fontsize=7); b.invert_yaxis()
    b.set_xlabel("Thermal energy (TWh$_{th}$)")
    b.set_title("B  Energy content vs. modeled fleet demand", loc="left", fontsize=8)
    fig.tight_layout()
    save(fig, "Fig2_Fissile_Fuel")

    # Fig 3 - economics (A) and emissions (B)
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0))
    for i, c in enumerate(COUNTRIES):
        r = [e for e in erows if e["country"] == c][0]
        a.bar(i - 0.2, r["nuke_saving_central_bn"], width=0.38, color=COL[c])
        a.bar(i + 0.2, r["transport_saving_bn"], width=0.38, color=COL[c], alpha=0.45, hatch="///",
              edgecolor="white", linewidth=0)
        a.errorbar(i - 0.2, r["nuke_saving_central_bn"],
                   yerr=[[r["nuke_saving_central_bn"] - r["nuke_saving_low_bn"]],
                         [r["nuke_saving_high_bn"] - r["nuke_saving_central_bn"]]],
                   color="#191919", lw=0.8, capsize=2)
    a.axhline(0, color="#666666", lw=0.6)
    a.set_xticks(range(3)); a.set_xticklabels(COUNTRIES)
    a.set_ylabel("US$ billion per year")
    a.set_title("A  Annual savings", loc="left", fontsize=8)
    a.legend(handles=[Patch(color="#888888", label="Weapons spending (25-55% cut)"),
                      Patch(facecolor="#888888", alpha=0.45, hatch="///", label="Transport energy system")],
             frameon=False, fontsize=7, loc="upper right")
    for i, c in enumerate(COUNTRIES):
        r = [e for e in erows if e["country"] == c][0]
        b.bar(i - 0.2, r["ref_mt"], width=0.38, color=COL[c], alpha=0.45)
        b.bar(i + 0.2, r["alt_mt"], width=0.38, color=COL[c])
    b.set_xticks(range(3)); b.set_xticklabels(COUNTRIES)
    b.set_ylabel("Mt CO$_2$e per year (partial boundary)")
    b.set_title("B  Transport emissions, 2050 screen", loc="left", fontsize=8)
    b.legend(handles=[Patch(color="#888888", alpha=0.45, label="Continued petroleum"),
                      Patch(color="#888888", label="Petroleum-free system")], frameon=False, fontsize=7)
    fig.tight_layout()
    save(fig, "Fig3_Economics")

    # Fig 4 - Fuel for Equipment bargain
    d = json.load(open("DtD_summary.json"))["deal"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.6, 3.1), gridspec_kw={"width_ratios": [1, 1]})
    steps = [("Transport\npremium", -d["russia_gap_bn"]),
             ("Weapons\nsavings", d["before_bn"]["Russia"] + d["russia_gap_bn"]),
             ("Own first\ncores", d["base"]["russia_own_cores_bn"]),
             ("Seed sold\nto China", d["base"]["russia_seed_sale_bn"]),
             ("Chinese\nequipment", d["china_contribution_bn"]),
             ("U.S. payment for\nverified cuts", d["us_contribution_bn"])]
    run = 0.0
    for k, (lab, v) in enumerate(steps):
        a.barh(k, v, left=run, height=0.62, color=COL["Russia"] if v >= 0 else "#b33a3a")
        a.plot([run + v, run + v], [k + 0.31, k + 0.69], color="#666666", lw=0.6)
        run += v
    a.barh(len(steps), run, height=0.62, color="#191919")
    a.axvline(0, color="#666666", lw=0.6)
    a.set_yticks(range(len(steps) + 1))
    a.set_yticklabels([s_[0].replace("\n", " ") for s_ in steps] + ["Russia net"], fontsize=7)
    a.invert_yaxis()
    a.set_xlabel("Russia, US$ bn per year")
    a.set_title("A  Russia's annual position under the bargain", loc="left", fontsize=8)
    labs = ["Russian seed offered\nto China", "China thorium-fleet\nstartup need", "Russian first cores\n(kept)",
            "U.S. surplus\n(own supply)", "U.S. first cores"]
    vals = [d["russia_tradable_u235_t"], d["china_thorium_startup_t"], d["russia_first_cores_t"],
            d["us_surplus_u235_t"], d["us_first_cores_t"]]
    cols = [COL["Russia"], COL["China"], COL["Russia"], COL["United States"], COL["United States"]]
    alph = [1, 1, 0.45, 1, 0.45]
    for j, (v, cc, al) in enumerate(zip(vals, cols, alph)):
        b.barh(j, v, color=cc, alpha=al, height=0.6)
    b.set_yticks(range(len(labs))); b.set_yticklabels(labs, fontsize=7); b.invert_yaxis()
    b.set_xlabel("Uranium-235 (t)")
    b.set_title("B  Seed fuel supply and need", loc="left", fontsize=8)
    fig.tight_layout()
    save(fig, "Fig4_Bargain")



if __name__ == "__main__":
    main()

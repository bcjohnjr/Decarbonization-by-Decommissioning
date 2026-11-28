# Decarbonization by Decommissioning (release DtD v1.3)

Code and data for "Decarbonization through decommissioning: Linking nuclear disarmament and clean transportation" (J. K. Bily, Cloud Wash Laundry Corporation).

Repository: https://github.com/bcjohnjr/Decarbonization-by-Decommissioning

All files sit at the top level (no sub-directories). Run:

    pip install matplotlib
    python dtd_calculations.py

Outputs: DtD_T1_arsenals.csv, DtD_T2_fissile_surplus.csv, DtD_T3_fleet_fuel.csv, DtD_T4_blast_and_famine.csv, DtD_T5_economics.csv, DtD_T6_bargain.csv, DtD_summary.json, Fig1–Fig4 (.png and 600-dpi .tif).

Input export_fuel_inventory_v12.csv (from the Russia V13 package) is optional; it reproduces the Russian freed-petroleum figures (1.67 mb/d, US$49.6 billion/yr at Sep 2025 FOB).

All inputs are public estimates documented in the Supplementary Materials. This is an annual screening calculation, not a verification protocol, fuel-cycle design or forecast.

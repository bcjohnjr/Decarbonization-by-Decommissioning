# Decarbonization by Decommissioning (DtD v1.7)

Calculation package for *Decarbonization through decommissioning: Linking nuclear disarmament and clean transportation* (Jonathan Karl Bily), the fourth manuscript of a program covering the United States, China and Russia.

    pip install -r requirements.txt     # Python 3.13; versions pinned for byte-identical figures
    python dtd_calculations.py

The script couples warhead reductions, material release, fuel fabrication, reactor construction, seed-fuel deliveries, transport benefits, weapons savings and trilateral transfers in a single annual scenario (2027–2050). It reruns that scenario in 10,000 seeded uncertainty draws and stops if a material or money balance fails.

## Files (flat)
- `dtd_calculations.py`: the calculation script
- `export_fuel_inventory_v12.csv`: Russian freed-fuel inventory, an input from the Russia model
- `DtD_T1`–`DtD_T11` CSV tables:
  - T1: arsenals
  - T2: material categories
  - T3: fleets
  - T4: blast and famine
  - T5: harmonized economics
  - T6: ledger
  - T7: NPV and break-even
  - T8: coupled chronology
  - T9: uncertainty
  - T10: exports
  - T11: provenance of national results
- `DtD_summary.json`: headline numbers
- `Fig1`–`Fig5`: PNG at 300 dpi and TIFF at 600 dpi
- Documents:
  - `DtD_v1.7_Title_Page.docx`
  - `DtD_v1.7_Manuscript.docx`
  - `DtD_v1.7_Supplementary_Materials.docx`
  - `DtD_v1.7_Response_to_Referee.docx`
- `MANIFEST.sha256`: SHA-256 hashes of all other files

## Release notes

### v1.7 (final editorial round)
- Terminology: "before/after compensatory transfers" replaces "without/with bargain" in Figures 4A and 5C and in the text.
- Wording on delayed adoption and the 2055 horizon clarified; Table S7b caption corrected.
- Figure 3 caption now reads "harmonized accounting basis".
- No numerical change from v1.6.
- The response document is internal and is not for journal submission.

### v1.6 (third referee round)
- Added a China fuel-baseline sensitivity (no avoided-purchase credit).
- Added boundary sensitivities: transport-only and integrated-program.
- Added an equal-horizon (2027-2055) test of the delayed case.
- Clarified that the feasibility statistic refers to Russian break-even only.
- Clarified how to interpret the uncertainty analysis.
- Fixed the Supplementary Materials text that dropped the Russian weapons figure (unescaped dollar signs).
- Abstract now reports that all three nations gain in 66% of draws.
- Removed the version number from the title page.
- Updated the IPNDV and IAEA wording after checking the sources.

### v1.5 (second referee round)
- Coupled the chronology and the economics. Seed deliveries now come from a per-country material balance with fabrication limits.
- China receives no weapons-budget saving, because it makes no reduction.
- Break-even share solved exactly. Shares of 15–35% tested; 25% is the illustrative share.
- Benefits phase in with reactor construction. Delayed and half-fabrication cases added.
- Coupled economic uncertainty analysis with 10,000 draws.
- Seed handling and safeguards costs added. China's fuel-cost additionality documented.
- Petroleum-only export proxies for the United States and China.
- Corrected emission boundaries: all totals are transport only.
- New provenance table, T11.
- Primary source for the Shenzhen declaration.
- Pinned dependencies; byte-identical reruns.

### v1.4 (first referee round)
- Harmonized economics, ledger, NPV, material categories, chronology, uncertainty analysis, weapons scenarios, export scenarios and separate China cases.

Release commit and archival DOI to be added on acceptance.

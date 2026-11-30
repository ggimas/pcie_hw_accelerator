# CAD sources — supplier and aggregator check (SPEC §1.19 step 7)

Checked 2026-11-30.  This is a record of what was found, not a sign-off:
every downloaded model must still be compared against the manufacturer
datasheet before use.

## Search summary

| Part | Source checked | Result |
|---|---|---|
| XCAU7P-2SBVC484I (AU7P, SBVC484) | Ultra Librarian (`app.ultralibrarian.com`) | Part page exists (`AMD/XCAU7P-2SBVC484I`), symbol/footprint preview shown, login required to download. Model is "Built & Verified by Ultra Librarian" — still needs pin/ball comparison with the AMD CSV before use |
| XCAU7P-2SBVC484I | SnapEDA (`snapeda.com`) | Search returned sponsored/filtered results; no verified exact KiCad model confirmed in this pass |
| XCAU7P-2SBVC484I | DigiKey EDA/CAD Models | Not checked at part level (DigiKey blocks automated requests, HTTP 403). DigiKey's EDA/CAD facility exists (forum note, 15 free downloads/month) and is worth re-checking once an OPN is chosen |
| XCSU65P-1CMVB529E (SU65P, CMVB529) | DigiKey | GlobalSpec lists the OPN as `122-XCSU65P-1CMVB529E-ND`; the checked DigiKey pages show **no EDA/CAD Models row** (SPEC §1.19.2). No verified exact KiCad model |
| XCSU65P-1CMVB529E | SnapEDA | Search returned no verified exact model in this pass |
| XCSU65P-1CMVB529E | Ultra Librarian | Not found as a verified exact part in this pass |
| XCSU65P-1CMVB529E | Component Search Engine | Not found as a verified exact part in this pass |
| ISSI IS43LQ16256A-062BLI (x16 LPDDR4) | Component Search Engine | Listings exist for x16 ISSI LPDDR4 parts; treated as leads only |
| ISSI IS43QR16256B-083RBLI (x16 DDR4) | DigiKey EDA/CAD Models | An EDA/CAD Models link is present for the industrial part (SPEC §1.19.2) |
| Infineon S80KS5122 (HyperRAM) | DigiKey EDA/CAD Models | **EDA/CAD Models link is present** on the DigiKey product page (448-S80KS5122GABHI020-ND). Downloaded the Altium package (`ul_S80KS5122GABHI020.zip`): contains `.SchLib` + `.PcbLib` only, no KiCad files. Pin names (CK_N, CS_N, RESET_N, RWDS, DQ[7:0], VCC/VCCQ/VSS/VSSQ, RFU1-5) confirmed against the datasheet. The project-local symbol/footprint was generated from the datasheet ballout (Rev. C, Figure 33) instead |
| Infineon S80KS5122 (HyperRAM) | Infineon | Datasheet (Rev. C, 2025-06-13) with full 24-ball FBGA ballout (Figure 33). Project-local symbol/footprint generated from the datasheet ballout (Rev. C) and validated against the stock KiCad BGA-24 land pattern. Verilog and IBIS simulation models available from Infineon's gated download portal |

## Conclusions

- No supplier/aggregator model has been downloaded or committed.  The project
  still uses only the CAD generated from public manufacturer data (AMD pinout,
  ISSI datasheet) plus stock KiCad libraries.
- The AU7P Ultra Librarian entry is the most promising external source and
  should be downloaded and compared pin-for-pin with `xcau7psbvc484pkg.csv`
  before any fabrication release.
- SU65P/CMVB529 has no verified external CAD anywhere checked.  The
  provisional footprint in `hw/lib/pcie_local.pretty/` stays the only source
  until AMD publishes per-pin data.
- x16 LPDDR4 external models are leads, not drop-ins: the project-local symbol
  was generated from the datasheet and verified against the stock land pattern
  (see `hw/scripts/verify_lpddr4_ballout.py`).

## If a model is downloaded later

1. Save the KiCad files into a new directory under `hw/lib/` with a clear name.
2. Record in the file header / a sidecar note: source, part number, download
   date, and provisional status.
3. Compare pin numbers and ball coordinates against the manufacturer datasheet
   and against the generated CAD; note any differences.
4. Keep AMD proprietary pinout data out of the public repo (gitignore it).
5. Do not redistribute third-party models without checking their licence.

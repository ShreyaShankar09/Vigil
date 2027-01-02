# NarcoTrace demo sample pack (SYNTHETIC)

Computer-generated images from the project's synthetic colour dataset. These are
not real test photos, evidence, or field validation. The filename prefix and
`true_class` describe the synthetic source class, not a guaranteed app verdict.
Use the actual backend outputs recorded in the repository's `docs/DEMO.md`; do
not remove or hide samples whose app result differs from the filename.

| File prefix | Synthetic source class |
|---|---|
| positive_blue / purple / purple-black / orange-brown / orange-red | Presumptive positive-class colour; actual app result depends on image quality, calibration, and kit policy |
| negative_no-reaction | Synthetic no-reaction class |
| weak_partial | Synthetic partial-reaction class |
| inconclusive_unreadable_* | Synthetic unreadable image class |

`INDEX.csv` shows the source split. The held-out test-split files were not used
for model training and are recommended for the demo. Drug names, when shown,
are chart-consistent presumptive matches only; always show the confirmatory-lab
disclaimer. The model and all samples are synthetic and not validated for field use.

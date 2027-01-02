# Three-minute VIGIL demo

**Synthetic demo data only.** These generated images and model outputs are not
real evidence, a field validation, or a confirmed drug identification. Every
result is presumptive; confirmatory laboratory analysis is required. Kit charts
remain unverified against manufacturers' charts.

## Recommended sample files

These six files are from the held-out `test` split in `narcotrace-demo-samples/INDEX.csv`
and were run through the same backend `classifier.analyze()` path used by the
online app. Use these files for the walkthrough:

- `positive_purple-black_2.jpg` — KIT-MDMA-03, positive, 97.4% confidence
- `positive_orange-brown_3.jpg` — KIT-METH-05, positive, 95.1% confidence
- `positive_orange-red_1.jpg` — KIT-METH-05, positive, 98.4% confidence
- `negative_no-reaction_2.jpg` — KIT-MDMA-03, negative, 93.9% confidence
- `inconclusive_unreadable_dark.jpg` — KIT-METH-05, inconclusive, 100.0% confidence
- `weak_partial_2.jpg` — KIT-METH-05, inconclusive, 75.8% confidence

Use the app's `Upload existing image` action for these files. The samples were
classified online; the optional offline browser inference path can differ
slightly and must also be presented as synthetic.

## Three-minute script

| Time | Demo action |
| --- | --- |
| 0:00–0:25 | Open sign-in, show the language picker and the always-visible synthetic/presumptive banner, then sign in with the demo field-officer account. |
| 0:25–0:50 | Start a test. Show that `Test kit` comes first, `Sample type` stays disabled until kit selection, the generated case ID is specific, and the sample choice resets if the kit changes. |
| 0:50–1:35 | Select KIT-MDMA-03 and upload `positive_purple-black_2.jpg`. Show the visible reference-card guidance, preview, Retake/Use this photo actions, colour result, approximate/close candidate matches if available, and the confirmatory-lab disclaimer. Explain that candidate names are only colour-chart-consistent presumptive matches, never identification. |
| 1:35–2:10 | Run `negative_no-reaction_2.jpg`, then `inconclusive_unreadable_dark.jpg`. Point out that a no-reaction result is not proof of absence and that poor/unreadable evidence is inconclusive with a clear retake path. |
| 2:10–2:40 | Open the evidence record and show the actual photo hash, custody chain, and sync status. If the demo device is taken offline, capture and seal still queue locally; explain that offline analysis requires cached kits/model assets. |
| 2:40–3:00 | Return online, show queued sync if used, and repeat that this is a synthetic presumptive demo, not operational evidence or a validated forensic conclusion. |

## Analysis of all 24 synthetic samples

The backend classifier was called once for every image. Reagent-policy kits were
selected by sample class: blue → KIT-COC-04; purple → KIT-THC-02;
purple-black → KIT-MDMA-03; orange-brown/orange-red/partial/unreadable →
KIT-METH-05; no-reaction → KIT-MDMA-03. A high-confidence colour can still be
inconclusive when calibration detects clipped exposure or another policy issue.

| File | Kit | Verdict | Confidence | Reason |
| --- | --- | --- | ---: | --- |
| `positive_blue_1.jpg` | KIT-COC-04 | inconclusive | 97.8% | EXPOSURE_CLIPPED |
| `positive_blue_2.jpg` | KIT-COC-04 | positive | 96.6% | expected-colour policy match |
| `positive_blue_3.jpg` | KIT-COC-04 | positive | 98.2% | expected-colour policy match |
| `positive_purple_1.jpg` | KIT-THC-02 | inconclusive | 99.6% | EXPOSURE_CLIPPED |
| `positive_purple_2.jpg` | KIT-THC-02 | positive | 99.7% | expected-colour policy match |
| `positive_purple_3.jpg` | KIT-THC-02 | positive | 99.7% | expected-colour policy match |
| `positive_purple-black_1.jpg` | KIT-MDMA-03 | inconclusive | 92.6% | EXPOSURE_CLIPPED |
| `positive_purple-black_2.jpg` | KIT-MDMA-03 | positive | 97.4% | expected-colour policy match |
| `positive_purple-black_3.jpg` | KIT-MDMA-03 | positive | 97.1% | expected-colour policy match |
| `positive_orange-brown_1.jpg` | KIT-METH-05 | inconclusive | 81.6% | EXPOSURE_CLIPPED |
| `positive_orange-brown_2.jpg` | KIT-METH-05 | inconclusive | 99.2% | EXPOSURE_CLIPPED |
| `positive_orange-brown_3.jpg` | KIT-METH-05 | positive | 95.1% | expected-colour policy match |
| `positive_orange-red_1.jpg` | KIT-METH-05 | positive | 98.4% | expected-colour policy match |
| `positive_orange-red_2.jpg` | KIT-METH-05 | inconclusive | 92.5% | EXPOSURE_CLIPPED |
| `positive_orange-red_3.jpg` | KIT-METH-05 | inconclusive | 64.0% | LOW_CONFIDENCE |
| `negative_no-reaction_1.jpg` | KIT-MDMA-03 | inconclusive | 96.5% | EXPOSURE_CLIPPED |
| `negative_no-reaction_2.jpg` | KIT-MDMA-03 | negative | 93.9% | NO_REACTION_CONFIRMATION_REQUIRED |
| `negative_no-reaction_3.jpg` | KIT-MDMA-03 | inconclusive | 93.3% | EXPOSURE_CLIPPED |
| `weak_partial_1.jpg` | KIT-METH-05 | inconclusive | 96.2% | EXPOSURE_CLIPPED |
| `weak_partial_2.jpg` | KIT-METH-05 | inconclusive | 75.8% | PARTIAL_REACTION |
| `weak_partial_3.jpg` | KIT-METH-05 | inconclusive | 85.5% | EXPOSURE_CLIPPED |
| `inconclusive_unreadable_dark.jpg` | KIT-METH-05 | inconclusive | 100.0% | EXPOSURE_DARK, TEST_REGION_UNREADABLE |
| `inconclusive_unreadable_overexposed.jpg` | KIT-METH-05 | inconclusive | 99.9% | CARD_NOT_FOUND, TEST_REGION_UNREADABLE |
| `inconclusive_unreadable_blur.jpg` | KIT-METH-05 | inconclusive | 35.0% | CARD_NOT_FOUND, EXPOSURE_DARK, LOW_CONFIDENCE |

Do not swap in a file just because its filename suggests a positive: the table
records the app's actual output, including the samples rejected by policy.

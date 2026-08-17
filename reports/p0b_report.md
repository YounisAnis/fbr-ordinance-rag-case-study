# P0-b - Structural parser - stage report

**Source:** `/tmp/fbr/repo/fbr-ordinance-rag-case-study/data/income_tax_ordinance_2001.pdf`

## Tier-2 structural gate

| Check | Result |
|---|---|
| Duplicate section numbers | none |
| Sections out of document order | 0 |
| Verified-omitted sections wrongly present | none |
| Sections detected outside pages 1-487 | none |
| Chapter-body pages with no section | none |
| Schedule units running backwards in a Part | 0 |
| Units demoted as nested sub-units | 1 |
| **Gate** | **PASSED** |

## Structural totals vs. the Phase-1 analysis baseline

| Element | Analysis baseline | This run | |
|---|---|---|---|
| Chapters | 13 | 13 | PASS |
| Parts | 64 | 64 | PASS |
| Divisions | 52 | 52 | PASS |
| Schedules | 15 | 15 | PASS |
| Sections | 369 | 369 | PASS |
| Schedule units | (measured this stage) | 416 | - |
| Units total | - | 785 | - |

## Units per region

| Region | Units |
|---|---|
| Chapter I - Preliminary | 3 |
| Chapter II - Charge of Tax | 16 |
| Chapter III - Tax on Taxable Income | 73 |
| Chapter IV - Common Rules | 15 |
| Chapter V - Provisions Governing Persons | 22 |
| Chapter VI - Special Industries | 12 |
| Chapter VII - International | 9 |
| Chapter VIII - Anti-Avoidance | 8 |
| Chapter IX - Minimum Tax | 2 |
| Chapter X - Procedure | 137 |
| Chapter XI - Administration | 45 |
| Chapter XII - Transitional Advance Tax Provisions | 17 |
| Chapter XIII - Miscellaneous | 10 |
| Second Schedule | 211 |
| Fourth Schedule | 9 |
| Fifth Schedule | 13 |
| Sixth Schedule | 38 |
| Seventh Schedule | 14 |
| Eighth Schedule | 8 |
| Ninth Schedule | 28 |
| Tenth Schedule | 11 |
| Eleventh Schedule | 10 |
| Thirteenth Schedule | 65 |
| Fourteenth Schedule | 9 |

## Running header vs. body content

The running header is not used as a label source. These ranges are where it contradicts the body, detected live rather than read from a constant:

| Pages | Header says | Body actually is |
|---|---|---|
| 169-187 | Chapter VII – International | Chapter VI - Special Industries |
| 762-767 | Eleventh  Schedule | Tenth Schedule |

Total pages carrying a wrong header: **25**. Every chunk from these pages will carry `header_conflict: true`.

## Schedule unit-marker indent (derived, not hardcoded)

| Schedule | Unit kind | Modal marker x0 |
|---|---|---|
| First | division | - |
| Second | clause | 72.0 |
| Third | division | - |
| Fourth | rule | 72.0 |
| Fifth | rule | 72.0 |
| Sixth | rule | 72.0 |
| Seventh | rule | 72.0 |
| Eighth | rule | 72.0 |
| Ninth | rule | 99.0 |
| Tenth | rule | 72.0 |
| Eleventh | rule | 72.0 |
| Twelfth | table | - |
| Thirteenth | list_item | 81.9 |
| Fourteenth | rule | 54.0 |
| Fifteenth | table | - |

The indent is the mode of that Schedule's own unit rows. It differs per Schedule (72.0 for most, 99.0 for the Ninth, 81.9 for the Thirteenth, 54.0 for the Fourteenth), which is why no single constant is used.

## Units demoted as nested sub-units

| Region | Part | Number | Page | Follows | Raw |
|---|---|---|---|---|---|
| Second Schedule | I | (3) | 564 | (56) | `(3) If during service, a judge dies, exemption from tax in r` |

Demoted because the number runs backwards inside its Part, which means it is a sub-unit sitting at the same left indent as its parent. Recorded, never dropped silently.

## Output

- `data/p0b_structure.json` - every heading and every unit with `kind, number, title, region, part, division, pdf_page, y, end_page, end_y, breadcrumb`

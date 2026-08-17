# Chunking Report

## 1. Chunk counts

| | Version 1 | Version 2 |
|---|---|---|
| Total chunks | 191 | **700** |
| From the main body | 191 | 461 |
| From the Schedules | 0 | 175 |
| Unique sections captured | 190 | **371** |

Version 1 produced **0** chunks from the Schedules -- pages 507 to 821 were skipped entirely. Those pages contain every tax rate table and every exemption in the Ordinance.

## 2. Coverage against the table of contents

The contents page lists **427** section identifiers. **64** of them it marks "Omitted", so they have no text to capture, leaving **363** sections that are in force.

The denominator matters. An earlier version of this report divided by 217 -- the subset whose contents entry happened to fit a rigid three-line pattern -- and reported 86.6%. Those 217 are the single-line titles, which are also the easiest to capture, so that subsample is biased in our favour. The figure below uses every identifier on the page.

| | Live sections captured | Coverage |
|---|---|---|
| Version 1 | 186 / 363 | 51.2% |
| Version 2 | 363 / 363 | **100.0%** |

Separately, **64 of the 64** repealed sections carry a short stub recording the fact of repeal and the Act that did it. They hold no repealed wording -- only the statement that the section is no longer in force, so "was section 62 repealed?" is answerable without cancelled law entering the corpus.

## 3. Are the answers to our test questions actually present?

If the section that holds an answer is missing from our data, no AI model can get that question right. This is a hard ceiling on accuracy.

| | Questions whose answer was missing |
|---|---|
| Version 1 | **27 of 84** |
| Version 2 | **0 of 84** |

### 27 questions that version 1 could never have answered

| # | Needed section | Question |
|---|---|---|
| 6 | `4C` | What is the super tax on high earning persons? |
| 7 | `5A` | Is there a tax on undistributed profits of a company? |
| 9 | `7E` | What is deemed income and how is it taxed? |
| 30 | `74` | What is a tax year? |
| 33 | `4B, 4C` | What is a super tax and when does it apply? |
| 34 | `7C, 7D, 7F, 100D` | Are builders and developers taxed differently from ordinary companies? |
| 38 | `15A` | What deductions are allowed when computing income from property? |
| 48 | `109A` | What is a controlled foreign company? |
| 51 | `59B` | What is group relief and who can claim it? |
| 53 | `113` | What is minimum tax and who does it apply to? |
| 58 | `130, 131` | What is the Appellate Tribunal and when can it be approached? |
| 59 | `205` | What is default surcharge and when is it charged? |
| 61 | `182, 182A` | What are the penalties for failing to file a return? |
| 64 | `153` | How is tax deducted on payments for goods and services? |
| 65 | `155` | How is rent of immovable property taxed at source? |
| 72 | `37A` | What are the tax rates on capital gains from securities? |
| 77 | `100` | How is income from oil and gas exploration computed? |
| 80 | `236C` | What is the rate of advance tax on the sale of immovable property? |
| 81 | `100A` | How are the profits and gains of a banking company computed? |
| 82 | `100B` | How are capital gains on listed securities computed and collected? |
| 83 | `99A` | What is the special procedure for traders who opt to be assessed under it? |
| 84 | `100BA` | How much extra tax applies to a person not on the active taxpayers list? |
| 85 | `100D` | How are the profits and gains of builders and developers computed? |
| 88 | `100E` | How are the profits of a small and medium enterprise computed? |
| 89 | `114C` | What is the threshold for economic transactions by ineligible persons? |
| 90 | `62` | Was section 62 repealed, and if so when? |
| 91 | `65D` | Is section 65D still available as a tax credit? |

## 4. Chunk sizes

- Smallest: 15 tokens
- Median:   378 tokens
- Largest:  900 tokens
- Average:  442 tokens

No chunk is over 1000 tokens, so five chunks fit comfortably inside the model's context window.

Chunks per Schedule:

- Second Schedule: 57
- First Schedule: 44
- Twelfth Schedule: 22
- Sixth Schedule: 11
- Seventh Schedule: 10
- Fifth Schedule: 6
- Ninth Schedule: 5
- Tenth Schedule: 4
- Third Schedule: 3
- Fourth Schedule: 3
- Eighth Schedule: 3
- Eleventh Schedule: 3
- Thirteenth Schedule: 2
- Fourteenth Schedule: 1
- Fifteenth Schedule: 1

## 5. Samples

**Body chunk -- Section 149: Salary**  
Chapter X (PROCEDURE), Part V, printed page 308, 647 tokens

```
149. Salary. — (1) Every 6[person responsible for] paying salary to an employee
shall, at the time of payment, deduct tax from the amount paid at the employee’s
average rate of tax computed at the rates specified in Division I of Part I of the First
Schedule on the estimated income of the employee c ...
```

**Schedule chunk -- First Schedule, Part I, Division I**  
Printed page 491, 859 tokens

```
1[ Division I

[Rates of Tax for Individuals and Association of Persons]

(1) Subject to clause (2), the rates of tax imposed on income of every
individual and association of persons except a salaried individual shall be
as set out in the following Table, namely:—
1[ ]

Provided that where the taxab ...
```

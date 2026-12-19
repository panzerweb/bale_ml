# Synthetic Dataset Generation Specification

**Current revision:** generator v2.1.0 retains four scenarios and adds buyer mappings to `geographic_patterns`, independently of telemetry. Preserve old archives; see [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md).

## 1. Goal and truthfulness

Build deterministic, **realistically structured** historical e-commerce/POS data for testing the machine-learning code and presenting a convincing, explainable simulation. The records are **not real sales** and must never be described as evidence of actual demand in Panabo or for actual businesses. The purpose of realistic text labels is readability, **not** concealment of provenance.

The synthetic generator and its configuration belong to the Python package (`src/bale_ml/...`) with a CLI wrapper `scripts/generate_synthetic_data.py`. Source records must be generated **before** models train. Never derive the synthetic “actual sales” targets from trained-model predictions; that invalidates evaluation.

## 2. Naming rules — especially important

**Never create human-readable names with artificial demonstration markers.**

| Field | Acceptable | Unacceptable |
|---|---|---|
| City | `Panabo City` | `Demo-Panabo`, `CityTest` |
| Barangay | `San Francisco`, `Gredu`, `New Pandan`, `Cagangohan` | `Demo-Sanfrancisco`, `Area-001`, `Fake Gredu` |
| Shop | `Tindahan ni Aling Nena`, `Pandan Family Grocery` | `Store-Demo`, `Mock Shop 1`, `Store A` |
| Product | `Jasmine Rice 5 kg`, `Banana Chips 100 g` | `Demo Product`, `Test Item 001` |
| Customer display name | `Mika`, `Carlo`, `Aileen` | `FakeCustomer_9`, `Demo User B` |

Store/area/product **IDs** may still be technical (`STR_0021`, `AREA_0007`, UUID etc.) and dataset filenames/metadata must explicitly say `synthetic` to preserve transparency. The restriction targets customer-facing labels, not metadata or schema. The website must always show **“Synthetic / Simulated Data — Not Actual Store Sales.”**

**Real geographic names:** Prefer reviewed Panabo barangays such as `Gredu`, `New Pandan`, `San Francisco`, `Cagangohan`, `New Visayas`, `Southern Davao`, `San Vicente`, `J.P. Laurel`, `Dapco`, `Tibungol`. Validate spelling/identity and official codes against:
- https://panabocity.gov.ph/barangays/
- https://psa.gov.ph/classification/psgc/barangays/1102315000

**Do not invent coordinates.** Load verified public area centroids or omit the map/coordinate field and use a sorted comparison table until a trustworthy geographic registry is available. No individual household locations. Do not conflate store-origin barangay and buyer-delivery barangay.

**Real business caution:** A verified place label such as `Gaisano Mall of Panabo` can be used as a **landmark in a location dictionary**; do not assign invented transaction volumes to the real mall or imply it is a participating Bale seller. Use naturally named **fictional businesses** for simulated sales. Do not copy real persons' contacts, exact addresses or tax identifiers.

## 3. Suggested natural store roster

Store names are invented illustrative labels; any accidental resemblance to an existing business is coincidental. Generate additional names using carefully curated local-language components and check duplicates, casing and awkward combinations.

| Store name | Approximate type | Geographic setting |
|---|---|---|
| Tindahan ni Aling Nena | Sari-sari / groceries | Gredu |
| Pandan Family Grocery | Groceries | New Pandan |
| Mang Kiko's Hardware | Hardware | San Francisco |
| Luna's Bakehouse | Bakery | Cagangohan |
| Gredu Home Essentials | Household goods | Gredu |
| Aling Tess Rice and Grocery | Rice and groceries | New Visayas |
| Davao North School Supplies | School and office goods | Southern Davao |
| San Vicente Fresh Goods | Groceries and fresh produce | San Vicente |
| Kapehan ni Tito Jun | Coffee and beverages | J.P. Laurel |
| Tibungol General Merchandise | Mixed retail | Tibungol |
| Dapco Everyday Mart | Convenience store | Dapco |
| Barangay Basket Grocery | Neighborhood groceries | San Francisco |

Do not force every store to carry every category or product; create realistic assortments and variation in store age, active periods, price bands, capacity, weekend opening patterns, reporting quality and operating schedules.

## 4. Product/category library

Use stable product identifiers and, where available, sellable variants. Examples:

| Category | Product display name | Example variant / unit |
|---|---|---|
| Rice & Grains | Jasmine Rice | 1 kg, 5 kg |
| Packaged Food | Canned Sardines | 155 g can |
| Packaged Food | Instant Noodles | 60 g pack |
| Beverages | Instant Coffee | 100 g pouch |
| Beverages | Bottled Drinking Water | 500 mL bottle |
| Household Essentials | Laundry Detergent | 500 g pouch |
| Personal Care | Shampoo | 170 mL bottle |
| School Supplies | Ruled Notebook | 80 leaves |
| Electronics & Accessories | USB-C Charging Cable | 1 m |
| Hardware | LED Light Bulb | 9 W |
| Bakery & Snacks | Banana Chips | 100 g pouch |
| Gifts & Decorations | Gift Wrap Roll | 2 m |
| Gifts & Decorations | Christmas String Lights | 10 m |
| Clothing | Plain Cotton T-shirt | Medium / Large |

Use natural casing and realistic unit labels; avoid trademarked product claims or fabricated vendor affiliation. Record `currency=PHP`, plausible unit prices/discounts, distinct store assortments, durable product-to-category relations and category-specific event effects. A `5 kg rice bag` quantity is number of **bags**, not 5 kg unless the target explicitly changes to weight.

## 5. Seasonal event calendar

Events are **application-defined inputs**, not proof that a surge actually occurs. Overlaps are allowed, record effective/known-at timestamps and specific dates for each year.

| Event | Proposed dates | Important nuance |
|---|---|---|
| Ber Months | Sept 1–Dec 31 | Marketing season, overlaps Christmas |
| Christmas Shopping | Dec 1–31 | Optional lead-up indicators before Dec 1 |
| Valentine's Shopping | Feb 1–14 | Events relevant to gifts/flowers/sweets, not all categories |
| Halloween | Oct 31 | Do **not** label all of November “Halloween” |
| Undas | Nov 1–2 | Separate local observance, optional lead-in |
| Back-to-School | Configurable verified local school dates | Do not assume identical school calendars across years |
| Store-specific Campaign | Recorded configured promotion dates | May differ by store/category/product |

Model features include `is_ber_months`, `is_christmas_season`, `is_valentines_season`, `is_halloween`, `is_undas`, `days_until_christmas`, `days_until_valentines` and promotion flags **only if scheduled and known by forecast issuance**. Some events may increase sales of some categories and decrease sales of others. Distinguish storewide events, barangay events and global calendar events.

## 6. Date range, sizes and computational constraints

**Standard scenario date span:** `2024-01-01` to `2026-11-30` inclusive for all four scenarios. This offers two complete Christmas periods (2024 and 2025), several Valentine's periods and a partial third Ber Months period. Data after the user-date/time cutoff must never be manufactured as historical actuals by default. This period can be adjusted from CLI configuration with a logged run manifest.

**Generator modes:**

| Mode | Example size | Purpose |
|---|---|---|
| `tiny` | 4 stores, 4 areas, ~90 days, a few thousand lines | Very fast package and website import smoke tests; **not** sufficient to validate annual seasonality |
| `standard` | 30–40 stores, 8–10 areas, 10–15 categories, ~100–300 products, multi-year dates | Full Colab CPU research/demonstration |
| `extended` | 80–120 stores, 15+ areas, more records | Optional scalability tests, not required for first passing build |

Actual line counts are configurable and recorded, not hard-coded assumptions. Prefer simple efficient generation rather than multi-million-row stress tests on the first Colab run.

## 7. Four required experimental scenarios

Implement the following profiles using a **common ID catalog, date period, random-seed policy and versioned generation functions** to make source differences transparent. They may be derived from a common latent generator; if so **disclose their overlap**, do not treat them as four independent real-world datasets.

### Scenario A — Everyday Retail Patterns (`ordinary_commerce`)

- Variation by store, day of week, category, monthly/weekly trend and modest random noise.
- Valid completed transactions with stable IDs; complete reporting for a clearly declared subset.
- Realistic product assortment, prices and store-specific volumes.
- Includes true zeros only with verified complete reporting and offered/available products.
- Purpose: baseline correctness and model comparison.

### Scenario B — Data Quality and Late Reporting (`reporting_challenges`)

- Start from the same or closely aligned clean process as A; deliberately add documented **exact duplicates, conflicting sale identities, cancellations, voids, invalid quantities, missing product keys, unsupported statuses, whitespace/casing/known aliases, record shuffling**.
- Simulate late `known_at` for some transactions and coverage statements; simulate partial-day reporting, closures and stockouts.
- Preserve a **private generator ground truth** for checks but do not let training read it.
- Purpose: prove cleansing, quarantine, true-zero and no-future-data rules. Audit exact mutation counts; do not assume that a cleaner is correct solely because accuracy scores look plausible.

### Scenario C — Geographic Mix and Store Differences (`geographic_patterns`)

- Assign stores to verified barangays. Vary category mix by store and area, store scale, active start dates and customer delivery-area distribution.
- Track **store-origin sales trends** explicitly. For online orders, optional buyer/delivery barangay can differ from seller barangay; this field cannot be treated as seller geography.
- Include some sparse area/category combinations and never invent area sales where no participating stores reported them.
- Purpose: validate geographic aggregation, map/table displays and geographic-feature ablation.

### Scenario D — Seasonal Events and Customer Interactions (`seasonal_behavior`)

- Include recurrent changes for Christmas, Valentine's and Ber Months and some temporary promotions, persistent demand shifts and intermittent selling.
- Generate time-ordered synthetic views → carts → purchases, with realistic incompleteness; tie completed purchase events to transactions **without double-counting**.
- Seasonal indicators must come from `seasonal_events.csv`, not a hidden feature derived from the target.
- Include some events where no sales uplift occurs to avoid teaching “all events cause demand increase.”
- Purpose: test event overlap, known-at timing, behavior features and ablation, and customer demo rankings.

## 8. Relationship of input tables

```text
areas.csv                 areas / store-origin geography
     ↑
stores.csv   ← product_offerings.csv → products.csv → categories.csv
     ↑                    ↑                ↑
transactions.csv ---------+----------------+
     ↑
coverage.csv, inventory_daily.csv, promotions.csv (optional)

user_events.csv → historical aggregate behavior features
order_buyer_areas.csv → optional separately labeled buyer/delivery geography
seasonal_events.csv → event flags based on the as-of calendar definition
```

Required/optional schema and IDs in `03_DATA_CONTRACTS.md`. Every synthetic ZIP needs a correct `dataset_manifest.json` with hashes and source type. Do not generate personal phone, email, street address or financial-card details. For simulated profiles keep fictional first names and preference weights only.

## 9. Invariants and generator acceptance

- Same seed + same configuration ⇒ same file content/checksums (deterministic date/order/ID generation).
- Distinct transaction item keys with deliberate exception sets in dirty profile only.
- `transaction_datetime <= known_at` where appropriate; explicit late arrival cases.
- All complete sales reference existing store, catalog, category and area identifiers; valid statuses.
- All completed quantities positive and finite; invalid deliberate mutations quarantined, not absorbed into totals.
- Missing/partial reports ≠ zero sales. Product not offered ≠ zero sales. Stockout ≠ evidence of low demand.
- Seasonal event coverage and overlap testable by day, year and geography.
- Profile D purchase events reconcile to transaction records; views/carts need not convert.
- Exported website files do not include raw user-level event history.
- Human-readable labels contain **no visible demo/mock/test prefixes**; technical provenance is explicit and unavoidable.
- Include `generation_report.json`: actual row counts, date range, store/category/product/area counts, seed, parameters, mutation counts and source caveats.

## 10. Example generator command contracts (to implement, not yet executable)

```bash
python scripts/generate_synthetic_data.py --profile ordinary_commerce --seed 42 --size standard --start-date 2024-01-01 --end-date 2026-11-30 --output artifacts/inputs/ordinary_commerce.zip
python scripts/generate_synthetic_data.py --profile reporting_challenges --seed 42 --size standard --start-date 2024-01-01 --end-date 2026-11-30 --output artifacts/inputs/reporting_challenges.zip
python scripts/generate_synthetic_data.py --profile geographic_patterns --seed 42 --size standard --start-date 2024-01-01 --end-date 2026-11-30 --output artifacts/inputs/geographic_patterns.zip
python scripts/generate_synthetic_data.py --profile seasonal_behavior --seed 42 --size standard --start-date 2024-01-01 --end-date 2026-11-30 --output artifacts/inputs/seasonal_behavior.zip
```

Generator must produce a compact `tiny` mode for automatic tests; the full command may be modified for actual CLI usability so long as contracts and documentation stay consistent. The goal is **repeatable, defensible experimental data**, not decorative fake dashboards.

# Vehicle Catalog — Target Daihatsu Models (Client-Approved List)

**Source:** Handwritten note dated 2026-08-24, signed by Mohammad Mahsul Islam, Dhaka Palace Co., Limited — "I hope, it's better to study below of this vehicles as follows." This is the authoritative target catalog of 28 Daihatsu models the business intends to source and list, cross-referenced here against Wikipedia's "Category:Daihatsu vehicles" for canonical naming and vehicle-class verification (confirmed via live search against Wikipedia and related sources, not from memory).

**This list replaces the placeholder 6-model shortlist (Tanto, Move, Mira, Wake, Rocky, Taft) used earlier in `todo.md` Step 37 and `data-model.md`.** Use the "Canonical name" column as the actual value stored in the `model` field everywhere in the system.

---

## 1. Full Catalog, Cross-Referenced

| # | Client's handwriting | Canonical name (Wikipedia) | Vehicle class | Notes |
|---|---|---|---|---|
| 1 | Atrai Van | Daihatsu Atrai | Kei (cargo van) | |
| 2 | Atrai Wagon | Daihatsu Atrai (Wagon variant) | Kei (passenger wagon) | Same base platform as #1, passenger-spec body variant |
| 3 | Cast | Daihatsu Cast | Kei | Model code LA250 |
| 4 | Coo | Daihatsu Coo | **Not kei** — compact tall wagon | ~1.3-1.5L; predecessor to the Thor |
| 5 | Copen | Daihatsu Copen | Kei | 660cc sports car |
| 6 | Esse | Daihatsu Esse | Kei | |
| 7 | Hijet Van | Daihatsu Hijet | Kei (van body) | Wikipedia covers Van/Truck under one "Hijet" article |
| 8 | Hijet Truck | Daihatsu Hijet | Kei (truck body) | Same article as #7, truck body variant |
| 9 | Mebius | Daihatsu Mebius | **Not kei** — compact MPV | Mechanically identical to the Toyota Prius v; unusually large for a Daihatsu-badged model |
| 10 | Mira | Daihatsu Mira | Kei | |
| 11 | Mira Cocoa | Daihatsu Mira Cocoa | Kei | |
| 12 | Mira Gino | Daihatsu Mira Gino | Kei (city-car class for the export "Trevis" variant only) | |
| 13 | Mira Tocot | Daihatsu Mira Tocot | Kei | |
| 14 | Mira e:s | Daihatsu Mira e:S | Kei | Note the capitalization: **e:S**, not "e:s" |
| 15 | Move | Daihatsu Move | Kei | |
| 16 | Move Canbus | Daihatsu Move Canbus | Kei | |
| 17 | Move Conte | Daihatsu Move Conte | Kei | |
| 18 | Move Latte | Daihatsu Move Latte | Kei | |
| 19 | Sonica | Daihatsu Sonica | Kei | |
| 20 | Taft | Daihatsu Taft (LA900, current generation) | Kei | Two other Wikipedia entries exist for older non-kei "Taft (F10)" export models from the 1970s-80s — confirm with the client that the **current LA900 kei generation** is what's intended, since the name has been reused across eras |
| 21 | Tanto | Daihatsu Tanto | Kei | |
| 22 | Tanto Exe | Daihatsu Tanto Exe | Kei | **Spelling correction:** earlier project notes (`study.md` listing L6) used "Tanto Exse" — the correct name, confirmed against Wikipedia and dealer inventory sites, is **"Tanto Exe"** (no second "s"). This should be corrected wherever it appears. |
| 23 | Wake | Daihatsu Wake | Kei | |
| 24 | Naked | Daihatsu Naked | Kei | Model code L750 |
| 25 | Terios | Daihatsu Terios | **Not kei** — mini/compact SUV | Only the Terios Kid (below) is kei-classed; the standard Terios itself is not, despite sharing a name family |
| 26 | Terios Kid (Jeep type) | Daihatsu Terios Kid | Kei | The kei-classed mini-SUV sibling of #25 |
| 27 | Rocky (1000cc) | Daihatsu Rocky (A200, current generation) | **Not kei** — subcompact crossover SUV | The "(1000cc)" annotation matches the current A200's 996cc turbo engine exactly, confirming this is the modern (2019-present) Rocky, not the 1980s-2002 Rugger-based Rocky (F300/F70), which used 1.6-2.7L engines and no longer exists in production |
| 28 | Thor (1000cc) | Daihatsu Thor | **Not kei** — mini MPV | 996cc engine; explicitly excluded from kei classification by Japan's exterior-dimension rules despite the small engine |

---

## 2. Important Flag: 5 of 28 Models Are Not Kei-Class

**Coo, Mebius, Terios (standard, not Kid), Rocky, and Thor are not kei cars** — they're compact cars, MPVs, or SUVs, classified differently under Japanese vehicle regulations (larger exterior dimensions and/or engine displacement, even where the engine itself is close to 1000cc as with Rocky and Thor). This has two concrete implications worth confirming with the client rather than assuming:

1. **Domain/branding.** The business's domain, `keicarhub.com`, was chosen to signal a kei-car specialist. Roughly 18% of the approved catalog falls outside that category. This may be entirely fine (many kei-car specialists also carry a handful of adjacent compact models), but it's worth a deliberate decision rather than a silent mismatch between the brand name and the actual inventory.
2. **Automobile tax handling.** The auction Rough Estimate documented in `study.md` §7 has a line item explicitly labeled *"Automobile tax (deposit in the case of a Kei-Car)"* — implying non-kei vehicles are taxed differently and the flat kei treatment doesn't apply. The data model needs a `vehicle_class` field (see Section 3 below) so the pricing/estimate logic doesn't silently apply kei-car tax assumptions to a Rocky or Thor listing.

## 3. Data Model Update Required

Add a `vehicle_class` attribute to the Listing entity in `data-model.md` (public field, since it's useful for customer filtering too):

| Attribute | Type | Values | Notes |
|---|---|---|---|
| `vehicle_class` | String (enum) | `KEI` \| `COMPACT` \| `SUV` \| `MPV` | Derived from the model per the table in Section 1 above; drives which automobile-tax logic applies in the internal Rough-Estimate-style pricing calculation |

Recommended enum mapping from Section 1: Coo → `MPV`, Mebius → `MPV`, Terios → `SUV`, Rocky → `SUV`, Thor → `MPV`; every other model in the catalog → `KEI`.

## 4. Corrections to Apply to Existing Documents

- **`study.md` / `sample-data.json` (listing L6):** rename `"Daihatsu Tanto Exse"` to `"Daihatsu Tanto Exe"` throughout.
- **`todo.md` Step 37:** replace the placeholder "Model attribute pre-populated with Tanto, Move, Mira, Wake, Rocky, Taft" with a reference to this full 28-model catalog.
- **`data-model.md` Section 3 (Listing entity):** add the `vehicle_class` attribute described above.

## 5. Open Question for the Client

Which generation of **Taft** is intended — only the current kei-class LA900, or should older non-kei Taft (F10) export-market vehicles also be in scope? The catalog above assumes **LA900 only**, since that matches the rest of the list being a modern-used-kei-car-plus-a-few-adjacent-models catalog, but this is worth a one-line confirmation rather than an assumption baked silently into the model list.

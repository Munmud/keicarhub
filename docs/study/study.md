# Study Notes: i-Auc Auction Platform (Source Material for keicarhub.com Sourcing Workflow)

This document compiles everything extracted from the uploaded screenshots (iPad photos of the **i-Auc** platform, `iauc.co.jp`, operated by 株式会社アイオーク / iOak Co., Ltd., since 2002). These are photos of a real Japanese used-car auction access portal that staff will use internally to source vehicles. This document exists so an AI agent without image access can still work from the same source material.

**Important: none of this internal terminology, these fields, or this workflow should ever be shown to customers.** Per the project's auction-visibility rule, this is exclusively for the staff-only sourcing/admin side of the system.

---

## 1. What i-Auc Is

i-Auc is a web-based (used on an iPad browser in these screenshots) portal that lets a registered dealer (`ID: W72799800` in these screenshots) search, view, and bid on vehicles listed across **multiple underlying Japanese auto auction houses** in one place. Observed underlying auction sites accessed through i-Auc:

- **AUCNET Kyoyuzaiko**
- **JU Kyoyuzaiko** / **JU Kanagawa One Price**
- **Quick Kyoyuzaiko**
- **Gulliver One Price** — a fourth underlying auction site identified in a second batch of screenshots; its listing used a notably more detailed, panel-by-panel condition report format than the others (see Section 6a)

The top bar on every screen shows: `MENU`, dealer `ID`, a `価格表示` (price display) toggle, a `DS ON/OFF` toggle, a `JP/EN` language toggle, and a red `Logout` button. The UI is available in English (as seen) or Japanese.

## 2. Main Navigation / Menu Structure

From the listing browse screens, the following action buttons recur:

- **Apply for purchase** (red button) — submit a bid/purchase request
- **Realwise Bid / Realbid** (Free Bid Fee) — a specific bidding mechanism with no extra fee
- **Print** — print the current listing/estimate
- **Market Price** — pricing reference tool
- **Rough Estimate** — opens the full landed-cost calculator (see Section 5)
- **Create Quotation**
- **Bid List** — the dealer's active bids
- **Terms**
- **Estimated Transport Cost**
- **Complaint/discharge deadline**
- Tabs: **My List A / B / C / D** — the dealer's own saved-listing folders
- A **search bar** (search by make/model/chassis code or Lot No.)
- A **"Please confirm the Notes ▼"** expandable disclaimer link above every listing's detail table

## 3. Auction Sheet Field Glossary (per-listing data fields)

Every listing exposes a long vertical field/value table. Observed fields, in the order they generally appear:

| Field | Meaning / Notes |
|---|---|
| Lot No. | Unique auction lot number for that sale |
| Grade | Trim level (e.g. "L", "G", "カスタムRS" / Custom RS, "Xスペシャル", "特Lスマートセレクション SA") |
| Grade Supplement | Additional trim qualifier, often blank |
| Year | Manufacture month/year (e.g. "Feb.2012") |
| cc | Engine displacement — always 660cc in this dataset (kei car class) |
| Inspection | Shaken (vehicle inspection/registration) expiry month/year, plus usage type in brackets, e.g. "Apr.2027 [自家用]" (自家用 = private/personal use) |
| Transmission | e.g. "4AT" ("IAT" appears to be an OCR/handwriting misread of "4AT" in several screenshots), "CVT" ("CAT" similarly likely a misread of "CVT") |
| Doors | Door count, always 5 in this dataset |
| A/C | Air conditioning present ("AC") |
| Fuel | Fuel type — "ガソリン" (gasoline) in all observed listings |
| Dimensions (Reference) | Length/width/height in cm, e.g. "長さ:339cm 幅:147cm 高さ:153cm" |
| Document | Recycling-fee deposit status, e.g. "預託済み8,730円" (deposit of ¥8,730 already made) or "預り証あり8,730円" (deposit receipt available) |
| Score | Overall condition score (e.g. 3.5, 4, 4.5) plus a qualifier such as "出品店自己申告 修復歴なし" (seller self-reported, no accident/repair history) or "AIS検査 修復歴なし" (third-party AIS-inspected, no repair history) |
| Exterior | Exterior condition grade letter (A/B/C/D scale) |
| Interior | Interior condition grade letter (A/B/C/D scale) |
| Odometer | Displayed as a rounded figure plus exact km in parentheses, e.g. "166,000km (165,803km)" |
| Drive | "2WD" or "4WD" |
| Exterior Color | Color name/category (often abbreviated/hard to read in these photos) |
| Color No. | Manufacturer paint code (e.g. "T19", "S28", "W16", "T22", "R59") |
| Seats/Load Capacity | Passenger count, e.g. "4人" (4 people) |
| Spec No. / Classification No. | Regulatory classification numbers, usually blank in this dataset |
| Type | Body type code, usually blank |
| Serial No. | Chassis serial, usually blank in the table (chassis code instead appears in the listing title, e.g. "L675S-0095267") |
| SAIKIDORI information | A section header for further inspection detail, contents not detailed in these captures |
| Equipment | Row of colored icon tags — see Section 4 |
| Inspection Comments | Free-text notes, frequently including a line like "■ささどり査定ダイレクト対象車両■引渡可能日9月14日" (eligible for "Sasadori" direct-assessment purchase; available-for-handover date) and a self-report line like "自己申告あり 評価3.5 外装_ 内装B" |
| Cautions / Declaration Field | Free-text seller-declared defects, e.g. "傷、凹み有り バックカメラ写らない パワーウインドウ、エアコン、ミラー良好" (scratches/dents present; backup camera doesn't display; power windows/AC/mirrors good) |
| Sales Points | Free-text positives, e.g. "社外7インチナビ" (aftermarket 7-inch navigation) |
| i-Auc Comments | Platform-added notes, often blank |
| Wholesale Price | The current asking/wholesale price in yen (this is the base "Vehicle price" used in the Rough Estimate) |
| Result | Listing status — observed values: **Active**, **Closed (for bidding)** |
| Auction Site | Which underlying auction house this lot is on |
| Number of Times Held | A running counter/session number for that auction site (e.g. "2996", "2997", "779", "619") |
| Holding Date | The date this auction session is held |
| Negotiation Deadline | Date + time (often 23:59 or a specific hour) by which a negotiated/fixed-price offer must be accepted |
| AIS Inspection Due Date | Either a date or "検査なし" (no inspection) |
| Stock No. | An internal stock/reference number, sometimes suffixed with a program name like "さきどり査定ダイレクト" ("Sakidori" advance-assessment direct program) |
| Vehicle Location | Prefecture/city where the car physically sits, e.g. "静岡/浜松市" (Shizuoka/Hamamatsu), "徳島/徳島市" (Tokushima), "岩手/盛岡市" (Iwate/Morioka), "大阪/寝屋川市" (Osaka/Neyagawa), "宮崎/宮崎市" (Miyazaki), "新潟/新潟市" (Niigata), "滋賀/栗東市" (Shiga/Ritto), "福岡/古賀市" (Fukuoka/Koga) |
| Status | Bracketed lifecycle tag — observed values: **[Applications accepted]**, **[Reception end]** |

Every listing detail screen ends with the disclaimer: *"No claim based on the above written information will be accepted. Check the following auction sheet carefully before making an application."* — and separately, under the body diagram: *"The above inspection is not a guarantee of the quality of the vehicle, but a reference for transactions between the members."*

## 4. Equipment Icon Tags

A colored row of short-code badges appears under "Equipment," observed combinations include: `KEY` (keyless entry), `AB` (airbag), `ABS`, `AW` (alloy wheels), `PS` (power steering), `PW` (power windows), `PS PW` combos, `TV`, `ナビ` (navigation), `BM`, `ETC` (electronic toll collection), `1DK`/similar. These are color-highlighted (yellow/green/red backgrounds seen) in the source screenshots to flag notable equipment at a glance.

## 5. Damage/Condition Code Legend (full, as captured)

This is the standard letter-code legend used on the body diagram (see Section 6) to mark condition issues at specific panel locations:

| Code | Meaning |
|---|---|
| A | Scratch |
| U | Dent |
| P | Paint Required |
| W | Repaired Mark |
| S | Rust |
| C | Corrosion |
| X | Replacement Required |
| B | Dent With other defects, deep scratch |
| G | Window screen chip and/or scratch |
| (cyan/teal highlight) | Replaced |

## 6. Body Diagram (AIS Inspection Diagram)

Each listing includes a schematic top-down/front car body diagram with labeled panel zones: フロントクロスメンバー (front cross member), コアサポ (core support), Aピラー ×2 (A-pillars), Bピラー ×2 (B-pillars), バックパネル (back panel), リアクロスメンバー (rear cross member), スペア (spare tire area), plus numbered zone codes like A1, A2, A3, B1, B2, B4, P2, U1, U2, W1, W2, W3, tt* (a center reference mark). Observed listings ranged from completely clean diagrams (no codes marked) to diagrams with multiple A/W/P/U/B codes marking specific scratches, dents, repaints, or repairs at specific body positions. The disclaimer under every diagram: *"The above inspection is not a guarantee of the quality of the vehicle, but a reference for transactions between the members."*

## 6a. Alternate Condition Report Format (Gulliver One Price) and Multi-Location Scheduling

One listing sourced from **Gulliver One Price** (a Daihatsu Move Canbus, chassis LA800S-0070890) used a meaningfully different, more granular condition-reporting format than the standard i-Auc body diagram + free-text cautions seen elsewhere in this dataset:

- **A per-part condition table**, listing each part (steering wheel, front window, front bumper, rear bumper, each front door, each door trim, each front seat, each step outer) with a short defect description and a size qualifier (小/中/大 — small/medium/large), e.g. "フロントバンパー: 汚れ 大" (front bumper: dirt, large).
- **A "Status" field of "Currently listed on a provisional basis"** rather than the usual "Applications accepted"/"Reception end"/"Active" states — suggesting Gulliver listings can be in a pre-final, provisional state before becoming fully bookable.
- **A "Result" of "Temporary"** rather than a firm wholesale price status.
- **A multi-day, multi-location "Schedule" table**, listing specific dates (e.g. Aug 22-28) each paired with a prefecture (alternating between 広島県/Hiroshima and 宮崎県/Miyazaki in this example) — this appears to represent a touring/rotating physical location schedule for the vehicle rather than a single fixed location, distinct from every other listing in this dataset which had one static "Vehicle Location."

This suggests that if the internal sourcing data model needs to support multiple auction platforms (not just i-Auc/AUCNET-style feeds), it should treat both the **condition-report structure** and the **location field** as potentially variable/richer per source, rather than assuming every listing has exactly one flat "Vehicle Location" string and one short "Cautions" free-text field. A flexible/JSON-ish internal notes field (already planned) comfortably absorbs this variation without a schema change.



Every listing has a "Rough Estimate" screen with a `Print` and `Close` button, showing:

**Header row:** Auction Site | Number of times held | Lot No. | Model | Inspection, followed by a prominent **Total amount** figure in yen, with the note: *"The above is a rough estimate. It may differ from the actual amount, which will be shown after you win the bid."*

**Line-item table:**

| Line item | Notes |
|---|---|
| Vehicle price | The wholesale/asking price, with consumption tax shown separately (10% observed throughout) |
| Successful bid fee | A radio-button choice of **four bidding mechanisms**: **Bidding/Realbid**, **i-Auc real**, **Negotiation**, **One price bid** — each has a different fee; observed fee amounts clustered around ¥20,000–26,600 plus 10% tax |
| Automobile tax (deposit in the case of a Kei-Car) | Often ¥0 in these examples, sometimes carrying the recycling deposit figure |
| Recycling fee | Varies substantially by vehicle — observed from ¥0 up to ¥66,443; this is Japan's mandatory 自動車リサイクル料金 |
| Transportation fee | Varies heavily by vehicle location relative to the delivery address — see Section 8 for observed figures |
| — checkbox | "Do not include transportation fee" — lets the buyer exclude delivery and arrange it separately |
| Transportation options | Radio choice: **i-Auc Transportation** / **Self-arranged** / **Direct** (marked "NG" in these examples, i.e. not available for this lot) |
| Total | Subtotal before final rounding |
| **Total amount** | Final all-in landed cost estimate in yen |
| Delivery address | The receiving address used for the estimate — every example in this dataset used the same address: **東京都羽村市神明台1-16-2** (Hamura-shi, Tokyo) |

**Standard footer disclaimer ("About Service Fees"):**
- *About automobile tax:* actual amount may differ depending on model year, load capacity, and fuel type — the shown figure is a guide only.
- *About the roughly estimated transportation fee:* (1) if the destination is Okinawa, the fee shown applies to transport to Naha Shinko/Naha New Port (including a BAF — Bunker Adjustment Factor), not to the shop; (2) the transportation fee shown is not final, guide only; (3) transportation fee may differ according to the vehicle's condition.

## 8. Observed Transportation Fee Variation (by vehicle location, same Tokyo delivery address)

| Vehicle location | Transportation fee (pre-tax) |
|---|---|
| Shizuoka / Hamamatsu | ¥23,475 |
| Kanagawa / Odawara | ¥13,938 |
| Tokushima | ¥43,806 (notably higher — likely reflects ferry/longer-haul shipping) |
| Osaka / Neyagawa | ¥34,060 |
| Iwate / Morioka | ¥53,867 |
| Niigata / Niigata | ¥30,078 |
| (unspecified, one listing) | ¥66,443 recycling fee example — an outlier, likely a larger/older-spec vehicle with a higher mandated recycling cost |

This confirms transportation cost is a meaningful, location-dependent variable that any internal cost calculator needs to account for per listing rather than using a flat average.

## 9. Order/Listing Lifecycle States Observed

- **Active** — currently biddable
- **[Applications accepted]** — currently open to purchase applications
- **[Reception end]** — application window closed
- **Closed (for bidding)** — bidding has ended (seen paired with a wholesale price and a final "0" figure)

These are the *auction platform's own* internal states — distinct from (and a source/input into) the internal sourcing status fields our own system tracks (see Section 11).

## 10. Sample Vehicle Data Set (all listings identified in the source images)

*This table matches the consolidated listings in `sample-data.json`/`sample-data.csv` (IDs L1-L13). A couple of ID associations (marked "inferred") were reconstructed by matching deposit/fee figures across screenshots taken mid-scroll, since a single listing sometimes spanned several photos.*

| ID | Model / Chassis Code | Grade | Year | Odometer | Score | Wholesale Price | Auction Site | Vehicle Location |
|---|---|---|---|---|---|---|---|---|
| L1 | Daihatsu Mira Cocoa, L675S-0095267 | ココアXスペシャル (Cocoa X Special) | Feb.2012 | 166,000km | 3.5 | ¥55,000 | AUCNET Kyoyuzaiko | Shizuoka/Hamamatsu |
| L2 | Daihatsu Mira Gino, L650S-0059914 | L | Jun.2007 | 81,000km | 3.5 | ¥69,000 | JU Kanagawa One Price | Kanagawa/Odawara |
| L3 | Daihatsu Mira e:s, LA300S-1362283 | X_SA | Jan.2016 | 109,000km | 3.5 | ¥90,000 | AUCNET Kyoyuzaiko | Tokushima |
| L4 | Daihatsu Atrai Wagon, S321G-0055420 | カスタム TB RS リミテッド (Custom TB RS Limited) | Sep.2013 | 100,000km | 3.5 | ¥120,000 | AUCNET Kyoyuzaiko | Shiga/Ritto |
| L5 | Daihatsu Tanto, L350S-0124249 | カスタムRS (Custom RS) | Jul.2005 | 71,000km | 4.5 | ¥50,000 (Closed) | AUCNET Kyoyuzaiko | Osaka/Neyagawa |
| L6 | Daihatsu Tanto Exe (タントエグゼ) | G | 2011 | 108,000km | 4 | ¥50,000 | Quick Kyoyuzaiko | Miyazaki |
| L7 | Daihatsu Tanto (pink, custom) | カスタムRS (Custom RS) | Jun.2010 | 133,000km | 3.5 | ¥70,000 | AUCNET Kyoyuzaiko | Iwate/Morioka |
| L8 | Daihatsu kei car (printed sheet, illegible) | ~Custom G | ~2010-2011 | — | 3.5 | — | (handwritten/printed sheet, site unclear) | — |
| L9 | Daihatsu kei car (white) | カスタムG (Custom G) | Aug.2011 | 110,000km | 3.5 | ¥80,000 | JU Kyoyuzaiko | Fukuoka/Koga |
| L10 | Daihatsu Move (gold) | L | Oct.2011 | 112,000km | 4 | ¥50,000 | AUCNET Kyoyuzaiko | Miyazaki *(inferred)* |
| L11 | Daihatsu Move, LA100S-0292536 | 特 Lスマートセレクション SA | Jul.2014 | 141,000km | 3.5 | ¥59,000 | AUCNET Kyoyuzaiko | Niigata |
| L12 | Daihatsu Move, LA100S-1083101 | カスタムRS_SA (Custom RS SA) | Apr.2014 | 193,000km | 3.5 | ¥50,000 | AUCNET Kyoyuzaiko | Shimane/Matsue |
| L13 | Daihatsu Move Canbus, LA800S-0070890 | GメイクアップSA II (G Make-up SA II) | Sep.2017 | 187,000km | 3.5 | ¥315,000 | Gulliver One Price | Miyazaki (touring schedule) |

*Note: L3's fields were completed once its Rough Estimate screen (captured on a later screenshot) was matched back to lot 80451. L8 was too glare-obscured to extract reliably and is kept only as a placeholder — see `sample-data.json` for the full flag.*

## 11. Implications for the keicarhub.com Build

This study directly informs the **internal, staff-only sourcing fields** already planned in the todo.md (Section F / Step 42, "internal-only sourcing fields"). Based on this material, those internal fields should capture at minimum:

- Auction site name (e.g. AUCNET Kyoyuzaiko, JU Kyoyuzaiko, Quick Kyoyuzaiko)
- Lot number
- Grade/trim (Japanese trim name)
- Score (numeric condition score) + score qualifier (self-reported vs. AIS-inspected)
- Exterior/Interior letter grades
- Equipment tag list
- Inspection comments (free text)
- Cautions/declared defects (free text)
- Sales points (free text)
- Wholesale price
- Recycling fee (varies per vehicle — do not assume a flat figure)
- Transportation fee (varies significantly by vehicle location — must be looked up/entered per listing, not defaulted)
- Successful-bid-fee mechanism used (Bidding/Realbid, i-Auc real, Negotiation, or One-price bid) and its fee amount
- Negotiation deadline (this maps directly to the internal "bid/negotiation deadline" field already planned)
- Vehicle location (prefecture/city)
- Auction platform status (Active / Applications accepted / Reception end / Closed)

The **customer-facing "Condition Grade"** field (Step 40 in todo.md) should map to the Score field here (e.g. "3.5," "4," "4.5"), and the **customer-facing "Condition Report" image** (Step 46) should map to the auction sheet/body-diagram scan shown in these screenshots — with all auction-site names, lot numbers, and negotiation deadlines stripped out before anything reaches the public listing, per the auction-visibility rule.

The **estimated total price** shown to customers should be built from the same Rough Estimate formula documented in Section 7 (vehicle price + successful bid fee + automobile tax + recycling fee + transportation fee), consistent with the pricing formula already established earlier in this project's planning.

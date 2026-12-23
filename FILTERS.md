# Friendly Diamonds filters: exact names and values

Read from the live site (filter panels, `/api/us/diamond/filter/min-max`, and the requests the
pages make) and tried against the API on 2026-12-22. The code copy is
`friendly_agent/backend/cyo/filters.py`, `backend/loose_diamond/filters.py` and
`backend/shared/values.py` (jewelry: [FINE_JEWELRY_API.md](FINE_JEWELRY_API.md)); `tests/test_filters.py` checks it
against the live site, so a change on the site fails a test.

**The API is strict and fails quietly.** Use these spellings exactly. The backend converts what
people and the model write ("hidden halo", "d-f", "Very Good") and rejects anything else with
the valid list.

## Ring settings: `GET /api/us/config/setting/list`

Always sent with `Category=ring` and `page=N` (12 to 14 settings a page; 225 settings in all).

| Filter | Parameter | Exact values | Notes |
|---|---|---|---|
| Style | `Style` | `Solitaire` `Halo` `Side-Stone` `Three-Stone` `Vintage` `Hidden-Halo` `Crest` `Twisted` `Bezel` | Hyphen, never a space: `hidden halo` is a **422**. Case does not matter. |
| Center diamond shape | `Shape` | `Round` `Oval` `Pear` `Cushion` `Princess` `Radiant` `Emerald` `Heart` `Asscher` `Marquise` | Case does not matter here (it does for diamonds). Also exposed as a flag on each setting (`item["round"]`). |
| Band width | `BandWidth` | `1.5mm-2mm` `2mm-3mm` `3mm-4mm` `Above-4mm` | |
| Profile | `Profile` | `Low` `High` | |
| Accent diamond spread | `AccentSpread` | `50` `75` `100` | Percent, number only. Not for solitaires. |
| Accent diamond carat | `AccentCarat` | `Under-0.5ct` `0.5ct-1ct` `1ct-1.5ct` `1.5ct-2ct` | Not for solitaires. |
| Setting price | `PriceFrom` + `PriceTo` | numbers | **Send both.** `PriceTo` alone returns 0. The backend filters price itself instead. |
| Ships by | `Estdate` | a number of days, such as `8` | The site maps dates to numbers (Jan 5 is `8`). Not used by the agent. |
| Metal | `Metal` | `10KtWhiteGold` `10KtYellowGold` `10KtRoseGold` `14Kt…` `18Kt…` `Platinum` | Only changes which metal a card shows; it never removes a setting. Not sent. |
| Sort | `Sort` | `Featured` `Bestseller` `NewArrival` `PriceLow` `PriceHigh` | The backend sorts itself. |

## Loose diamonds: `GET /api/us/diamond/filter/loose`

Sent as `module_type=cyo`, `page=N` (60 per page, at most 10 pages).

| Filter | Parameter | Exact values | Notes |
|---|---|---|---|
| Shape | `Shape` | `Round` `Oval` `Pear` `Marquise` `Emerald` `Princess` `Cushion` `Radiant` `Heart` `Asscher` | **First letter capital.** `round` returns 0 stones. |
| Carat | `CaratFrom`, `CaratTo` | numbers | Either one alone works. |
| Price | `PriceFrom`, `PriceTo` | numbers | Either one alone works (unlike settings). |
| Color | `Color` | `D E F G H I J K L M` (D is colorless) | Comma list, **upper case**. A range like `D-F` returns 0. |
| Clarity | `Clarity` | `FL IF VVS1 VVS2 VS1 VS2 SI1 SI2 I1` | Comma list, upper case. |
| Cut | `Cut` | `ID EX VG GD FR` | ideal, excellent, very good, **good = `GD`**, fair. `G` matches nothing. |
| Polish | `Polish` | `EX VG GD FR` | Comma list. |
| Symmetry | `Symmetry` | `ID EX VG GD FR` | Comma list. |
| Certificate lab | `Report` | `IGI` `GIA` `GCAL` | |
| Diamond score | `DiamondScore` | `Exceptional` (90+) `Signature` (80+) `Premium` (70+) `Good` (60+) | Each tier includes the better ones. |
| Length to width | `LWRatioFrom`, `LWRatioTo` | numbers, 0.8 to 2.5 | `RatioFrom/To` and `LwRatio…` do nothing. |
| Depth, table | `DepthFrom/To`, `TableFrom/To` | numbers | Work; not used by the agent. |
| Ships by | `Estdate` | `9` `10` `12` `13` `15` `16` | Days. Not used by the agent. |
| Sort | `Sort` | `BestValue` `PriceLow` `PriceHigh` `CaratHigh` `CaratLow` `ColorHigh` `ColorLow` `ClarityHigh` `ClarityLow` `ScoreHigh` `ScoreLow` | `ColorHigh` and `ClarityHigh` put the best grade first. An unknown value is silently ignored. **`CutHigh` and `CutLow` are listed on the site but return a 500**, so the agent never sends them. |

The agent's words for these live in `filters.DIAMOND_SORTS` (`price_asc`, `carat_desc`,
`color_desc`, `score_desc`, and so on).

## Known gaps and quirks

- **Colored diamonds** (blue, pink, yellow, red, green) are a separate catalog
  (`/fancy-colored-diamonds`) that the agent does not search. The API route for it is not mapped.
- **Fluorescence:** only `None` returned stones in testing, and `QuickShip` returned 0.
  Neither is used.
- **Ready to Ship** (the switch on the settings page) opens a different catalog of finished
  rings (`/ready-to-ship-engagement-rings`), not a filter on settings.
- **Preset rings** (`/preset-engagement-rings`) are also separate: finished rings, not CYO.
- **Diamond first:** the site also lets a customer start with a diamond (`/loose-diamonds?cyo=ring`)
  and then pick the setting. The agent only does setting first.
- Prices from both APIs already include the 50% sale; a setting's price is for the setting alone.

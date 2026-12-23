# Fine jewelry APIs

Captured from the live site (its requests and page scripts) and tried with our key on
2026-12-23. Same base URL and `fd-api-key` header as the ring APIs. All are GET.
**The agent uses** the list, detail and description routes (`backend/fine_jewelry/`).

## Routes

| Route | Returns | Tested |
|---|---|---|
| `/api/us/config/shop/lister-cards` | Product list, 12 a page (864 products, 72 pages) | Works |
| `/api/us/config/shop/filters/min-max` | The filter names, values and price range | Works (`?sub_type=Stud-earring` gave 422) |
| `/api/us/config/shop/detail/{slug}` | One product: price, metals, carat options, stone specs | Works; unknown slug is 404 |
| `/api/us/config/shop/size/detail/{slug}` | Sizes and chain length | Works |
| `/api/us/config/shop/attribute/detail/{slug}` | Product attributes | Works |
| `/api/us/config/shop/detail/description/{slug}` | Long description | Works |
| `/api/us/config/product-review/{id}` | Reviews and average rating | Works |
| `/api/us/config/bundles/christmas-sets/list` | Jewelry sets (47) | Works |
| `/api/us/config/bundles/christmas-sets/filters/min-max` | Set filters: price, metal, sort | Works |
| `/api/us/config/shop/sale-lister-cards` | Sale list | Works but returned 0 products |
| `/api/us/config/shop/list/dropdown?sn={sn}` | Initial-necklace dropdown | Returned empty for a bracelet |

`{slug}` is the last part of the product URL, such as `paula-round-fashion-bracelet-afdfbr8001`.
In a list result it is the end of `default_selection.path`.

## List filters (`lister-cards`)

`page=N` plus any of these. Several categories or colors can be joined with commas.

| Filter | Parameter | Exact values |
|---|---|---|
| Category | `Style` | `Tennis-bracelet` `Full-eternity-ring` (Eternity Rings) `Couple-bands-ring` `Band-ring` (Women's Wedding Rings) `Stud-earring` `Tennis-necklace` `Solitaire-necklace` `Hoop-earring` `Huggie-earring` `Anniversary-ring` `Five-stone` `Seven-stone` `Toi-et-moi-ring` `Fashion-bracelet` `Fashion-earring` `Hues-ring` `Soiree-ring` `Soiree-earring` `Roses-portraits-ring` `Fashion-necklace` `Openable-bangle` `Initial-necklace` `Mens-ring` |
| Diamond color | `FancyColor` | `white_diamond` (colorless) `black` `brown` `cherry_cognac` `ice_blue` `treated_yellow` (Lemon Yellow) `ocean_green` `purple` `royal_blue` `as_grown_yellow` (Sunlit Yellow) `vivid_pink` |
| Shape | `Shape` | `Round` `Oval` `Cushion` `Emerald` `Pear` `Princess` `Heart` `Marquise` `Baguette` `Tapper` `Radiant` `Asscher` |
| Metal | `Metal` | `10KtWhiteGold` `10KtYellowGold` `10KtRoseGold` `14Kt…` `18Kt…` `Platinum` |
| Price | `PriceFrom`, `PriceTo` | numbers ($425 to $33,405); either works alone |
| Total carat | `Carat` | whole numbers such as `1`, `2`, `3`, `10` |
| Ships by | `Shipdate` | a value from `min-max`, such as `3_days` (changes daily) |
| Sort | `Sort` | `Featured` `NewArrival` `PriceLow` `PriceHigh` |

## How it differs from the ring APIs (easy to get wrong)

- Category is `Style`, color is `FancyColor`, ship date is `Shipdate` (rings use `Estdate`).
- A bad `Metal`, `Sort` or `Shipdate` is a **422**. A bad `Style` or `FancyColor` returns **0 products**.
  `Stud earring` with a space returns 0.
- **`Bestseller` sort does not exist here** (422), though ring settings have it.
- `Carat=0.5` and `Carat=1-2` are silently ignored (all 864 come back).
- `Size` changed nothing in testing.
- `Shape` is not case-sensitive here (it is for loose diamonds).
- `Asscher` is listed but has 0 products.
- `PriceHigh` does not return products in price order, so the agent sorts that one itself.
- For colored-diamond pieces the detail route returns the white-diamond price; use the list price.
- A detail variant (metal and carat) is `?variant=14ktrg-100ct`; an unknown variant is a 404.
- Prices are `sale_price` (after the 50% sale) and `list_price`.

## Not found or not checked

- No cart route for jewelry was captured.
- Jewelry sets: only the `christmas-sets` collection was seen.

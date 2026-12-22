# Supplemental dessert and soup menu

This is a separate, documented extension to the official seed. It does
not edit, rename, renumber, or replace any official restaurant or dish:
`data/restaurants.json`, `data/restaurants.csv`, `data/dishes.json`, and
`data/dishes.csv` remain the official 120-restaurant / 3,000-dish seed,
with official IDs `R001`–`R120` and `D0001`–`D3000` unchanged.

`data/supplemental_dishes.json` adds 60 clearly labelled dishes
(`S0001`–`S0060`, each with `"source": "supplemental"` and an explicit
`"category"`). Every supported city gets five desserts and five soups,
attached to five existing open restaurants in that city. All supplemental
desserts cost Rs 139–199, so “dessert under 200” returns actual cards in
every city. The soup set includes gentle vegetarian soups for a sick/light
request, plus egg and chicken soups that remain hidden from vegetarian
profiles.

The same fields and guardrails apply as for official dishes:
`veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`,
`prep_minutes`, and `rating` are checked in code before a dish is shown,
added, previewed, or ordered. In particular, each city has allergen-free
dessert and soup options, while dairy/soy/egg items declare those
allergens explicitly. Supplemental dishes are loaded only through
`load_catalog_dishes()`; `load_dishes()` still returns exactly the
official seed for dataset-count and ID checks.

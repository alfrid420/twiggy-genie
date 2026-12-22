import unittest
from collections import Counter

from app import core
from app.genie import Genie
from app.store import TwiggyStore

CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
DESSERT_TERMS = (
    "rasmalai", "gulab jamun", "brownie", "fruit custard", "chikki",
    "sorbet", "payasam", "baked yogurt", "chocolate mousse", "cream cup",
)


def make_genie(city="Hyderabad", diet="veg", allergens=("peanut",),
               budget=1000):
    store = TwiggyStore()
    store.set_profile("u", diet=diet, allergens=list(allergens),
                      city=city, budget=budget)
    return store, Genie(store)


class SupplementalCatalogTests(unittest.TestCase):
    def test_official_seed_unchanged_and_supplemental_separate(self):
        official = core.load_dishes()
        supplemental = core.load_supplemental_dishes()
        catalog = core.load_catalog_dishes()
        restaurants = {r["id"]: r for r in core.load_restaurants()}

        self.assertEqual(len(official), 3000)
        self.assertEqual(official[0]["id"], "D0001")
        self.assertEqual(official[-1]["id"], "D3000")
        self.assertTrue(all("category" not in d and "source" not in d
                            for d in official))
        self.assertFalse(any("soup" in d["name"].lower()
                             for d in official))

        self.assertEqual(len(supplemental), 60)
        self.assertEqual(len(catalog), 3060)
        self.assertEqual([d["id"] for d in supplemental],
                         [f"S{i:04d}" for i in range(1, 61)])
        self.assertTrue({d["id"] for d in official}.isdisjoint(
            d["id"] for d in supplemental))
        self.assertTrue(all(d["source"] == "supplemental"
                            for d in supplemental))
        self.assertEqual(Counter(d["category"] for d in supplemental),
                         {"dessert": 30, "soup": 30})

        for city in CITIES:
            rows = [d for d in supplemental
                    if restaurants[d["restaurant_id"]]["city"] == city]
            self.assertEqual(len(rows), 10, city)
            self.assertEqual(Counter(d["category"] for d in rows),
                             {"dessert": 5, "soup": 5}, city)
            self.assertTrue(all(
                restaurants[d["restaurant_id"]]["is_open"] for d in rows),
                city)
            desserts = [d for d in rows if d["category"] == "dessert"]
            soups = [d for d in rows if d["category"] == "soup"]
            self.assertTrue(all(d["price"] <= 199 for d in desserts), city)
            self.assertTrue(any(d["price"] <= 149 for d in desserts), city)
            self.assertTrue(any(d["price"] <= 149 for d in soups), city)
            self.assertEqual({d["veg_type"] for d in soups},
                             {"veg", "egg", "nonveg"}, city)
            self.assertTrue(any(not d["allergens"] for d in desserts), city)
            self.assertTrue(any(not d["allergens"] for d in soups), city)

    def test_core_menu_and_search_category_filters(self):
        menu = core.get_menu("R046", diet="veg", allergens=["peanut"],
                             category="dessert")
        self.assertTrue(any(d["id"] == "S0031" for d in menu["dishes"]))
        self.assertTrue(all(
            d.get("category") == "dessert"
            or any(term in d["name"].lower() for term in DESSERT_TERMS)
            for d in menu["dishes"]))

        menu = core.get_menu("R046", diet="veg", allergens=["peanut"],
                             category="soup")
        self.assertEqual([d["name"] for d in menu["dishes"]],
                         ["Clear Vegetable Soup"])

        results = core.search_restaurants(
            city="Hyderabad", query="soup", diet="veg",
            allergens=["peanut"], limit=20)
        self.assertTrue(results)
        self.assertTrue(all(r["matching_dish_count"] > 0
                            for r in results))


class SupplementalGenieTests(unittest.TestCase):
    def test_every_city_actual_dessert_and_soup_cards(self):
        for city in CITIES:
            _, genie = make_genie(city=city)
            dessert = genie.handle("u", "dessert under 200")
            self.assertGreaterEqual(len(dessert["dishes"]), 3,
                                    (city, dessert))
            self.assertTrue(all(
                d["price"] <= 200 and d["veg_type"] == "veg"
                and "peanut" not in d["allergens"]
                and any(term in d["name"].lower()
                        for term in DESSERT_TERMS)
                for d in dessert["dishes"]), (city, dessert["dishes"]))

            soup = genie.handle("u", "soup")
            self.assertGreaterEqual(len(soup["dishes"]), 3, (city, soup))
            self.assertTrue(all(
                "soup" in d["name"].lower()
                and d["veg_type"] == "veg"
                and "peanut" not in d["allergens"]
                and d["spice_level"] <= 2
                for d in soup["dishes"]), (city, soup["dishes"]))

    def test_nonveg_soup_and_veg_exclusion(self):
        _, genie = make_genie(diet="any")
        soup = genie.handle("u", "soup")
        names = [d["name"] for d in soup["dishes"]]
        self.assertIn("Chicken Clear Soup", names)
        self.assertIn("Egg Drop Soup", names)

        _, genie = make_genie(diet="veg")
        soup = genie.handle("u", "soup")
        self.assertTrue(all(d["veg_type"] == "veg"
                            for d in soup["dishes"]))
        self.assertNotIn("Chicken Clear Soup",
                         [d["name"] for d in soup["dishes"]])

    def test_allergen_and_budget_safe_actual_cards(self):
        for city in CITIES:
            _, genie = make_genie(
                city=city, allergens=("peanut", "dairy"), budget=200)
            dessert = genie.handle("u", "dessert under 200")
            self.assertTrue(dessert["dishes"], (city, dessert))
            self.assertTrue(all(
                not {"peanut", "dairy"} & set(d["allergens"])
                and d["price"] <= 200
                for d in dessert["dishes"]), (city, dessert["dishes"]))

            _, genie = make_genie(city=city, budget=150)
            for message in ("dessert under 200", "soup"):
                result = genie.handle("u", message)
                self.assertTrue(result["dishes"], (city, message, result))
                self.assertTrue(all(d["price"] <= 150
                                    for d in result["dishes"]),
                                (city, message, result["dishes"]))

        _, genie = make_genie(allergens=("peanut", "soy"))
        soup = genie.handle("u", "soup")
        self.assertTrue(soup["dishes"])
        self.assertTrue(all("soy" not in d["allergens"]
                            for d in soup["dishes"]))

    def test_sick_light_soup_first_plus_khichdi(self):
        _, genie = make_genie()
        result = genie.handle("u", "I am feeling sick")
        names = [d["name"].lower() for d in result["dishes"]]
        self.assertIn("soup", names[0], result)
        self.assertTrue(any("khichdi" in name for name in names), result)
        self.assertTrue(all(d["spice_level"] <= 2
                            and d["veg_type"] == "veg"
                            and "peanut" not in d["allergens"]
                            for d in result["dishes"]))

    def test_add_first_dessert_and_soup_exact(self):
        for message in ("dessert under 200", "soup"):
            _, genie = make_genie()
            result = genie.handle("u", message)
            added = genie.handle("u", "add 1")
            self.assertEqual(added["cart"]["items"][0]["dish_id"],
                             result["dishes"][0]["id"], message)
            self.assertEqual(added["cart"]["items"][0]["name"],
                             result["dishes"][0]["name"], message)


if __name__ == "__main__":
    unittest.main()

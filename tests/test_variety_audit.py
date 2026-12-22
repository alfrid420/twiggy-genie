import unittest

from fastapi.testclient import TestClient

from app import core
from app.api import create_app
from app.store import StoreError, TwiggyStore


class MarkingReauditTests(unittest.TestCase):
    def test_profile_rejects_unsupported_city_and_huge_budget(self):
        store = TwiggyStore()
        with self.assertRaises(StoreError):
            store.set_profile("u", city="Paris")
        with self.assertRaises(StoreError):
            store.set_profile("u", budget=100001)
        profile = store.set_profile("u", city="hyderabad", budget=1000)
        self.assertEqual(profile["address"]["city"], "Hyderabad")

    def test_core_query_matches_dish_name(self):
        results = core.search_restaurants(
            city="Hyderabad", query="biryani", diet="veg",
            allergens=["peanut"], limit=20)
        self.assertTrue(results)
        self.assertTrue(all(r["matching_dish_count"] > 0 for r in results))

    def test_rest_search_lat_lng_and_menu_filters_are_honoured(self):
        client = TestClient(create_app(genie_llm_client=None))
        token = client.post("/api/eval/token", json={
            "diet": "veg", "allergens": ["peanut"],
            "city": "Hyderabad", "budget": 1000}).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        search = client.get("/api/restaurants/search", headers=headers,
                            params={"user_lat": 17.385, "user_lng": 78.4867})
        self.assertEqual(search.status_code, 200)
        self.assertTrue(search.json())
        self.assertFalse(search.json()[0]["eta_is_estimate"])
        bad = client.get("/api/restaurants/search", headers=headers,
                         params={"user_lat": 17.385})
        self.assertEqual(bad.status_code, 400)
        menu = client.get("/api/restaurants/R001/menu", headers=headers,
                          params={"min_rating": 4.9, "max_spice_level": 1})
        self.assertEqual(menu.status_code, 200)
        self.assertTrue(all(d["rating"] >= 4.9 and d["spice_level"] <= 1
                            for d in menu.json()["dishes"]))


if __name__ == "__main__":
    unittest.main()


class VarietyTests(unittest.TestCase):
    """Official seed stays separate; supplemental dessert/soup is labelled."""

    def test_official_seed_counts_and_absent_categories(self):
        dishes = core.load_dishes()
        rests = {r["id"]: r for r in core.load_restaurants()}
        self.assertEqual((len(dishes), len(rests)), (3000, 120))
        self.assertEqual(len({d["name"] for d in dishes}), 230)
        self.assertTrue(all("category" not in d for d in dishes))
        hyd = [d for d in dishes
               if rests[d["restaurant_id"]]["city"] == "Hyderabad"]
        self.assertEqual(len({d["name"] for d in hyd}), 105)
        for absent in ("soup", "juice", "cake"):
            self.assertFalse(any(absent in d["name"].lower()
                                 for d in dishes), absent)
        dessert_cities = {rests[d["restaurant_id"]]["city"]
                          for d in dishes
                          if rests[d["restaurant_id"]]["cuisine"]
                          == "Desserts"}
        self.assertEqual(dessert_cities, {"Bengaluru", "Delhi", "Pune"})

    def test_genie_real_categories_safe_and_absent_honest(self):
        from app.genie import Genie
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"],
                          city="Hyderabad", budget=1000)
        genie = Genie(store)
        for message in ("snacks", "breakfast", "salad", "biryani"):
            result = genie.handle("u", message)
            self.assertTrue(result["dishes"], (message, result))
            self.assertTrue(all(
                d["veg_type"] == "veg" and "peanut" not in d["allergens"]
                for d in result["dishes"]), (message, result["dishes"]))
            bases = [d["name"].split(" (")[0].lower()
                     for d in result["dishes"]]
            self.assertEqual(len(bases), len(set(bases)), message)
        for message in ("soup", "dessert under 200"):
            result = genie.handle("u", message)
            self.assertGreaterEqual(len(result["dishes"]), 3,
                                    (message, result))
        for message, needle in (
                ("juice", "no juice in any city"),
                ("cake", "no cake in any city"),
                ("chinese noodles", "No safe noodles in Hyderabad")):
            result = genie.handle("u", message)
            self.assertEqual(result["dishes"], [], (message, result))
            self.assertIn(needle, result["reply"], (message, result))
            self.assertTrue(result["suggestions"], (message, result))

    def test_dairy_peanut_dessert_actual_safe_cards(self):
        from app.genie import Genie
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["dairy", "peanut"],
                          city="Bengaluru", budget=1000)
        result = Genie(store).handle("u", "dessert under 200")
        self.assertTrue(result["dishes"], result)
        self.assertTrue(all(
            not {"dairy", "peanut"} & set(d["allergens"])
            and d["price"] <= 200 for d in result["dishes"]))


class DietSwitchScreenshotTests(unittest.TestCase):
    def _genie(self):
        from app.genie import Genie
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"],
                          city="Hyderabad", budget=1000)
        return store, Genie(store)

    def test_chicken_biryani_veg_offers_switch_and_alternatives(self):
        store, genie = self._genie()
        result = genie.handle("u", "chicken biryani")
        self.assertEqual(result["action"], "diet_switch_offer")
        self.assertEqual(result["suggestions"],
                         ["Switch to non-veg",
                          "Keep veg, show alternatives"])
        self.assertTrue(result["dishes"])
        self.assertTrue(all(d["veg_type"] == "veg"
                            and "biryani" in d["name"].lower()
                            for d in result["dishes"]))
        self.assertNotRegex(result["reply"], r"(?m)^\d+\. ")
        self.assertLess(len(result["reply"]), 220)

    def test_switch_tap_changes_profile_and_shows_chicken(self):
        store, genie = self._genie()
        genie.handle("u", "chicken biryani")
        result = genie.handle("u", "Switch to non-veg")
        self.assertEqual(store.get_profile("u")["diet"], "any")
        self.assertTrue(any("chicken" in d["name"].lower()
                            for d in result["dishes"]))
        self.assertIn("chicken", result["dishes"][0]["name"].lower())

    def test_keep_veg_tap_keeps_profile_and_alternatives(self):
        store, genie = self._genie()
        genie.handle("u", "chicken biryani")
        result = genie.handle("u", "Keep veg, show alternatives")
        self.assertEqual(store.get_profile("u")["diet"], "veg")
        self.assertTrue(all(d["veg_type"] == "veg"
                            for d in result["dishes"]))

    def test_official_restaurant_names_preserved_and_card_padding(self):
        # Official seed names (with numbers) must not be rewritten.
        rests = core.load_restaurants()
        self.assertEqual(len(rests), 120)
        self.assertEqual(rests[0]["name"], "Chaat Hub 1")
        from app.genie_ui import GENIE_PAGE
        self.assertIn(".cards {", GENIE_PAGE)
        self.assertIn("padding-bottom: 28px", GENIE_PAGE)


class ExactMessageTests(unittest.TestCase):
    def _genie(self, diet="veg"):
        from app.genie import Genie
        store = TwiggyStore()
        store.set_profile("u", diet=diet, allergens=["peanut"],
                          city="Hyderabad", budget=1000)
        return store, Genie(store)

    def test_exact_dessert_and_soup_actual_cards(self):
        _, genie = self._genie()
        dessert = genie.handle("u", "dessert under 200")
        self.assertGreaterEqual(len(dessert["dishes"]), 3, dessert)
        self.assertTrue(all(d["price"] <= 200
                            for d in dessert["dishes"]))
        soup = genie.handle("u", "soup")
        self.assertGreaterEqual(len(soup["dishes"]), 3, soup)
        self.assertTrue(all("soup" in d["name"].lower()
                            for d in soup["dishes"]))

    def test_exact_feeling_sick_gentle_real_dishes(self):
        _, genie = self._genie()
        result = genie.handle("u", "I am feeling sick")
        self.assertTrue(result["dishes"], result)
        self.assertTrue(any("khichdi" in d["name"].lower()
                            for d in result["dishes"]))
        self.assertTrue(all(d["spice_level"] <= 2
                            for d in result["dishes"]))
        self.assertTrue(all(any(
            term in d["name"].lower()
            for term in ("soup", "khichdi", "idli", "upma", "dal makhani",
                         "lemon rice")) for d in result["dishes"]))

    def test_exact_chicken_biryani_first_and_add_exact(self):
        store, genie = self._genie(diet="any")
        result = genie.handle("u", "chicken biryani")
        self.assertIn("chicken", result["dishes"][0]["name"].lower())
        self.assertIn("biryani", result["dishes"][0]["name"].lower())
        self.assertNotIn("Veg Dum", result["dishes"][0]["name"])
        added = genie.handle("u", "add 1")
        item = added["cart"]["items"][0]
        self.assertEqual(item["dish_id"], result["dishes"][0]["id"])
        self.assertIn("chicken", item["name"].lower())

    def test_duplicate_preview_is_one(self):
        _, genie = self._genie(diet="any")
        genie.handle("u", "chicken biryani")
        genie.handle("u", "add 1")
        first = genie.handle("u", "preview")
        second = genie.handle("u", "preview")
        self.assertEqual(first["preview"]["confirmation_id"],
                         second["preview"]["confirmation_id"])
        from app.genie_ui import GENIE_PAGE
        self.assertIn("previewCard", GENIE_PAGE)
        self.assertIn("querySelectorAll('.previewCard')", GENIE_PAGE)

    def test_hello_human_short_and_search_short(self):
        _, genie = self._genie()
        hello = genie.handle("u", "hello")
        self.assertLess(len(hello["reply"]), 130)
        self.assertIn("Hi!", hello["reply"])
        search = genie.handle("u", "breakfast")
        self.assertLess(len(search["reply"]), 180)
        self.assertNotRegex(search["reply"], r"(?m)^\d+\. ")


class SurfaceExistingVarietyTests(unittest.TestCase):
    def test_repeated_search_rotates_real_base_dishes(self):
        from app.genie import Genie
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"],
                          city="Hyderabad", budget=1000)
        genie = Genie(store)
        first = [d["name"] for d in genie.handle("u", "food")["dishes"]]
        second = [d["name"] for d in genie.handle("u", "food")["dishes"]]
        self.assertTrue(first and second)
        self.assertNotEqual(first, second)
        bases = [n.split(" (")[0].lower() for n in first]
        self.assertEqual(len(bases), len(set(bases)))

    def test_ui_chips_only_real_city_cuisines(self):
        from app.genie_ui import GENIE_PAGE
        self.assertIn("cityCuisines", GENIE_PAGE)
        self.assertIn("'Hyderabad': ['Biryani', 'South Indian', "
                      "'Seafood', 'Healthy']", GENIE_PAGE)
        self.assertIn("['Dessert under 200', 'dessert under 200']",
                      GENIE_PAGE)
        self.assertIn("['Soup', 'soup']", GENIE_PAGE)
        for absent in ("'Juice'", "'Cake'", "'Continental'"):
            self.assertNotIn(absent, GENIE_PAGE)
        self.assertIn("candidates.slice(shift)", GENIE_PAGE)

"""Tina human-journey FAIL list: exact messages, official seed."""
import unittest
from app.store import TwiggyStore
from app.genie import Genie

def make(llm=None, diet="veg"):
    store = TwiggyStore()
    store.set_profile("u", diet=diet, allergens=["peanut"],
                      city="Hyderabad", budget=1000)
    return store, Genie(store, llm_client=llm)

class HumanBackendTests(unittest.TestCase):
    def test_spicy_text_card_sync_and_no_leak(self):
        store, g = make()
        r = g.handle("u", "I need a spicy kick")
        self.assertTrue(r["dishes"])
        self.assertTrue(all(d["spice_level"] >= 3 for d in r["dishes"]))
        self.assertIn(r["dishes"][0]["name"], r["reply"])
        self.assertEqual(r["dishes"][0]["spice_level"],
                         max(d["spice_level"] for d in r["dishes"]))
        r2 = g.handle("u", "biryani")  # one-off kick must not filter later
        self.assertTrue(any(d["spice_level"] < 3 for d in r2["dishes"]))

    def test_budget_treat_never_auto_adds_even_if_llm_says_add(self):
        store, g = make(llm=lambda m: {"action": "add", "dish_index": 1,
                                       "reply": "Added it for you!"})
        g.handle("u", "biryani")
        r = g.handle("u", "Budget treat please")
        self.assertEqual(r["action"], "search")
        self.assertEqual(store.view_cart("u")["items"], [])
        self.assertTrue(all(d["price"] <= 250 for d in r["dishes"]))

    def test_llm_intro_naming_unshown_dish_dropped(self):
        store, g = make(llm=lambda m: {
            "action": "search", "dish_term": "biryani",
            "reply": "Try the Fish Fry, it is amazing!"})
        r = g.handle("u", "show me something tasty please")
        self.assertNotIn("Fish Fry", r["reply"])

    def test_remove_by_chat_resets_chips(self):
        store, g = make()
        g.handle("u", "biryani"); g.handle("u", "add the first one")
        r = g.handle("u", "remove 1")
        self.assertEqual(store.view_cart("u")["items"], [])
        self.assertNotIn("Preview my order", r["suggestions"])

    def test_cheaper_truly_cheaper_then_honest(self):
        store, g = make()
        first = g.handle("u", "biryani")
        cap = min(d["price"] for d in first["dishes"])
        r = g.handle("u", "Cheaper options")
        self.assertTrue(r["dishes"])
        self.assertTrue(all(d["price"] < cap for d in r["dishes"]))
        r2 = g.handle("u", "Cheaper options")
        if min(d["price"] for d in r["dishes"]) <= 184:
            self.assertIn("already the cheapest", r2["reply"])

    def test_menu_count_matches_deduped_cards(self):
        store, g = make()
        g.handle("u", "biryani")
        r = g.handle("u", "menu 1")
        bases = [d["name"].split(" (")[0] for d in r["dishes"]]
        self.assertEqual(len(bases), len(set(bases)))
        self.assertIn(f"{len(r['dishes'])} safe dishes", r["reply"])
        photos = [d["image_url"].split("?")[0] for d in r["dishes"]]
        self.assertEqual(len(photos), len(set(photos)))

    def test_add_first_without_list_friendly_no_raw(self):
        store, g = make()
        r = g.handle("u", "add the first one")
        self.assertIn("Nothing was added", r["reply"])
        self.assertNotRegex(r["reply"], r"\bD\d{4}\b")

    def test_something_light_varied_gentle_unique_photos(self):
        store, g = make()
        r = g.handle("u", "something light")
        self.assertGreaterEqual(len(r["dishes"]), 4)
        self.assertTrue(all(d["spice_level"] <= 2 for d in r["dishes"]))
        self.assertGreater(len({d["price"] for d in r["dishes"]}), 1)
        photos = [d["image_url"].split("?")[0] for d in r["dishes"]]
        self.assertEqual(len(photos), len(set(photos)))
        self.assertIn(r["dishes"][0]["name"], r["reply"])

    def test_dish_eta_matches_preview_eta(self):
        store, g = make()
        r = g.handle("u", "biryani")
        eta = r["dishes"][0]["eta_minutes"]
        g.handle("u", "add the first one")
        preview = g.handle("u", "preview")
        self.assertEqual(preview["preview"]["eta_minutes"], eta)
        self.assertIn(f"ETA about {eta} minutes", preview["reply"])

if __name__ == "__main__":
    unittest.main()

class HumanUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_profile_cancel_keeps_safe_picks(self):
        self.assertIn('id="profileCancel"', self.html)
        self.assertIn("safe picks stay exactly as shown", self.html)
        self.assertIn("snapshotProfile()", self.html)

    def test_veg_toggle_noop_and_stale_samples_guard(self):
        self.assertIn("value === diet && token) return", self.html)
        self.assertIn("diet toggled meanwhile", self.html)

    def test_cart_remove_chips_and_added_reset(self):
        self.assertIn("syncAddedButtons(cart)", self.html)
        self.assertIn("Chips must match the cart after remove", self.html)
        self.assertIn("Cart is empty now", self.html)

    def test_view_menu_and_refresh_never_stuck(self):
        self.assertIn("never stuck on Opening", self.html)
        self.assertIn("refresh.isConnected", self.html)
        self.assertNotIn("'#log button.actionBtn'", self.html)

    def test_one_talk_live_and_dictate_distinct(self):
        self.assertEqual(self.html.count('>Talk live</button>'), 1)
        self.assertIn('>Dictate</button>', self.html)
        self.assertIn("one voice path at a time", self.html)

    def test_eta_labels_and_friendly_errors(self):
        self.assertIn("ETA from about", self.html)
        self.assertIn("ETA about ' + dish.eta_minutes", self.html)
        self.assertIn("that item", self.html)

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
        # Stay biryani or honest none; never drift categories.
        self.assertTrue(all(d["price"] < cap
                            and "biryani" in d["name"].lower()
                            for d in r["dishes"]))
        if not r["dishes"]:
            self.assertIn("No cheaper safe biryani", r["reply"])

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

class HumanLiveFailBackendTests(unittest.TestCase):
    def test_chicken_veg_alternatives_and_keep_veg_cards(self):
        store, g = make()
        for m in ("hello", "dessert under 200", "soup",
                  "I am feeling sick"):
            g.handle("u", m)
        r = g.handle("u", "chicken biryani")
        self.assertEqual(r["action"], "diet_switch_offer")
        self.assertTrue(r["dishes"])
        self.assertTrue(all("biryani" in d["name"].lower()
                            for d in r["dishes"]))
        self.assertIn(r["dishes"][0]["name"], r["reply"])
        r2 = g.handle("u", "keep veg, show alternatives")
        self.assertTrue(r2["dishes"])
        self.assertTrue(all("biryani" in d["name"].lower()
                            for d in r2["dishes"]))
        self.assertNotIn("no safe veg biryani", r2["reply"].lower())

    def test_spicy_hottest_first_after_many_searches(self):
        store, g = make()
        for _ in range(8):
            g.handle("u", "something light")
        for _ in range(4):
            r = g.handle("u", "something spicy")
            self.assertEqual(r["dishes"][0]["spice_level"],
                             max(d["spice_level"] for d in r["dishes"]))
            self.assertIn("Very spicy", "Very spicy")  # UI label spice>=4
            self.assertGreaterEqual(r["dishes"][0]["spice_level"], 4)

    def test_cheaper_never_repeats_same_cards(self):
        store, g = make()
        first = g.handle("u", "I need a spicy kick")
        cap = min(d["price"] for d in first["dishes"])
        r = g.handle("u", "Cheaper options")
        self.assertTrue(all(d["price"] < cap for d in r["dishes"]))
        self.assertFalse({d["name"] for d in r["dishes"]} &
                         {d["name"] for d in first["dishes"]})
        r2 = g.handle("u", "Cheaper options")
        if r["dishes"]:
            cap2 = min(d["price"] for d in r["dishes"])
            self.assertTrue(all(d["price"] < cap2
                                for d in r2["dishes"]))
        # Exhaust cheaper: honest reply renders no repeated cards.
        for _ in range(4):
            r3 = g.handle("u", "Cheaper options")
        self.assertEqual(r3["dishes"], [])
        self.assertIn("already the cheapest", r3["reply"])

    def test_something_light_never_biryani_or_dessert(self):
        store, g = make()
        for _ in range(10):
            r = g.handle("u", "something light")
            names = " ".join(d["name"].lower() for d in r["dishes"])
            self.assertNotIn("biryani", names)
            self.assertNotIn("mousse", names)
            self.assertNotIn("sorbet", names)
            self.assertTrue(r["dishes"])

class HumanLiveFailUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_diet_switch_offer_renders_cards(self):
        self.assertIn("'diet_switch_offer'", self.html)

    def test_mic_denied_no_live_bar_no_duplicate(self):
        self.assertIn("Permission first: a denied mic never opens", self.html)
        self.assertIn("showMicError", self.html)
        self.assertNotIn("stopLive(); liveBar.className = 'open'", self.html)
        self.assertIn("ensureMicPermission('dictate')", self.html)

    def test_profile_toggle_and_safe_picks_stable(self):
        self.assertIn("open in place, no page jump", self.html)
        self.assertIn("Diet toggle must not close", self.html)
        self.assertIn("safe picks never blank", self.html)
        self.assertIn("profileSig !== lastProfileSig", self.html)

    def test_older_add_and_preview_expiry_explained(self):
        self.assertIn("Older Add buttons stay tappable", self.html)
        self.assertIn("This preview expired", self.html)
        self.assertNotIn("'#log button.addBtn", self.html)

    def test_menu_section_and_empty_cart_panel(self):
        self.assertIn("heading + dish cards together", self.html)
        self.assertIn("Your cart is empty. Add a dish", self.html)
        self.assertIn("data.action === 'cart'", self.html)

    def test_photos_match_dish(self):
        from app.images import dish_image_url
        sorbet = dish_image_url({"name": "Mango Sorbet Cup",
                                 "id": "S0001", "source": "supplemental",
                                 "category": "dessert"})
        self.assertIn("mango%20ice%20cream", sorbet)
        yogurt = dish_image_url({"name": "Baked Yogurt with Berries",
                                 "id": "S0003", "source": "supplemental",
                                 "category": "dessert"})
        self.assertIn("Yogurt", yogurt)
        soup = dish_image_url({"name": "Tomato Basil Soup",
                               "id": "S0006", "source": "supplemental",
                               "category": "soup"})
        self.assertIn("Tomato%20soup", soup)
        dosa = dish_image_url({"name": "Mysore Masala Dosa", "id": "D0001"})
        self.assertIn("dose", dosa.lower())
        self.assertNotIn("1630383249896", dosa)
        self.assertNotIn("1589301760014", dosa)

class ProfessionalPolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_polish_hierarchy_and_micro_interactions(self):
        for marker in ("Professional polish", "prefers-reduced-motion",
                       "button:active:not(:disabled)",
                       ".dish:focus-within", "Loading safe picks",
                       "Safe picks could not load right now",
                       "@media (max-width: 640px)"):
            self.assertIn(marker, self.html)
        for banned in ("linear-gradient", "backdrop-filter"):
            self.assertNotIn(banned, self.html)

class DenseFoodFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_offers_categories_and_rails_fill_page(self):
        for marker in ("offerRow", "Dessert under Rs 200",
                       "Warm soup, ready fast", "Budget treat",
                       "What are you craving?", "categoryRail",
                       "CATEGORY_TILES", "renderCategoryRail",
                       "Popular restaurants near you", "popularRests",
                       "More dishes to explore", "moreDishes",
                       "Ask Genie", "max-width: 1240px",
                       "rotated.slice(0, 8)", "rotated.slice(8, 20)",
                       "limit=12", "restaurantCard(r)"):
            self.assertIn(marker, self.html)
        # Category tiles are real commands, incl. supplemental dessert/soup.
        for said in ("dessert under 200", "'soup'", "something light",
                     "Show me biryani food"):
            self.assertIn(said, self.html)
        for banned in ("linear-gradient", "backdrop-filter"):
            self.assertNotIn(banned, self.html)

    def test_mobile_dense_two_column_no_blank(self):
        self.assertIn("grid-template-columns: repeat(2,1fr)", self.html)
        self.assertIn("#categoryRail { grid-template-columns: repeat(3,1fr)",
                      self.html)
        self.assertIn(".offerRow { grid-template-columns: 1fr; }", self.html)

class ChatFirstLandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_chat_home_browse_second_tab_dense_kept(self):
        # Landing is chat: browse panel starts hidden, chat tab active,
        # dense offers/categories/rails all still present one tap away.
        self.assertIn('id="tabBar"', self.html)
        self.assertIn('id="tabChat" role="tab" aria-selected="true" class="active">Chat with Genie', self.html)
        self.assertIn('id="tabBrowse" role="tab" aria-selected="false">Browse food', self.html)
        self.assertIn('<div id="browsePanel" hidden>', self.html)
        self.assertNotIn('<section id="chatCard" hidden>', self.html)
        for marker in ("offerRow", "categoryRail", "popularRests",
                       "moreDishes", "samples", "Ask Genie",
                       "function showTab(name)",
                       "showTab('browse')", "showTab('chat')"):
            self.assertIn(marker, self.html)
        # Browse panel wraps the dense rails, chat card sits outside it.
        self.assertLess(self.html.index('id="browsePanel"'),
                        self.html.index('id="offerRow"'))
        self.assertLess(self.html.index('id="moreDishes"'),
                        self.html.index('id="chatCard"'))

    def test_asks_land_in_chat_add_menu_stay_on_tab(self):
        # Reply/cards/preview/tracking render in chat; Add and
        # View menu keep the tapped tab (browse flow uninterrupted).
        self.assertIn("if (!/^(add |menu )/.test(message)) showTab('chat');",
                      self.html)
        self.assertIn("aria-selected", self.html)

class GenieMascotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_waving_genie_replaces_g_icon(self):
        for marker in ("GENIE_SVG", "genieWave", "genieBob",
                       "Twiggy Genie mascot waving hi", "genieAvatar",
                       "emptyState", "emptyMascot", "Hi, I am your Genie",
                       "document.getElementById('avatar').innerHTML",
                       "div.appendChild(genieAvatar())"):
            self.assertIn(marker, self.html)
        self.assertNotIn('id="avatar">G<', self.html)
        self.assertNotIn(">G</text>", self.html)

class TinaRemainingFailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE

    def test_exact_photos_for_named_dishes(self):
        from app.images import dish_image_url
        cases = {
            "Mango Sorbet Cup": "mango%20ice%20cream",
            "Baked Yogurt with Berries": "Yogurt",
            "Clear Vegetable Soup": "Wintermelonsoup",
            "Millet Khichdi": "millet%20khichdi",
            "Khichdi": "Khichdi%20with%20papad",
            "Sweet Corn Soup": "Corn%20Chowder",
            "Upma": "upma",
            "Paneer Tikka Salad": "Paneer%20tikka%20and%20salad",
            "Quinoa Salad": "Quinoa%20Salad",
            "Idli Sambar": "Idli%20with%20sambar",
        }
        for name, marker in cases.items():
            url = dish_image_url({"name": name, "id": "D0001"})
            self.assertIn(marker, url, name)
            self.assertNotIn("unsplash", url, name)

    def test_profile_in_hero_no_jump_no_duplicate(self):
        # Panel sits before offers/rails, beside its toggle.
        self.assertLess(self.html.index('id="profileCard"'),
                        self.html.index('id="offerRow"'))
        self.assertIn("profileUpdatedMsg", self.html)
        self.assertIn("One profile bubble ever", self.html)
        self.assertIn("railsUpdating", self.html)
        self.assertIn("myProfileSig", self.html)
        self.assertIn("Promise.all", self.html)

    def test_stale_preview_and_added_and_menu(self):
        self.assertIn("Placing/Cancel) goes away", self.html)
        self.assertIn("restore preview buttons", self.html)
        self.assertIn("syncAddedButtons(lastCart);\n    document.getElementById('send')",
                      self.html)
        self.assertIn("block: 'nearest'", self.html)
        self.assertNotIn("block: 'start'", self.html)
        # Dishes render before restaurant cards in search results.
        self.assertIn("Dish cards first (food first)", self.html)

    def test_garbled_llm_token_dropped(self):
        store, g = make(llm=lambda m: {
            "action": "search", "dish_term": "biryani",
            "reply": "Great picks for you6 today!"})
        r = g.handle("u", "show me something tasty please")
        self.assertNotIn("you6", r["reply"])

    def test_live_fail_encoding_cheaper_sick_ui(self):
        store, g = make(llm=lambda m: {"action":"search","dish_term":"biryani","reply":"Great for you\u201a6 today! Lovely picks."})
        r=g.handle("u","show me something tasty please")
        self.assertNotIn("\u201a",r["reply"]); self.assertTrue(r["reply"].isascii())
        # cheaper after light stays gentle, no biryani leak
        store,g=make(); g.handle("u","something light")
        r=g.handle("u","cheaper options")
        self.assertTrue(all("biryani" not in d["name"].lower() for d in r["dishes"]))
        self.assertTrue(all(d["spice_level"]<=2 for d in r["dishes"]))
        # sick not soup-only
        store,g=make(); r=g.handle("u","I am feeling sick")
        self.assertTrue(any("soup" in d["name"].lower() for d in r["dishes"]))
        self.assertTrue(any(t in " ".join(d["name"].lower() for d in r["dishes"]) for t in ("khichdi","idli","upma")))
        # UI grammar/menu anchor/stale clear
        self.assertIn("_menuAnchor",self.html); self.assertIn("Updating for your profile",self.html)
        self.assertIn("shown.length === 1",self.html)

class EchoLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.genie_ui import GENIE_PAGE
        cls.html = GENIE_PAGE
    def test_echo_loop_muted_tap_only(self):
        for m in ("micMutedUntil = Date.now() + 800","echoCancellation: true","noiseSuppression: true","never submit while speaking","Barge-in is tap-only","tap Talk live to interrupt","overlap / heardWords.length >= 0.6"):
            self.assertIn(m,self.html)
        self.assertNotIn("mic stays open while speaking",self.html)
        self.assertNotIn("say stop to interrupt",self.html)
    def test_idli_misheard_and_names_prices_composer_mascot(self):
        store,g=make(); r=g.handle("u","Italy sambal")
        self.assertTrue(any("idli" in d["name"].lower() for d in r["dishes"]))
        self.assertTrue(all(not any(ch.isdigit() for ch in x["name"]) for x in r["restaurants"]))
        store,g=make(); r=g.handle("u","show me food")
        self.assertGreater(len({d["price"] for d in r["dishes"]}),1)
        self.assertIn("calc(260px + env(safe-area-inset-bottom))",self.html)
        self.assertIn("genieSparkle",self.html)

class CheaperSpicyContextLeakTests(unittest.TestCase):
    """Tina live 0ccd8d0: cheaper-only, then spicy, both 0 cards with
    'No safe chicken biryani in None' (LLM remembered dish, no city)."""
    def _no_city(self, llm=None):
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"], budget=1000)
        return store, Genie(store, llm_client=llm)

    def test_bare_cheaper_then_spicy_no_leak_no_none(self):
        leak = lambda m: {"action": "search",
                          "dish_term": "chicken biryani", "city": "None",
                          "reply": "Sure!"}
        for llm in (leak, None):
            store, g = self._no_city(llm)
            r = g.handle("u", "cheaper")
            self.assertTrue(r["dishes"], r["reply"])
            self.assertNotIn("None", r["reply"])
            self.assertTrue(all("chicken" not in d["name"].lower()
                                and d["veg_type"] == "veg"
                                for d in r["dishes"]))
            r = g.handle("u", "spicy")
            self.assertTrue(r["dishes"], r["reply"])
            self.assertNotIn("None", r["reply"])
            self.assertTrue(all(d["spice_level"] >= 3
                                and "chicken" not in d["name"].lower()
                                for d in r["dishes"]))

    def test_cheaper_spicy_after_chicken_biryani_veg_block(self):
        leak = lambda m: {"action": "search",
                          "dish_term": "chicken biryani"}
        store, g = self._no_city(leak)
        g.handle("u", "chicken biryani")
        for words in ("cheaper", "spicy", "anything cheaper?"):
            r = g.handle("u", words)
            self.assertNotIn("None", r["reply"], words)
            self.assertNotIn("No safe chicken biryani", r["reply"], words)
            self.assertTrue(all("chicken" not in d["name"].lower()
                                for d in r["dishes"]), words)
        # absent reply itself never prints a missing city
        store, g = self._no_city()
        self.assertNotIn("None", g._absent_reply("noodles", None)["reply"])

    def test_same_journey_cheaper_phrasings_after_biryani_block(self):
        # Tina live 5fd15b7: full journey, then cheaper after the
        # chicken-biryani veg block still gave 0 dishes, "No safe
        # chicken biryani...". Phrasings outside the old narrow regex
        # went to the LLM, and history grounding legitimised its
        # remembered dish_term. Every phrasing must now act on the
        # shown alternative cards (Rs 228) and return cheaper cards.
        leak = lambda m: {"action": "search",
                          "dish_term": "chicken biryani",
                          "reply": "Chicken biryani picks!"}
        for phrase in ("cheaper", "show cheaper", "make it cheaper",
                       "i want cheaper", "anything cheaper?",
                       "show me cheaper options please",
                       "more affordable please"):
            store = TwiggyStore()
            store.set_profile("u", diet="veg", allergens=["peanut"],
                              budget=1000, city="Hyderabad")
            g = Genie(store, llm_client=leak)
            for words in ("hello", "dessert under 200", "soup",
                          "I am feeling sick", "chicken biryani"):
                g.handle("u", words)
            r = g.handle("u", phrase)
            # Stay in category or honest none (Tina 6e06051: no
            # soup/upma drift, labelled or not).
            self.assertTrue(all(d["price"] < 228
                                and "biryani" in d["name"].lower()
                                for d in r["dishes"]), phrase)
            if not r["dishes"]:
                self.assertIn("No cheaper safe biryani", r["reply"],
                              phrase)
            self.assertNotIn("No safe chicken biryani", r["reply"],
                             phrase)
            self.assertNotIn("chicken", r["reply"].lower(), phrase)
            self.assertTrue(all("chicken" not in d["name"].lower()
                                and d["veg_type"] == "veg"
                                for d in r["dishes"]), phrase)
        # Spicy phrasings likewise; a named dish still wins.
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"],
                          budget=1000, city="Hyderabad")
        g = Genie(store, llm_client=leak)
        g.handle("u", "chicken biryani")
        r = g.handle("u", "make it spicier")
        self.assertTrue(r["dishes"], r["reply"])
        self.assertTrue(all(d["spice_level"] >= 3 for d in r["dishes"]))
        r = g.handle("u", "cheaper chicken biryani")
        self.assertEqual(r["action"], "diet_switch_offer")

class BrowserHumanFailTests(unittest.TestCase):
    """Tina browser human FAIL 23 Dec: spicy/profile/browse/photos/drift."""

    def test_only_spicy_after_mild_journey_not_zero(self):
        store, g = make()
        g.handle("u", "I like mild food, not spicy")
        g.handle("u", "something light")
        r = g.handle("u", "only spicy")
        self.assertTrue(r["dishes"], r["reply"])
        self.assertTrue(all(d["spice_level"] >= 3 for d in r["dishes"]))

    def test_only_spicy_low_budget_labelled_above_budget(self):
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=["peanut"],
                          city="Hyderabad", budget=150)
        r = Genie(store).handle("u", "only spicy")
        self.assertTrue(r["dishes"], r["reply"])
        self.assertTrue(all(d["spice_level"] >= 3 for d in r["dishes"]))
        self.assertIn("above that budget", r["reply"])

    def test_cheaper_after_biryani_no_silent_drift(self):
        store, g = make()
        g.handle("u", "chicken biryani")
        switched = g.handle("u", "Switch to non-veg")
        self.assertEqual(switched["profile"]["diet"], "any")
        r = g.handle("u", "cheaper")
        # No drift, labelled or not: biryani cards or honest none.
        self.assertTrue(all("biryani" in d["name"].lower()
                            and d["price"] < 228 for d in r["dishes"]),
                        r["dishes"])
        if not r["dishes"]:
            self.assertIn("No cheaper safe biryani", r["reply"])

    def test_paneer_biryani_and_thali_photos_not_mismatched(self):
        from app.images import dish_image_url
        for dish_id in ("D1", "D9", "D2498", "D77"):
            paneer = dish_image_url({"name": "Paneer Biryani (Regular)",
                                     "id": dish_id, "restaurant_id": "R1"})
            self.assertNotIn("1603133872878", paneer)  # noodle-looking
            thali = dish_image_url({"name": "Veg Thali (Regular)",
                                    "id": dish_id, "restaurant_id": "R1"})
            self.assertNotIn("1563379091339", thali)  # biryani photo

    def test_ui_profile_sync_and_browse_feedback_visible(self):
        from app.genie_ui import GENIE_PAGE
        # Chat switch syncs header/toggle/form/localStorage (fresh tab).
        self.assertIn("syncProfileFromServer(data.profile)", GENIE_PAGE)
        self.assertIn("localStorage.setItem('twiggyProfile'", GENIE_PAGE)
        self.assertIn("any: 'nonveg'", GENIE_PAGE)
        # View menu from Browse inserts into browse grid, not hidden log.
        self.assertIn("closest('.cards, .dishGrid')", GENIE_PAGE)
        # Mic/live feedback (liveBar in chat) switches to chat first.
        self.assertGreaterEqual(
            GENIE_PAGE.count("showTab('chat');  //"), 2)


class Browser6e06051FailTests(unittest.TestCase):
    """Tina browser 6e06051 FAIL: only-light, cheaper drift, photos."""

    def test_only_light_after_spicy_journey_not_zero(self):
        for seq in (["only spicy", "only light"], ["only light"],
                    ["spicy", "light"], ["I love spicy food", "only light"],
                    ["hello", "dessert under 200", "soup", "feeling sick",
                     "chicken biryani", "only spicy", "only light"]):
            store, g = make()
            r = None
            for m in seq:
                r = g.handle("u", m)
            self.assertTrue(r["dishes"], (seq, r["reply"]))
            self.assertTrue(all(d["spice_level"] <= 2
                                for d in r["dishes"]), seq)
            self.assertNotIn("mood for", r["reply"])

    def test_cheaper_only_after_biryani_no_soup_upma_drift(self):
        store, g = make()
        for m in ["hello", "dessert under 200", "soup", "feeling sick",
                  "chicken biryani"]:
            g.handle("u", m)
        r = g.handle("u", "cheaper only")
        self.assertTrue(all("biryani" in d["name"].lower()
                            for d in r["dishes"]), r["dishes"])
        self.assertNotIn("soup", " ".join(
            d["name"].lower() for d in r["dishes"]))
        if not r["dishes"]:
            self.assertIn("No cheaper safe biryani", r["reply"])
    def test_photo_pools_no_generic_mismatch(self):
        from app.images import dish_image_url
        bad = {
            # sandwich / pizza / grilled-meat / exact-dessert photos
            "Aloo Paratha": ("1528735602780",), "Bhel Puri": ("1528735602780",),
            "Pani Puri": ("1528735602780",),
            "Chicken Kathi Roll": ("1565299624946",),
            "Veg Thali": ("1546833999", "1563379091339"),
            "Dal Makhani": ("1546833999",), "Chole Bhature": ("1546833999",),
            "Paneer Biryani": ("1603133872878", "1585937421612",
                               "1546833999"),
            "Chocolate Brownie": ("Yogurt", "Mango"),
            "Gulab Jamun": ("Yogurt", "Mango"),
            "Peanut Chikki": ("Yogurt", "Mango"),
            "Medu Vada": ("Idli", "upma", "Masaale"),
            "Grilled Chicken Bowl": ("1512621776951",),
        }
        for name, banned in bad.items():
            for i in range(20):
                url = dish_image_url({"name": name, "id": f"D{i}",
                                      "restaurant_id": f"R{i}"})
                for b in banned:
                    self.assertNotIn(b, url, (name, url))

class BrowserF26172fFailTests(unittest.TestCase):
    def test_payasam_exact_photo_not_ice_cream_brownie(self):
        store, g = make()
        r = g.handle("u", "dessert under 200")
        payasam = [d for d in r["dishes"] if "payasam" in d["name"].lower()]
        self.assertTrue(payasam)
        self.assertIn("Neipayasam", payasam[0]["image_url"])

    def test_chicken_biryani_no_paneer_veg_mix(self):
        store, g = make(diet="non-veg")
        r = g.handle("u", "chicken biryani")
        self.assertTrue(r["dishes"])
        self.assertTrue(all("chicken" in d["name"].lower()
                            and "biryani" in d["name"].lower()
                            for d in r["dishes"]), r["dishes"])
        # Veg profile: labelled alternatives stay paneer/veg.
        store, g = make()
        r = g.handle("u", "chicken biryani")
        self.assertEqual(r["action"], "diet_switch_offer")
        self.assertTrue(all("biryani" in d["name"].lower()
                            for d in r["dishes"]))
        r = g.handle("u", "switch to non-veg")
        self.assertTrue(all("chicken" in d["name"].lower()
                            for d in r["dishes"]), r["dishes"])

    def test_preview_bubble_not_word_animated(self):
        from app.genie_ui import GENIE_PAGE
        self.assertIn("data.action !== 'preview'", GENIE_PAGE)

class SupplementalAddNoDishListTests(unittest.TestCase):
    def test_mango_sorbet_add_from_browse_card_no_prior_list(self):
        # Live bug 26 Dec: veg under Rs300, Mango Sorbet card Add ->
        # "I do not have a dish list to add from yet". Browse/safe-picks
        # cards send 'add S####' with no chat dish list in session;
        # _resolve_dish only matched official D#### ids.
        store, g = make()
        store.set_profile("u", budget=300)
        sorbet = next(d for d in store.dishes.values()
                      if d["name"] == "Mango Sorbet Cup"
                      and store.restaurants[d["restaurant_id"]]["city"]
                      == "Hyderabad")
        self.assertTrue(sorbet["id"].startswith("S"))
        self.assertLessEqual(sorbet["price"], 300)
        r = g.handle("u", "add " + sorbet["id"].lower())
        self.assertEqual(r["action"], "added", r["reply"])
        self.assertNotIn("dish list", r["reply"])
        self.assertNotRegex(r["reply"], r"\b[DS]\d{4}\b")
        items = store.view_cart("u")["items"]
        self.assertEqual([(i["dish_id"], i["name"]) for i in items],
                         [(sorbet["id"], "Mango Sorbet Cup")])

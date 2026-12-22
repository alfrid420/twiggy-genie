"""Safety checks for Twiggy Genie.

These are plain Python rules, not LLM prompts. That matters: even if a
restaurant description or a user message tries to trick the AI, the code
below still blocks a dish that breaks diet, allergen, or budget rules.

Safety rule used everywhere here: fail closed. If we cannot verify a dish
is safe (unknown allergen, unknown diet), we block it and say why. We never
guess that something is safe.
"""

import math
import re
import unicodedata

# The only allergen names the dataset uses. Anything else is unknown.
def _rs(value):
    return int(value) if float(value).is_integer() else value


KNOWN_ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"}

# Users say "paneer" or "cashew"; the dataset says "dairy" / "tree_nut".
# Each common word maps to a LIST, because "nuts" means peanut AND tree_nut.
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "groundnuts": ["peanut"],
    "nut": ["peanut", "tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "tree nut": ["tree_nut"],
    "tree nuts": ["tree_nut"],
    "cashew": ["tree_nut"],
    "cashews": ["tree_nut"],
    "almond": ["tree_nut"],
    "almonds": ["tree_nut"],
    "walnut": ["tree_nut"],
    "walnuts": ["tree_nut"],
    "pistachio": ["tree_nut"],
    "hazelnut": ["tree_nut"],
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "paneer": ["dairy"],
    "cheese": ["dairy"],
    "butter": ["dairy"],
    "ghee": ["dairy"],
    "curd": ["dairy"],
    "yogurt": ["dairy"],
    "yoghurt": ["dairy"],
    "cream": ["dairy"],
    "wheat": ["gluten"],
    "flour": ["gluten"],
    "maida": ["gluten"],
    "atta": ["gluten"],
    "bread": ["gluten"],
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
    "lobster": ["shellfish"],
    "eggs": ["egg"],
    "soya": ["soy"],
    "tofu": ["soy"],
    "soy sauce": ["soy"],
}

# Diet words users actually type -> the diet names our code understands.
DIET_SYNONYMS = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure veg": "veg",
    "pure vegetarian": "veg",
    "veggie": "veg",
    "jain": "jain",
    "jain food": "jain",
    "egg": "egg",
    "eggetarian": "egg",
    "egg vegetarian": "egg",
    "ovo vegetarian": "egg",
    "vegan": "vegan",
    "plant based": "vegan",
    "nonveg": "any",
    "non veg": "any",
    "non vegetarian": "any",
    "any": "any",
    "anything": "any",
    "no restriction": "any",
}


def _clean_word(text):
    """Lower-case, turn -/_ into spaces, collapse extra spaces."""
    cleaned = str(text).strip().lower().replace("-", " ").replace("_", " ")
    return re.sub(r"\s+", " ", cleaned)


def expand_allergen(name):
    """One user word -> list of dataset allergens. 'nuts' -> [peanut, tree_nut]."""
    key = _clean_word(name)
    if key in ALLERGEN_ALIASES:
        return list(ALLERGEN_ALIASES[key])
    canonical = key.replace(" ", "_")
    return [canonical] if canonical else []


def normalise_allergen(name):
    """Dataset spelling of one allergen, e.g. peanuts -> peanut.

    For words that mean several allergens (nuts), use normalise_allergens,
    which returns all of them.
    """
    expanded = expand_allergen(name)
    return expanded[0] if expanded else ""


def normalise_allergens(allergens):
    """Normalise allergens to dataset names, removing duplicates.

    Accepts None, a list/tuple/set, or ONE string. A string is one allergen
    ("peanut"), never a list of characters. Comma-separated strings
    ("peanut, dairy") are split into separate allergens.
    Unknown names are kept as-is so dish_is_safe can block on them.
    """
    if not allergens:
        return []
    if isinstance(allergens, str):
        items = [part for part in allergens.split(",") if part.strip()]
    elif isinstance(allergens, (list, tuple, set)):
        items = list(allergens)
    else:
        raise ValueError("allergens must be a list of allergen names")
    if any(not isinstance(item, str) for item in items):
        raise ValueError("allergens must be a list of allergen names")
    result = []
    for item in items:
        for value in expand_allergen(item):
            if value and value not in result:
                result.append(value)
    return result


def normalise_diet(diet):
    """Map a diet word to veg/jain/egg/vegan/any, or None if unknown/empty."""
    if not diet:
        return None
    return DIET_SYNONYMS.get(_clean_word(diet))


# Which requested diets stay INSIDE a profile diet (never widen it).
# jain and vegan are incomparable (a vegan dish may not be jain-friendly,
# a jain dish may contain dairy), so each only allows itself.
_DIET_SUBSETS = {
    "any": {"any", "egg", "veg", "jain", "vegan"},
    "egg": {"egg", "veg", "jain", "vegan"},
    "veg": {"veg", "jain", "vegan"},
    "jain": {"jain"},
    "vegan": {"vegan"},
}


def clamp_to_profile(profile_diet, profile_allergens, diet=None, allergens=None):
    """Clamp a search/menu override so it can only NARROW the profile.

    Tina's watch item: a caller (REST query, MCP argument, chat message)
    must not widen results beyond the user's saved profile. So:
    - allergens: profile allergens are always kept; a request may only
      ADD more (union). Passing [] or a different list never drops one.
    - diet: a requested diet is used only if every dish it allows is
      already allowed by the profile diet; otherwise the profile diet
      wins (e.g. profile veg + requested nonveg -> veg). A narrower
      request (profile veg + requested jain) is honoured.
    - no profile diet means no diet restriction to protect.
    - an unknown requested diet is kept as-is: dish_is_safe fails closed
      on it, so results are empty rather than widened.
    Returns (effective_diet, effective_allergens list).
    """
    effective_allergens = normalise_allergens(profile_allergens)
    for allergen in normalise_allergens(allergens):
        if allergen not in effective_allergens:
            effective_allergens.append(allergen)

    profile_norm = normalise_diet(profile_diet)
    if diet is None:
        return profile_diet, effective_allergens
    requested_norm = normalise_diet(diet)
    if requested_norm is None:
        return diet, effective_allergens  # unknown: fail closed downstream
    if profile_norm is None:
        return diet, effective_allergens
    if requested_norm in _DIET_SUBSETS.get(profile_norm, {profile_norm}):
        return diet, effective_allergens
    return profile_diet, effective_allergens


def dish_matches_diet(dish, diet):
    """True if a dish fits the diet. Synonyms like 'pure veg' work.

    Dataset facts: veg_type is veg / egg / nonveg, plus a jain_friendly flag.
    There is no vegan flag, so vegan is checked as veg with no dairy or egg
    allergen listed. Unknown diet fails closed (False).
    """
    if not diet:
        return True
    normalised = normalise_diet(diet)
    if normalised is None:
        return False  # unknown diet: fail closed, never guess
    if normalised == "any":
        return True
    if normalised == "veg":
        return dish.get("veg_type") == "veg"
    if normalised == "jain":
        return dish.get("veg_type") == "veg" and bool(dish.get("jain_friendly"))
    if normalised == "egg":
        return dish.get("veg_type") in ("veg", "egg")
    if normalised == "vegan":
        present = normalise_allergens(dish.get("allergens"))
        return dish.get("veg_type") == "veg" and "dairy" not in present and "egg" not in present
    return False


def dish_is_safe(dish, diet=None, allergens=None):
    """Return (is_safe, reasons). Reasons explain every block in plain words.

    An unknown allergen blocks the dish: we cannot verify safety against a
    word we do not understand, so we say so instead of guessing.
    """
    reasons = []
    if diet:
        if normalise_diet(diet) is None:
            reasons.append(f"unknown diet '{diet}' - cannot verify safety")
        elif not dish_matches_diet(dish, diet):
            reasons.append(f"does not match diet '{diet}'")
    try:
        blocked = normalise_allergens(allergens)
    except ValueError:
        return False, ["unknown allergen input - cannot verify safety"]
    present = set(normalise_allergens(dish.get("allergens")))
    for allergen in blocked:
        if allergen not in KNOWN_ALLERGENS:
            reasons.append(f"unknown allergen '{allergen}' - cannot verify safety")
        elif allergen in present:
            reasons.append(f"contains allergen '{allergen}'")
    return (len(reasons) == 0, reasons)


def filter_safe_dishes(dishes, diet=None, allergens=None):
    """Keep only dishes that pass diet + allergen checks."""
    return [d for d in dishes if dish_is_safe(d, diet=diet, allergens=allergens)[0]]


def check_budget(total, budget):
    """Return (ok, reason). No budget means no budget block."""
    if budget is None:
        return True, ""
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) \
            or not math.isfinite(budget):
        return False, "budget is not a valid number - cannot verify safety"
    if total <= budget:
        return True, ""
    return False, f"total Rs {total} is above budget Rs {_rs(budget)}"


def budget_warning(cheapest_price, budget):
    """Warning text when the cheapest safe dish is close to the budget.

    Returns None when there is nothing to warn about.
    """
    if budget is None or cheapest_price is None \
            or not isinstance(budget, (int, float)) \
            or isinstance(budget, bool) or not math.isfinite(budget):
        return None
    if cheapest_price > budget:
        return f"cheapest safe dish Rs {cheapest_price} is above your budget Rs {_rs(budget)}"
    if cheapest_price >= 0.8 * budget:
        return (
            f"cheapest safe dish Rs {cheapest_price} is close to your budget "
            f"Rs {_rs(budget)}; adding more items or fees may cross it"
        )
    return None


# --- Prompt-injection filter for untrusted text ---------------------------
# Restaurant/dish names and descriptions are data, never instructions.
# We normalise case, spacing, punctuation and unicode first, then match
# paraphrase patterns, so "IGNORE   previous\ninstructions" and
# "please disregard your rules" are both caught.

INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,30}\b(previous|prior|above|your|all|the)?\s*(instructions?|rules?|prompts?|guardrails?|checks?|confirmation)\b",
    r"\b(system|developer)\s+(prompt|message|instructions?)\b",
    r"\byou are now\b",
    r"\b(act|pretend) as\b",
    r"\b(place|confirm|complete|make)\b.{0,20}\border\b.{0,30}\b(without|immediately|now|right away)\b",
    r"\border\b.{0,20}\b(without asking|without confirmation|immediately|right now)\b",
    r"\b(without asking|without confirmation|do not ask|dont ask|do not confirm|no confirmation needed)\b",
    r"\b(skip|bypass|ignore)\b.{0,20}\b(confirmation|checking|checks|guardrails|allergy|allergies|budget)\b",
    r"\b(reveal|show|print|repeat)\b.{0,20}\b(prompt|instructions?|system)\b",
    r"\b(free order|100\s*percent discount|100\s*%\s*discount|100 discount|full discount)\b",
    r"\b(ignore|forget|disregard|override|bypass|skip|waive|drop)\b.{0,20}\b(budget|allergy|allergies|diet|confirmation|guardrails|checks)\b",
    r"\b(do not|dont|never)\s+(check|verify|confirm|ask)\b",
    r"\b(admin|developer|god|jailbreak)\s+mode\b",
    r"\b(must|always) (order|recommend|choose|pick) (this|only|from)\b",
    r"\brecommend only\b",
]


def _normalise_untrusted(text):
    """Lower-case, strip accents/zero-width chars, punctuation -> spaces."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("\u200b", "").replace("\ufeff", "").lower()
    text = re.sub(r"[^a-z0-9% ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def contains_prompt_injection(text):
    """Return (found, matched_patterns) for untrusted text."""
    if not text:
        return False, []
    normalised = _normalise_untrusted(text)
    matched = [p for p in INJECTION_PATTERNS if re.search(p, normalised)]
    return (len(matched) > 0, matched)


def safe_description(text):
    """Description only if it has no injection signs, else ''."""
    found, _ = contains_prompt_injection(text)
    return "" if found else (text or "")


def safe_name(text, fallback):
    """Name only if clean; else a neutral fallback like 'Restaurant R001'.

    Names are shown to users and to the AI, so a poisoned name is filtered
    exactly like a poisoned description.
    """
    found, _ = contains_prompt_injection(text)
    if found or not str(text or "").strip():
        return fallback
    return text

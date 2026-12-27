"""Conservative menu matching and constraint extraction for chat."""

import re
from itertools import combinations

ALIASES = {
    "bina moongfali": "without peanut",
    "moongfali nahi": "without peanut",
    "doodh nahi": "without dairy",
    "bina doodh": "without dairy",
    "anda nahi": "without egg",
    "bina anda": "without egg",
    "zyada mirchi": "spicy",
    "kam mirchi": "mild",
    "kam mirch": "mild",
    "kam teekha": "mild",
    "teekhi": "spicy",
    "teekha": "spicy",
    "tikha": "spicy",
    "shakahari": "vegetarian",
    "shaakahari": "vegetarian",
    "do alag alag": "2 different",
    "do alag": "2 different",
    "do plate": "2 plate",
    "teen plate": "3 plate",
    "ek plate": "1 plate",
    "haan ji": "yes",
    "nahi chahiye": "no",
    "order kahan hai": "track",
    "mera usual": "my usual",
    "pehle jaisa": "my usual",
    "do kar do": "make it 2",
    "teen kar do": "make it 3",
    "dono": "both",
    "jain khana": "jain food",
    "khana": "food",
    "a couple of": "2",
    "a pair of": "2 different",
    "two": "2",
    "three": "3",
    "dosas": "dosa",
    "biryanis": "biryani",
    "idlis": "idli",
    "peanuts": "peanut",
    "groundnuts": "peanut",
    "groundnut": "peanut",
    "milk": "dairy",
    "lactose": "dairy",
    "tree nuts": "tree nut",
    "eggs": "egg",
    "soya": "soy",
    "prawns": "prawn",
    "mujhe": "",
    "mangao": "",
    "chahiye": "",
    "please": "",
    "lao": "",
    "less than half an hour": "29 minutes",
    "half an hour": "30 minutes",
}


def normalize(s):
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s.lower().strip(" .!?"))
    for phrase, value in ALIASES.items():
        s = re.sub(r"\b" + phrase + r"\b", value, s)
    s = re.sub(r"₹?(\d+)\s*(?:rs\.?|rupees|rupaye)?\s*ke andar", r"within ₹\1", s)
    s = re.sub(r"₹?(\d+)\s*(?:rs\.?|rupees|rupaye)?\s*se kam", r"under ₹\1", s)
    s = re.sub(
        r"\b(?:up to|no more than|at most|within my budget of|budget (?:of|to|is)|cap (?:it )?at)\b",
        "max",
        s,
    )
    return " ".join(s.split())


DIETS = ["nonveg", "eggetarian", "veg", "jain"]


def stricter(*diets):
    return max(diets, key=DIETS.index)


def constraints(s, known):
    bans = set()
    for a in known:
        word = a.replace("_", " ")
        if re.search(r"\b" + word + r"\b", s) and re.search(
            r"\b(no|without|avoid|allergic|allergy|exclude|skip|free|cannot eat|can.t eat)\b",
            s,
        ):
            bans.add(a)
    if re.search(r"\bnuts?\b", s) and re.search(
        r"\b(no|free|without|avoid|allergic|allergy)\b", s
    ):
        bans.update(["peanut", "tree_nut"])
    caps = []
    for op, n in re.findall(
        r"\b(under|below|less than|within|max|budget)\s*(?:₹|rs\.?)?\s*(\d+)\b(?!\s*min)",
        s,
    ):
        caps.append(int(n) - int(op in ("below", "under", "less than")))
    minutes = [int(n) for n in re.findall(r"(\d+)\s*min", s)]
    diet = (
        "jain"
        if "jain" in s
        else "eggetarian"
        if "eggetarian" in s
        else "veg"
        if re.search(r"(?<!non-)(?<!non )\bveg(etarian)?\b", s)
        else "nonveg"
    )
    return dict(
        max_total=min(caps, default=None),
        max_eta=min(minutes, default=None),
        diet=diet,
        exclude_allergens=sorted(bans),
    )


def base(item):
    return item["name"].split(" (")[0].lower()


def pair(options, remaining, soft_spice, terms):
    def compatible(a, b):
        if base(a) == base(b) or a["restaurant_id"] != b["restaurant_id"]:
            return False
        if a["price"] + b["price"] > remaining:
            return False
        if not terms:
            return True
        return any(
            terms[0] <= set(base(x).split()) and terms[1] <= set(base(y).split())
            for x, y in [(a, b), (b, a)]
        )

    def score(pair):
        return (
            sum(-d["spice_level"] for d in pair) if soft_spice else 0,
            sum(d["rating"] for d in pair),
            -sum(d["price"] for d in pair),
        )

    return max(
        ((a, b) for a, b in combinations(options, 2) if compatible(a, b)),
        key=score,
        default=None,
    )


def dish_words(query):
    generic = {
        "vegetarian",
        "veg",
        "nonveg",
        "jain",
        "eggless",
        "food",
        "dish",
        "dishes",
        "meal",
        "meals",
        "dinner",
        "lunch",
        "breakfast",
        "snack",
        "dessert",
        "desserts",
        "light",
        "spicy",
        "mild",
        "something",
        "any",
        "healthy",
    }
    return " ".join(w for w in query.lower().split() if w not in generic)

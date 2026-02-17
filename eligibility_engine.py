from dotenv import load_dotenv
load_dotenv()

from pymongo import MongoClient
from sentence_transformers import SentenceTransformer
import os

# ==============================
# CONFIG
# ==============================

MONGO_URI = os.getenv("MONGO_URI")

DB_NAME = "niti_setu"
COLLECTION_NAME = "scheme_chunks"
VECTOR_INDEX_NAME = "vector_index"

model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

client = MongoClient(MONGO_URI)
collection = client[DB_NAME][COLLECTION_NAME]

# ==============================
# VECTOR RETRIEVAL
# ==============================

def retrieve(query, scheme_name):
    embedding = model.encode(query).tolist()

    pipeline = [
        {
            "$vectorSearch": {
                "index": VECTOR_INDEX_NAME,
                "path": "embedding",
                "queryVector": embedding,
                "numCandidates": 200,
                "limit": 6
            }
        },
        {"$match": {"scheme": scheme_name}},
        {
            "$project": {
                "_id": 0,
                "scheme": 1,
                "page": 1,
                "text": 1,
                "score": {"$meta": "vectorSearchScore"}
            }
        }
    ]

    return list(collection.aggregate(pipeline))


# ==============================
# PM-KISAN LOGIC
# ==============================

def evaluate_pm_kisan(user):

    score = 0

    if not user.get("land_size") or user["land_size"] <= 0:
        return False, {
            "code": "NO_LAND",
            "message": "No cultivable land available."
        }, 0

    score += 30

    if user.get("income_tax_payer"):
        return False, {
            "code": "INCOME_TAX_EXCLUSION",
            "message": "Income tax payer in last assessment year is excluded."
        }, 0

    if user.get("pension") and user["pension"] > 10000:
        return False, {
            "code": "HIGH_PENSION_EXCLUSION",
            "message": "Monthly pension above ₹10,000 is excluded."
        }, 0

    if user.get("annual_income") and user["annual_income"] > 1000000:
        return False, {
            "code": "HIGH_ANNUAL_INCOME",
            "message": "High annual income likely excluded."
        }, 0

    score += 40

    return True, {
        "code": "ELIGIBLE_LANDHOLDER",
        "message": "Eligible landholding farmer family."
    }, score


# ==============================
# PM-KUSUM COMPONENT LOGIC
# ==============================

def evaluate_pm_kusum(user):

    components = {}
    land = user.get("land_size", 0)
    electricity = user.get("electricity_connection", False)
    category = user.get("category", "GENERAL")

    subsidy = 60
    if category in ["SC", "ST"]:
        subsidy = 90

    # -------- Component A --------
    if land >= 2:
        components["Component_A"] = {
            "eligible": True,
            "reason": {
                "code": "SUFFICIENT_LAND",
                "message": "Sufficient land for solar plant."
            },
            "subsidy_percent": subsidy,
            "score": 70
        }
    else:
        components["Component_A"] = {
            "eligible": False,
            "reason": {
                "code": "INSUFFICIENT_LAND",
                "message": "Minimum ~2 acres required."
            },
            "subsidy_percent": None,
            "score": 0
        }

    # -------- Component B --------
    if land > 0 and not electricity:
        components["Component_B"] = {
            "eligible": True,
            "reason": {
                "code": "NO_ELECTRICITY_ELIGIBLE",
                "message": "Eligible for standalone solar pump."
            },
            "subsidy_percent": subsidy,
            "score": 85
        }
    else:
        components["Component_B"] = {
            "eligible": False,
            "reason": {
                "code": "REQUIRES_NO_ELECTRICITY",
                "message": "Requires land and no electricity connection."
            },
            "subsidy_percent": None,
            "score": 0
        }

    # -------- Component C --------
    if land > 0 and electricity:
        components["Component_C"] = {
            "eligible": True,
            "reason": {
                "code": "GRID_SOLARIZATION",
                "message": "Eligible for solarization of grid pump."
            },
            "subsidy_percent": subsidy,
            "score": 75
        }
    else:
        components["Component_C"] = {
            "eligible": False,
            "reason": {
                "code": "NO_GRID_CONNECTION",
                "message": "Requires existing grid connection."
            },
            "subsidy_percent": None,
            "score": 0
        }

    return components


# ==============================
# MAIN ENGINE
# ==============================

def eligibility_engine(user_profile):

    results = {}

    # -------- PM-KISAN --------
    eligible, reason, score = evaluate_pm_kisan(user_profile)
    kisan_snippets = retrieve(
        "Eligibility including income tax and pension rules",
        "PM-KISAN"
    )

    results["PM-KISAN"] = {
        "eligible": eligible,
        "reason": reason,
        "benefit": "₹6,000/year" if eligible else None,
        "score": score,
        "proof": kisan_snippets[:3]
    }

    # -------- PM-KUSUM --------
    kusum_components = evaluate_pm_kusum(user_profile)
    kusum_snippets = retrieve(
        "Eligibility for solar pump and plant",
        "PM-KUSUM"
    )

    results["PM-KUSUM"] = {
        "components": kusum_components,
        "proof": kusum_snippets[:3]
    }

    # ==============================
    # BEST SCHEME SELECTION
    # ==============================

    best_scheme = "None"
    highest_score = 0

    if results["PM-KISAN"]["eligible"]:
        highest_score = results["PM-KISAN"]["score"]
        best_scheme = "PM-KISAN"

    for comp, data in kusum_components.items():
        if data["eligible"] and data["score"] > highest_score:
            highest_score = data["score"]
            best_scheme = f"PM-KUSUM - {comp}"

    results["best_scheme"] = best_scheme

    # ==============================
    # SUMMARY
    # ==============================

    if best_scheme == "None":
        summary = "You are currently not eligible for the selected central agricultural schemes."

    elif "PM-KISAN" in best_scheme:
        summary = "You qualify for PM-KISAN income support of ₹6,000 per year."

    elif "Component_B" in best_scheme:
        summary = "You are an ideal candidate for PM-KUSUM standalone solar pump subsidy."

    elif "Component_A" in best_scheme:
        summary = "You may set up a decentralized solar power plant under PM-KUSUM."

    elif "Component_C" in best_scheme:
        summary = "You can solarize your existing grid-connected pump under PM-KUSUM."

    results["summary"] = summary

    return results


# ==============================
# TEST
# ==============================

if __name__ == "__main__":

    user = {
        "land_size": 1.2,
        "income_tax_payer": False,
        "pension": 0,
        "annual_income": 350000,
        "electricity_connection": False,
        "category": "SC",
        "state": "Telangana"
    }

    output = eligibility_engine(user)

    print("\n===== ELIGIBILITY RESULT =====\n")
    for k, v in output.items():
        print(k, ":", v)

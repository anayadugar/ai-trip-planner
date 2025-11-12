from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import re
import requests

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------------------------
# Global session store (persistent across requests)
# ----------------------------
user_sessions = {}

# ----------------------------
# Extraction helpers
# ----------------------------
def extract_days(text):
    text = text.lower().strip()
    match = re.search(r'(\d+)\s*(day|days)?', text)
    if match:
        num = int(match.group(1))
        if 1 <= num <= 60:
            return num
    return None


def extract_destination(text):
    places = ["paris", "tokyo", "london", "bali", "rome", "new york", "singapore", "dubai", "sydney", "amsterdam"]
    for place in places:
        if place in text.lower():
            return place.title()
    return None

def extract_budget(text):
    match = re.search(r'\$?(\d+)', text)
    return int(match.group(1)) if match else None

# ----------------------------
# API: Get coordinates
# ----------------------------
def get_coordinates(destination):
    try:
        url = "https://api.opentripmap.com/0.1/en/places/geoname"
        params = {"name": destination, "apikey": "5ae2e3f221c38a28845f05b611ddce6d"}
        r = requests.get(url, params=params, timeout=5)
        data = r.json()
        return data.get("lat"), data.get("lon")
    except Exception:
        return None, None

# ----------------------------
# API: Get hotels/restaurants/places
# ----------------------------


def get_places(destination, kind="hotel"):
    kind_map = {
        "hotel": "other_hotels",
        "hotels": "other_hotels",
        "restaurants": "foods",
        "interesting_places": "interesting_places"
    }
    api_kind = kind_map.get(kind.lower(), kind.lower())

    lat, lon = get_coordinates(destination)
    if not lat or not lon:
        return [f"Sorry, I couldn’t find coordinates for {destination}. Please try another location."]

    url = "https://api.opentripmap.com/0.1/en/places/radius"
    params = {
        "radius": 3000,
        "lon": lon,
        "lat": lat,
        "kinds": api_kind,
        "limit": 5,
        "format": "json",
        "apikey": "5ae2e3f221c38a28845f05b611ddce6d"
    }

    try:
        r = requests.get(url, params=params, timeout=5)
        if r.status_code == 429:
            return [f"Too many requests to the travel API today 😅 Please try again later."]
        elif r.status_code != 200:
            return [f"Couldn’t fetch {kind} data for {destination} (Error {r.status_code})."]

        results = r.json()
        if not isinstance(results, list) or not results:
            return [f"No {kind} found in {destination}. Try a nearby area."]

        places = []
        for place in results:
            name = place.get("name")
            if not name:
                continue
            xid = place.get("xid")
            link = f"https://opentripmap.com/en/card/{xid}" if xid else ""
            places.append(f"{name} — [View Details]({link})")

        if not places:
            return [f"Couldn’t find any named {kind} in {destination} right now."]

        return places

    except requests.Timeout:
        return [f"The travel API took too long to respond 😕 Please try again."]
    except requests.RequestException as e:
        print("Network error while fetching places:", e)
        return [f"Couldn’t connect to the travel API right now. Please try again later."]



# ----------------------------
# Itinerary generator
# ----------------------------

def generate_itinerary(destination, days, budget):
    sample_itineraries = {
        "Paris": [
            "Arrival & Orientation – Explore Montmartre and visit the Sacré-Cœur Basilica.",
            "Historic Paris – Visit Notre-Dame, Sainte-Chapelle, and walk along the Seine.",
            "Art & Culture – Spend time at the Louvre Museum and Tuileries Gardens.",
            "Royal Day Trip – Visit the Palace of Versailles and relax along the Champs-Élysées.",
            "Modern Paris – Explore La Défense and visit Musée d’Orsay.",
            "Parks & Local Life – Enjoy Luxembourg Gardens and shopping in Le Marais.",
            "Eiffel Finale – Visit the Eiffel Tower and have a sunset picnic at Champ de Mars."
        ],
        "Tokyo": [
            "Arrival & Shibuya – Explore Shibuya Crossing and Hachiko Statue.",
            "Cultural Tokyo – Visit Meiji Shrine and Harajuku.",
            "Asakusa & Skytree – See Senso-ji Temple and Tokyo Skytree.",
            "Day Trip – Head to Mt. Fuji or Hakone for the day.",
            "Modern Tokyo – Explore Akihabara and Odaiba.",
            "Nature & Parks – Visit Ueno Park and local museums.",
            "Shopping – Relax and shop in Ginza or Shinjuku."
        ],
        "Bali": [
            "Arrival & Beach Relaxation – Spend time at Seminyak Beach.",
            "Cultural Day – Visit Ubud Monkey Forest and local temples.",
            "Adventure – Go snorkeling in Nusa Penida.",
            "Nature – Trek Mount Batur for sunrise.",
            "Local Life – Visit rice terraces and traditional villages.",
            "Relaxation – Spa day and beach sunset.",
            "Final Day – Visit Tanah Lot Temple before departure."
        ]
    }

    if destination in sample_itineraries:
        itinerary_list = sample_itineraries[destination]
    else:
        itinerary_list = [
            f"Explore landmarks, local cuisine, and cultural sites in {destination}.",
            f"Take a day trip to nearby attractions around {destination}.",
            f"Enjoy local markets and parks in {destination}.",
            f"Try adventure or outdoor activities in {destination}.",
            f"Relax and enjoy a farewell dinner in {destination}."
        ]

    itinerary = []
    for i in range(1, days + 1):
        activity = itinerary_list[(i - 1) % len(itinerary_list)]
        itinerary.append(f"Day {i}: {activity}")

    return (
        f"Here’s your {days}-day itinerary for {destination} under ${budget}:\n"
        + "\n".join(itinerary)
        + "\n\nWould you like me to suggest hotels, restaurants, or things to do next?"
    )


# ----------------------------
# Main chat logic (with persistent session)
# ----------------------------
def generate_reply(user_id, message):
    msg = message.lower().strip()

    # Get user session or create one
    session = user_sessions.get(user_id, {"destination": None, "days": None, "budget": None})

    # Restart logic
    if "restart" in msg or "start over" in msg:
        session = {"destination": None, "days": None, "budget": None}
        user_sessions[user_id] = session
        return "Okay! Let's start a new trip plan. Where would you like to go?"

    # Step 1: Destination
    if not session["destination"]:
        destination = extract_destination(msg)
        if destination:
            session["destination"] = destination
            user_sessions[user_id] = session
            return f"Great choice! How many days are you planning to stay in {destination}?"
        else:
            user_sessions[user_id] = session
            return "Sure! Where would you like to travel?"

    # Step 2: Days
    elif not session["days"]:
        days = extract_days(msg)
        if days:
            session["days"] = days
            user_sessions[user_id] = session
            return f"Got it! What’s your approximate budget for {days} days?"
        else:
            user_sessions[user_id] = session
            return "How many days are you planning for the trip?"

    # Step 3: Budget
    elif not session["budget"]:
        budget = extract_budget(msg)
        if budget:
            session["budget"] = budget
            user_sessions[user_id] = session
            itinerary = generate_itinerary(session['destination'], session['days'], budget)
            return itinerary + "\n\nWould you like me to suggest hotels, restaurants, or things to do next?"
        else:
            user_sessions[user_id] = session
            return "Could you please tell me your budget in dollars?"

    # Step 4: Post-itinerary
    else:
        if "hotel" in msg or "stay" in msg:
            hotels = get_places(session["destination"], "hotels")
            return f"Here are some top hotels in {session['destination']}:\n" + "\n".join(hotels)

        elif "food" in msg or "restaurant" in msg:
            restaurants = get_places(session["destination"], "restaurants")
            return f"Here are some popular restaurants in {session['destination']}:\n" + "\n".join(restaurants)

        elif "things" in msg or "places" in msg or "do" in msg or "activities" in msg:
            attractions = get_places(session["destination"], "interesting_places")
            return f"Here are some must-visit attractions in {session['destination']}:\n" + "\n".join(attractions)

        elif msg in ["yes", "yeah", "yup", "sure", "ok", "okay"]:
            return "Would you like me to suggest *hotels*, *restaurants*, or *things to do*?"

        else:
            return "I can suggest hotels, restaurants, or things to do. Which one would you like?"

# ----------------------------
# FastAPI endpoints
# ----------------------------
@app.get("/")
def home():
    return {"message": "AI Trip Planner API is running."}

@app.post("/chat")
async def chat(request: Request):
    data = await request.json()
    user_input = data.get("message", "")
    user_id = "default_user"  # could later come from frontend session ID
    reply = generate_reply(user_id, user_input)
    return {"reply": reply}

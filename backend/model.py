import random
import requests
import re

# --------------------------------------------
# Temporary conversation memory
# --------------------------------------------
conversation_state = {
    "destination": None,
    "days": None,
    "budget": None
}

# --------------------------------------------
# Extract details from user input
# --------------------------------------------
def extract_trip_details(text):
    text = text.lower().strip()
    details = {"destination": None, "days": None, "budget": None}

    # --- Destination extraction ---
    places = [
        "paris", "tokyo", "london", "bali", "rome", "new york",
        "singapore", "dubai", "sydney", "amsterdam"
    ]
    for place in places:
        if place in text:
            details["destination"] = place.title()
            break

    # --- Days extraction (handles '7', '7 days', etc.) ---
    match_days = re.search(r"(\d+)\s*(day|days)?", text)
    if match_days:
        num = int(match_days.group(1))
        if 1 <= num <= 60:
            details["days"] = num

    # --- Budget extraction (handles $1500, 1500 USD, etc.) ---
    match_budget = re.search(r"\$?\s?(\d{3,6})\s*(usd|dollars)?", text)
    if match_budget:
        details["budget"] = int(match_budget.group(1))

    return details


# --------------------------------------------
# Main trip planner logic
# --------------------------------------------
def generate_trip_plan(details):
    # Update memory progressively
    for key in ["destination", "days", "budget"]:
        if details.get(key):
            conversation_state[key] = details[key]

    dest = conversation_state["destination"]
    days = conversation_state["days"]
    budget = conversation_state["budget"]

    # Step-by-step conversational flow
    if not dest:
        return "Sure! Where would you like to travel?"
    
    elif dest and not days:
        return f"Great choice! How many days are you planning to stay in {dest}?"
    
    elif dest and days and not budget:
        return f"Nice! You’ll be spending {days} days in {dest}. What’s your approximate budget for the trip?"
    
    elif dest and days and budget:
        reply = create_itinerary(dest, days, budget)
        for k in conversation_state.keys():
            conversation_state[k] = None
        return reply


# --------------------------------------------
# Create itinerary plan
# --------------------------------------------
def create_itinerary(dest, days, budget):
    """
    Generates a detailed itinerary for a given destination.
    Uses predefined plans for known places, and API-based exploration for others.
    """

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

    # Use predefined itineraries if available
    if dest in sample_itineraries:
        itinerary_list = sample_itineraries[dest]
    else:
        # Fallback to API-based generation
        lat, lon = get_coordinates(dest)
        itinerary_list = []

        if lat and lon:
            try:
                url = "https://api.opentripmap.com/0.1/en/places/radius"
                params = {
                    "radius": 8000,
                    "lon": lon,
                    "lat": lat,
                    "kinds": "interesting_places,architecture,monuments,museums,churches,bridges",
                    "limit": min(days * 2, 20),
                    "format": "json",
                    "apikey": "5ae2e3f221c38a28845f05b611ddce6d"
                }
                response = requests.get(url, params=params, timeout=5)
                data = response.json()

                if isinstance(data, list) and data:
                    for place in data:
                        name = place.get("name")
                        if name:
                            itinerary_list.append(f"Visit {name}.")
            except Exception:
                itinerary_list = [f"Explore the main attractions and local culture of {dest}."]

        if not itinerary_list:
            itinerary_list = [
                f"Explore landmarks, local cuisine, and cultural sites in {dest}.",
                f"Take a day trip to nearby attractions around {dest}.",
                f"Enjoy local markets and parks in {dest}.",
                f"Try adventure or outdoor activities in {dest}.",
                f"Relax and enjoy a farewell dinner in {dest}."
            ]

    # Build final itinerary
    itinerary = []
    for i in range(1, days + 1):
        activity = itinerary_list[(i - 1) % len(itinerary_list)]
        itinerary.append(f"Day {i}: {activity}")

    return (
        f"Here’s your {days}-day itinerary for {dest} under ${budget}:\n"
        + "\n".join(itinerary)
        + "\n\nWould you like me to suggest hotels, restaurants, or things to do next?"
    )


# --------------------------------------------
# API helpers
# --------------------------------------------
def get_coordinates(destination):
    try:
        url = "https://api.opentripmap.com/0.1/en/places/geoname"
        params = {"name": destination, "apikey": "5ae2e3f221c38a28845f05b611ddce6d"}
        r = requests.get(url, params=params, timeout=5)
        data = r.json()
        return data.get("lat"), data.get("lon")
    except Exception:
        return None, None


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

# --------------------------------------------
# Example test usage
# --------------------------------------------
if __name__ == "__main__":
    while True:
        user_input = input("You: ")
        details = extract_trip_details(user_input)
        reply = generate_trip_plan(details)
        print("Bot:", reply)

        if "hotels" in user_input.lower():
            dest = conversation_state["destination"] or "Paris"
            hotels = get_places(dest, "hotels")
            print("\n".join(hotels))

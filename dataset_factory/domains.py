"""Fictional, semantically coherent templates; no real-world claims."""
import numpy as np

DOMAINS = {
 "Business and sales": ("Quarterly Store Revenue", ["North","South","East","West"], ["Online","In-store"], "USD thousands", 12, 240),
 "Finance": ("Monthly Operating Costs", ["Jan","Feb","Mar","Apr","May","Jun"], ["Payroll","Operations"], "USD thousands", 20, 380),
 "Weather": ("Weekly Rainfall Totals", ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"], ["Coastal","Inland"], "mm", 0, 90),
 "Education": ("Assessment Scores by Subject", ["Math","Science","History","English","Art"], ["Class A","Class B"], "points", 35, 100),
 "Sports": ("Training Distance by Week", ["Week 1","Week 2","Week 3","Week 4","Week 5"], ["Team Red","Team Blue"], "km", 8, 70),
 "Transportation": ("Daily Passenger Counts", ["Mon","Tue","Wed","Thu","Fri","Sat"], ["Bus","Rail"], "passengers", 200, 2600),
 "Healthcare": ("Clinic Visits by Department", ["Primary care","Dental","Pediatrics","Imaging"], ["Morning","Afternoon"], "visits", 20, 300),
 "Agriculture": ("Seasonal Harvest Output", ["Wheat","Corn","Rice","Soy"], ["Farm A","Farm B"], "tonnes", 5, 160),
 "Energy consumption": ("Monthly Electricity Consumption", ["January","February","March","April","May","June"], ["Building A","Building B"], "kWh", 180, 520),
 "Population statistics": ("Neighborhood Population Profile", ["Central","Riverside","Hillview","Lakeside"], ["Adults","Children"], "people", 400, 4200),
 "E-commerce": ("Weekly Orders by Channel", ["Week 1","Week 2","Week 3","Week 4","Week 5"], ["Web","Mobile","Marketplace"], "orders", 30, 700),
 "Product inventories": ("Warehouse Stock Levels", ["Laptops","Monitors","Keyboards","Mice","Headsets"], ["Warehouse East","Warehouse West"], "units", 10, 950),
 "Technology": ("Monthly Support Tickets", ["Jan","Feb","Mar","Apr","May","Jun"], ["Platform","Devices"], "tickets", 25, 420),
 "Environmental statistics": ("Quarterly Recycling Totals", ["Paper","Glass","Metal","Plastic"], ["Site A","Site B"], "kg", 15, 310),
 "Website analytics": ("Daily Page Views", ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"], ["Home","Catalog"], "views", 350, 8500),
 "Manufacturing": ("Production Line Output", ["Line A","Line B","Line C","Line D"], ["Shift 1","Shift 2"], "items", 80, 1100),
 "Food and nutrition": ("Cafeteria Meal Selections", ["Salad","Pasta","Soup","Rice bowl"], ["Lunch","Dinner"], "meals", 15, 360),
}

EXTRA_CATEGORIES = {
    "Business and sales": ["Central", "Airport", "Harbor", "Market", "Uptown", "Midtown"],
    "Education": ["Geography", "Physics", "Chemistry", "Biology", "Computing"],
    "Healthcare": ["Cardiology", "Nutrition", "Dermatology", "Eye care", "Orthopedics", "Rehab"],
    "Agriculture": ["Barley", "Oats", "Rye", "Millet", "Peas", "Canola"],
    "Population statistics": ["Parkside", "Brookfield", "Oakridge", "West End", "Northgate", "Fairview"],
    "Product inventories": ["Webcams", "Docks", "Printers", "Routers", "Speakers"],
    "Environmental statistics": ["Cardboard", "Textiles", "Electronics", "Wood", "Batteries", "Organics"],
    "Food and nutrition": ["Sandwich", "Noodles", "Tacos", "Stew", "Omelet", "Flatbread"],
}
COUNT_UNITS = {"passengers", "visits", "people", "orders", "units", "tickets", "views", "items", "meals"}


def make_data(domain: str, visual_type: str, difficulty: str, rng: np.random.Generator,
              subtype: str | None = None):
    name = str(rng.choice(list(DOMAINS))) if domain == "mixed" else domain
    if name not in DOMAINS: raise ValueError(f"Unknown domain: {name}")
    title, allcats, allseries, unit, lo, hi = DOMAINS[name]
    n = int(rng.integers(3,6) if difficulty=="easy" else rng.integers(4,8) if difficulty=="medium" else rng.integers(6,11))
    if visual_type == "line" and difficulty != "easy": n=max(n,6)
    if visual_type == "pie": n=min(n,7)
    if name == "Energy consumption":
        allcats = [*allcats, "July", "August", "September", "October", "November", "December"]
    elif name in {"Finance", "Technology"}:
        allcats = [*allcats, "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    elif name in {"Transportation", "Weather", "Website analytics"}:
        allcats = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    elif name in {"Sports", "E-commerce", "Manufacturing"}:
        prefix = allcats[0].split()[0]
        allcats = [f"{prefix} {i}" for i in range(1, 11)] if prefix == "Week" else [
            f"Line {letter}" for letter in "ABCDEFGHIJ"]
    else:
        allcats = [*allcats, *EXTRA_CATEGORIES.get(name, [])]
    length = min(n, len(allcats))
    temporal_domains = {"Energy consumption", "Finance", "Technology", "Transportation",
                        "Weather", "Website analytics", "Sports", "E-commerce"}
    if visual_type == "line" and name in temporal_domains:
        start = int(rng.integers(len(allcats) - length + 1))
        cats = allcats[start:start + length]
    else:
        picks = np.sort(rng.choice(len(allcats), size=length, replace=False))
        cats = [allcats[int(i)] for i in picks]
    count = 1 if difficulty=="easy" or visual_type=="pie" else int(rng.integers(2,4))
    series_names = list(allseries[:count])
    scale=(hi-lo)
    data={}
    for j,s in enumerate(series_names):
        vals = rng.uniform(lo,hi,len(cats))
        if visual_type == "line":
            trend = "seasonal" if subtype == "seasonal" else rng.choice(
                ["increasing", "decreasing", "fluctuating"])
            t=np.arange(len(cats)); base=lo+scale*(.25 if trend=="increasing" else .72)
            slope=scale*.05*(1 if trend=="increasing" else -1 if trend=="decreasing" else 0)
            if trend == "seasonal":
                phase = j * .65
                vals = lo + scale * (.5 + .27 * np.sin(t * 2 * np.pi / max(3, len(cats) / 2) + phase))
                vals += rng.normal(0, scale * .025, len(cats))
            else:
                vals = base + slope*t + rng.normal(0, scale*.1, len(cats))
            vals = np.clip(vals, lo, hi)
        if visual_type == "pie":
            vals = rng.uniform(max(1, lo), hi, len(cats))
        if name=="Education": vals=np.clip(vals,0,100)
        decimals = 1 if rng.random() < .55 and unit not in COUNT_UNITS else 0
        vals = np.round(vals, decimals)
        data[s] = vals.tolist() if decimals else vals.astype(int).tolist()
    return name,title,cats,series_names,unit,data

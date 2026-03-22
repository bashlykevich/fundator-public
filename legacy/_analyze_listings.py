#!/usr/bin/env python3
"""
Analyze Funda listings against buyer criteria and output JSON.
"""
import json
import re
import sys

# Read the entire file
with open('/Users/bashlykevich/Housing/_funda_prompt.txt', 'r', encoding='utf-8') as f:
    content = f.read()

# Split into listings
listing_blocks = re.split(r'=== LISTING ID: (\d+) ===', content)
# listing_blocks[0] is the preamble, then alternating: id, content, id, content...

listings_raw = []
for i in range(1, len(listing_blocks), 2):
    lid = listing_blocks[i]
    block = listing_blocks[i+1] if i+1 < len(listing_blocks) else ""
    listings_raw.append((lid, block))

print(f"Found {len(listings_raw)} listings", file=sys.stderr)

def extract_price(text):
    """Extract asking price in thousands."""
    m = re.search(r'€\s*([\d.]+)\s*k\.k\.', text.replace('.', '').replace(',', '.'))
    if not m:
        # Try format with dots as thousand separators
        m = re.search(r'€\s*([\d.]+)\s*k\.k\.', text)
    # Try another pattern
    prices = re.findall(r'€\s*([\d.]+(?:\.\d{3})*)\s*k\.k\.', text)
    if prices:
        p = prices[0].replace('.', '')
        try:
            return int(p) / 1000
        except:
            pass
    # Try Vraagprijs
    m = re.search(r'Vraagprijs\s*€\s*([\d.]+)', text)
    if m:
        p = m.group(1).replace('.', '')
        try:
            return int(p) / 1000
        except:
            pass
    # Simple pattern
    m = re.search(r'€\s*(\d[\d.]*)\s', text)
    if m:
        p = m.group(1).replace('.', '')
        try:
            val = int(p)
            if val > 100000:
                return val / 1000
        except:
            pass
    return None

def extract_size(text):
    """Extract living area in m²."""
    # Look for wonen pattern first
    m = re.search(r'(\d+)\s*m²\s*\n?\s*wonen', text)
    if m:
        return int(m.group(1))
    # Woonoppervlakte pattern
    m = re.search(r'[Ww]oon(?:oppervlakte?|opp\.?)\s*(?:ca\.?\s*)?(\d+)', text)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s*m²\s*woon', text)
    if m:
        return int(m.group(1))
    # Oppervlakte pattern
    m = re.search(r'Oppervlakte\s*\n?\s*(\d+)\s*m²\s*wonen', text)
    if m:
        return int(m.group(1))
    # Generic
    m = re.search(r'(\d+)\s*m[²2]\s*(?:woon|leef|wonen)', text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    # ca. X m²
    m = re.search(r'ca\.?\s*(\d+)\s*m[²2]', text)
    if m:
        return int(m.group(1))
    return None

def extract_bedrooms(text):
    """Extract number of bedrooms."""
    # Pattern: N slaapkamer(s)
    m = re.search(r'(\d+)\s*\n?\s*slaapkamer', text)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s*slaapkamer', text)
    if m:
        return int(m.group(1))
    # kamers pattern
    m = re.search(r'(\d+)\s*kamers?\s*\((\d+)\s*slaapkamer', text)
    if m:
        return int(m.group(2))
    return None

def extract_energy_label(text):
    """Extract energy label."""
    lines = text.split('\n')
    for i, line in enumerate(lines):
        stripped = line.strip().lower()
        # Pattern: label is on line BEFORE "energielabel"
        if stripped == 'energielabel' and i > 0:
            prev = lines[i-1].strip()
            m = re.match(r'^([A-G]\+*)$', prev)
            if m:
                return m.group(1).upper()
        # Pattern: "Energielabel" followed by label on next line
        if stripped == 'energielabel' and i + 1 < len(lines):
            nxt = lines[i+1].strip()
            m = re.match(r'^([A-G]\+*)$', nxt)
            if m:
                return m.group(1).upper()
    # Inline pattern: "Energielabel A" or "energielabel A"
    m = re.search(r'[Ee]nergielabel\s+([A-G]\+*)', text)
    if m:
        return m.group(1).upper()
    # "label A"
    m = re.search(r'label\s+([A-G]\+*)\b', text, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    # Standalone in features section
    m = re.search(r'[Ee]nergie(?:label)?\s*\n\s*([A-G]\+*)\s*\n', text)
    if m:
        return m.group(1).upper()
    return None

def extract_address(text):
    """Extract address from the listing."""
    # Try URL-based extraction first - most reliable
    m = re.search(r'appartement-([^/]+)/\d+/', text)
    if m:
        raw = m.group(1)
        # Convert URL slug to address: keep numbers, capitalize words
        parts = raw.split('-')
        addr = ' '.join(parts).title()
        # Fix common patterns
        addr = re.sub(r'(\d+)\s+(\d+)', r'\1-\2', addr)  # rejoin split house numbers like "68 1" -> "68-1"
        return addr

    # Fallback: look for address in text
    lines = text.strip().split('\n')
    for i, line in enumerate(lines):
        line = line.strip()
        if re.match(r'\d{4}\s*[A-Z]{2}\s*Amsterdam', line):
            for j in range(max(0, i-3), i):
                prev = lines[j].strip()
                if prev and not prev.startswith(('/', 'Amsterdam', 'Bewaren', 'Foto', 'Plattegrond')) and len(prev) > 3:
                    return prev
    return "Unknown"

def extract_neighbourhood(text):
    """Extract neighbourhood."""
    # Pattern: "1060 RN AmsterdamDe Aker-Oost"
    m = re.search(r'\d{4}\s*[A-Z]{2}\s*Amsterdam([A-Z][\w\s\-/().]+)', text)
    if m:
        n = m.group(1).strip()
        # Clean up - take first line only
        n = n.split('\n')[0].strip()
        if n and n != 'Bewaren':
            return n
    # Fallback: look for line after Amsterdam
    lines = text.strip().split('\n')
    for i, line in enumerate(lines):
        if line.strip() == 'Amsterdam':
            # Skip '/' lines
            for j in range(i+1, min(i+5, len(lines))):
                nl = lines[j].strip()
                if nl and nl != '/' and not any(c.isdigit() for c in nl) and nl != 'Bewaren':
                    return nl
    return "Unknown"

def extract_build_year(text):
    """Extract build year."""
    m = re.search(r'[Bb]ouwjaar\s*\n?\s*(\d{4})', text)
    if m:
        return int(m.group(1))
    m = re.search(r'gebouwd in (\d{4})', text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r'uit (\d{4})', text)
    if m:
        yr = int(m.group(1))
        if 1800 < yr < 2030:
            return yr
    return None

def extract_floor(text):
    """Extract floor level."""
    m = re.search(r'[Gg]elegen op\s*\n?\s*(\d+)e\s*(?:woon)?(?:verdieping|woonlaag)', text)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)e\s*verdieping', text)
    if m:
        return int(m.group(1))
    if re.search(r'[Bb]egane\s*grond|[Bb]enedenwoning|ground\s*floor', text, re.IGNORECASE):
        return 0
    m = re.search(r'(\d+)(?:st|nd|rd|th)\s*floor', text)
    if m:
        return int(m.group(1))
    # "op de Xe verdieping"
    m = re.search(r'op de (\d+)e', text)
    if m:
        return int(m.group(1))
    # "eerste verdieping"
    floor_words = {'eerste': 1, 'tweede': 2, 'derde': 3, 'vierde': 4, 'vijfde': 5, 'zesde': 6, 'zevende': 7, 'achtste': 8, 'negende': 9, 'tiende': 10}
    for word, num in floor_words.items():
        if re.search(rf'op de {word}\s*verdieping', text, re.IGNORECASE):
            return num
        if re.search(rf'{word}\s*(?:woon)?verdieping.*(?:entree|appartement)', text, re.IGNORECASE):
            return num
    return None

def check_erfpacht(text):
    """Check erfpacht status. Returns (status, details)."""
    text_lower = text.lower()

    if 'eigen grond' in text_lower or 'volle eigendom' in text_lower:
        return ('eigen_grond', 'Eigen grond - no erfpacht')

    if 'eeuwigdurend afgekocht' in text_lower:
        return ('eeuwigdurend_afgekocht', 'Eeuwigdurend afgekocht')

    if 'eeuwigdurend' in text_lower and 'afgekocht' in text_lower:
        return ('eeuwigdurend_afgekocht', 'Eeuwigdurend afgekocht')

    # Check for afgekocht tot date
    m = re.search(r'afgekocht tot\s*([\d\-\/]+\d{4}|\d{4})', text, re.IGNORECASE)
    if m:
        return ('afgekocht_tijdelijk', f'Afgekocht tot {m.group(1)}')

    # Check for canon amount
    m = re.search(r'canon\s*(?:bedraagt|is|van)?\s*€?\s*([\d.,]+)\s*(?:per\s*(?:jaar|maand))?', text, re.IGNORECASE)
    if m:
        canon = m.group(1)
        period = 'per jaar' if 'jaar' in text[m.start():m.start()+100].lower() else 'per maand'

        # Check if voorbehoud van splitsing
        if 'voorbehoud van splitsing' in text_lower or 'splitsing' in text_lower and 'voorbehoud' in text_lower:
            return ('splitsing_pending', f'Erfpacht - verkoop onder voorbehoud van splitsing')

        return ('canon_active', f'Canon €{canon} {period}')

    if 'erfpacht' in text_lower:
        # Check for eeuwigdurend vastgeklikt
        if 'vastgeklikt' in text_lower:
            return ('vastgeklikt', 'Erfpacht eeuwigdurend vastgeklikt')
        if 'voorbehoud van splitsing' in text_lower:
            return ('splitsing_pending', 'Verkoop onder voorbehoud van splitsing')
        return ('erfpacht_unknown', 'Erfpacht details unclear')

    return ('unknown', 'Ownership status unclear')

def check_vve(text):
    """Check VvE status."""
    text_lower = text.lower()
    flags = []

    if 'vve in oprichting' in text_lower or 'in oprichting' in text_lower:
        return ('dealbreaker', 'VvE in oprichting', flags)

    if 'actieve vve' in text_lower or 'actieve vereniging' in text_lower:
        flags.append('active')

    if 'professioneel beheer' in text_lower or 'professioneel' in text_lower and 'beheer' in text_lower:
        flags.append('professional_management')
    elif 'eigen beheer' in text_lower:
        flags.append('self_managed')

    if 'mjop' in text_lower or 'meerjarenonderhoudsplan' in text_lower or 'meerjaren onderhoudsplan' in text_lower:
        flags.append('mjop_present')

    # Service costs
    m = re.search(r'[Ss]ervicekosten\s*(?:bedragen)?\s*€?\s*([\d.,]+)', text)
    if m:
        cost = m.group(1).replace('.', '').replace(',', '.')
        try:
            flags.append(f'servicekosten_€{float(cost):.0f}')
        except:
            pass

    # Bijdrage VvE
    m = re.search(r'[Bb]ijdrage\s*VvE\s*€?\s*([\d.,]+)', text)
    if m:
        cost = m.group(1).replace('.', '').replace(',', '.')
        try:
            flags.append(f'servicekosten_€{float(cost):.0f}')
        except:
            pass

    # Number of members
    m = re.search(r'(\d+)\s*leden', text)
    if m:
        members = int(m.group(1))
        if members < 6:
            flags.append(f'small_vve_{members}_members')

    if not any('servicekosten' in f for f in flags) and 'vve' not in text_lower and 'vereniging' not in text_lower:
        return ('unknown', 'No VvE info', flags)

    return ('ok', 'VvE present', flags)

def has_balcony(text):
    """Check for balcony/terrace."""
    text_lower = text.lower()
    return bool(re.search(r'balkon|terras|loggia|dakterras', text_lower))

def get_orientation(text):
    """Get orientation details."""
    orientations = []
    text_lower = text.lower()
    for orient in ['zuiden', 'zuidwesten', 'zuidoosten', 'noorden', 'noordwesten', 'noordoosten', 'westen', 'oosten']:
        if orient in text_lower:
            orientations.append(orient)
    # English
    for orient in ['south', 'north', 'east', 'west']:
        if orient in text_lower:
            orientations.append(orient)
    return orientations

def has_water_view(text):
    """Check for water view."""
    text_lower = text.lower()
    return bool(re.search(r'uitzicht.*water|water.*uitzicht|kanaal|gracht.*uitzicht|IJ.*uitzicht|uitzicht.*IJ|aan het water|over het water', text_lower))

def is_ground_floor(text):
    """Check if ground floor."""
    text_lower = text.lower()
    return bool(re.search(r'begane\s*grond|benedenwoning|ground\s*floor', text_lower))

def has_garden(text):
    """Check for garden."""
    text_lower = text.lower()
    return bool(re.search(r'tuin|garden', text_lower))

def check_niet_zelfbewoning(text):
    """Check for niet-zelfbewoningsclausule."""
    return 'niet-zelfbewoningsclausule' in text.lower() or 'niet-zelfbewoning' in text.lower()

def check_voorbehoud_splitsing(text):
    """Check for verkoop onder voorbehoud van splitsing."""
    return 'voorbehoud van splitsing' in text.lower()

def has_double_glazing(text):
    """Check for double/triple glazing."""
    text_lower = text.lower()
    return bool(re.search(r'dubbel glas|double glazing|hr\+\+|triple|driedubbel|isolatieglas', text_lower))

def estimate_bike_to_yoga(neighbourhood):
    """Estimate bike minutes to Equal Yoga, Rozengracht 109."""
    # Rough estimates based on Amsterdam geography
    close = {
        'jordaan': 3, 'anjeliersbuurt': 3, 'driehoekbuurt': 4, 'lindengracht': 3,
        'oud-west': 5, 'bellamybuurt': 6, 'helmersbuurt': 6, 'vondelbuurt': 7,
        'de baarsjes': 8, 'mercatorbuurt': 8, 'robert scottbuurt': 8,
        'bos en lommer': 9, 'landlust': 9, 'fannius scholten': 8,
        'westerpark': 7, 'spaarndammerbuurt': 8, 'zeeheldenbuurt': 7,
        'houthavens': 8, 'staatsliedenbuurt': 6,
        'de pijp': 10, 'sarphatiparkbuurt': 10,
        'oud-zuid': 8, 'museumkwartier': 7, 'johannes vermeer': 8,
        'rivierenbuurt': 12, 'rijnbuurt': 13, 'scheldebuurt': 12, 'ijselbuurt': 12,
        'centrum': 5, 'lastage': 8, 'nieuwmarkt': 8, 'den tex': 8,
        'westerdokseiland': 6, 'westerdok': 6,
        'overtoomse veld': 10, 'laan van spartaan': 9,
        'oost': 15, 'watergraafsmeer': 16, 'indische buurt': 14,
        'zeeburg': 15, 'zeeburgereiland': 18, 'sportheldenbuurt': 18,
        'oostpoort': 14,
        'amsterdam-noord': 18, 'loenermark': 20, 'buikslotermeer': 20,
        'nieuw-west': 18, 'osdorp': 20, 'de aker': 22, 'slotermeer': 18,
        'slotervaart': 15, 'overtoomse': 10,
        'architectenbuurt': 15,
        'amstelkwartier': 14,
        'schipluidenbuurt': 12,
        'koningin wilhelminaplein': 12,
        'lodewijk van deysselbuurt': 16,
        'cremerbuurt': 6,
        'postjeskade': 8, 'westindische buurt': 8,
        'kinkerbuurt': 5, 'ten kate': 5,
        'weesperzijde': 14,
        'middelveldsche akerpolder': 22,
        'meer en oever': 20,
        'paramariboplein': 8,
        'orteliusbuurt': 8,
        'woon- en groengebied sloterdijk': 10,
        'haarlemmerweg': 9,
        'buitenveldert': 16,
    }
    n_lower = neighbourhood.lower()
    for key, mins in close.items():
        if key in n_lower:
            return mins
    # Default for unknown locations
    return 15

def rate_light(text, floor, orientations, neighbourhood):
    """Rate light quality 1-3 suns."""
    score = 0
    text_lower = text.lower()

    # Floor level
    if floor is not None:
        if floor >= 3:
            score += 2
        elif floor >= 2:
            score += 1.5
        elif floor >= 1:
            score += 1
        elif floor == 0:
            score -= 0.5

    # Orientation
    south_facing = any(o in ['zuiden', 'zuidwesten', 'zuidoosten', 'south'] for o in orientations)
    if south_facing:
        score += 1.5
    elif any(o in ['westen', 'oosten', 'west', 'east'] for o in orientations):
        score += 0.5

    # Text indicators
    if any(w in text_lower for w in ['zeer licht', 'uitzonderlijk licht', 'enorm veel licht', 'exceptionally light', 'very bright']):
        score += 2
    elif any(w in text_lower for w in ['licht appartement', 'lichte woonkamer', 'veel licht', 'prettige lichtinval', 'rijkelijk', 'heerlijk licht']):
        score += 1

    if 'grote raampartij' in text_lower or 'large windows' in text_lower:
        score += 0.5

    if 'hoek' in text_lower and ('appartement' in text_lower or 'woning' in text_lower):
        score += 0.5  # Corner apartment

    if 'doorzon' in text_lower:
        score += 0.5

    if 'vrij uitzicht' in text_lower:
        score += 0.5

    if score >= 4:
        return '☀️☀️☀️'
    elif score >= 2.5:
        return '☀️☀️'
    else:
        return '☀️'

def calc_benchmark_score(listing):
    """Calculate benchmark score -100 to +100 vs Marcantilaan 380."""
    # Benchmark: 73m², €600k ask (€9,041/m² sold), 2BR, label A, eeuwigdurend afgekocht,
    # 2nd floor, south balcony, water view, quiet, Kop van Jut, active VvE

    score = 0

    # Light quality (30% weight, so max ±30)
    light = listing.get('light_rating', '☀️')
    if light == '☀️☀️☀️':
        score += 20  # benchmark was exceptional
    elif light == '☀️☀️':
        score += 0
    else:
        score -= 20

    # Location (25% weight, so max ±25)
    bike = listing.get('bike_to_yoga_min', 15)
    if bike <= 8:
        score += 15
    elif bike <= 12:
        score += 5
    elif bike <= 15:
        score -= 5
    else:
        score -= 15

    # Price/m² vs €9,041 (20% weight, so max ±20)
    price = listing.get('price_k', 0) * 1000
    size = listing.get('size_m2', 1)
    if size and price:
        ppm = price / size
        if ppm < 7000:
            score += 15
        elif ppm < 8000:
            score += 10
        elif ppm < 9041:
            score += 5
        elif ppm < 10000:
            score -= 5
        elif ppm < 11000:
            score -= 10
        else:
            score -= 15

    # Energy label (10% weight, so max ±10)
    label = listing.get('energy_label', '')
    label_scores = {'A+': 8, 'A': 5, 'B': 2, 'C': 0, 'D': -5, 'E': -10}
    score += label_scores.get(label, -5)

    # Eigendom (10% weight, so max ±10)
    eigendom = listing.get('eigendom', '')
    if 'eigen grond' in eigendom.lower() or 'eeuwigdurend afgekocht' in eigendom.lower():
        score += 8
    elif 'afgekocht' in eigendom.lower():
        score += 3
    elif 'vastgeklikt' in eigendom.lower():
        score += 2
    elif 'canon' in eigendom.lower():
        score -= 3
    else:
        score -= 5

    # Layout/size (5% weight, so max ±5)
    bedrooms = listing.get('bedrooms', 0)
    if bedrooms >= 2 and size >= 70:
        score += 5
    elif bedrooms >= 2 and size >= 55:
        score += 2
    elif bedrooms >= 2:
        score += 0
    elif bedrooms == 1 and size >= 60:
        score -= 2
    else:
        score -= 5

    # Bonus/malus for special features
    if listing.get('_water_view'):
        score += 5
    if listing.get('_has_balcony'):
        score += 2
    if listing.get('_quiet'):
        score += 2

    return max(-100, min(100, score))

def score_listing(listing):
    """Score a passing listing 1-10."""
    s = 5.0  # baseline

    # Price sweet spot
    price = listing.get('price_k', 600)
    if 500 <= price <= 600:
        s += 1.5
    elif 400 <= price < 500:
        s += 1.0
    elif 600 < price <= 660:
        s += 0
    elif price > 660:
        s -= 1.0

    # Light
    light = listing.get('light_rating', '☀️')
    if light == '☀️☀️☀️':
        s += 1.5
    elif light == '☀️☀️':
        s += 0.5

    # Location
    bike = listing.get('bike_to_yoga_min', 15)
    if bike <= 8:
        s += 1.0
    elif bike <= 12:
        s += 0.5
    elif bike > 18:
        s -= 1.0

    # Bedrooms
    if listing.get('bedrooms', 0) >= 2:
        s += 0.5

    # Energy
    label = listing.get('energy_label', 'C')
    if label in ('A+', 'A'):
        s += 0.5
    elif label == 'D':
        s -= 0.5

    # Eigendom
    eigendom = listing.get('eigendom', '')
    if 'eigen grond' in eigendom.lower() or 'eeuwigdurend afgekocht' in eigendom.lower():
        s += 0.5

    # Size
    size = listing.get('size_m2') or 50
    if size >= 80:
        s += 0.5
    elif size < 45:
        s -= 0.5

    return max(1, min(10, round(s)))

# Primary corridor neighborhoods
PRIMARY_CORRIDOR = [
    'oud-west', 'de baarsjes', 'bos en lommer', 'westerpark', 'houthavens',
    'jordaan', 'helmersbuurt', 'bellamybuurt', 'kinkerbuurt', 'ten kate',
    'vondelbuurt', 'overtoomse veld', 'mercatorbuurt', 'robert scott',
    'cremerbuurt', 'fannius scholten', 'landlust', 'spaarndammerbuurt',
    'zeeheldenbuurt', 'staatsliedenbuurt', 'laan van spartaan',
    'anjeliersbuurt', 'driehoekbuurt', 'lindengracht',
    'westindische buurt', 'paramariboplein', 'postjeskade',
    'orteliusbuurt',
]

EXTENDED_CORRIDOR = [
    'oud-zuid', 'museumkwartier', 'johannes vermeer', 'de pijp', 'sarphatipark',
    'rivierenbuurt', 'centrum', 'den tex', 'westerdok', 'westerdokseiland',
    'scheldebuurt', 'ijselbuurt', 'rijnbuurt', 'schipluidenbuurt',
    'koningin wilhelminaplein',
]

results = []

for lid, block in listings_raw:
    price_k = extract_price(block)
    size_m2 = extract_size(block)
    bedrooms = extract_bedrooms(block)
    energy_label = extract_energy_label(block)
    address = extract_address(block)
    neighbourhood = extract_neighbourhood(block)
    build_year = extract_build_year(block)
    floor_level = extract_floor(block)
    erfpacht_status, erfpacht_details = check_erfpacht(block)
    vve_status, vve_details, vve_flags = check_vve(block)
    balcony = has_balcony(block)
    orientations = get_orientation(block)
    water_view = has_water_view(block)
    ground_floor = is_ground_floor(block)
    garden = has_garden(block)
    double_glass = has_double_glazing(block)
    niet_zelfbewoning = check_niet_zelfbewoning(block)
    voorbehoud = check_voorbehoud_splitsing(block)

    bike_min = estimate_bike_to_yoga(neighbourhood)
    light_rating = rate_light(block, floor_level, orientations, neighbourhood)

    # Determine eigendom string
    if erfpacht_status == 'eigen_grond':
        eigendom = 'volle eigendom'
    elif erfpacht_status == 'eeuwigdurend_afgekocht':
        eigendom = 'eeuwigdurend afgekocht'
    elif erfpacht_status == 'afgekocht_tijdelijk':
        eigendom = erfpacht_details
    elif erfpacht_status == 'vastgeklikt':
        eigendom = 'eeuwigdurend vastgeklikt'
    elif erfpacht_status == 'canon_active':
        eigendom = erfpacht_details
    elif erfpacht_status == 'splitsing_pending':
        eigendom = 'voorbehoud van splitsing'
    else:
        eigendom = 'erfpacht (details unclear)'

    # Check dealbreakers
    elimination_reason = None
    flags = []

    # Price over budget
    if price_k is not None and price_k > 700:
        elimination_reason = f"Over budget: €{price_k:.0f}k"

    # Energy label E or lower
    if energy_label in ('E', 'F', 'G'):
        elimination_reason = f"Energy label {energy_label} - dealbreaker"

    # VvE in oprichting
    if vve_status == 'dealbreaker':
        elimination_reason = "VvE in oprichting"

    # Voorbehoud van splitsing
    if voorbehoud:
        elimination_reason = "Verkoop onder voorbehoud van splitsing"

    # Energy label D - not a dealbreaker per se, but flag it
    if energy_label == 'D' and elimination_reason is None:
        flags.append("energy label D")

    # Ground floor without exceptional garden
    if ground_floor and not garden and elimination_reason is None:
        elimination_reason = "Ground floor without compensating outdoor space"

    # 1 bedroom - check if acceptable
    if bedrooms == 1 and elimination_reason is None:
        # 1BR acceptable only if spacious living and emotional hook
        if size_m2 and size_m2 < 50:
            elimination_reason = "1 bedroom, too small (<50m²) for single-bedroom layout"

    # Niet-zelfbewoningsclausule - flag it
    if niet_zelfbewoning:
        flags.append("niet-zelfbewoningsclausule")

    # No balcony
    if not balcony:
        flags.append("no balcony/terrace")

    # Erfpacht flags
    if erfpacht_status == 'canon_active':
        flags.append(f"erfpacht: {erfpacht_details}")
    elif erfpacht_status == 'erfpacht_unknown':
        flags.append("erfpacht details unclear")

    # Small VvE
    for f in vve_flags:
        if 'small_vve' in f:
            flags.append(f"small VvE ({f.split('_')[-2]} members)")
        if 'self_managed' in f:
            flags.append("VvE self-managed")

    # Service costs
    for f in vve_flags:
        if 'servicekosten' in f:
            cost_str = f.split('€')[1] if '€' in f else ''
            try:
                cost_val = float(cost_str)
                if cost_val > 250:
                    flags.append(f"servicekosten high (€{cost_val:.0f}/m)")
            except:
                pass

    # Busy road
    block_lower = block.lower()
    if any(road in block_lower for road in ['drukke weg', 'hoofdweg', 'busy road']):
        flags.append("potential street noise")

    # Closed kitchen (not dealbreaker, just note)
    if 'dichte keuken' in block_lower or 'afgesloten keuken' in block_lower or 'gesloten keuken' in block_lower:
        flags.append("closed kitchen")

    # Renovation needed
    if any(w in block_lower for w in ['te renoveren', 'opknapwoning', 'casco', 'renovation needed']):
        flags.append("needs renovation")
    if 'casco' in block_lower and 'keuken' in block_lower:
        flags.append("kitchen needs installation")

    # Price per m²
    if price_k and size_m2:
        ppm2 = (price_k * 1000) / size_m2
    else:
        ppm2 = None

    tier = 'eliminated' if elimination_reason else 'pass'

    # Determine urgency
    urgency = '⚪'
    if tier == 'pass':
        if price_k and 500 <= price_k <= 600:
            urgency = '🔴'  # Sweet spot
        elif price_k and price_k < 500:
            urgency = '🟡'
        elif price_k and 600 < price_k <= 660:
            urgency = '🟡'
        else:
            urgency = '⚪'

    listing_data = {
        'listing_id': lid,
        'tier': tier,
        'rank': None,
        'score': None,
        'address': address,
        'neighbourhood': neighbourhood,
        'price_k': price_k,
        'size_m2': size_m2,
        'bedrooms': bedrooms or 0,
        'energy_label': energy_label or 'unknown',
        'eigendom': eigendom,
        'light_rating': light_rating,
        'urgency': urgency,
        'bike_to_yoga_min': bike_min,
        'flags': flags,
        'elimination_reason': elimination_reason,
        'notes': None,
        'vs_benchmark': None,
        'benchmark_score': None,
        '_water_view': water_view,
        '_has_balcony': balcony,
        '_quiet': bool(re.search(r'rustig|quiet|autoluw|stil', block_lower)),
        '_price_per_m2': ppm2,
        '_build_year': build_year,
        '_floor': floor_level,
        '_ground_floor': ground_floor,
        '_garden': garden,
    }

    results.append(listing_data)

# Generate notes and benchmark comparisons for passing listings
for r in results:
    if r['tier'] == 'pass':
        r['score'] = score_listing(r)
        r['benchmark_score'] = calc_benchmark_score(r)

        # Generate notes
        notes_parts = []
        if r['size_m2'] and r['price_k']:
            ppm = (r['price_k'] * 1000) / r['size_m2']
            if ppm < 8000:
                notes_parts.append(f"good value at €{ppm:.0f}/m²")
            elif ppm < 9041:
                notes_parts.append(f"fair value at €{ppm:.0f}/m²")
            else:
                notes_parts.append(f"premium pricing at €{ppm:.0f}/m²")

        if r['bedrooms'] >= 2:
            notes_parts.append(f"{r['bedrooms']}BR")
        else:
            notes_parts.append("1BR")

        if r['_water_view']:
            notes_parts.append("water view")
        if r['light_rating'] == '☀️☀️☀️':
            notes_parts.append("excellent light")
        if r['_quiet']:
            notes_parts.append("quiet location")

        r['notes'] = '; '.join(notes_parts) if notes_parts else "Standard listing"

        # vs benchmark
        bs = r['benchmark_score']
        if bs > 10:
            r['vs_benchmark'] = f"better — score {bs}"
        elif bs > -10:
            r['vs_benchmark'] = f"comparable — score {bs}"
        else:
            r['vs_benchmark'] = f"weaker — score {bs}"
    else:
        # Eliminated
        r['notes'] = r['elimination_reason']

# Sort passing listings by score (desc), then benchmark_score (desc)
passing = [r for r in results if r['tier'] == 'pass']
eliminated = [r for r in results if r['tier'] == 'eliminated']

passing.sort(key=lambda x: (-(x['score'] or 0), -(x['benchmark_score'] or -100)))

for i, r in enumerate(passing):
    r['rank'] = i + 1

# Clean up internal fields
all_listings = passing + eliminated
for r in all_listings:
    for key in list(r.keys()):
        if key.startswith('_'):
            del r[key]

# Output
output = {"listings": all_listings}
output_json = json.dumps(output, ensure_ascii=False, indent=2)

with open('/Users/bashlykevich/Housing/_funda_output.txt', 'w', encoding='utf-8') as f:
    f.write(output_json)

print(f"Output written: {len(passing)} passing, {len(eliminated)} eliminated", file=sys.stderr)

"""Offline town references for locating study grids; not an administrative boundary map.
Town-centre coordinates: GeoNames (CC BY 4.0), via Planicus atlas:
https://planicus.org/atlas/india/assam/ and https://planicus.org/atlas/india/meghalaya/.
Only reference towns near the supplied study footprint are offered in the form.
"""
import numpy as np

TOWNS = {
    'Assam': {
        'Guwahati': (26.184, 91.746), 'Jorhat': (26.758, 94.203),
        'Nagaon': (26.350, 92.667), 'Tezpur': (26.633, 92.800),
        'Bongaigaon': (26.477, 90.558), 'Dhubri': (26.019, 89.986),
        'Diphu': (25.843, 93.431), 'Goalpara': (26.177, 90.626),
        'Barpeta': (26.323, 91.006), 'Golaghat': (26.512, 93.960),
        'Bilasipara': (26.233, 90.234), 'Hojai': (26.003, 92.856),
        'Lanka': (25.929, 92.949), 'Barpeta Road': (26.503, 90.969),
        'Kokrajhar': (26.401, 90.273), 'Lumding': (25.749, 93.170),
        'Mankachar': (25.533, 89.864), 'Morigaon': (26.249, 92.348),
    },
    'Meghalaya': {
        'Shillong': (25.569, 91.883), 'Tura': (25.514, 90.202),
        'Mawlai': (25.623, 91.882), 'Nongstoin': (25.517, 91.265),
        'Jowai': (25.436, 92.191), 'Williamnagar': (25.496, 90.617),
        'Resubelpara': (25.904, 90.607), 'Nongpoh': (25.902, 91.877),
        'Mairang': (25.562, 91.636), 'Cherrapunjee (Sohra)': (25.301, 91.696),
        'Umsning': (25.736, 91.888), 'Baghmara': (25.190, 90.648),
    },
}
ANCHORS = [(name, state, lat, lon) for state, towns in TOWNS.items()
           for name, (lat, lon) in towns.items()]


def distance_km(lat, lon, other_lat, other_lon):
    lat, lon, other_lat, other_lon = map(np.radians, (lat, lon, other_lat, other_lon))
    h = np.sin((other_lat-lat)/2)**2 + np.cos(lat)*np.cos(other_lat)*np.sin((other_lon-lon)/2)**2
    return 2*6371.0088*np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def nearby_grids(grids, lat, lon):
    result = grids.copy()
    result['town_distance_km'] = distance_km(lat, lon, result.latitude.to_numpy(), result.longitude.to_numpy())
    return result.sort_values('town_distance_km').reset_index(drop=True)


def available_towns(grids, state):
    return {name: coords for name, coords in sorted(TOWNS[state].items())
            if not grids.empty and nearby_grids(grids, *coords).iloc[0].town_distance_km <= 20}


def grid_name(lat, lon):
    names, states, lats, lons = zip(*ANCHORS)
    distances = distance_km(lat, lon, np.asarray(lats), np.asarray(lons))
    idx = int(np.argmin(distances))
    # Avoid implying that a remote grid is physically inside the nearest named town.
    if distances[idx] > 35:
        return 'Study grid'
    return f'Near {names[idx]} ({states[idx]})'


def grid_label(row):
    return f"{grid_name(row.latitude, row.longitude)} | {row.cell_id}"

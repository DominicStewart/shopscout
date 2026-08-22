RETAILERS = ["tesco", "sainsburys", "asda", "morrisons", "waitrose", "aldi"]

STORES = [
    {"retailer": "tesco", "name": "Tesco Express Gloucester Road", "travel_minutes": 8},
    {"retailer": "waitrose", "name": "Waitrose Gloucester Road", "travel_minutes": 10},
    {"retailer": "sainsburys", "name": "Sainsbury's Cromwell Road", "travel_minutes": 12},
    {"retailer": "aldi", "name": "Aldi Kensington High Street", "travel_minutes": 22},
    {"retailer": "asda", "name": "Asda Park Royal", "travel_minutes": 38},
    {"retailer": "morrisons", "name": "Morrisons Camden", "travel_minutes": 44},
]

TRAVEL = {store["retailer"]: float(store["travel_minutes"]) for store in STORES}

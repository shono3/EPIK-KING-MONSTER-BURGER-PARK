# SC01 Team 1-11
# Xavier Ang, 1010545
# Sean Chew, 1011739
# Justen Ong, 1011501

import json
import re
import random

date_ph_dict = dict()
with open('./data/PublicHolidaysfor2026-2027.csv', 'r') as f:
    f.readline()

    for line in f.readlines():
        line = line.strip()
        if line == '': break
        [date, day, holiday] = line.split(sep=',')
        date_ph_dict[date] = holiday

    f.close()

def is_weekend(date):
    weekday = date.weekday() + 1 # +1 for normal comparison (1=Mon, 2=Tue, ...)
    return weekday >= 6

def get_ph(date):
    date_key = date.strftime('%Y-%m-%d')
    if date_key in date_ph_dict:
        return date_ph_dict[date_key]

def normalise_phone(phone):
    # Remove spaces and dashes
    return phone.replace(' ', '').replace('-', '')

# Checks if email is in the form of name@example.com
def is_valid_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


BOOKINGS_FILE = "bookings.json"

def load_bookings():
    # Return a dict {ticket_id: booking_dict}. Return {} if the file doesn't exist yet
    try:
        with open(BOOKINGS_FILE, "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}

def save_booking(ticket_id, booking):
    # Add one booking and write the whole dict back to the file
    bookings = load_bookings()
    bookings[ticket_id] = booking
    with open(BOOKINGS_FILE, "w") as file:
        json.dump(bookings, file, indent=2)

def generate_ticket_id(bookings):
    characters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    while True:
        ticket_id = ''.join(random.choices(characters, k=6))
        # Keep looping until we get one nobody has used yet
        if ticket_id not in bookings:
            return ticket_id


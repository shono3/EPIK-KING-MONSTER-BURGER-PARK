# SC01 Team 1-11
# Xavier Ang, 1010545
# Sean Chew, 1011739
# Justen Ong, 1011501

from config import *
from util import *
from datetime import datetime, date
import streamlit as st

session = st.session_state

# helper function to create session data if it doesn't exist
def create_key(key, val):
    if key not in session:
        session[key] = val

def init_state():
    create_key('surcharge', False)
    for k in ['name', 'email', 'phone']:
        key = f'contact.{k}.touched'
        create_key(key, False)

    create_key('contact.errors', {})

# E.g. 0-4, 60+
def create_age_interval_str(age_interval):
    age_min, age_max = age_interval

    if age_max is None: # None means no limit here
        return f'{age_min}+'
    else:
        return f'{age_min}-{age_max}'

def create_ticket_price_table():
    # | Header | Header | Header |
    # | --- | --- | --- |
    table = '| Category | Age | Price |\n|---|---|---|\n'
    for k, v in ticket_prices.items():
        price_str = 'Free' if v == 0 else f'${v}'
        age_str = create_age_interval_str(age_group[k])
        table += f'| {k.capitalize()} | {age_str} | {price_str} |\n'
    return st.markdown(table)

def create_date_input():
    c = st.container(height='content', width='content')

    visit_date = c.date_input('When are you visiting?', key='visit_date', min_value=date.today(), max_value=date(2027, 12, 31))
    ph = get_ph(visit_date)
    weekend = is_weekend(visit_date)
    # reason = visit_date.strftime('%A, %d %B %Y')
    session['surcharge'] = False
    reason = 'Weekday, standard price'

    # Show reasons why surcharge applies
    if weekend:
        session['surcharge'] = True
        reason = 'Weekend'
        if ph:
            reason += f' and {ph}'
        reason += ', surcharge applies'
    elif ph is not None:
        session['surcharge'] = True
        reason = f'{ph}, surcharge applies'

    st.badge(reason, color='blue')

def create_ticket_inputs():
    container = st.container()
    col_widths = [2, 2, 2, 2, 2]

    # Create headers
    headers = ['Category', 'Age', 'Price', 'Quantity', 'Subtotal']
    header_cols = container.columns(col_widths, vertical_alignment='center')

    # zip(1, 2): {'a': 1, 'b': 2, 'c': 3}
    # 1: ['a', 'b', 'c']
    # 2: [1, 2, 3]
    # Create Header
    for header, col in zip(headers, header_cols):
        col.markdown(f'**{header}**')

    # Create rows of inputs
    for k, v in age_group.items():
        c = container.container(height='content')

        cols = c.columns(col_widths, vertical_alignment='center')
        label_col, age_col, price_col, input_col, subtotal_col = cols
        label = k.capitalize()
        label_col.text(label)

        age_col.text(create_age_interval_str(v))
        price = ticket_prices[k]
        price_str = 'Free' if price == 0 else f'${price}'
        price_col.text(price_str)

        # Ticket quantity 'count.[k]'
        # use flat key because number_input doesn't support nested key access
        input_col.number_input(label, min_value=0, max_value=50, label_visibility='collapsed', step=1, format='%d', key=f'count.{k}', persist_state='session', width='stretch')

        subtotal_str = '-'
        count = session[f'count.{k}']
        subtotal = price * count
        subtotal_surcharge = 0
        if count > 0 and price > 0:
            if session['surcharge']:
                subtotal_surcharge = SURCHARGE * count
                subtotal_str = f'${subtotal + subtotal_surcharge} (${subtotal} + ${subtotal_surcharge})'
            else:
                subtotal_str = f'${subtotal}'

        # session[f'subtotals.{k}'] = subtotal
        # session[f'surcharge_subtotals.{k}'] = subtotal_surcharge
        subtotal_col.text(subtotal_str, text_alignment='right', width='stretch')

    return container

def create_order_summary():
    apply_surcharge = session['surcharge']
    total_count = 0
    total_price = 0

    container = st.container(border=True, gap='xxsmall')
    container.markdown('### Order summary')
    container.space()

    for k, price in ticket_prices.items():
        count = session[f'count.{k}']
        if count == 0:
            continue

        price_str = 'Free'
        if price > 0:
            price_str = f'${count * price}'
            total_price += count * price
            if apply_surcharge:
                total_price += count * SURCHARGE
        
        total_count += count
        with container.container(horizontal=True, horizontal_alignment='distribute'):
            st.markdown(f'{count} × {k.capitalize()}')
            st.markdown(price_str)

    session['total_count'] = total_count
    session['total_price'] = total_price

    # Surcharge subtotals
    toddler_count = session[f'count.{TODDLER}']
    if apply_surcharge and (total_count - toddler_count) > 0:
        with container.container(horizontal=True, horizontal_alignment='distribute'):
            st.text(f'Surcharge ({total_count - toddler_count} × ${SURCHARGE})')
            st.text(f'${(total_count - toddler_count) * SURCHARGE}')

    container.divider()
    with container.container(horizontal=True, horizontal_alignment='distribute'):
        st.markdown('#### Total')
        st.html(f'<div style="text-align:right;font-size:1.4rem;font-weight:600;">${total_price}</div>')

def create_contact_inputs():
    # Returns an on_change function that can be passed to Streamlit's input functions
    # Marks inputs as touched so validation errors only show after interaction
    # Actually we realised we can use the 'args' parameter in input to pass arguments
    # instead of composing the function like this
    def on_change_fn(key, clean=None):
        def on_change():
            session[f'contact.{key}.touched'] = True
            # Automatically strips whitespace
            session[f'contact.{key}'] = session[f'contact.{key}'].strip()
            session['contact.errors'] = validate_contact(key=key)
            if clean:
                session[f'contact.{key}'] = clean(session[f'contact.{key}'])

        return on_change

    error_box = st.container(key='error-box', gap='xxsmall')
    css = '''
        .st-key-error-box {
            background-color: rgba(237, 181, 175, 0.4);
            padding: 0.25rem;
            padding: 0.5rem 0.75rem;
            border-radius: 0.75rem;
            border: solid 1px #d67f75;
        }
    '''
    st.html(f'<style>{css}</style>')

    st.text_input('Full name', key='contact.name', on_change=on_change_fn('name'))
    email_col, phone_col = st.columns(2)
    email_col.text_input(
        'Email', placeholder='name@example.com', help='Used to retrieve your ticket later.',
        key="contact.email",
        on_change=on_change_fn('email')
    )

    phone_col.text_input('Phone number', placeholder='8123 4567',
        key='contact.phone',
        on_change=on_change_fn('phone', normalise_phone))

    for error in session['contact.errors'].values():
        if error is not None:
            error_box.write(f':red[{error}]')

def validate_contact(key=None):
    # Return a dict of error messages (empty list means valid)
    # Only validate if input has had interaction (via '[key].touched')

    name = session['contact.name']
    email = session['contact.email']
    phone = session['contact.phone']
    errors = session['contact.errors']

    # Only check the specified key. If key is None, check all keys
    # This ensures more granularity and one input's validation not affecting the other
    # Can optimise further by doing one session update instead of three
    if key is None or key == 'name':
        err = 'Please enter your full name'
        errors['name'] = None if name != '' else err

    if key is None or key == 'email':
        err = 'Please enter a valid email address'
        errors['email'] = None if is_valid_email(email) else err

    if key is None or key == 'phone':
        err = f'Phone must be {8} digits'
        errors['phone'] = None if phone.isdigit() and len(phone) == 8 else err

    return errors.copy()

def book_tickets():
    ticket_id = generate_ticket_id(load_bookings())
    counts = {k: session[f'count.{k}'] for k in [TODDLER, CHILD, ADULT, SENIOR]}
    booking = {
        'name': session['contact.name'],
        'email': session['contact.email'],
        'phone': session['contact.phone'],
        'visit_date': session['visit_date'].isoformat(),
        'counts': counts,
        'total': session['total_price'],
        'booked_at': datetime.now().isoformat(timespec="seconds"),
        'surcharge': session['surcharge'],
    }
    save_booking(ticket_id, booking)
    session['retrieval_method'] = 'Ticket ID'
    session['retrieve_ticket_id'] = ticket_id
    session['bookings_found'] = {ticket_id: booking}
    session.just_booked = True

def create_book_button():
    c = st.container()
    def on_click():
        errors = validate_contact()
        has_error = any(map(lambda v: v != None, errors.values()))
        if has_error:
            c.badge('There were some errors in input', color='red')
        else:
            book_tickets()
            st.switch_page('page_booking.py')

    c.button('Confirm booking', on_click=on_click, type='primary', disabled=session['total_count'] == 0)

def create_cart_page():
    init_state()
    # create_ticket_price_table()
    st.markdown('### Contact details')
    create_contact_inputs()

    st.markdown('### Choose your epik tickets')
    create_date_input()
    create_ticket_inputs()
    create_order_summary()

    st.space()
    create_book_button()

create_cart_page()


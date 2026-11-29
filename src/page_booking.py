# SC01 Team 1-11
# Xavier Ang, 1010545
# Sean Chew, 1011739
# Justen Ong, 1011501

from config import *
from util import *
from datetime import datetime
import streamlit as st

session = st.session_state

# Sync fields so that they persist across pages
# Because keys attached to widgets are dropped when we navigate away
def sync_field(widget_key, saved_key, transform=None):
    if widget_key in session:
        if transform:
            session[widget_key] = transform(session[widget_key])
        session[saved_key] = session[widget_key]

def create_key(key, val):
    if key not in session:
        session[key] = val

def init_state():
    create_key('search_clicked', False)
    create_key('retrieval_method', 'Ticket ID')
    create_key('retrieval_ticket_id', '')
    create_key('retrieval_email', '')

def reset_booking():
    # Clear the booking and the cart so the user starts fresh
    for key in session:
        if key.startswith('count.') or key.startswith('contact.'):
            del session[key]
    for key in ['ticket_id', 'booking', 'total_count', 'total_price', 'surcharge']:
        session.pop(key, None)

    st.switch_page('page_cart.py')

def create_retrieve_section():
    c = st.grid(wrap=True, vertical_alignment='bottom', gap='xxsmall')

    # Dropdown to select retrieval method
    with c.container(width='content'):
        retrieval_options = ['Ticket ID', 'Email']
        current_index = retrieval_options.index(session['retrieval_method'])
        st.selectbox(
            'Retrieve ticket via',
            retrieval_options,
            index=current_index,
            key='_retrieval_method',
            on_change=sync_field,
            args=('_retrieval_method', 'retrieval_method'))

    retrieval_method = session['retrieval_method']

    # Value to use for retrieval
    with c.container(width='content'):
        if retrieval_method == 'Ticket ID':
            if 'retrieve_ticket_id' not in session:
                session['retrieve_ticket_id'] = ''

            def format_input(str):
                return str.strip().upper()
                # session['retrieve_ticket_id'] = session['retrieve_ticket_id'].strip().upper()

            st.text_input(
                'Enter Ticket ID',
                key='_retrieve_ticket_id',
                value=session['retrieve_ticket_id'],
                label_visibility='collapsed',
                placeholder='ABC123',
                on_change=sync_field,
                args=('_retrieve_ticket_id', 'retrieve_ticket_id', format_input))
            st.html('''<style>
                .st-key-retrieve_ticket_id input {
                    font-family: monospace;
                }
            </style>''')
        elif retrieval_method == 'Email':
            if 'retrieve_email' not in session:
                session['retrieve_email'] = ''

            def format_input(str):
                return str.strip()
                # session['retrieve_email'] = session['retrieve_email'].strip()

            st.text_input(
                'Enter Email Address',
                key='_retrieve_email',
                value=session['retrieve_email'],
                label_visibility='collapsed',
                placeholder='name@example.com',
                on_change=sync_field,
                args=('_retrieve_email', 'retrieve_email', format_input))
    def on_search():
        bookings = load_bookings()
        bookings_found = {}

        method = session['retrieval_method']
        # method = retrieval_method
        if method == 'Ticket ID':
            tid = session['retrieve_ticket_id']
            if tid in bookings:
                bookings_found[tid] = bookings[tid]
        elif method == 'Email':
            bookings_found = {k: v for k, v in bookings.items() if v['email'] == session['retrieve_email']}

        session['search_clicked'] = True
        session['bookings_found'] = bookings_found

    c.button('Search', icon=':material/search:', type='primary', on_click=on_search)

def create_details_section(ticket_id, booking):
    visit_date = datetime.fromisoformat(booking['visit_date']).strftime('%A, %d %B %Y')

    # Use custom CSS to style expander label as it only allows inline elements (no headings)
    st.html('''<style>
        [data-testid="stExpander"] summary p {
            font-size: 24px;
            font-weight: 600;
        }
        [data-testid="stExpander"] summary code {
            background: none;
            font-size: 28px;
            font-weight: 600;
        }
        </style>''')

    # Using session allows for all expanders to be collapsed/expanded together
    container = st.expander(f'Ticket ID: `{ticket_id}`', expanded=session['retrieve_expanded'])

    tickets_strs = []
    for k, v in booking['counts'].items():
        if v > 0:
            tickets_strs.append(f'{v} {k.capitalize()}')

    rows = [
        ('Ticket ID', f'`{ticket_id}`'),
        ('Name', booking['name']),
        ('Email', booking['email']),
        ('Phone', booking['phone']),
        ('Tickets', ', '.join(tickets_strs)),
        ('Total price', f'${booking['total']}'),
        ('Visit date', visit_date),
    ]
    for label, value in rows:
        with container.container(horizontal=True, horizontal_alignment='distribute'):
            st.markdown(label)
            st.markdown(f'**{value}**')

    if booking['surcharge']:
        with container.container(horizontal_alignment='right'):
            st.badge('Surcharge applied for this date', color='blue')

def create_bookings_found_section():
    bookings_found = session.get('bookings_found', {})
    if len(bookings_found) > 0:
        st.markdown(f'## Bookings')
        st.toggle('Expand all', key='retrieve_expanded')
        for tid, booking in bookings_found.items():
            create_details_section(tid, booking)
    elif session['search_clicked']:
        st.warning('No bookings found')

def create_booking_page():
    init_state()

    if session.get('just_booked'):
        st.success('Your booking is confirmed!', icon='🎉')
        session.just_booked = False
        st.markdown('Please keep your ticket ID. You will need it (with your email) to retrieve your tickets later.')

    create_retrieve_section()
    create_bookings_found_section()

    st.space()
    st.button('Make another booking', on_click=reset_booking, type='primary')

create_booking_page()


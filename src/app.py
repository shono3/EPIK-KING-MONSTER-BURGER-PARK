# SC01 Team 1-11
# Xavier Ang, 1010545
# Sean Chew, 1011739
# Justen Ong, 1011501

import streamlit as st

session = st.session_state
session.ticket_counts = {}

st.markdown('# Epik King Monster Burger Park')

# Use [page].py instead of callable to prevent circular imports
checkout_page = st.Page('page_cart.py', title='Buy tickets', url_path='checkout')
booking_page = st.Page('page_booking.py', title='Retrieve ticket', url_path='booking')

# Requires registration via st.navigation() for navigation to work
pg = st.navigation([checkout_page, booking_page], position='top')
pg.run()


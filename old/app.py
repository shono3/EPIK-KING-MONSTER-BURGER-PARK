from datetime import date, datetime

import streamlit as st

from config import (
    CATEGORIES,
    DISCOUNT_RATE,
    FAMILY_DISCOUNT_RATE,
    FAMILY_SET_ADULTS,
    FAMILY_SET_CHILDREN,
    MAX_PER_CATEGORY,
)
from logic import (
    calculate_order,
    calculate_ticket_price,
    format_date_with_holiday,
    format_money,
    format_phone,
    format_tickets,
    generate_ticket_id,
    normalize_phone,
    validate_contact,
)
from storage import find_booking, load_bookings, save_booking

# Widget keys we copy in/out of st.session_state
# (Streamlit forgets widget value when widget not drawn,
#  so keep own copy + re-seed widget from it)
COUNT_KEYS = {category: f"count_{category}" for category in CATEGORIES}
DATE_KEY = "visit_date_input"
CONTACT_KEYS = ["name", "email", "phone"]

# Session state helpers
def default_counts():
    """One adult ticket to start with, nothing else."""
    counts = {category: 0 for category in CATEGORIES}
    counts["adult"] = 1
    return counts

def init_state():
    """Set defaults the first time the app runs."""
    # Streamlit reruns whole script every interaction, so set only once
    if "step" not in st.session_state:
        st.session_state.step = "select"
        st.session_state.counts = default_counts()
        st.session_state.visit_date = date.today()
        st.session_state.contact = {"name": "", "email": "", "phone": ""}
        st.session_state.ticket_id = None
        st.session_state.booking = None

def seed(key, value):
    """Give a widget its starting value only if it has none yet."""
    if key not in st.session_state:
        st.session_state[key] = value

def go_to(step):
    """Change screen and redraw."""
    st.session_state.step = step
    st.rerun()

def reset_booking():
    """Clear everything so the visitor can start a new booking."""
    st.session_state.counts = default_counts()
    st.session_state.visit_date = date.today()
    st.session_state.contact = {"name": "", "email": "", "phone": ""}
    st.session_state.ticket_id = None
    st.session_state.booking = None
    # Remove old widget values too, so widgets re-seed from defaults
    for key in list(COUNT_KEYS.values()) + [DATE_KEY] + [f"contact_{k}" for k in CONTACT_KEYS]:
        st.session_state.pop(key, None)

# Small display helpers (shared by screens)
def price_tiers():
    """(name, ages, price_text, note) per category for the price cards, built from config."""
    tiers = []
    for category, details in CATEGORIES.items():
        if details["free"]:
            price_text = ":green[FREE]"
        else:
            price_text = f":primary[{format_money(calculate_ticket_price(category, False))}]"
        # Every card gets a note so all four are the same height
        if details["free"]:
            note = "Always free"
        elif details["discounted"]:
            note = f"{round(DISCOUNT_RATE * 100)}% off"
        else:
            note = "Standard price"
        tiers.append((details["label"], f"Ages {details['ages']}", price_text, note))
    return tiers

def money_row(label, amount_text, big=False, highlight=False):
    """One row: label on the left, amount right-aligned on the right."""
    left, right = st.columns([4, 1], vertical_alignment="center")
    # Escape $ so Streamlit doesn't read "$...$" as LaTeX maths
    label = label.replace("$", "\\$")
    amount = amount_text.replace("$", "\\$")
    if highlight:
        amount = f":primary[{amount}]"  # theme orange
    # Big rows (totals) use a level-3 heading; normal rows are plain text
    prefix = "### " if big else ""
    left.markdown(f"{prefix}{label}", anchors=False)
    right.markdown(f"{prefix}{amount}", text_alignment="right", anchors=False)

def detail_row(label, value):
    """Grey label + value, used on the confirmation and retrieve cards."""
    left, right = st.columns([1, 3])
    left.markdown(f":gray[{label}]")
    right.write(value)

def show_order_lines(order):
    """Line items, surcharge and total. Used on screens 1 and 2."""
    for line in order["lines"]:
        text = f"{line['quantity']}x {line['label']}"
        if line["discounted"]:
            text += f" ({round(DISCOUNT_RATE * 100)}% off)"
        amount = "Free" if line["unit_price"] == 0 else format_money(line["subtotal"])
        money_row(text, amount)

    if order["surcharge_day"]:
        unit = order["surcharge_total"] / order["surcharge_qty"] if order["surcharge_qty"] else 0
        # Show PH name on surcharge line (why extra charge)
        if order["holiday_name"]:
            reason = f"Public holiday surcharge – {order['holiday_name']}"
        else:
            reason = "Weekend surcharge"
        money_row(
            f"{reason} ({order['surcharge_qty']} × {format_money(unit)})",
            format_money(order["surcharge_total"]),
        )

    if order["family_discount"] > 0:
        sets = order["family_sets"]
        money_row(
            f"Family Bundle ({sets} set{'s' if sets != 1 else ''}, "
            f"{round(FAMILY_DISCOUNT_RATE * 100)}% off)",
            f":green[-{format_money(order['family_discount'])}]",
        )

    st.divider()
    money_row("Total", format_money(order["total"]), big=True, highlight=True)

def show_family_bundle_status(counts, order):
    """Success box when the bundle applies, or a hint saying what's missing."""
    adults, children = counts["adult"], counts["child"]
    if order["family_sets"] > 0:
        sets = order["family_sets"]
        st.success(
            f"Family Bundle applied: {sets} set{'s' if sets != 1 else ''}, "
            f"you save {format_money(order['family_discount'])}".replace("$", "\\$")
        )
    elif adults > 0 or children > 0:
        # How many more of each are needed for the first complete set
        missing = []
        adults_needed = max(0, FAMILY_SET_ADULTS - adults)
        children_needed = max(0, FAMILY_SET_CHILDREN - children)
        if adults_needed:
            missing.append(f"{adults_needed} more Adult{'s' if adults_needed != 1 else ''}")
        if children_needed:
            missing.append(
                f"{children_needed} more {'Children' if children_needed != 1 else 'Child'}"
            )
        st.info(
            f"Add {' and '.join(missing)} to unlock the Family Bundle "
            f"({round(FAMILY_DISCOUNT_RATE * 100)}% off)."
        )

def show_ticket_card(ticket_id):
    """Big red ticket ID header shared by screens 3 and 4."""
    st.caption("Ticket ID")
    st.markdown(f"## :red[{ticket_id}]")
    st.divider()

# Screen 1: select tickets
def show_select_screen():
    # Banner: text on the left, mascot on the right
    col1, col2 = st.columns([3, 1], vertical_alignment="bottom")
    with col1:
        st.caption("Step 1 of 3 · Choose your tickets")
        st.title("Claim your Burger Pass", anchor=False)
        st.write(
            "Pick a date, round up your crew and storm the park. "
            "Weekend and public-holiday prices are applied automatically."
        )
    with col2:
        st.image("assets/mascot.png", width=110)

    # Price cards built from config (price change = no edit here)
    cols = st.columns(4)
    for col, (name, ages, price_text, note) in zip(cols, price_tiers()):
        with col:
            with st.container(border=True):
                st.caption(ages)
                st.markdown(f"**{name}**")
                st.subheader(price_text, anchor=False)
                if note:
                    st.caption(note)

    # --- Visit date + surcharge notice ---
    # max() so old saved date doesn't break min_value
    seed(DATE_KEY, max(st.session_state.visit_date, date.today()))
    # Left: date input, then pricing notice underneath. Right: Family Bundle info
    col_left, col_right = st.columns(2)
    visit_date = col_left.date_input(
        "Visit date", min_value=date.today(), format="YYYY/MM/DD", key=DATE_KEY
    )
    st.session_state.visit_date = visit_date

    with col_right:
        with st.container(border=True, height=170):
            st.markdown(":orange[**−15%**] **Family Bundle**")
            st.caption(
                "Every set of 2 Adults + 2 Children (5–11) gets 15% off those four tickets. "
                "Toddlers are always free."
            )

    # --- One counter per category ---
    count_cols = st.columns(len(CATEGORIES))
    counts = {}
    for column, (category, details) in zip(count_cols, CATEGORIES.items()):
        seed(COUNT_KEYS[category], st.session_state.counts[category])
        counts[category] = column.number_input(
            f"{details['label']} ({details['ages']})",
            min_value=0,
            max_value=MAX_PER_CATEGORY,
            step=1,
            key=COUNT_KEYS[category],
        )
    st.session_state.counts = counts

    order = calculate_order(counts, visit_date)

    # Notice goes under the date input (same column), now order known
    # PH checked first (e.g. Vesak Day on Sunday still shows PH name)
    if order["holiday_name"]:
        col_left.warning(f"🎉 Public holiday: **{order['holiday_name']}**  \nSurcharge applies")
    elif order["surcharge_day"]:
        col_left.warning("Weekend surcharge applies")
    else:
        col_left.success("Standard pricing applies")

    # --- Family Bundle status (applied / how many more needed) ---
    show_family_bundle_status(counts, order)

    # --- Order summary ---
    with st.container(border=True):
        st.subheader("Your order", anchor=False)
        if order["total_tickets"] == 0:
            st.write("No tickets selected yet.")
        else:
            show_order_lines(order)

    _, button_col = st.columns([3, 1])
    if button_col.button(
        "Proceed to checkout",
        type="primary",
        use_container_width=True,
        disabled=order["total_tickets"] == 0,  # need min 1 ticket
    ):
        go_to("checkout")

# Screen 2: checkout
def show_checkout_screen():
    st.title("Theme Park Tickets", anchor=False)
    st.caption("Step 2 of 3: Checkout")

    counts = st.session_state.counts
    visit_date = st.session_state.visit_date
    order = calculate_order(counts, visit_date)

    # Collapsed order summary (date shows PH name if any)
    summary = (
        f"{format_date_with_holiday(visit_date)} · {order['total_tickets']} tickets · "
        f"Total {format_money(order['total'])}"
    )
    with st.expander(f"Review order: {summary}"):
        show_order_lines(order)

    # --- Contact details ---
    st.subheader("Your details")
    contact = st.session_state.contact
    for field in CONTACT_KEYS:
        seed(f"contact_{field}", contact[field])

    name = st.text_input("Full name", key="contact_name")
    email_col, phone_col = st.columns(2)
    email = email_col.text_input(
        "Email", placeholder="name@example.com", help="Used to retrieve your ticket later.",
        key="contact_email",
    )
    phone = phone_col.text_input("Phone number", placeholder="8123 4567", key="contact_phone")
    st.session_state.contact = {"name": name, "email": email, "phone": phone}

    # Errors drawn here (above buttons)
    error_box = st.container()

    back_col, _, confirm_col = st.columns([1, 3, 1])
    if back_col.button("Back", use_container_width=True):
        go_to("select")

    if confirm_col.button("Confirm & pay", type="primary", use_container_width=True):
        errors = validate_contact(name, email, phone)
        if errors:
            with error_box:
                for message in errors:
                    st.error(message)
        else:
            # No real payment (prototype)
            ticket_id = generate_ticket_id(load_bookings())
            booking = {
                "name": name.strip(),
                "email": email.strip(),
                "phone": normalize_phone(phone.strip()),
                "visit_date": visit_date.isoformat(),
                "counts": counts,
                "total": order["total"],
                "booked_at": datetime.now().isoformat(timespec="seconds"),
            }
            save_booking(ticket_id, booking)
            st.session_state.ticket_id = ticket_id
            st.session_state.booking = booking
            go_to("confirmation")

# Screen 3: confirmation
def show_confirmation_screen():
    booking = st.session_state.booking
    if booking is None:
        # Nothing to confirm (e.g. page reloaded), send visitor back
        go_to("select")
        return

    st.title("Theme Park Tickets", anchor=False)
    st.caption("Step 3 of 3: Confirmation")
    st.success("Booking confirmed!")

    with st.container(border=True):
        show_ticket_card(st.session_state.ticket_id)
        detail_row("Visitor", booking["name"])
        detail_row("Visit date", format_date_with_holiday(date.fromisoformat(booking["visit_date"])))
        detail_row("Tickets", format_tickets(booking["counts"]))
        detail_row("Contact", f"{booking['email']} · {format_phone(booking['phone'])}")
        st.divider()
        money_row("Total paid", format_money(booking["total"]), big=True)
        st.caption("Keep your ticket ID to retrieve this booking later.")

    if st.button("Book another", type="primary"):
        reset_booking()
        go_to("select")

# Screen 4: retrieve ticket
def show_retrieve_screen():
    st.title("Retrieve your ticket", anchor=False)
    st.caption("Find an existing booking")

    contact_col, id_col = st.columns(2)
    contact = contact_col.text_input("Email or phone number", placeholder="name@example.com")
    ticket_id = id_col.text_input("Ticket ID", placeholder="TP-XXXXXX")

    if st.button("Find ticket", type="primary"):
        booking = find_booking(ticket_id, contact)
        if booking is None:
            # Same msg for wrong ID or contact (IDs can't be guessed)
            st.error("No booking found. Check your details and try again.")
        else:
            with st.container(border=True):
                show_ticket_card(ticket_id.strip().upper())
                detail_row("Visit date", format_date_with_holiday(date.fromisoformat(booking["visit_date"])))
                detail_row("Tickets", format_tickets(booking["counts"]))
                detail_row("Total paid", format_money(booking["total"]))

# Main: sidebar nav + pick screen to draw
# Step -> screen function (no long if/elif chain)
BOOKING_SCREENS = {
    "select": show_select_screen,
    "checkout": show_checkout_screen,
    "confirmation": show_confirmation_screen,
}

def main():
    st.set_page_config(
        page_title="Epik King Monster Burger Park", page_icon="assets/mascot.png", layout="wide"
    )
    st.logo("assets/mascot.png")
    init_state()

    st.sidebar.markdown("## EPIK KING\n**MONSTER BURGER PARK**")
    st.sidebar.caption("Navigation")
    page = st.sidebar.radio(
        "Navigation", ["Book Tickets", "Retrieve Ticket"], label_visibility="collapsed"
    )

    if page == "Book Tickets":
        BOOKING_SCREENS[st.session_state.step]()
    else:
        show_retrieve_screen()

main()

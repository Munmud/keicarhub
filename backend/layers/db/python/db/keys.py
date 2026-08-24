"""Every pk/sk/GSI key string is built HERE and nowhere else (docs/data-model.md §2),
so no handler ever hand-concatenates a key — casing and separators can't drift.
"""


# --- item keys ---------------------------------------------------------------
def listing_keys(listing_id):
    return {"pk": f"LISTING#{listing_id}", "sk": "METADATA"}


def order_keys(order_id):
    return {"pk": f"ORDER#{order_id}", "sk": "METADATA"}


def customer_keys(customer_id):
    return {"pk": f"CUSTOMER#{customer_id}", "sk": "METADATA"}


def payment_keys(order_id, payment_id):
    return {"pk": f"ORDER#{order_id}", "sk": f"PAYMENT#{payment_id}"}


def status_event_keys(order_id, timestamp):
    return {"pk": f"ORDER#{order_id}", "sk": f"STATUSEVENT#{timestamp}"}


# --- GSI keys ----------------------------------------------------------------
# Listings: gsi1 = public browse by type; gsi2 = public filter by model; gsi3 = staff sourcing queue.
def listing_gsi1(listing_type, status, created_at):
    return {
        "gsi1pk": f"LISTINGTYPE#{listing_type}",
        "gsi1sk": f"STATUS#{status}#CREATED#{created_at}",
    }


def listing_gsi2(model, listing_id):
    return {"gsi2pk": f"MODEL#{model}", "gsi2sk": f"LISTING#{listing_id}"}


def listing_gsi3(sourcing_status, listing_id):
    return {"gsi3pk": f"SOURCINGSTATUS#{sourcing_status}", "gsi3sk": f"LISTING#{listing_id}"}


# Customers: gsi1 = email lookup; gsi2 = token-sub lookup (Section C).
# Emails are lowercased so lookups are case-insensitive; subs are used verbatim.
def customer_gsi1(email, customer_id):
    return {"gsi1pk": f"EMAIL#{str(email).lower()}", "gsi1sk": f"CUSTOMER#{customer_id}"}


def customer_gsi2(cognito_sub):
    return {"gsi2pk": f"SUB#{cognito_sub}", "gsi2sk": f"CUSTOMER#{cognito_sub}"}


# Orders: gsi2 = customer's history (newest first); gsi3 = staff queue by internal status.
# Both SKs end with the entity id so same-instant entries never collide.
def order_gsi2(customer_id, created_at, order_id):
    return {"gsi2pk": f"CUSTOMER#{customer_id}", "gsi2sk": f"ORDER#{created_at}#{order_id}"}


def order_gsi3(status, updated_at, order_id):
    return {"gsi3pk": f"ORDERSTATUS#{status}", "gsi3sk": f"ORDER#{updated_at}#{order_id}"}

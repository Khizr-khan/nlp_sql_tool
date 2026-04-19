"""
setup_db.py
-----------
Run this ONCE from your laptop to create all tables and seed dummy data.

Steps:
  1. Copy the SQL printed by this script into Supabase SQL Editor and run it
  2. Create a .env file with your SUPABASE_URL and SUPABASE_KEY
  3. Run:  pip install supabase python-dotenv
  4. Run:  python setup_db.py
"""

import os
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY in your .env file")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ---------------------------------------------------------------------------
# SQL to create tables — paste this into Supabase SQL Editor first
# ---------------------------------------------------------------------------

CREATE_TABLES_SQL = """
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS inventory   CASCADE;
DROP TABLE IF EXISTS orders      CASCADE;
DROP TABLE IF EXISTS products    CASCADE;
DROP TABLE IF EXISTS employees   CASCADE;
DROP TABLE IF EXISTS customers   CASCADE;
DROP TABLE IF EXISTS departments CASCADE;
DROP TABLE IF EXISTS regions     CASCADE;

CREATE TABLE regions (
    id          SERIAL PRIMARY KEY,
    region_name TEXT NOT NULL,
    country     TEXT NOT NULL
);

CREATE TABLE departments (
    id              SERIAL PRIMARY KEY,
    department_name TEXT    NOT NULL,
    budget          NUMERIC NOT NULL
);

CREATE TABLE customers (
    id            SERIAL PRIMARY KEY,
    customer_name TEXT    NOT NULL,
    email         TEXT    NOT NULL,
    region_id     INTEGER REFERENCES regions(id),
    status        TEXT    NOT NULL DEFAULT 'active',
    created_at    DATE    NOT NULL
);

CREATE TABLE employees (
    id            SERIAL PRIMARY KEY,
    full_name     TEXT    NOT NULL,
    department_id INTEGER REFERENCES departments(id),
    region_id     INTEGER REFERENCES regions(id),
    salary        NUMERIC NOT NULL,
    status        TEXT    NOT NULL DEFAULT 'active',
    hired_at      DATE    NOT NULL
);

CREATE TABLE products (
    id           SERIAL PRIMARY KEY,
    product_name TEXT    NOT NULL,
    category     TEXT    NOT NULL,
    unit_price   NUMERIC NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'active'
);

CREATE TABLE orders (
    id             SERIAL PRIMARY KEY,
    customer_id    INTEGER REFERENCES customers(id),
    employee_id    INTEGER REFERENCES employees(id),
    order_date     DATE    NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'pending',
    payment_method TEXT    NOT NULL,
    total_amount   NUMERIC NOT NULL
);

CREATE TABLE order_items (
    id           SERIAL PRIMARY KEY,
    order_id     INTEGER REFERENCES orders(id),
    product_id   INTEGER REFERENCES products(id),
    quantity     INTEGER NOT NULL,
    unit_price   NUMERIC NOT NULL,
    discount_pct NUMERIC NOT NULL DEFAULT 0
);

CREATE TABLE inventory (
    id               SERIAL PRIMARY KEY,
    product_id       INTEGER REFERENCES products(id) UNIQUE,
    quantity_on_hand INTEGER NOT NULL,
    reorder_point    INTEGER NOT NULL,
    last_restocked   DATE    NOT NULL
);
"""

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def random_date(start_days_ago=730, end_days_ago=0):
    days = random.randint(end_days_ago, start_days_ago)
    return (datetime.today() - timedelta(days=days)).strftime("%Y-%m-%d")

# ---------------------------------------------------------------------------
# Seed data
# ---------------------------------------------------------------------------

REGIONS = [
    {"id": 1, "region_name": "Northeast", "country": "USA"},
    {"id": 2, "region_name": "West",      "country": "USA"},
    {"id": 3, "region_name": "South",     "country": "USA"},
    {"id": 4, "region_name": "Midwest",   "country": "USA"},
    {"id": 5, "region_name": "Europe",    "country": "UK"},
]

DEPARTMENTS = [
    {"id": 1, "department_name": "Sales",       "budget": 500000},
    {"id": 2, "department_name": "Engineering", "budget": 1200000},
    {"id": 3, "department_name": "HR",          "budget": 300000},
    {"id": 4, "department_name": "Finance",     "budget": 400000},
    {"id": 5, "department_name": "Operations",  "budget": 600000},
    {"id": 6, "department_name": "Marketing",   "budget": 450000},
]

CUSTOMER_NAMES = [
    "Acme Corp", "Globex Inc", "Initech", "Umbrella Ltd", "Stark Industries",
    "Wayne Enterprises", "Oscorp", "Dunder Mifflin", "Vandelay Industries",
    "Sterling Cooper", "Bluth Company", "Pied Piper", "Hooli", "Massive Dynamic",
    "Tessla Electric", "Quantum Dynamics", "NovaTech Solutions", "BlueSky Analytics",
    "Apex Systems", "Meridian Group", "Falcon Logistics", "Nexus Corp",
    "Orbit Media", "Pinnacle Retail", "Stratos Finance", "Vortex Industries",
    "Zenith Partners", "Atlas Global", "Crest Solutions", "Delta Networks",
    "Echo Technologies", "Forge Manufacturing", "Glacier Foods", "Harbor Shipping",
    "Iris Healthcare", "Jade Consulting", "Kite Software", "Lumen Energy",
    "Matrix Robotics", "Nova Pharma", "Onyx Capital", "Pacific Ventures",
    "Quest Analytics", "Radius Tech", "Summit Retail", "Titan Aerospace",
    "Unity Labs", "Vertex Systems", "Willow Creek", "Xenon Dynamics",
]

FIRST_NAMES = [
    "James", "Sara", "Omar", "Priya", "Lucas", "Emily", "David", "Aisha",
    "Michael", "Sofia", "Ryan", "Nadia", "Kevin", "Fatima", "Chris", "Yuna",
    "Daniel", "Layla", "Andrew", "Mei", "Joshua", "Hannah", "Matthew", "Zara",
    "Benjamin", "Lena", "Samuel", "Riya", "Nathan", "Elena", "Tyler", "Amara",
    "Brandon", "Leila", "Justin", "Sasha", "Aaron", "Kavya", "Adam", "Ingrid",
    "Eric", "Nora", "Patrick", "Dina", "Sean", "Yuki", "Kyle", "Tara",
    "Derek", "Mia",
]

LAST_NAMES = [
    "Holloway", "Mitchell", "Farooq", "Sharma", "Weber", "Clarke", "Kim",
    "Hassan", "Peterson", "Rossi", "Thompson", "Patel", "Anderson", "Ali",
    "Johnson", "Park", "Williams", "Okafor", "Brown", "Chen", "Davis",
    "Nakamura", "Miller", "Singh", "Wilson", "Muller", "Moore", "Gupta",
    "Taylor", "Ivanova", "Martin", "Diallo", "Jackson", "Yilmaz", "White",
    "Kowalski", "Harris", "Rao", "Lewis", "Berg", "Robinson", "El-Amin",
    "Walker", "Tanaka", "Hall", "Johansson", "Allen", "Fernandez", "Young", "Novak",
]

PRODUCTS = [
    ("Wireless Keyboard",          "Electronics", 49.99,  "active"),
    ("Office Chair",               "Furniture",   299.00, "active"),
    ("USB-C Hub",                  "Electronics", 39.99,  "discontinued"),
    ("Standing Desk",              "Furniture",   549.00, "active"),
    ("Laptop Stand",               "Electronics", 29.99,  "active"),
    ("Monitor 27inch",             "Electronics", 399.00, "active"),
    ("Ergonomic Mouse",            "Electronics", 59.99,  "active"),
    ("Noise Cancelling Headphones","Electronics", 199.00, "active"),
    ("Whiteboard",                 "Office",      89.00,  "active"),
    ("Desk Lamp",                  "Office",      45.00,  "active"),
    ("Filing Cabinet",             "Furniture",   149.00, "active"),
    ("Webcam HD",                  "Electronics", 79.99,  "active"),
    ("Paper Shredder",             "Office",      119.00, "discontinued"),
    ("Cable Management Kit",       "Electronics", 19.99,  "active"),
    ("Mechanical Keyboard",        "Electronics", 89.99,  "active"),
    ("Conference Phone",           "Electronics", 249.00, "active"),
    ("Printer Laser",              "Electronics", 349.00, "active"),
    ("Desk Organizer",             "Office",      34.99,  "active"),
    ("Power Strip",                "Electronics", 24.99,  "active"),
    ("Bookshelf",                  "Furniture",   199.00, "active"),
    ("Executive Desk",             "Furniture",   699.00, "active"),
    ("Floor Mat",                  "Office",      49.99,  "discontinued"),
    ("Projector",                  "Electronics", 599.00, "active"),
    ("HDMI Cable",                 "Electronics", 14.99,  "active"),
    ("Tablet Stand",               "Electronics", 22.99,  "active"),
    ("Smart Thermostat",           "Electronics", 129.00, "active"),
    ("Air Purifier",               "Office",      179.00, "active"),
    ("Coffee Machine",             "Office",      149.99, "active"),
    ("Mini Fridge",                "Office",      219.00, "discontinued"),
    ("Digital Clock",              "Office",      29.99,  "active"),
]

PAYMENT_METHODS  = ["credit_card", "credit_card", "bank_transfer", "paypal", "cheque"]
ORDER_STATUSES   = ["completed", "completed", "completed", "pending", "cancelled"]
CUSTOMER_STATUSES = ["active", "active", "active", "active", "inactive"]
EMPLOYEE_STATUSES = ["active", "active", "active", "inactive"]

# ---------------------------------------------------------------------------
# Seeding functions
# ---------------------------------------------------------------------------

def seed_regions():
    print("  Seeding regions...")
    supabase.table("regions").insert(REGIONS).execute()
    print(f"    → {len(REGIONS)} rows")

def seed_departments():
    print("  Seeding departments...")
    supabase.table("departments").insert(DEPARTMENTS).execute()
    print(f"    → {len(DEPARTMENTS)} rows")

def seed_customers():
    print("  Seeding customers...")
    rows = []
    for name in CUSTOMER_NAMES:
        domain = name.lower().replace(" ", "").replace(".", "").replace("'", "") + ".com"
        rows.append({
            "customer_name": name,
            "email":         f"contact@{domain}",
            "region_id":     random.randint(1, 5),
            "status":        random.choice(CUSTOMER_STATUSES),
            "created_at":    random_date(900, 60),
        })
    supabase.table("customers").insert(rows).execute()
    print(f"    → {len(rows)} rows")

def seed_employees():
    print("  Seeding employees...")
    rows = []
    used = set()
    while len(rows) < 100:
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        if name in used:
            continue
        used.add(name)
        rows.append({
            "full_name":     name,
            "department_id": random.randint(1, 6),
            "region_id":     random.randint(1, 5),
            "salary":        round(random.uniform(55000, 135000), -2),
            "status":        random.choice(EMPLOYEE_STATUSES),
            "hired_at":      random_date(1500, 30),
        })
    supabase.table("employees").insert(rows).execute()
    print(f"    → {len(rows)} rows")

def seed_products():
    print("  Seeding products...")
    rows = [
        {"product_name": n, "category": c, "unit_price": p, "status": s}
        for n, c, p, s in PRODUCTS
    ]
    supabase.table("products").insert(rows).execute()
    print(f"    → {len(rows)} rows")

def seed_orders_and_items():
    print("  Seeding orders...")
    orders = []
    for _ in range(500):
        num_items    = random.randint(1, 5)
        total_amount = round(sum(random.uniform(20, 600) for _ in range(num_items)), 2)
        orders.append({
            "customer_id":    random.randint(1, 50),
            "employee_id":    random.randint(1, 100),
            "order_date":     random_date(730, 0),
            "status":         random.choice(ORDER_STATUSES),
            "payment_method": random.choice(PAYMENT_METHODS),
            "total_amount":   total_amount,
        })

    result   = supabase.table("orders").insert(orders).execute()
    order_ids = [row["id"] for row in result.data]
    print(f"    → {len(order_ids)} orders")

    print("  Seeding order_items...")
    items = []
    for order_id in order_ids:
        num_items   = random.randint(1, 4)
        product_ids = random.sample(range(1, 31), min(num_items, 30))
        for pid in product_ids:
            items.append({
                "order_id":    order_id,
                "product_id":  pid,
                "quantity":    random.randint(1, 10),
                "unit_price":  round(random.uniform(15, 600), 2),
                "discount_pct": random.choice([0, 0, 0, 5, 10, 15]),
            })

    batch = 200
    for i in range(0, len(items), batch):
        supabase.table("order_items").insert(items[i:i + batch]).execute()
    print(f"    → {len(items)} order_items")

def seed_inventory():
    print("  Seeding inventory...")
    rows = []
    for pid in range(1, 31):
        rows.append({
            "product_id":       pid,
            "quantity_on_hand": random.randint(0, 200),
            "reorder_point":    random.randint(10, 50),
            "last_restocked":   random_date(180, 0),
        })
    supabase.table("inventory").insert(rows).execute()
    print(f"    → {len(rows)} rows")

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  NL Query Tool — Database Setup")
    print("=" * 60)
    print()
    print("STEP 1 — Run this SQL in Supabase SQL Editor:")
    print("-" * 60)
    print(CREATE_TABLES_SQL)
    print("-" * 60)
    print()
    ans = input("Have you run the SQL above in Supabase? (yes/no): ").strip().lower()
    if ans != "yes":
        print("Please run the SQL first, then re-run this script.")
        exit(0)

    print()
    print("STEP 2 — Seeding data into Supabase...")
    print()

    try:
        seed_regions()
        seed_departments()
        seed_customers()
        seed_employees()
        seed_products()
        seed_orders_and_items()
        seed_inventory()

        print()
        print("=" * 60)
        print("  Done! Database is ready. You can now run app.py")
        print("=" * 60)
        print()

    except Exception as e:
        print(f"\nError: {e}")
        print("Check your SUPABASE_URL and SUPABASE_KEY in .env")
        raise
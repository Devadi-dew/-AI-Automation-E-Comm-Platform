import sqlite3
import random
import os
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("DailyReports.Database")

def get_db_connection(db_path):
    """Establishes a connection to the SQLite database."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path):
    """Initializes the database schema and indexes."""
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    logger.info("Initializing database tables...")
    
    # Orders Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_num TEXT UNIQUE NOT NULL,
            customer_id INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            shipping_country TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL
        )
    """)

    # Order Items Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        )
    """)

    # CRITICAL: Create indexes for high-volume query optimization
    logger.info("Creating optimization indexes...")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)")
    
    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")

def generate_mock_data(db_path, num_days=7, orders_per_day=15000):
    """
    Efficiently generates bulk mock order data for testing high-volume reporting.
    Inserts data in batches to keep performance high and memory footprint low.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    # Check if we already have data
    cursor.execute("SELECT COUNT(*) FROM orders")
    count = cursor.fetchone()[0]
    if count > 0:
        logger.info(f"Database already has {count} orders. Skipping mock data generation.")
        conn.close()
        return

    logger.info(f"Generating mock data for the last {num_days} days ({orders_per_day} orders/day)...")
    
    categories = ['Electronics', 'Clothing', 'Home & Kitchen', 'Beauty', 'Sports', 'Books']
    payment_methods = ['Credit Card', 'PayPal', 'Apple Pay', 'Google Pay', 'Stripe']
    countries = ['US', 'CA', 'GB', 'DE', 'FR', 'AU', 'IN', 'JP']
    statuses = ['completed', 'completed', 'completed', 'completed', 'completed', 
                'refunded', 'failed', 'cancelled', 'pending']
    
    products = {
        'Electronics': [('Smartphone X', 699.99), ('Laptop Pro', 1299.99), ('Wireless Buds', 89.99), ('Smart Watch', 199.99)],
        'Clothing': [('Denim Jacket', 59.99), ('Designer Tee', 29.99), ('Running Shoes', 79.99), ('Winter Coat', 149.99)],
        'Home & Kitchen': [('Coffee Maker', 49.99), ('Air Fryer', 89.99), ('Robot Vacuum', 249.99), ('Blender', 39.99)],
        'Beauty': [('Skincare Serum', 35.00), ('Lipstick Trio', 45.00), ('Hair Dryer', 120.00), ('Moisturizer', 28.00)],
        'Sports': [('Yoga Mat', 25.00), ('Dumbbell Set', 45.00), ('Fitness Tracker', 59.99), ('Water Bottle', 15.00)],
        'Books': [('Sci-Fi Novel', 14.99), ('Tech Cookbook', 44.99), ('Self-Help Guide', 18.99), ('History Book', 22.00)]
    }

    start_date = datetime.now() - timedelta(days=num_days)
    
    order_insert_query = """
        INSERT INTO orders (order_num, customer_id, total_amount, status, payment_method, shipping_country, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    
    item_insert_query = """
        INSERT INTO order_items (order_id, product_id, product_name, category, quantity, unit_price)
        VALUES (?, ?, ?, ?, ?, ?)
    """

    order_batch = []
    
    # Disable synchronous writes & journal mode for blazing-fast mock generation
    cursor.execute("PRAGMA synchronous = OFF")
    cursor.execute("PRAGMA journal_mode = MEMORY")
    
    order_counter = 1
    
    for day in range(num_days + 1):
        target_date = start_date + timedelta(days=day)
        logger.info(f"Generating orders for date: {target_date.strftime('%Y-%m-%d')}")
        
        for _ in range(orders_per_day):
            # Distribute orders hourly to simulate traffic peaks
            hour = random.choices(
                population=list(range(24)),
                weights=[2, 1, 1, 1, 2, 3, 5, 8, 10, 12, 11, 10, 12, 13, 12, 11, 12, 14, 15, 14, 12, 9, 6, 4],
                k=1
            )[0]
            
            minute = random.randint(0, 59)
            second = random.randint(0, 59)
            order_time = target_date.replace(hour=hour, minute=minute, second=second)
            
            customer_id = random.randint(10000, 99999)
            status = random.choice(statuses)
            payment = random.choice(payment_methods)
            country = random.choice(countries)
            
            # Select items for the order
            num_items = random.choices([1, 2, 3, 4], weights=[60, 25, 10, 5], k=1)[0]
            order_items = []
            total_amount = 0.0
            
            for _ in range(num_items):
                cat = random.choice(categories)
                prod, price = random.choice(products[cat])
                qty = random.choices([1, 2, 3], weights=[80, 15, 5], k=1)[0]
                prod_id = random.randint(200, 500)
                
                order_items.append((prod_id, prod, cat, qty, price))
                total_amount += price * qty
            
            order_num = f"ORD-{order_time.strftime('%Y%m%d%H%M')}-{order_counter:05d}"
            order_counter += 1
            
            # Execute insert for order and get its ID
            cursor.execute(order_insert_query, (order_num, customer_id, total_amount, status, payment, country, order_time.strftime('%Y-%m-%d %H:%M:%S')))
            order_id = cursor.lastrowid
            
            # Prepare items inserts
            for item in order_items:
                cursor.execute(item_insert_query, (order_id, item[0], item[1], item[2], item[3], item[4]))
                
        # Commit daily batch
        conn.commit()
        logger.info(f"Daily batch committed for {target_date.strftime('%Y-%m-%d')}")

    conn.commit()
    conn.close()
    logger.info("Mock data generation complete!")

import sqlite3
import uuid

DB_NAME = "store.db"


def connect():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ═══════════════════════════════════════
# ТОВАРЫ (products)
# ═══════════════════════════════════════
def create_table_products():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            emoji TEXT DEFAULT '📦'
        )
    """)
    conn.commit()
    conn.close()


def add_product(name, category, price, stock, description="", emoji="📦"):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO products (name, category, price, stock, description, emoji) VALUES (?, ?, ?, ?, ?, ?)",
        (name, category, price, stock, description, emoji or "📦")
    )
    conn.commit()
    conn.close()


def update_product(product_id, name, category, price, stock, description, emoji="📦"):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "UPDATE products SET name=?, category=?, price=?, stock=?, description=?, emoji=? WHERE id=?",
        (name, category, price, stock, description, emoji or "📦", product_id)
    )
    conn.commit()
    conn.close()


def get_all_products():
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products ORDER BY id DESC")
    products = cur.fetchall()
    conn.close()
    return products


def get_product_by_id(product_id):
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id=?", (product_id,))
    product = cur.fetchone()
    conn.close()
    return product


def delete_product(product_id):
    conn = connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()
    conn.close()


def get_categories():
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT category FROM products ORDER BY category")
    cats = [row["category"] for row in cur.fetchall()]
    conn.close()
    return cats


def filter_products(query="", category=""):
    conn = connect()
    cur = conn.cursor()
    sql = "SELECT * FROM products WHERE 1=1"
    params = []
    if query:
        sql += " AND (name LIKE ? OR category LIKE ?)"
        params += [f"%{query}%", f"%{query}%"]
    if category:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY id DESC"
    cur.execute(sql, params)
    products = cur.fetchall()
    conn.close()
    return products


def get_stats():
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total, SUM(stock) as total_stock FROM products")
    row = cur.fetchone()
    conn.close()
    return row


# ═══════════════════════════════════════
# ЗАКАЗЫ (orders) — каждая строка = один товар в заказе,
# order_group объединяет товары, оформленные в одном чеке
# ═══════════════════════════════════════
def create_table_orders():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_group TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            quantity INTEGER NOT NULL DEFAULT 1,
            total_price REAL NOT NULL,
            order_date TEXT DEFAULT (datetime('now','localtime')),
            status TEXT DEFAULT 'Новый',
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()


def new_order_group():
    return uuid.uuid4().hex[:10]


def add_order_item(order_group, product_id, customer_name, phone, quantity, total_price, status="Новый"):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO orders (order_group, product_id, customer_name, phone, quantity, total_price, status)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (order_group, product_id, customer_name, phone, quantity, total_price, status)
    )
    conn.commit()
    conn.close()


def get_all_order_rows():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        SELECT orders.id, orders.order_group, products.name, products.id as product_id,
               orders.customer_name, orders.phone, orders.quantity, orders.total_price,
               orders.order_date, orders.status
        FROM orders
        JOIN products ON orders.product_id = products.id
        ORDER BY orders.id DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def get_grouped_orders():
    """Возвращает заказы, сгруппированные по чеку (order_group) — как в реальном магазине."""
    rows = get_all_order_rows()
    groups = {}
    order_seq = []
    for r in rows:
        g = r["order_group"]
        if g not in groups:
            groups[g] = {
                "order_group": g,
                "customer_name": r["customer_name"],
                "phone": r["phone"],
                "order_date": r["order_date"],
                "status": r["status"],
                "lines": [],
                "total": 0,
            }
            order_seq.append(g)
        groups[g]["lines"].append(r)
        groups[g]["total"] += r["total_price"]
    return [groups[g] for g in order_seq]


def get_order_group(order_group):
    for g in get_grouped_orders():
        if g["order_group"] == order_group:
            return g
    return None


def update_order_group_status(order_group, status):
    conn = connect()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET status=? WHERE order_group=?", (status, order_group))
    conn.commit()
    conn.close()


def delete_order_group(order_group):
    conn = connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM orders WHERE order_group=?", (order_group,))
    conn.commit()
    conn.close()


def get_order_stats():
    groups = get_grouped_orders()
    total = len(groups)
    revenue = sum(g["total"] for g in groups)
    done = sum(1 for g in groups if g["status"] == "Выполнен")
    return {"total": total, "revenue": revenue, "done": done}


# ═══════════════════════════════════════
# ОТЗЫВЫ (reviews)
# ═══════════════════════════════════════
def create_table_reviews():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            author TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            comment TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()


def add_review(product_id, author, rating, comment):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO reviews (product_id, author, rating, comment) VALUES (?, ?, ?, ?)",
        (product_id, author, rating, comment)
    )
    conn.commit()
    conn.close()


def get_all_reviews():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        SELECT reviews.id, products.name, reviews.author,
               reviews.rating, reviews.comment, reviews.created_at
        FROM reviews
        JOIN products ON reviews.product_id = products.id
        ORDER BY reviews.id DESC
    """)
    reviews = cur.fetchall()
    conn.close()
    return reviews


def get_reviews_for_product(product_id):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM reviews WHERE product_id=? ORDER BY id DESC",
        (product_id,)
    )
    reviews = cur.fetchall()
    conn.close()
    return reviews


def delete_review(review_id):
    conn = connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM reviews WHERE id=?", (review_id,))
    conn.commit()
    conn.close()


def get_review_stats():
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total, ROUND(AVG(rating), 1) as avg_rating FROM reviews")
    row = cur.fetchone()
    conn.close()
    return row


def get_review_stats_for_product(product_id):
    conn = connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) as total, ROUND(AVG(rating), 1) as avg_rating FROM reviews WHERE product_id=?",
        (product_id,)
    )
    row = cur.fetchone()
    conn.close()
    return row


# ═══════════════════════════════════════
# ИНИЦИАЛИЗАЦИЯ + ДЕМО-ДАННЫЕ
# ═══════════════════════════════════════
def init_all():
    create_table_products()
    create_table_orders()
    create_table_reviews()

    # Миграция старых баз: добавляем новые колонки, если их ещё нет
    conn = connect()
    cur = conn.cursor()
    for table, col, ddl in [
        ("products", "emoji", "ALTER TABLE products ADD COLUMN emoji TEXT DEFAULT '📦'"),
        ("orders", "order_group", "ALTER TABLE orders ADD COLUMN order_group TEXT DEFAULT ''"),
        ("orders", "phone", "ALTER TABLE orders ADD COLUMN phone TEXT DEFAULT ''"),
    ]:
        cur.execute(f"PRAGMA table_info({table})")
        existing_cols = [c[1] for c in cur.fetchall()]
        if col not in existing_cols:
            cur.execute(ddl)
    # заполняем order_group для старых записей без него (по одной группе на строку)
    cur.execute("SELECT id FROM orders WHERE order_group IS NULL OR order_group = ''")
    for row in cur.fetchall():
        cur.execute("UPDATE orders SET order_group=? WHERE id=?", (uuid.uuid4().hex[:10], row["id"]))
    conn.commit()
    conn.close()

    # Добавляем демо-товары, если база пустая
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as cnt FROM products")
    if cur.fetchone()["cnt"] == 0:
        demo_products = [
            ("iPhone 15 Pro", "Смартфоны", 89990, 15, "Apple A17 Pro, 48 МП, titanium корпус", "📱"),
            ("Samsung Galaxy S24", "Смартфоны", 74990, 10, "Snapdragon 8 Gen 3, 200 МП камера", "📱"),
            ("MacBook Air M3", "Ноутбуки", 129990, 8, "Apple M3, 16 ГБ RAM, 512 ГБ SSD", "💻"),
            ("AirPods Pro 2", "Наушники", 24990, 30, "Активное шумоподавление, MagSafe", "🎧"),
            ("iPad Air 5", "Планшеты", 59990, 12, "M1 чип, 10.9\", 5G поддержка", "📟"),
        ]
        for p in demo_products:
            cur.execute(
                "INSERT INTO products (name, category, price, stock, description, emoji) VALUES (?, ?, ?, ?, ?, ?)", p
            )
        conn.commit()
    conn.close()

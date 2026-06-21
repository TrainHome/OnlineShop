from flask import Flask, render_template, request, redirect, url_for, flash, session
import database as db

app = Flask(__name__)
app.secret_key = "supersecretkey2026"

EMOJI_CHOICES = ["📦", "📱", "💻", "🎧", "📟", "⌚", "🖥️", "📷", "🎮", "🔌"]


def get_cart():
    return session.setdefault("cart", {})


def cart_count(cart):
    return sum(cart.values())


@app.context_processor
def inject_cart_count():
    return {"cart_count": cart_count(session.get("cart", {}))}


# ═══════════════════════════════════════════════════════
# ВИТРИНА — для обычных посетителей
# ═══════════════════════════════════════════════════════
@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    products = db.filter_products(query, category)
    categories = db.get_categories()
    return render_template("store_index.html", products=products, categories=categories,
                            query=query, active_category=category)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db.get_product_by_id(product_id)
    if not product:
        flash("❌ Товар не найден", "error")
        return redirect(url_for("index"))
    reviews = db.get_reviews_for_product(product_id)
    review_stats = db.get_review_stats_for_product(product_id)
    return render_template("product.html", product=product, reviews=reviews, review_stats=review_stats)


@app.route("/product/<int:product_id>/review", methods=["POST"])
def add_product_review(product_id):
    product = db.get_product_by_id(product_id)
    if not product:
        flash("❌ Товар не найден", "error")
        return redirect(url_for("index"))

    author = request.form.get("author", "").strip()
    rating = request.form.get("rating")
    comment = request.form.get("comment", "").strip()

    if not author or not rating:
        flash("❌ Заполните имя и оценку!", "error")
        return redirect(url_for("product_detail", product_id=product_id))

    db.add_review(product_id, author, int(rating), comment)
    flash("⭐ Спасибо за отзыв!", "success")
    return redirect(url_for("product_detail", product_id=product_id))


# ── КОРЗИНА ──
@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    product = db.get_product_by_id(product_id)
    if not product:
        flash("❌ Товар не найден", "error")
        return redirect(url_for("index"))

    qty = int(request.form.get("quantity", 1) or 1)
    if qty < 1:
        qty = 1

    cart = get_cart()
    cart[str(product_id)] = cart.get(str(product_id), 0) + qty
    session["cart"] = cart
    flash(f"🛒 «{product['name']}» добавлен в корзину", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def cart_view():
    cart = get_cart()
    items = []
    total = 0
    for pid_str, qty in cart.items():
        product = db.get_product_by_id(int(pid_str))
        if not product:
            continue
        line_total = product["price"] * qty
        total += line_total
        items.append({"product": product, "quantity": qty, "line_total": line_total})
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    qty = int(request.form.get("quantity", 1) or 1)
    cart = get_cart()
    if qty < 1:
        cart.pop(str(product_id), None)
    else:
        cart[str(product_id)] = qty
    session["cart"] = cart
    return redirect(url_for("cart_view"))


@app.route("/cart/remove/<int:product_id>")
def cart_remove(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    session["cart"] = cart
    flash("🗑️ Товар удалён из корзины", "info")
    return redirect(url_for("cart_view"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart = get_cart()
    if not cart:
        flash("🛒 Ваша корзина пуста", "info")
        return redirect(url_for("index"))

    items = []
    total = 0
    for pid_str, qty in cart.items():
        product = db.get_product_by_id(int(pid_str))
        if not product:
            continue
        line_total = product["price"] * qty
        total += line_total
        items.append({"product": product, "quantity": qty, "line_total": line_total})

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not customer_name or not phone:
            flash("❌ Укажите имя и телефон для связи!", "error")
            return render_template("checkout.html", items=items, total=total)

        group = db.new_order_group()
        for it in items:
            db.add_order_item(group, it["product"]["id"], customer_name, phone,
                               it["quantity"], it["line_total"])

        session["cart"] = {}
        flash("✅ Заказ оформлен! Мы свяжемся с вами для подтверждения.", "success")
        return redirect(url_for("order_success", order_group=group))

    return render_template("checkout.html", items=items, total=total)


@app.route("/order/success/<order_group>")
def order_success(order_group):
    order = db.get_order_group(order_group)
    if not order:
        flash("❌ Заказ не найден", "error")
        return redirect(url_for("index"))
    return render_template("order_success.html", order=order)


# ═══════════════════════════════════════════════════════
# АДМИН-ПАНЕЛЬ — управление магазином (/admin)
# ═══════════════════════════════════════════════════════
@app.route("/admin")
def admin_dashboard():
    product_stats = db.get_stats()
    order_stats = db.get_order_stats()
    review_stats = db.get_review_stats()
    recent_orders = db.get_grouped_orders()[:5]
    return render_template("admin/dashboard.html", product_stats=product_stats,
                            order_stats=order_stats, review_stats=review_stats,
                            recent_orders=recent_orders)


# ── ТОВАРЫ ──
@app.route("/admin/products")
def admin_products():
    query = request.args.get("q", "").strip()
    products = db.filter_products(query, "")
    stats = db.get_stats()
    return render_template("admin/products.html", products=products, stats=stats,
                            query=query, emoji_choices=EMOJI_CHOICES)


@app.route("/admin/products/add", methods=["POST"])
def admin_add_product():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    price = request.form.get("price")
    stock = request.form.get("stock")
    description = request.form.get("description", "").strip()
    emoji = request.form.get("emoji", "📦").strip()

    if not name or not category or not price:
        flash("❌ Заполните обязательные поля!", "error")
        return redirect(url_for("admin_products"))

    try:
        db.add_product(name, category, float(price), int(stock or 0), description, emoji)
        flash(f"✅ Товар «{name}» добавлен!", "success")
    except Exception as e:
        flash(f"❌ Ошибка: {e}", "error")
    return redirect(url_for("admin_products"))


@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
def admin_edit_product(product_id):
    product = db.get_product_by_id(product_id)
    if not product:
        flash("❌ Товар не найден!", "error")
        return redirect(url_for("admin_products"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        price = request.form.get("price")
        stock = request.form.get("stock")
        description = request.form.get("description", "").strip()
        emoji = request.form.get("emoji", "📦").strip()

        if not name or not category or not price:
            flash("❌ Заполните обязательные поля!", "error")
            return render_template("admin/product_edit.html", product=product, emoji_choices=EMOJI_CHOICES)

        db.update_product(product_id, name, category, float(price), int(stock or 0), description, emoji)
        flash(f"✅ Товар «{name}» обновлён!", "success")
        return redirect(url_for("admin_products"))

    return render_template("admin/product_edit.html", product=product, emoji_choices=EMOJI_CHOICES)


@app.route("/admin/products/delete/<int:product_id>")
def admin_delete_product(product_id):
    db.delete_product(product_id)
    flash("🗑️ Товар удалён!", "info")
    return redirect(url_for("admin_products"))


# ── ЗАКАЗЫ ──
@app.route("/admin/orders")
def admin_orders():
    orders = db.get_grouped_orders()
    stats = db.get_order_stats()
    return render_template("admin/orders.html", orders=orders, stats=stats)


@app.route("/admin/orders/update/<order_group>/<status>")
def admin_update_order_status(order_group, status):
    allowed = ["Новый", "В обработке", "Выполнен", "Отменён"]
    if status not in allowed:
        flash("❌ Недопустимый статус!", "error")
        return redirect(url_for("admin_orders"))
    db.update_order_group_status(order_group, status)
    flash(f"🔄 Статус заказа изменён на «{status}»", "info")
    return redirect(url_for("admin_orders"))


@app.route("/admin/orders/delete/<order_group>")
def admin_delete_order(order_group):
    db.delete_order_group(order_group)
    flash("🗑️ Заказ удалён!", "info")
    return redirect(url_for("admin_orders"))


# ── ОТЗЫВЫ ──
@app.route("/admin/reviews")
def admin_reviews():
    all_reviews = db.get_all_reviews()
    stats = db.get_review_stats()
    return render_template("admin/reviews.html", reviews=all_reviews, stats=stats)


@app.route("/admin/reviews/delete/<int:review_id>")
def admin_delete_review(review_id):
    db.delete_review(review_id)
    flash("🗑️ Отзыв удалён!", "info")
    return redirect(url_for("admin_reviews"))


# ═══════════════════════════════════════
# ЗАПУСК
# ═══════════════════════════════════════
if __name__ == "__main__":
    db.init_all()
    app.run(debug=True, host="0.0.0.0", port=5000)

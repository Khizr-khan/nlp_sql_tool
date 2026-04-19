"""
queries.py
----------
Base SQL query catalog. Two types of queries:

  TYPE 1 — Detail queries
    Row-by-row data. LLM adds WHERE filters only.

  TYPE 2 — Aggregation queries
    Pre-grouped summaries. LLM adds WHERE filters AND can modify
    GROUP BY / ORDER BY / HAVING to change the grouping dimension or threshold.
"""

QUERY_CATALOG = {

    # =========================================================================
    # TYPE 1 — DETAIL QUERIES
    # =========================================================================

    "orders_detail": {
        "query_type": "detail",
        "description": (
            "Shows individual order rows — one row per order. "
            "Each row includes: order ID, order date, order status, payment method, "
            "total amount, customer name, customer status, customer join date, "
            "employee who handled it, employee status, region name, department name. "
            "Use for: show me orders, list orders, find orders, view specific orders, "
            "show cancelled orders, show completed orders, show pending orders, "
            "orders above or below a certain amount, orders by a specific customer, "
            "orders handled by a specific employee, orders from a specific region, "
            "orders paid by credit card or paypal or bank transfer or cheque, "
            "orders in a date range, orders from 2024 or 2025 or 2026, "
            "show me all orders where status is cancelled or completed or pending. "
            "Can be filtered by: order status, payment method, region, customer name, "
            "employee name, department, date range, order amount. "
            "Do NOT use for: counting or summing orders, grouped summaries, "
            "average calculations, top N lists, percentage questions, "
            "inventory questions, salary questions, or any aggregation."
        ),
        "base_sql": """
            SELECT
                o.id               AS order_id,
                o.order_date,
                o.status           AS order_status,
                o.payment_method,
                o.total_amount,
                c.customer_name,
                c.status           AS customer_status,
                c.created_at       AS customer_since,
                e.full_name        AS handled_by,
                e.status           AS employee_status,
                r.region_name,
                d.department_name
            FROM  orders      o
            JOIN  customers   c ON o.customer_id   = c.id
            JOIN  employees   e ON o.employee_id   = e.id
            JOIN  regions     r ON c.region_id     = r.id
            JOIN  departments d ON e.department_id = d.id
            WHERE 1=1
            ORDER BY o.order_date DESC
        """,
    },

    "order_items_detail": {
        "query_type": "detail",
        "description": (
            "Shows individual order line items — one row per product per order. "
            "Each row includes: item ID, order date, order status, payment method, "
            "customer name, region, product name, product category, product status, "
            "quantity ordered, unit price, discount percentage, and line total. "
            "Use for: which products were sold, what was ordered, product line items, "
            "show items in orders, products sold in cancelled or completed orders, "
            "items with discounts, quantity of a specific product ordered, "
            "line total for each product, products ordered from a specific region, "
            "what products did a customer buy, items ordered by category. "
            "Can be filtered by: product name, product category, order status, "
            "customer name, region, payment method, discount percentage, date range. "
            "Returns: item-level data not order-level totals. "
            "Do NOT use for: inventory levels, stock quantities, reorder points, "
            "employee salaries, order totals grouped by region, aggregated summaries."
        ),
        "base_sql": """
            SELECT
                oi.id              AS item_id,
                o.order_date,
                o.status           AS order_status,
                o.payment_method,
                c.customer_name,
                r.region_name,
                p.product_name,
                p.category         AS product_category,
                p.status           AS product_status,
                oi.quantity,
                oi.unit_price,
                oi.discount_pct,
                ROUND(oi.quantity * oi.unit_price * (1 - oi.discount_pct / 100.0), 2)
                                   AS line_total
            FROM  order_items  oi
            JOIN  orders       o  ON oi.order_id   = o.id
            JOIN  products     p  ON oi.product_id = p.id
            JOIN  customers    c  ON o.customer_id = c.id
            JOIN  regions      r  ON c.region_id   = r.id
            WHERE 1=1
            ORDER BY o.order_date DESC
        """,
    },

    "customers_detail": {
        "query_type": "detail",
        "description": (
            "Shows individual customer records — one row per customer. "
            "Each row includes: customer ID, name, email, status, join date, "
            "region, country, total number of orders placed, total revenue generated. "
            "Use for: show me customers, list customers, find a specific customer, "
            "active customers, inactive customers, customers who joined after a date, "
            "customers from a specific region, customers who have placed orders, "
            "top customers by revenue, customers since 2023 or 2024, "
            "show me all active customers in the Northeast or West or South or Midwest or Europe, "
            "customers who joined before or after a certain date, "
            "how many orders has each customer placed, which customers generate the most revenue. "
            "Can be filtered by: customer status (active, inactive), region name, "
            "join date, total orders, total revenue. "
            "Do NOT use for: order details, product details, employee data, "
            "inventory levels, salary information, aggregated order statistics."
        ),
        "base_sql": """
            SELECT
                c.id               AS customer_id,
                c.customer_name,
                c.email,
                c.status           AS customer_status,
                c.created_at       AS customer_since,
                r.region_name,
                r.country,
                COUNT(o.id)        AS total_orders,
                COALESCE(SUM(o.total_amount), 0) AS total_revenue
            FROM  customers  c
            JOIN  regions    r ON c.region_id   = r.id
            LEFT JOIN orders o ON o.customer_id = c.id
            WHERE 1=1
            GROUP BY c.id, c.customer_name, c.email, c.status,
                     c.created_at, r.region_name, r.country
            ORDER BY total_revenue DESC
        """,
    },

    "employees_detail": {
        "query_type": "detail",
        "description": (
            "Shows individual employee records — one row per employee. "
            "Each row includes: employee ID, full name, salary, employment status, "
            "hire date, department name, department budget, region name. "
            "Use for: show me employees, list employees, find a specific employee, "
            "active employees, inactive employees, employees in Engineering or Sales or HR "
            "or Finance or Operations or Marketing, employees hired after a date, "
            "employees with salary above or below a threshold, highest paid employees, "
            "show me all employees in the Northeast or West or South, "
            "employees hired in 2023 or 2024, who works in which department, "
            "employees earning more than X dollars. "
            "Can be filtered by: employee status (active, inactive), department name, "
            "region name, salary range, hire date. "
            "Do NOT use for: order data, customer data, inventory levels, "
            "aggregated salary statistics by department, salary totals or averages grouped by department. "
            "Use employee_salary_aggregation for grouped salary statistics."
        ),
        "base_sql": """
            SELECT
                e.id               AS employee_id,
                e.full_name,
                e.salary,
                e.status           AS employee_status,
                e.hired_at,
                d.department_name,
                d.budget           AS department_budget,
                r.region_name
            FROM  employees   e
            JOIN  departments d ON e.department_id = d.id
            JOIN  regions     r ON e.region_id     = r.id
            WHERE 1=1
            ORDER BY e.salary DESC
        """,
    },

    "inventory_detail": {
        "query_type": "detail",
        "description": (
            "Shows product inventory levels — one row per product. "
            "Each row includes: product ID, product name, category, unit price, "
            "product status, quantity on hand, reorder point, last restocked date, "
            "and stock status (ok, low_stock, or out_of_stock). "
            "Use for: which products are low on stock, running low, need restocking, "
            "products that are out of stock, inventory check, stock levels, "
            "products below their reorder point, products that need to be reordered, "
            "show me all products with low inventory, which products are almost out, "
            "inventory status by product category, discontinued products in inventory, "
            "when was a product last restocked, what is the reorder point for a product. "
            "A product is low_stock when quantity_on_hand is less than reorder_point. "
            "A product is out_of_stock when quantity_on_hand equals zero. "
            "Can be filtered by: product category (Electronics, Furniture, Office), "
            "stock status (low_stock, out_of_stock, ok), product name, product status. "
            "Do NOT use for: which regions are ordering low stock products (use inventory_by_region), "
            "order data, customer data, employee data, salary information, "
            "revenue questions, or any question involving orders or customers."
        ),
        "base_sql": """
            SELECT
                p.id               AS product_id,
                p.product_name,
                p.category,
                p.unit_price,
                p.status           AS product_status,
                i.quantity_on_hand,
                i.reorder_point,
                i.last_restocked,
                CASE
                    WHEN i.quantity_on_hand = 0 THEN 'out_of_stock'
                    WHEN i.quantity_on_hand < i.reorder_point THEN 'low_stock'
                    ELSE 'ok'
                END                AS stock_status
            FROM  products   p
            JOIN  inventory  i ON i.product_id = p.id
            WHERE 1=1
            ORDER BY i.quantity_on_hand ASC
        """,
    },

    "inventory_by_region": {
        "query_type": "detail",
        "description": (
            "Shows low stock or out of stock products linked to the regions that ordered them. "
            "Connects inventory through products, order items, orders, customers to regions. "
            "Each row includes: product name, category, quantity on hand, reorder point, "
            "last restocked date, stock status, region name, times ordered, total units ordered. "
            "Use for: which regions are ordering products that are low on stock, "
            "which regions are buying products that are running out, "
            "stock risk by region, which region is consuming low stock products most, "
            "inventory alerts by geography, supply chain risk by region, "
            "products running low that are being ordered from Northeast or West or South or Midwest or Europe, "
            "which regions keep ordering products below their reorder point. "
            "Can be filtered by: region name, stock status, product category, product name. "
            "Do NOT use for: simple inventory check without region (use inventory_detail), "
            "inventory by department (use inventory_by_department), "
            "order totals, revenue, salary, or employee data."
        ),
        "base_sql": """
            SELECT
                p.product_name,
                p.category,
                i.quantity_on_hand,
                i.reorder_point,
                i.last_restocked,
                CASE
                    WHEN i.quantity_on_hand = 0 THEN 'out_of_stock'
                    WHEN i.quantity_on_hand < i.reorder_point THEN 'low_stock'
                    ELSE 'ok'
                END                AS stock_status,
                r.region_name,
                COUNT(DISTINCT o.id)      AS times_ordered,
                SUM(oi.quantity)          AS total_units_ordered
            FROM  inventory    i
            JOIN  products     p  ON i.product_id  = p.id
            JOIN  order_items  oi ON oi.product_id = p.id
            JOIN  orders       o  ON oi.order_id   = o.id
            JOIN  customers    c  ON o.customer_id = c.id
            JOIN  regions      r  ON c.region_id   = r.id
            WHERE 1=1
            GROUP BY p.product_name, p.category, i.quantity_on_hand,
                     i.reorder_point, i.last_restocked, r.region_name
            ORDER BY i.quantity_on_hand ASC, total_units_ordered DESC
        """,
    },

    "inventory_by_department": {
        "query_type": "detail",
        "description": (
            "Shows products linked to the departments whose employees handled the orders. "
            "Connects inventory through products, order items, orders, employees to departments. "
            "Each row includes: product name, category, quantity on hand, reorder point, "
            "stock status, department name, times ordered, total units ordered. "
            "Use for: which departments are driving demand for low stock products, "
            "which department is ordering products that are running out, "
            "inventory impact by department, department-level stock planning, "
            "which department keeps ordering out of stock products, "
            "inventory risk by department, Sales or Engineering or HR or Finance "
            "or Operations or Marketing department and low stock products. "
            "Can be filtered by: department name, stock status, product category. "
            "Do NOT use for: inventory by region (use inventory_by_region), "
            "simple inventory without department context (use inventory_detail), "
            "salary data, customer data, or revenue questions."
        ),
        "base_sql": """
            SELECT
                p.product_name,
                p.category,
                i.quantity_on_hand,
                i.reorder_point,
                CASE
                    WHEN i.quantity_on_hand = 0 THEN 'out_of_stock'
                    WHEN i.quantity_on_hand < i.reorder_point THEN 'low_stock'
                    ELSE 'ok'
                END                AS stock_status,
                d.department_name,
                COUNT(DISTINCT o.id)      AS times_ordered,
                SUM(oi.quantity)          AS total_units_ordered
            FROM  inventory    i
            JOIN  products     p  ON i.product_id    = p.id
            JOIN  order_items  oi ON oi.product_id   = p.id
            JOIN  orders       o  ON oi.order_id     = o.id
            JOIN  employees    e  ON o.employee_id   = e.id
            JOIN  departments  d  ON e.department_id = d.id
            WHERE 1=1
            GROUP BY p.product_name, p.category, i.quantity_on_hand,
                     i.reorder_point, d.department_name
            ORDER BY i.quantity_on_hand ASC, total_units_ordered DESC
        """,
    },

    # =========================================================================
    # TYPE 2 — AGGREGATION QUERIES
    # =========================================================================

    "orders_aggregation": {
        "query_type": "aggregation",
        "description": (
            "Aggregated order statistics grouped by a single dimension. "
            "Returns: group label, order count, total revenue, average order value. "
            "Default grouping is by payment method but can be changed to any dimension. "
            "Use for: count of orders by payment method, count of cancelled orders by region, "
            "how many orders per payment method, order volume by department, "
            "order breakdown by status, how many orders per customer, "
            "order count by employee, orders by month, total orders per region, "
            "which payment method has the most orders, count of pending orders by region, "
            "how many completed orders by department, order volume analysis. "
            "Can be grouped by: region, department, payment method, order status, "
            "customer name, employee name, month. "
            "Can be filtered by: order status (cancelled, completed, pending), "
            "payment method, region, department, date range, order amount. "
            "Supports HAVING filters on order_count or total_revenue. "
            "Do NOT use for: salary questions, inventory questions, customer counts, "
            "percentage or ratio calculations, questions needing TWO grouping dimensions "
            "simultaneously (use orders_by_region_payment for region AND payment method), "
            "or individual order rows (use orders_detail)."
        ),
        "base_sql": """
            SELECT
                o.payment_method   AS group_label,
                COUNT(o.id)        AS order_count,
                ROUND(SUM(o.total_amount), 2)  AS total_revenue,
                ROUND(AVG(o.total_amount), 2)  AS avg_order_value
            FROM  orders      o
            JOIN  customers   c ON o.customer_id   = c.id
            JOIN  employees   e ON o.employee_id   = e.id
            JOIN  regions     r ON c.region_id     = r.id
            JOIN  departments d ON e.department_id = d.id
            WHERE 1=1
            GROUP BY o.payment_method
            HAVING COUNT(o.id) > 0
            ORDER BY order_count DESC
        """,
    },

    "revenue_aggregation": {
        "query_type": "aggregation",
        "description": (
            "Aggregated revenue and order statistics grouped by region. "
            "Returns: region name, total orders, total revenue, average order value, "
            "largest single order, smallest single order. "
            "Use for: total revenue by region, how much did each region make, "
            "which region has the highest revenue, regional sales performance, "
            "revenue comparison across regions, best and worst performing regions, "
            "average order value by region, largest order per region, "
            "which region generates the most money, regional revenue breakdown, "
            "regions with revenue above a certain amount. "
            "Can be filtered by: order status, payment method, date range, order amount. "
            "Supports HAVING filters on total_revenue, largest_order, total_orders. "
            "Do NOT use for: salary questions, inventory questions, "
            "revenue grouped by department or payment method or employee "
            "(use orders_aggregation for those), "
            "individual order rows (use orders_detail), "
            "percentage or ratio calculations."
        ),
        "base_sql": """
            SELECT
                r.region_name                  AS group_label,
                COUNT(o.id)                    AS total_orders,
                ROUND(SUM(o.total_amount), 2)  AS total_revenue,
                ROUND(AVG(o.total_amount), 2)  AS avg_order_value,
                ROUND(MAX(o.total_amount), 2)  AS largest_order,
                ROUND(MIN(o.total_amount), 2)  AS smallest_order
            FROM  orders      o
            JOIN  customers   c ON o.customer_id   = c.id
            JOIN  employees   e ON o.employee_id   = e.id
            JOIN  regions     r ON c.region_id     = r.id
            JOIN  departments d ON e.department_id = d.id
            WHERE 1=1
            GROUP BY r.region_name
            HAVING COUNT(o.id) > 0
            ORDER BY total_revenue DESC
        """,
    },

    "employee_salary_aggregation": {
        "query_type": "aggregation",
        "description": (
            "Aggregated salary and headcount statistics grouped by department. "
            "Returns: department name, headcount, average salary, total payroll, "
            "highest salary, lowest salary. "
            "Use for: average salary by department, which department pays the most, "
            "total payroll by department, headcount per department, "
            "how many employees in each department, salary comparison across departments, "
            "highest paid department, which department has the biggest payroll, "
            "salary statistics for Engineering or Sales or HR or Finance "
            "or Operations or Marketing, how many people work in each department, "
            "department with highest or lowest average salary. "
            "Can be filtered by: employee status (active, inactive), region name, hire date. "
            "Supports HAVING filters on avg_salary, total_payroll, headcount. "
            "Do NOT use for: individual employee records (use employees_detail), "
            "order data, revenue, inventory, customer data, "
            "percentage calculations, or salary grouped by region."
        ),
        "base_sql": """
            SELECT
                d.department_name              AS group_label,
                COUNT(e.id)                    AS headcount,
                ROUND(AVG(e.salary), 2)        AS avg_salary,
                ROUND(SUM(e.salary), 2)        AS total_payroll,
                ROUND(MAX(e.salary), 2)        AS highest_salary,
                ROUND(MIN(e.salary), 2)        AS lowest_salary
            FROM  employees   e
            JOIN  departments d ON e.department_id = d.id
            JOIN  regions     r ON e.region_id     = r.id
            WHERE 1=1
            GROUP BY d.department_name
            HAVING COUNT(e.id) > 0
            ORDER BY avg_salary DESC
        """,
    },

    "product_sales_aggregation": {
        "query_type": "aggregation",
        "description": (
            "Aggregated product sales statistics grouped by product. "
            "Returns: product name, category, total orders, total units sold, "
            "total revenue, average discount percentage. "
            "Use for: top selling products, best performing products, "
            "which product sells the most, total units sold per product, "
            "product revenue ranking, most discounted products, "
            "products by category performance, Electronics or Furniture or Office sales, "
            "which product generates the most revenue, product sales comparison, "
            "total revenue by product, how many units of each product were sold, "
            "best selling product in each category. "
            "Can be filtered by: product category, product status (active, discontinued), "
            "order status, region, date range. "
            "Do NOT use for: inventory levels or stock quantities (use inventory_detail), "
            "individual order items (use order_items_detail), "
            "customer data, employee salary, percentage calculations."
        ),
        "base_sql": """
            SELECT
                p.product_name                              AS group_label,
                p.category,
                COUNT(DISTINCT o.id)                        AS total_orders,
                SUM(oi.quantity)                            AS total_units_sold,
                ROUND(SUM(oi.quantity * oi.unit_price *
                    (1 - oi.discount_pct / 100.0)), 2)     AS total_revenue,
                ROUND(AVG(oi.discount_pct), 2)             AS avg_discount_pct
            FROM  order_items  oi
            JOIN  products     p  ON oi.product_id = p.id
            JOIN  orders       o  ON oi.order_id   = o.id
            JOIN  customers    c  ON o.customer_id = c.id
            JOIN  regions      r  ON c.region_id   = r.id
            WHERE 1=1
            GROUP BY p.product_name, p.category
            ORDER BY total_revenue DESC
        """,
    },

    "customers_by_region_status": {
        "query_type": "aggregation",
        "description": (
            "Count of customers grouped by region and status. "
            "Returns: region name, customer status, customer count. "
            "Use for: how many customers are in each region, customer distribution by region, "
            "active vs inactive customers per region, regional customer breakdown, "
            "how many active customers in Northeast or West or South or Midwest or Europe, "
            "customer count by region, which region has the most customers, "
            "customer status distribution across regions. "
            "Can be filtered by: region name, customer status (active, inactive). "
            "Do NOT use for: individual customer records (use customers_detail), "
            "order data, revenue, inventory, employee salary."
        ),
        "base_sql": """
            SELECT
                r.region_name      AS group_label,
                c.status           AS customer_status,
                COUNT(c.id)        AS customer_count
            FROM  customers c
            JOIN  regions   r ON c.region_id = r.id
            WHERE 1=1
            GROUP BY r.region_name, c.status
            ORDER BY r.region_name, customer_count DESC
        """,
    },

    "orders_by_region_payment": {
        "query_type": "detail",
        "description": (
            "Count of orders grouped by BOTH region AND payment method simultaneously. "
            "Returns: region name, payment method, order status, order count, "
            "total revenue, average order value. "
            "Use for: cancelled orders by region AND payment method together, "
            "breakdown of orders by both region and payment, "
            "cross analysis of region with payment method, "
            "how many credit card orders in each region, "
            "paypal orders by region, bank transfer orders per region, "
            "which regions use which payment methods most, "
            "orders split by region and payment type simultaneously. "
            "Can be filtered by: order status, payment method, region. "
            "Do NOT use for: grouping by only one dimension (use orders_aggregation), "
            "inventory, salary, or customer count questions."
        ),
        "base_sql": """
            SELECT
                r.region_name,
                o.payment_method,
                o.status           AS order_status,
                COUNT(o.id)        AS order_count,
                ROUND(SUM(o.total_amount), 2)  AS total_revenue,
                ROUND(AVG(o.total_amount), 2)  AS avg_order_value
            FROM  orders      o
            JOIN  customers   c ON o.customer_id   = c.id
            JOIN  employees   e ON o.employee_id   = e.id
            JOIN  regions     r ON c.region_id     = r.id
            JOIN  departments d ON e.department_id = d.id
            WHERE 1=1
            GROUP BY r.region_name, o.payment_method, o.status
            ORDER BY r.region_name, order_count DESC
        """,
    },

    "region_having_filter": {
        "query_type": "aggregation",
        "description": (
            "ALWAYS use this query when user says 'where largest order is greater than' or "
            "'where max order exceeds' or 'largest order above' any dollar amount. "
            "Aggregated order statistics per region with support for filtering on "
            "aggregated values using HAVING. "
            "Returns: region name, total orders, total revenue, average order value, "
            "largest order, smallest order. "
            "Use for: regions where the largest single order exceeds X dollars, "
            "regions where max order value is above a threshold, "
            "which regions have a biggest order above 2000 or 2200 or 3000 dollars, "
            "regions with more than N orders, regions where total revenue is above X, "
            "regions where the maximum order is greater than a specific amount, "
            "filter regions by their aggregated order statistics. "
            "Can filter on: largest_order, total_revenue, total_orders, avg_order_value. "
            "Do NOT use for: simple listing of all regions without a threshold filter, "
            "inventory questions, salary questions, customer counts, "
            "percentage calculations."
        ),
        "base_sql": """
            SELECT
                r.region_name,
                COUNT(o.id)                    AS total_orders,
                ROUND(SUM(o.total_amount), 2)  AS total_revenue,
                ROUND(AVG(o.total_amount), 2)  AS avg_order_value,
                ROUND(MAX(o.total_amount), 2)  AS largest_order,
                ROUND(MIN(o.total_amount), 2)  AS smallest_order
            FROM  orders    o
            JOIN  customers c ON o.customer_id = c.id
            JOIN  regions   r ON c.region_id   = r.id
            WHERE 1=1
            GROUP BY r.region_name
            HAVING MAX(o.total_amount) > 0
            ORDER BY largest_order DESC
        """,
    },

}
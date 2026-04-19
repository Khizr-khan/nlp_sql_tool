"""
llm.py
------
All LLM logic using Groq (llama-3.3-70b-versatile — free tier).

Two paths:
  SAFE PATH   — catalog query matched, LLM only adds WHERE filters
  CUSTOM PATH — no catalog match, LLM writes full SQL from schema
                user must confirm before execution
"""

import os
import json
import re
from groq import Groq
from queries import QUERY_CATALOG

# ---------------------------------------------------------------------------
# Model rotation — cycles through free Groq models when one hits rate limit
# ---------------------------------------------------------------------------

MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "llama-4-scout",
    "qwen/qwen3-32b",
]

def ask_groq(system_prompt: str, user_message: str) -> str:
    """Try each model in order until one succeeds."""
    last_error = None
    for model in MODELS:
        try:
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise ValueError("Missing GROQ_API_KEY")
            client   = Groq(api_key=api_key)
            response = client.chat.completions.create(
                model=model,
                temperature=0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_message},
                ],
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            if "rate_limit" in str(e).lower() or "429" in str(e):
                last_error = e
                continue
            raise
    raise Exception(
        f"All models hit rate limits. Try again in a few minutes. "
        f"Last error: {last_error}"
    )

# ---------------------------------------------------------------------------
# Pre-resolve obvious ambiguities in Python BEFORE sending to LLM
# This is the reliable fix — does not depend on LLM following instructions
# ---------------------------------------------------------------------------

# Each entry: (keyword_to_detect, table_alias, column, value_or_None)
OBVIOUS_RESOLUTIONS = [
    # Order status — most common source of false ambiguity
    ("cancelled orders",  "o", "status",   "cancelled"),
    ("completed orders",  "o", "status",   "completed"),
    ("pending orders",    "o", "status",   "pending"),
    ("order cancelled",   "o", "status",   "cancelled"),
    ("order completed",   "o", "status",   "completed"),
    ("order pending",     "o", "status",   "pending"),
    ("orders cancelled",  "o", "status",   "cancelled"),
    ("orders completed",  "o", "status",   "completed"),
    ("orders pending",    "o", "status",   "pending"),
    ("cancelled",         "o", "status",   "cancelled"),
    ("completed",         "o", "status",   "completed"),
    ("pending",           "o", "status",   "pending"),
    # Customer status
    ("active customers",  "c", "status",   "active"),
    ("inactive customers","c", "status",   "inactive"),
    ("active customer",   "c", "status",   "active"),
    ("inactive customer", "c", "status",   "inactive"),
    # Employee status
    ("active employees",  "e", "status",   "active"),
    ("inactive employees","e", "status",   "inactive"),
    ("active employee",   "e", "status",   "active"),
    ("inactive employee", "e", "status",   "inactive"),
    # Product status
    ("discontinued",      "p", "status",   "discontinued"),
    ("active products",   "p", "status",   "active"),
    ("active product",    "p", "status",   "active"),
    # Date columns
    ("customers who joined", "c", "created_at", None),
    ("customer since",       "c", "created_at", None),
    ("joined",               "c", "created_at", None),
    ("hired",                "e", "hired_at",   None),
    ("hire date",            "e", "hired_at",   None),
    ("orders placed",        "o", "order_date",  None),
    ("order date",           "o", "order_date",  None),
    # Inventory status — never ambiguous
    ("low on stock",    "i", "quantity_on_hand", None),
    ("low stock",       "i", "quantity_on_hand", None),
    ("out of stock",    "i", "quantity_on_hand", None),
    ("running low",     "i", "quantity_on_hand", None),
    ("need restock",    "i", "reorder_point",    None),
    ("reorder",         "i", "reorder_point",    None),
    ("below reorder",   "i", "reorder_point",    None),
    # Region — longer keywords MUST come before shorter ones
    # "midwest" must be before "west" to avoid "west" matching inside "midwest"
    ("northeast",  "r", "region_name", "Northeast"),
    ("midwest",    "r", "region_name", "Midwest"),
    ("west",       "r", "region_name", "West"),
    ("south",      "r", "region_name", "South"),
    ("europe",     "r", "region_name", "Europe"),
    # Payment methods — always use underscore format
    ("credit card",    "o", "payment_method", "credit_card"),
    ("bank transfer",  "o", "payment_method", "bank_transfer"),
    ("credit_card",    "o", "payment_method", "credit_card"),
    ("bank_transfer",  "o", "payment_method", "bank_transfer"),
    ("paypal",         "o", "payment_method", "paypal"),
    ("cheque",         "o", "payment_method", "cheque"),
    ("check",          "o", "payment_method", "cheque"),
    # Date columns — always use real column names not aliases
    ("customer since",   "c", "created_at", None),
    ("customers since",  "c", "created_at", None),
    ("after 2024",       "c", "created_at", None),
    ("joined after",     "c", "created_at", None),
    ("joined before",    "c", "created_at", None),
    ("joined in",        "c", "created_at", None),
]

def pre_resolve_prompt(user_prompt: str) -> str:
    """
    Appends explicit resolved column hints to the prompt so the LLM
    never needs to ask about obvious ambiguities.
    Works by keyword matching in Python — does not rely on LLM judgment.
    """
    prompt_lower = user_prompt.lower()
    hints        = []
    seen_cols    = set()  # avoid duplicate hints

    for keyword, alias, column, value in OBVIOUS_RESOLUTIONS:
        col_key = f"{alias}.{column}"
        # Use word boundary matching to prevent "west" matching inside "midwest"
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, prompt_lower) and col_key not in seen_cols:
            seen_cols.add(col_key)
            if value:
                hints.append(
                    f"'{keyword}' → use {alias}.{column} = '{value}'"
                )
            else:
                hints.append(
                    f"'{keyword}' → use {alias}.{column}"
                )

    if hints:
        resolution_note = (
            "\n\n[SYSTEM PRE-RESOLVED — do NOT ask about these, use them directly:\n"
            + "\n".join(f"  • {h}" for h in hints)
            + "\n]"
        )
        return user_prompt + resolution_note

    return user_prompt


def is_false_ambiguity(question: str, user_prompt: str) -> bool:
    """
    Returns True if the follow-up question is unnecessary given the prompt.
    Catches cases where LLM asks about status ambiguity when context is clear.
    """
    prompt_lower   = user_prompt.lower()
    question_lower = question.lower()

    # If LLM is asking about order vs customer status
    # but the prompt clearly mentions order-related words → false ambiguity
    if "order status" in question_lower or "customer status" in question_lower:
        order_clues = ["cancelled", "completed", "pending", "order",
                       "orders", "payment", "purchase"]
        if any(clue in prompt_lower for clue in order_clues):
            return True

    # If LLM is asking about hired vs created vs order date
    # but the prompt clearly mentions one of them
    if "hired" in question_lower and "hired" in prompt_lower:
        return True
    if "joined" in question_lower and "joined" in prompt_lower:
        return True
    # If LLM is asking about stock/inventory definitions — always false ambiguity
    inventory_clues = ["stock", "inventory", "reorder", "quantity", "restock"]
    if any(clue in question_lower for clue in inventory_clues):
        if any(clue in prompt_lower for clue in inventory_clues):
            return True

        return False
# ---------------------------------------------------------------------------
# Full database schema — used for custom SQL generation
# ---------------------------------------------------------------------------

DB_SCHEMA = """
TABLE: regions
  id          INTEGER  PRIMARY KEY
  region_name TEXT     (values: Northeast, West, South, Midwest, Europe)
  country     TEXT

TABLE: departments
  id              INTEGER  PRIMARY KEY
  department_name TEXT     (values: Sales, Engineering, HR, Finance, Operations, Marketing)
  budget          NUMERIC

TABLE: customers
  id            INTEGER  PRIMARY KEY
  customer_name TEXT
  email         TEXT
  region_id     INTEGER  FK → regions.id
  status        TEXT     (values: active, inactive)
  created_at    DATE     (when the customer joined)

TABLE: employees
  id            INTEGER  PRIMARY KEY
  full_name     TEXT
  department_id INTEGER  FK → departments.id
  region_id     INTEGER  FK → regions.id
  salary        NUMERIC
  status        TEXT     (values: active, inactive)
  hired_at      DATE

TABLE: products
  id           INTEGER  PRIMARY KEY
  product_name TEXT
  category     TEXT     (values: Electronics, Furniture, Office)
  unit_price   NUMERIC
  status       TEXT     (values: active, discontinued)

TABLE: orders
  id             INTEGER  PRIMARY KEY
  customer_id    INTEGER  FK → customers.id
  employee_id    INTEGER  FK → employees.id
  order_date     DATE
  status         TEXT     (values: pending, completed, cancelled)
  payment_method TEXT     (values: credit_card, bank_transfer, paypal, cheque)
  total_amount   NUMERIC

TABLE: order_items
  id           INTEGER  PRIMARY KEY
  order_id     INTEGER  FK → orders.id
  product_id   INTEGER  FK → products.id
  quantity     INTEGER
  unit_price   NUMERIC
  discount_pct NUMERIC

TABLE: inventory
  id               INTEGER  PRIMARY KEY
  product_id       INTEGER  FK → products.id  UNIQUE
  quantity_on_hand INTEGER
  reorder_point    INTEGER
  last_restocked   DATE

KEY RELATIONSHIPS:
  orders      → customers   via orders.customer_id      = customers.id
  orders      → employees   via orders.employee_id      = employees.id
  customers   → regions     via customers.region_id     = regions.id
  employees   → departments via employees.department_id = departments.id
  employees   → regions     via employees.region_id     = regions.id
  order_items → orders      via order_items.order_id    = orders.id
  order_items → products    via order_items.product_id  = products.id
  inventory   → products    via inventory.product_id    = products.id
"""

# ---------------------------------------------------------------------------
# Step 1 — Pick the best query from the catalog
# ---------------------------------------------------------------------------

PICK_QUERY_SYSTEM = """
You are a query router for a business intelligence tool.
You will be given a catalog of available SQL queries and a user's question.

STRICT MATCHING RULES:
- Only match if the query CAN FULLY ANSWER the question as-is
- If the question asks for a COUNT, the matched query must return a count column
- If the question asks for a PERCENTAGE, return null
- If the question asks to group by TWO dimensions simultaneously (e.g. by region AND payment method),
  return null — catalog queries only support one grouping dimension at a time
- If the question needs a subquery, calculation, or aggregation not in the catalog, return null
- When in doubt → return null. The custom path handles everything else.

Respond ONLY with valid JSON — no explanation, no markdown:
{
  "query_id": "<id from catalog or null>",
  "confidence": "high" | "medium" | "low",
  "reason": "<one sentence>"
}

IMPORTANT: Return null for query_id if confidence is medium OR low.
Only return a query_id when you are 100% certain the catalog query fully answers the question.
"""

def pick_query(user_prompt: str) -> dict:
    catalog_summary = "\n".join(
        f'- id: "{qid}" | {meta["description"]}'
        for qid, meta in QUERY_CATALOG.items()
    )
    message = f"Available queries:\n{catalog_summary}\n\nUser question: {user_prompt}"
    raw     = ask_groq(PICK_QUERY_SYSTEM, message)
    raw     = re.sub(r"```json|```", "", raw).strip()
    return json.loads(raw)

# ---------------------------------------------------------------------------
# Step 2a — Detail query filter system prompt
# ---------------------------------------------------------------------------

def detail_filter_system(base_sql: str) -> str:
    from datetime import date
    today = date.today().isoformat()
    return f"""
You are a SQL filter generator for a business intelligence tool.

BASE SQL:
{base_sql}

Today's date is {today}.

RULES:
- Every column in WHERE clause MUST be prefixed with its table alias
  exactly as shown in the base SQL (e.g. o.status, c.customer_name).
- NEVER use a bare column name without a table alias.
- Only use columns that already appear in the base SQL.
- Do NOT change SELECT, FROM, JOIN, GROUP BY, or ORDER BY.
- For dates use ISO format YYYY-MM-DD.
- Preserve proper casing: 'West' not 'west', 'Engineering' not 'engineering'.
- Use lowercase for status values: 'active', 'completed', 'pending'.
- NEVER use SELECT aliases in WHERE clause. Always use real column names:
  Use c.created_at not c.customer_since
  Use o.order_date not o.order_date_formatted
  Use e.hired_at not e.hire_date
  Aliases only exist in SELECT output, not in WHERE filters.
- Payment method values must use underscores: 'credit_card' not 'credit card',
  'bank_transfer' not 'bank transfer'.

AMBIGUITY RULE:
- If the prompt contains [SYSTEM PRE-RESOLVED] hints, use them directly.
  Do NOT ask any follow-up about those columns.
- Only ask a follow-up if a column is genuinely ambiguous AND has no
  pre-resolved hint AND has no context clue in the prompt at all.
- When in doubt — make a reasonable inference and run the query.

RESPOND ONLY with valid JSON — no explanation, no markdown fences.

If clear or pre-resolved:
{{
  "action": "run_query",
  "filters": "AND o.status = 'completed' AND o.order_date >= '2025-01-01'",
  "explanation": "Filtering for completed orders after Jan 1 2025"
}}

If genuinely ambiguous with no context at all:
{{
  "action": "follow_up",
  "question": "Could you clarify — do you mean order status or customer status?",
  "ambiguous_column": "status"
}}

If no filters needed:
{{
  "action": "run_query",
  "filters": "",
  "explanation": "No filters applied — returning all records"
}}
"""

# ---------------------------------------------------------------------------
# Step 2b — Aggregation query filter system prompt
# ---------------------------------------------------------------------------

def aggregation_filter_system(base_sql: str) -> str:
    from datetime import date
    today = date.today().isoformat()
    return f"""
You are a SQL filter and aggregation modifier for a business intelligence tool.

BASE SQL:
{base_sql}

Today's date is {today}.

CRITICAL GROUP BY RULE:
- When you change GROUP BY, return the new column in "new_select_col"
  so the app updates SELECT to match. This prevents PostgreSQL errors.
- If you do NOT change GROUP BY, return new_select_col as "".

RULES:
- Every WHERE column MUST have a table alias prefix.
- Only use columns that appear in the base SQL.
- Do NOT change SELECT columns beyond the grouping column or FROM or JOIN.
- Preserve casing: 'West', 'Engineering'. Lowercase for status values.
- If the prompt contains [SYSTEM PRE-RESOLVED] hints, use them directly.
  Do NOT ask any follow-up about those columns.

GROUPING REFERENCE:
- "by region"         → GROUP BY r.region_name     | new_select_col: r.region_name
- "by department"     → GROUP BY d.department_name | new_select_col: d.department_name
- "by customer"       → GROUP BY c.customer_name   | new_select_col: c.customer_name
- "by payment method" → GROUP BY o.payment_method  | new_select_col: o.payment_method
- "by order status"   → GROUP BY o.status          | new_select_col: o.status
- "by product"        → GROUP BY p.product_name    | new_select_col: p.product_name
- "by category"       → GROUP BY p.category        | new_select_col: p.category
- "by month"          → GROUP BY DATE_TRUNC('month', o.order_date) | new_select_col: DATE_TRUNC('month', o.order_date)
- "by employee"       → GROUP BY e.full_name       | new_select_col: e.full_name

HAVING FILTER RULE — CRITICAL, READ CAREFULLY:
Use HAVING (not WHERE) when the filter is on an AGGREGATED value.
HAVING goes in the "having" field. WHERE filters go in the "filters" field.
NEVER mix them up.

These ALWAYS go in "having" field:
- "headcount greater than X"     → "having": "HAVING COUNT(e.id) > X"
- "more than N employees"        → "having": "HAVING COUNT(e.id) > N"
- "more than N orders"           → "having": "HAVING COUNT(o.id) > N"
- "largest order above X"        → "having": "HAVING MAX(o.total_amount) > X"
- "max order exceeds X"          → "having": "HAVING MAX(o.total_amount) > X"
- "total revenue above X"        → "having": "HAVING SUM(o.total_amount) > X"
- "average salary above X"       → "having": "HAVING AVG(e.salary) > X"
- "total payroll above X"        → "having": "HAVING SUM(e.salary) > X"

These ALWAYS go in "filters" field (WHERE clause):
- status filters: AND o.status = 'cancelled'
- region filters: AND r.region_name = 'West'
- date filters:   AND o.order_date >= '2024-01-01'
- amount filters on individual rows: AND o.total_amount > 500

RESPOND ONLY with valid JSON — no explanation, no markdown fences.

If clear:
{{
  "action": "run_query",
  "filters": "AND o.status = 'completed'",
  "having": "",
  "group_by": "GROUP BY o.payment_method",
  "new_select_col": "o.payment_method",
  "order_by": "ORDER BY total_revenue DESC",
  "limit": "LIMIT 5",
  "explanation": "Revenue by payment method for completed orders, top 5"
}}

If HAVING filter needed:
{{
  "action": "run_query",
  "filters": "",
  "having": "HAVING MAX(o.total_amount) > 2200",
  "group_by": "",
  "new_select_col": "",
  "order_by": "ORDER BY largest_order DESC",
  "limit": "",
  "explanation": "Regions where max order exceeds 2200"
}}

If both WHERE and HAVING needed:
{{
  "action": "run_query",
  "filters": "AND o.status = 'cancelled'",
  "having": "HAVING MAX(o.total_amount) > 2200",
  "group_by": "",
  "new_select_col": "",
  "order_by": "",
  "limit": "",
  "explanation": "Cancelled orders in regions with max order above 2200"
}}

If no GROUP BY change:
{{
  "action": "run_query",
  "filters": "AND r.region_name = 'West'",
  "having": "",
  "group_by": "",
  "new_select_col": "",
  "order_by": "",
  "limit": "",
  "explanation": "Revenue filtered to West region"
}}

If ambiguous:
{{
  "action": "follow_up",
  "question": "When you say 'by status', did you mean:\\n• Order status (pending, completed, cancelled)\\n• Customer status (active, inactive)?",
  "ambiguous_column": "status"
}}
"""

# ---------------------------------------------------------------------------
# Step 2c — Custom SQL generation from schema (fallback path)
# ---------------------------------------------------------------------------

CUSTOM_SQL_SYSTEM = f"""
You are an expert PostgreSQL query writer for a business intelligence tool.

You will be given the full database schema and a user's question.
Write a SELECT query that answers the question.

DATABASE SCHEMA:
{DB_SCHEMA}

STRICT RULES — never break these:
- Write ONLY SELECT queries — never INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE
- Every column MUST be prefixed with a table alias (e.g. o.status, c.customer_name)
- Always define table aliases in FROM/JOIN clauses
- Only use tables and columns listed in the schema above
- For ambiguous column names (status, created_at, id) always use the table alias
- Use ISO date format YYYY-MM-DD for date filters
- Preserve proper casing for values: 'West', 'Northeast', 'Engineering'
- Use lowercase for status values: 'active', 'completed', 'pending'
- Always include meaningful column aliases (AS revenue, AS total_orders etc.)
- For aggregations always include a GROUP BY clause
- Add ORDER BY for meaningful sorting
- Add LIMIT when user asks for top N

RESPOND ONLY with a valid JSON object — no explanation, no markdown fences:
{{
  "sql": "<your complete SELECT query here>",
  "explanation": "<one sentence explaining what this query does>",
  "confidence": "high" | "medium" | "low",
  "warning": "<any caveats the user should know, or empty string>"
}}
"""

def generate_custom_sql(user_prompt: str, context: str = "") -> dict:
    full_prompt = user_prompt
    if context:
        full_prompt = f"Context from previous query: {context}\n\nUser question: {user_prompt}"
    raw = ask_groq(CUSTOM_SQL_SYSTEM, full_prompt)
    raw = re.sub(r"```json|```", "", raw).strip()
    return json.loads(raw)

# ---------------------------------------------------------------------------
# Step 2 — Build filters for catalog path
# ---------------------------------------------------------------------------

def build_filters(user_prompt: str, query_id: str, context: str = "") -> dict:
    query_meta  = QUERY_CATALOG[query_id]
    base_sql    = query_meta["base_sql"]
    query_type  = query_meta.get("query_type", "detail")

    # Pre-resolve obvious ambiguities in Python before sending to LLM
    resolved_prompt = pre_resolve_prompt(user_prompt)

    full_prompt = resolved_prompt
    if context:
        full_prompt = f"Previous context: {context}\n\nUser follow-up: {resolved_prompt}"

    if query_type == "aggregation":
        system = aggregation_filter_system(base_sql)
    else:
        system = detail_filter_system(base_sql)

    raw = ask_groq(system, full_prompt)
    raw = re.sub(r"```json|```", "", raw).strip()
    return json.loads(raw)

# ---------------------------------------------------------------------------
# Step 3 — Assemble the final SQL safely
# ---------------------------------------------------------------------------

def assemble_sql(query_id: str, filter_result: dict) -> str:
    query_meta     = QUERY_CATALOG[query_id]
    base           = query_meta["base_sql"].strip()
    query_type     = query_meta.get("query_type", "detail")
    filters        = filter_result.get("filters", "").strip()
    having         = filter_result.get("having", "").strip()
    group_by       = filter_result.get("group_by", "").strip()
    new_select_col = filter_result.get("new_select_col", "").strip()
    order_by       = filter_result.get("order_by", "").strip()
    limit          = filter_result.get("limit", "").strip()

    # Safety — reject dangerous keywords
    dangerous = ["drop table", "delete from", "update set", "insert into",
                 "alter table", "truncate table", "create table", "--", ";"]
    combined  = f"{filters} {group_by} {order_by} {limit}".lower()
    for word in dangerous:
        if word in combined:
            raise ValueError(f"Rejected: SQL contains forbidden keyword '{word}'")

    # Safety — reject bare column names in WHERE
    bare_col_pattern = re.compile(
        r'\bAND\s+(?![\w]+\.)(\w+)\s*[=<>!]', re.IGNORECASE
    )
    if bare_col_pattern.search(filters):
        raise ValueError("Rejected: filter contains a column without a table alias.")

    sql = base

    if filters:
        sql = sql.replace("WHERE 1=1", f"WHERE 1=1\n  {filters}")

    # Apply HAVING filter — replaces base HAVING clause
    if having:
        sql = re.sub(r'HAVING\s+[^\n]+', having.strip(), sql, flags=re.IGNORECASE)

    if query_type == "aggregation":
        if group_by and new_select_col:
            sql = re.sub(r'GROUP BY\s+[^\n]+', group_by, sql, flags=re.IGNORECASE)
            sql = re.sub(
                r'[\w.()\'"_]+\s+AS\s+group_label',
                f'{new_select_col} AS group_label',
                sql, flags=re.IGNORECASE
            )
        if order_by:
            sql = re.sub(r'ORDER BY\s+[^\n]+', order_by, sql, flags=re.IGNORECASE)
        if limit:
            sql = sql.rstrip() + f"\n            {limit}"

    return sql

# ---------------------------------------------------------------------------
# Safety validation for custom SQL
# ---------------------------------------------------------------------------

def validate_custom_sql(sql: str) -> tuple[bool, str]:
    sql_stripped = sql.strip().lower()
    if not sql_stripped.startswith("select"):
        return False, "Query must start with SELECT."
    dangerous = ["drop ", "delete ", "update ", "insert ",
                 "alter ", "truncate ", "create ", "grant ",
                 "revoke ", "execute ", "exec "]
    for word in dangerous:
        if word in sql_stripped:
            return False, f"Query contains forbidden keyword: '{word.strip()}'"
    if ";" in sql:
        return False, "Query must not contain semicolons."
    return True, ""

# ---------------------------------------------------------------------------
# Features: Summary, Follow-ups, Chart recommendation
# ---------------------------------------------------------------------------

def summarise_results(user_prompt: str, df_json: str) -> str:
    system = """
You are a data analyst assistant. Write a 2-3 sentence plain English summary
of the key insights from the query results. Be specific — mention actual values,
top items, and notable patterns. Keep it concise and business-friendly.
Do not say "the data shows" — just state the insights directly.
"""
    message = f"User asked: {user_prompt}\n\nResults (first 20 rows):\n{df_json}"
    try:
        return ask_groq(system, message)
    except Exception:
        return ""

def suggest_followups(user_prompt: str, query_id: str, df_columns: list) -> list:
    system = """
You are a business intelligence assistant. Based on the user's question,
the query that was run, and the columns in the result, suggest 3 natural
follow-up questions the user might want to ask next.
Make them specific and actionable — not generic.
Return ONLY a JSON array of 3 strings — no explanation, no markdown fences:
["question 1", "question 2", "question 3"]
"""
    message = (
        f"User asked: {user_prompt}\n"
        f"Query run: {query_id}\n"
        f"Result columns: {', '.join(df_columns)}"
    )
    try:
        raw = ask_groq(system, message)
        raw = re.sub(r"```json|```", "", raw).strip()
        return json.loads(raw)
    except Exception:
        return []

def recommend_chart(df_columns: list, df_sample: str) -> dict:
    system = """
You are a data visualisation assistant.
Given column names and sample data, decide the best chart type.

Rules:
- bar    : one text/category column + one or more numeric columns
- line   : one date column + one numeric column
- pie    : one text column + one numeric column with <=8 categories
- scatter: two numeric columns
- none   : data does not suit any chart

Respond ONLY with valid JSON — no explanation, no markdown fences:
{
  "chart_type": "bar" | "line" | "pie" | "scatter" | "none",
  "x_col": "<column name>",
  "y_cols": ["<column name>"],
  "reason": "<one sentence>"
}
"""
    message = f"Columns: {', '.join(df_columns)}\n\nSample data:\n{df_sample}"
    try:
        raw = ask_groq(system, message)
        raw = re.sub(r"```json|```", "", raw).strip()
        return json.loads(raw)
    except Exception:
        return {"chart_type": "none"}

# ---------------------------------------------------------------------------
# Main entry point — catalog path
# ---------------------------------------------------------------------------

def process_prompt(user_prompt: str, context: str = "") -> dict:
    try:
        # Hard block — percentage/rate questions always go to custom path
        percentage_keywords = [
            "percentage", "percent", "% of", "pct", "cancellation rate",
            "ratio", "proportion", "out of total", "per total",
            "rate of", "what rate", "what percentage", "what percent",
        ]
        if any(kw in user_prompt.lower() for kw in percentage_keywords):
            return {
                "status":  "no_match",
                "message": "Percentage calculations require a custom query.",
            }

        # Pre-resolve at the top level too for pick_query
        resolved_prompt = pre_resolve_prompt(user_prompt)
        pick_result     = pick_query(resolved_prompt)

        if not pick_result.get("query_id") or pick_result.get("confidence") in ("low", "medium"):
            return {
                "status":  "no_match",
                "message": pick_result.get("reason", "No matching query found."),
            }

        query_id      = pick_result["query_id"]
        filter_result = build_filters(user_prompt, query_id, context)

        if filter_result["action"] == "follow_up":
    # Check if this is a false ambiguity we can resolve automatically
            if is_false_ambiguity(filter_result["question"], user_prompt):
                # Re-run with forced resolution appended
                forced = user_prompt + "\n[FORCE: cancelled/completed/pending always means o.status. Do not ask about status ambiguity.]"
                filter_result = build_filters(forced, query_id, context)
                if filter_result["action"] == "follow_up":
                    # Still asking — just run without the filter
                    filter_result = {"action": "run_query", "filters": "", "explanation": "Returning all records"}
                final_sql   = assemble_sql(query_id, filter_result)
                explanation = filter_result.get("explanation", "")
                return {
                    "status":      "ready",
                    "query_id":    query_id,
                    "sql":         final_sql,
                    "explanation": explanation,
                }
            return {
                "status":   "follow_up",
                "query_id": query_id,
                "question": filter_result["question"],
            }

        final_sql   = assemble_sql(query_id, filter_result)
        explanation = filter_result.get("explanation", "")

        return {
            "status":      "ready",
            "query_id":    query_id,
            "sql":         final_sql,
            "explanation": explanation,
        }

    except json.JSONDecodeError as e:
        return {"status": "error", "message": f"LLM returned unexpected format: {e}"}
    except ValueError as e:
        return {"status": "error", "message": str(e)}
    except Exception as e:
        return {"status": "error", "message": f"Unexpected error: {e}"}

# ---------------------------------------------------------------------------
# Main entry point — custom path
# ---------------------------------------------------------------------------

def process_custom_prompt(user_prompt: str, context: str = "") -> dict:
    try:
        result = generate_custom_sql(user_prompt, context)
        sql    = result.get("sql", "").strip()
        if not sql:
            return {"status": "error", "message": "LLM did not generate any SQL."}
        is_safe, error = validate_custom_sql(sql)
        if not is_safe:
            return {"status": "error", "message": f"Unsafe SQL rejected: {error}"}
        return {
            "status":      "ready",
            "query_id":    "custom",
            "sql":         sql,
            "explanation": result.get("explanation", ""),
            "confidence":  result.get("confidence", "medium"),
            "warning":     result.get("warning", ""),
            "is_custom":   True,
        }
    except json.JSONDecodeError as e:
        return {"status": "error", "message": f"LLM returned unexpected format: {e}"}
    except Exception as e:
        return {"status": "error", "message": f"Unexpected error: {e}"}
# NL Query Tool

A proof of concept that lets non-technical users query a live database using plain English. No SQL knowledge required.

Built with **Groq** (LLM) + **Supabase** (PostgreSQL) + **Streamlit** (UI).

---

## What It Does

Instead of raising a ticket and waiting for a developer, a business user types a question like:

> *"Show me all cancelled orders from the Northeast region paid by credit card"*

The tool picks the right pre-written SQL query, applies the filters automatically, and returns live results in seconds — with charts, export, and a plain English summary.

---

## Architecture

```
User question
     ↓
LLM reads catalog descriptions → picks best query (high confidence only)
     ↓
LLM adds WHERE / HAVING filters to pre-written SQL
     ↓
SQL runs on Supabase (read-only)
     ↓
Results shown with table, chart builder, summary, and SQL tab
```

**Two paths:**

| Path | When | Trust level |
|---|---|---|
| Catalog path | Question matches a pre-written query | ✅ Fully trusted — SQL never changes |
| Custom path | No catalog match | ⚠️ AI-generated — shown with warning banner |

---

## Stack

| Layer | Technology | Cost |
|---|---|---|
| Frontend | Streamlit | Free (Community Cloud) |
| LLM | Groq API (Llama 3.3 70B) | Free tier |
| Database | Supabase (PostgreSQL) | Free tier |
| Language | Python 3.10+ | — |

---

## Project Structure

```
nl-query-tool/
├── app.py           # Streamlit UI — chat interface, result blocks, chart builder
├── llm.py           # All LLM logic — query routing, filter building, custom SQL
├── queries.py       # SQL query catalog — add your queries here
├── setup_db.py      # Run once to seed Supabase with dummy data
├── requirements.txt # Python dependencies
└── README.md        # This file
```

---

## Setup

### 1. Supabase (database)

1. Go to [supabase.com](https://supabase.com) and create a free account
2. Create a new project
3. Go to **Settings → API** and copy:
   - `Project URL` → `SUPABASE_URL`
   - `anon public` key → `SUPABASE_KEY`
4. In the **SQL Editor**, run this to enable raw query execution:

```sql
CREATE OR REPLACE FUNCTION run_query(sql_text TEXT)
RETURNS JSON AS $$
DECLARE result JSON;
BEGIN
  EXECUTE 'SELECT json_agg(t) FROM (' || sql_text || ') t' INTO result;
  RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
```

### 2. Groq (LLM)

1. Go to [console.groq.com](https://console.groq.com) and sign up (free, no card needed)
2. Go to **API Keys** and create a new key → `GROQ_API_KEY`

### 3. Local setup

```bash
# Install dependencies
pip install -r requirements.txt

# Create .env file
echo "SUPABASE_URL=https://xxxx.supabase.co" > .env
echo "SUPABASE_KEY=your-anon-key" >> .env
echo "GROQ_API_KEY=your-groq-key" >> .env

# Seed the database (run once)
python setup_db.py

# Start the app
streamlit run app.py
```

### 4. Deploy to Streamlit Cloud

1. Push all files to a GitHub repo
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your GitHub repo, set `app.py` as the main file
4. Go to **Settings → Secrets** and add:

```toml
SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "your-anon-key"
GROQ_API_KEY = "your-groq-key"
```

5. Click Deploy

---

## Adding Queries to the Catalog

Open `queries.py` and add a new entry to `QUERY_CATALOG`. The description is critical — the LLM uses it to decide which query to run.

```python
"my_query_id": {
    "query_type": "detail",  # or "aggregation"
    "description": (
        "One sentence summary of what this query returns. "
        "Use for: list of natural language questions this handles. "
        "Can be filtered by: list of filterable columns. "
        "Do NOT use for: what this query cannot do."
    ),
    "base_sql": """
        SELECT ...
        FROM   table_a a
        JOIN   table_b b ON a.id = b.a_id
        WHERE  1=1
        ORDER  BY a.created_at DESC
    """,
},
```

**Query types:**

| Type | LLM can modify | Use for |
|---|---|---|
| `detail` | WHERE filters only | Row-by-row results |
| `aggregation` | WHERE + GROUP BY + HAVING | Grouped summaries, counts, totals |

**Description writing tips:**
- Write in user language not technical language
- List every realistic question the query should answer
- Explicitly state what it CANNOT do — prevents wrong matches
- List every column it returns
- List every filter available

---

## Features

- **Chat interface** — conversational question and answer flow
- **Pre-built query catalog** — trusted SQL written by developers, AI only adds filters
- **Custom AI path** — for novel questions, AI generates SQL with warning banner
- **Interactive chart builder** — pick X axis, Y axis, chart type manually
- **Column selector** — show/hide columns without re-running the query
- **Export** — Download CSV, Download TSV, Copy to clipboard
- **AI summary** — plain English summary of results
- **Follow-up suggestions** — clickable suggested next questions
- **Query history** — re-run any previous question from the sidebar
- **SQL always visible** — even when 0 rows returned, SQL tab shows what ran

---

## Safety

- **Read-only** — the AI cannot INSERT, UPDATE, DELETE, or DROP anything
- **SQL validation** — dangerous keywords rejected before execution
- **Alias enforcement** — bare column names in WHERE rejected
- **SELECT only** — custom AI queries validated to start with SELECT
- **No semicolons** — prevents statement chaining

---

## LLM Model Rotation

Automatically cycles through Groq models when one hits rate limits:

```
1. llama-3.3-70b-versatile  (best quality)
2. llama-3.1-8b-instant     (14,400 req/day — best fallback)
3. llama-4-scout
4. qwen/qwen3-32b
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_KEY` | Your Supabase anon public key |
| `GROQ_API_KEY` | Your Groq API key |

---

## Known Limitations

- Percentage and ratio calculations go to the custom AI path
- Questions needing two simultaneous GROUP BY dimensions use `orders_by_region_payment`
- Response time is 2-4 seconds per question (two LLM calls + one DB call)
- Free tier Groq rate limits: 1,000 requests/day for 70B model, 14,400 for 8B

---

## Next Steps for Production

1. Connect to real database — swap Supabase connection (one afternoon)
2. Add real SQL queries to the catalog (minutes per query)
3. Add user authentication
4. Cache frequent queries for instant responses
5. Add query logging to track what users ask most

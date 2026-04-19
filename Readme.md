# NL Query Tool — Setup Guide

Natural language query tool powered by Groq (Llama 3.3) + Supabase + Streamlit.

---

## Step 1 — Supabase (database)

1. Go to https://supabase.com and create a free account
2. Create a new project (any name, any region)
3. Go to **Settings → API** and copy:
   - `Project URL`  → this is your `SUPABASE_URL`
   - `anon public` key → this is your `SUPABASE_KEY`
4. Go to **SQL Editor** in the Supabase dashboard
5. Run `setup_db.py` locally first — it will print the CREATE TABLE SQL
6. Paste that SQL into the Supabase SQL Editor and click Run

---

## Step 2 — Groq (LLM)

1. Go to https://console.groq.com and sign up (free, no card needed)
2. Go to **API Keys** and create a new key
3. Copy the key → this is your `GROQ_API_KEY`

---

## Step 3 — Create the Supabase RPC function

In the Supabase SQL Editor, also run this SQL (needed for raw query execution):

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

---

## Step 4 — Local setup

```bash
# Clone your repo
git clone https://github.com/yourusername/nl-query-tool
cd nl-query-tool

# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env and fill in your SUPABASE_URL, SUPABASE_KEY, GROQ_API_KEY

# Seed the database (run once)
python setup_db.py

# Run the app locally
streamlit run app.py
```

---

## Step 5 — Deploy to Streamlit Cloud

1. Push all files to your GitHub repo
2. Go to https://share.streamlit.io
3. Connect your GitHub account
4. Select your repo and set `app.py` as the main file
5. Go to **Settings → Secrets** and add:

```toml
SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "your-anon-key"
GROQ_API_KEY = "your-groq-key"
```

6. Click Deploy — your manager gets a public URL

---

## Project structure

```
nl-query-tool/
├── app.py           # Streamlit web interface
├── llm.py           # Groq LLM logic (query picking, filter building)
├── queries.py       # SQL query catalog — add your queries here
├── setup_db.py      # Run once to seed Supabase with dummy data
├── requirements.txt # Python dependencies
├── .env.example     # Template for environment variables
└── README.md        # This file
```

---

## Adding your own queries

Open `queries.py` and add a new entry to `QUERY_CATALOG`:

```python
"my_new_query": {
    "description": "Plain English description — what does this query answer?",
    "base_sql": """
        SELECT ...
        FROM   table_a a
        JOIN   table_b b ON a.id = b.a_id
        WHERE  1=1
        ORDER BY a.created_at DESC
    """,
},
```

The LLM will automatically pick it up on the next request.
No retraining, no extra configuration needed.
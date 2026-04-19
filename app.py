"""
app.py
------
Full featured Streamlit web app with:
  - Safe path  : catalog query matched -> trusted pre-written SQL
  - Custom path: no match -> user confirms -> LLM generates SQL from schema
  - Interactive chart builder
  - Download as CSV + TSV
  - Copy table to clipboard
  - SQL shown even when 0 rows returned
  - All columns selected by default
"""

import os
import streamlit.components.v1 as components
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client
from llm import (
    process_prompt,
    process_custom_prompt,
    summarise_results,
    suggest_followups,
)
from queries import QUERY_CATALOG

load_dotenv()

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Data Query Assistant",
    page_icon="🔍",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Supabase connection
# ---------------------------------------------------------------------------

@st.cache_resource
def get_supabase():
    url = os.getenv("SUPABASE_URL") or st.secrets.get("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") or st.secrets.get("SUPABASE_KEY")
    if not url or not key:
        st.error("Missing SUPABASE_URL or SUPABASE_KEY.")
        st.stop()
    return create_client(url, key)

def setup_groq_key():
    key = os.getenv("GROQ_API_KEY") or st.secrets.get("GROQ_API_KEY")
    if not key:
        st.error("Missing GROQ_API_KEY.")
        st.stop()
    os.environ["GROQ_API_KEY"] = key

# ---------------------------------------------------------------------------
# Database query executor
# ---------------------------------------------------------------------------

def run_sql(sql: str) -> pd.DataFrame:
    supabase = get_supabase()
    result   = supabase.rpc("run_query", {"sql_text": sql}).execute()
    if not result.data:
        return pd.DataFrame()
    return pd.DataFrame(result.data)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------

def init_state():
    defaults = {
        "messages":           [],
        "pending_query_id":   None,
        "pending_context":    "",
        "last_query_id":      None,
        "last_filters":       "",
        "query_history":      [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

# ---------------------------------------------------------------------------
# Interactive chart builder
# ---------------------------------------------------------------------------

def get_numeric_cols(df: pd.DataFrame) -> list:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]

def get_categorical_cols(df: pd.DataFrame) -> list:
    return [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]

def render_chart_builder(df: pd.DataFrame, result_index: int):
    if df.empty:
        st.caption("No data to chart.")
        return

    all_cols     = list(df.columns)
    numeric_cols = get_numeric_cols(df)
    cat_cols     = get_categorical_cols(df)
    uid          = f"{result_index}_{abs(hash(tuple(all_cols))) % 100000}"

    st.markdown("**Build your chart**")
    st.caption("Select your axes and chart type below.")

    chart_type = st.selectbox(
        "Chart type",
        options=["Bar chart", "Line chart", "Pie chart", "Area chart", "Scatter chart"],
        key=f"chart_type_{uid}",
    )

    x_options = numeric_cols if chart_type == "Scatter chart" else (cat_cols if cat_cols else all_cols)
    if not x_options:
        st.caption("No suitable columns for X axis.")
        return

    x_col = st.selectbox("X axis (labels / categories)", options=x_options, index=0, key=f"x_col_{uid}")

    if not numeric_cols:
        st.caption("No numeric columns available for Y axis.")
        return

    if chart_type in ["Bar chart", "Line chart", "Area chart"]:
        y_options  = [c for c in numeric_cols if c != x_col]
        default_y  = [y_options[0]] if y_options else []
        y_cols = st.multiselect(
            "Y axis (values) — select one or more",
            options=y_options,
            default=default_y,
            key=f"y_cols_{uid}",
        )
    else:
        y_options = [c for c in numeric_cols if c != x_col]
        if not y_options:
            st.caption("No numeric columns available for Y axis.")
            return
        y_cols = [st.selectbox("Y axis (values)", options=y_options, key=f"y_col_single_{uid}")]

    max_rows = len(df)

    if not y_cols:
        st.caption("Select at least one Y axis column.")
        return

    # Store chart config in session state so it persists across reruns
    chart_key = f"chart_config_{uid}"
    if st.button("Generate chart", key=f"gen_chart_{uid}", type="primary"):
        st.session_state[chart_key] = {
            "chart_type": chart_type,
            "x_col":      x_col,
            "y_cols":     y_cols,
            "max_rows":   max_rows,
        }

    # Render chart from stored config if it exists
    if chart_key in st.session_state:
        cfg      = st.session_state[chart_key]
        chart_df = df[[cfg["x_col"]] + cfg["y_cols"]].head(cfg["max_rows"])
        try:
            if cfg["chart_type"] == "Bar chart":
                st.bar_chart(chart_df.set_index(cfg["x_col"])[cfg["y_cols"]])
            elif cfg["chart_type"] == "Line chart":
                st.line_chart(chart_df.set_index(cfg["x_col"])[cfg["y_cols"]])
            elif cfg["chart_type"] == "Area chart":
                st.area_chart(chart_df.set_index(cfg["x_col"])[cfg["y_cols"]])
            elif cfg["chart_type"] == "Pie chart":
                import plotly.express as px
                fig = px.pie(chart_df, names=cfg["x_col"], values=cfg["y_cols"][0], hole=0.3)
                fig.update_traces(textposition="inside", textinfo="percent+label",
                    hovertemplate="<b>%{label}</b><br>Value: %{value}<br>Percentage: %{percent}<extra></extra>")
                fig.update_layout(margin=dict(t=20, b=20, l=0, r=0), showlegend=True,
                    legend=dict(title=cfg["x_col"]))
                st.plotly_chart(fig, width="stretch", key=f"pie_{uid}")
            elif cfg["chart_type"] == "Scatter chart":
                import plotly.express as px
                fig = px.scatter(chart_df, x=cfg["x_col"], y=cfg["y_cols"][0],
                                 title=f"{cfg['y_cols'][0]} vs {cfg['x_col']}")
                fig.update_layout(margin=dict(t=40, b=20, l=0, r=0))
                st.plotly_chart(fig, width="stretch", key=f"scatter_{uid}")
            st.caption(f"{cfg['chart_type']} — X: {cfg['x_col']} | Y: {', '.join(cfg['y_cols'])} | {min(cfg['max_rows'], len(df))} rows")
        except Exception as e:
            st.error(f"Could not render chart: {e}")

PAGE_SIZE = 20

def show_result_block(df: pd.DataFrame, sql: str, explanation: str,
                      query_id: str, user_prompt: str, result_index: int,
                      is_custom: bool = False, warning: str = "",
                      confidence: str = ""):

    # Show SQL even when no rows
    if df.empty:
        st.info("Query ran successfully but returned no rows for those filters.")
        with st.expander("View generated SQL — click to debug"):
            st.code(sql, language="sql")
            if explanation:
                st.caption(f"What was applied: {explanation}")
        return

    all_columns = list(df.columns)
    col_key     = f"cols_{result_index}"
    page_key    = f"page_{result_index}"
    ver_key     = f"cols_ver_{result_index}"

    # Default: all columns selected
    if col_key not in st.session_state:
        st.session_state[col_key] = all_columns
    if page_key not in st.session_state:
        st.session_state[page_key] = 0
    if ver_key not in st.session_state:
        st.session_state[ver_key] = 0

    # Custom query warning
    if is_custom:
        confidence_color = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(confidence, "🟡")
        st.warning(
            f"**Custom generated query** {confidence_color} "
            f"Confidence: {confidence}. "
            f"Results should be verified before acting on them."
        )
        if warning:
            st.caption(f"Note: {warning}")

    # Metrics
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows returned", len(df))
    c2.metric("Columns",       len(df.columns))
    if is_custom:
        c3.metric("Query", "Custom generated")
    else:
        desc = QUERY_CATALOG.get(query_id, {}).get("description", "")
        c3.metric("Query", desc[:40] + "..." if desc else "")

    # Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["Table", "Chart", "Summary", "SQL"])

    with tab1:
        # Column selector
        with st.expander("Select columns to display"):
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Select all", key=f"all_{result_index}"):
                    st.session_state[col_key] = all_columns
                    st.session_state[ver_key] += 1
            with b2:
                if st.button("Clear all", key=f"clr_{result_index}"):
                    st.session_state[col_key] = []
                    st.session_state[ver_key] += 1

            ver          = st.session_state[ver_key]
            selected     = list(st.session_state[col_key])
            cols_per_row = 3
            col_rows     = [all_columns[i:i+cols_per_row]
                            for i in range(0, len(all_columns), cols_per_row)]

            for row in col_rows:
                grid = st.columns(cols_per_row)
                for idx, col_name in enumerate(row):
                    with grid[idx]:
                        checked = st.checkbox(
                            col_name,
                            value=(col_name in selected),
                            key=f"chk_{result_index}_{col_name}_{ver}",
                        )
                        if checked and col_name not in selected:
                            selected.append(col_name)
                        elif not checked and col_name in selected:
                            selected.remove(col_name)

            st.session_state[col_key] = [c for c in all_columns if c in selected]

        display_cols = st.session_state[col_key]
        if not display_cols:
            st.warning("No columns selected.")
            if st.button("Restore all columns", key=f"restore_{result_index}"):
                st.session_state[col_key] = all_columns
                st.session_state[ver_key] += 1
        else:
            total_pages  = max(1, (len(df) - 1) // PAGE_SIZE + 1)
            current_page = st.session_state[page_key]
            start        = current_page * PAGE_SIZE
            end          = start + PAGE_SIZE

            st.dataframe(
                df[display_cols].iloc[start:end],
                use_container_width=True,
                hide_index=True,
            )

            if total_pages > 1:
                p1, p2, p3 = st.columns([1, 2, 1])
                with p1:
                    if st.button("← Prev", key=f"prev_{result_index}",
                                 disabled=(current_page == 0)):
                        st.session_state[page_key] -= 1
                with p2:
                    st.caption(f"Page {current_page+1} of {total_pages} ({len(df)} rows)")
                with p3:
                    if st.button("Next →", key=f"next_{result_index}",
                                 disabled=(current_page >= total_pages - 1)):
                        st.session_state[page_key] += 1

            # Export buttons
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                st.download_button(
                    label     = "Download as CSV",
                    data      = df[display_cols].to_csv(index=False),
                    file_name = f"{query_id}_results.csv",
                    mime      = "text/csv",
                    key       = f"dl_{result_index}",
                )
            with btn_col2:
                st.download_button(
                    label     = "Download as Excel TSV",
                    data      = df[display_cols].to_csv(index=False, sep="\t"),
                    file_name = f"{query_id}_results.tsv",
                    mime      = "text/tab-separated-values",
                    key       = f"tsv_{result_index}",
                )

            # Clipboard copy
            tsv_data = df[display_cols].to_csv(index=False, sep="\t")
            escaped  = (
                tsv_data
                .replace("\\", "\\\\")
                .replace("`", "'")
                .replace("${", "$\\{")
            )
            copy_html = f"""
<button onclick="
    navigator.clipboard.writeText(`{escaped}`).then(() => {{
        this.innerHTML = '&#10003;&nbsp;Copied to clipboard!';
        this.style.borderColor = '#1D9E75';
        this.style.color = '#1D9E75';
        setTimeout(() => {{
            this.innerHTML = '&#128203;&nbsp;Copy table to clipboard';
            this.style.borderColor = '#888';
            this.style.color = '';
        }}, 2000);
    }}).catch(() => {{
        this.innerHTML = 'Copy failed — use Download instead';
    }});
" style="
    background: transparent;
    border: 0.5px solid #888;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
    cursor: pointer;
    width: 100%;
    margin-top: 6px;
    transition: color 0.2s, border-color 0.2s;
">&#128203;&nbsp;Copy table to clipboard</button>
"""
            components.html(copy_html, height=48)

    with tab2:
        render_chart_builder(df, result_index)

    with tab3:
        with st.spinner("Generating summary..."):
            summary = summarise_results(
                user_prompt,
                df.head(20).to_json(orient="records")
            )
        if summary:
            st.markdown(summary)
        else:
            st.caption("Could not generate summary.")

        st.divider()
        st.markdown("**You might also want to ask:**")
        with st.spinner("Generating suggestions..."):
            suggestions = suggest_followups(user_prompt, query_id, all_columns)
        for s in suggestions:
            if st.button(f"↗ {s}", key=f"sug_{result_index}_{s[:20]}"):
                st.session_state["_prefill"] = s
                st.rerun()

    with tab4:
        st.code(sql, language="sql")
        if explanation:
            st.caption(f"What was applied: {explanation}")
        if is_custom:
            st.info(
                "This SQL was generated by AI from your database schema. "
                "Review it carefully before using in production."
            )

# ---------------------------------------------------------------------------
# Render a single chat message
# ---------------------------------------------------------------------------

def render_message(msg: dict, index: int):
    role = msg["role"]
    if role == "user":
        with st.chat_message("user"):
            st.write(msg["content"])
    elif role == "assistant":
        with st.chat_message("assistant"):
            st.write(msg["content"])
    elif role == "result":
        with st.chat_message("assistant"):
            show_result_block(
                df           = msg["df"],
                sql          = msg["sql"],
                explanation  = msg.get("explanation", ""),
                query_id     = msg.get("query_id", ""),
                user_prompt  = msg.get("user_prompt", ""),
                result_index = index,
                is_custom    = msg.get("is_custom", False),
                warning      = msg.get("warning", ""),
                confidence   = msg.get("confidence", ""),
            )

# ---------------------------------------------------------------------------
# Shared result handler
# ---------------------------------------------------------------------------

def handle_ready_result(result: dict, user_input: str):
    try:
        df          = run_sql(result["sql"])
        explanation = result.get("explanation", "")
        is_custom   = result.get("is_custom", False)
        row_count   = len(df)
        prefix      = "⚠️ Custom query — " if is_custom else ""
        summary_msg = f"{prefix}Found {row_count} row(s). {explanation}"
        st.write(summary_msg)

        st.session_state.messages.append({
            "role": "assistant", "content": summary_msg
        })

        result_index = len(st.session_state.messages)

        show_result_block(
            df           = df,
            sql          = result["sql"],
            explanation  = explanation,
            query_id     = result.get("query_id", "custom"),
            user_prompt  = user_input,
            result_index = result_index,
            is_custom    = is_custom,
            warning      = result.get("warning", ""),
            confidence   = result.get("confidence", ""),
        )

        st.session_state.messages.append({
            "role":        "result",
            "df":          df,
            "sql":         result["sql"],
            "explanation": explanation,
            "query_id":    result.get("query_id", "custom"),
            "user_prompt": user_input,
            "is_custom":   is_custom,
            "warning":     result.get("warning", ""),
            "confidence":  result.get("confidence", ""),
        })

        st.session_state.query_history.append({
            "prompt":   user_input,
            "query_id": result.get("query_id", "custom"),
            "sql":      result["sql"],
        })

        st.session_state.last_query_id = result.get("query_id", "custom")
        st.session_state.last_filters  = explanation

    except Exception as e:
        error_msg = f"Database error: {e}. Try rephrasing your question."
        st.write(error_msg)
        st.session_state.messages.append({
            "role": "assistant", "content": error_msg
        })

# ---------------------------------------------------------------------------
# Main app
# ---------------------------------------------------------------------------

def main():
    init_state()
    setup_groq_key()

    # Sidebar
    with st.sidebar:
        st.markdown("### Data Query Assistant")
        st.markdown(
            "Ask questions about your data in plain English. "
            "The AI picks the right query and applies filters automatically. "
            "If no pre-built query matches, it can generate one from scratch."
        )
        st.divider()

        if st.session_state.query_history:
            st.markdown("**Query history**")
            for i, h in enumerate(reversed(st.session_state.query_history[-10:])):
                label  = h["prompt"][:45] + ("..." if len(h["prompt"]) > 45 else "")
                prefix = "⚠️ " if h.get("query_id") == "custom" else "↺ "
                if st.button(f"{prefix}{label}", key=f"hist_{i}",
                             use_container_width=True):
                    st.session_state["_prefill"] = h["prompt"]
                    st.rerun()
            st.divider()

        # st.markdown("**Pre-built query topics**")
        # for qid, meta in QUERY_CATALOG.items():
        #     st.markdown(f"- {meta['description'][:55]}...")
        # st.divider()

        if st.button("Clear conversation", use_container_width=True):
            for key in ["messages", "query_history"]:
                st.session_state[key] = []
            for key in ["pending_query_id", "last_query_id"]:
                st.session_state[key] = None
            for key in ["pending_context", "last_filters"]:
                st.session_state[key] = ""
            st.rerun()

    # Header
    st.title("Data Query Assistant")
    st.caption(
        "Ask anything about orders, customers, employees, products, or inventory. "
        "Pre-built queries run safely. Unknown questions are generated automatically."
    )
    st.divider()

    # Render chat history
    for i, msg in enumerate(st.session_state.messages):
        render_message(msg, index=i)

    # Prefill from suggestion / history
    prefill    = st.session_state.pop("_prefill", None)
    user_input = st.chat_input(
        "Answer the question above..." if st.session_state.pending_query_id
        else "e.g. show completed orders, total revenue by region..."
    )

    if prefill and not user_input:
        user_input = prefill

    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})

        with st.chat_message("user"):
            st.write(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                context = ""
                if st.session_state.last_query_id and st.session_state.last_filters:
                    if any(word in user_input.lower() for word in
                           ["also", "same", "additionally", "and also",
                            "plus", "as well", "add", "now filter"]):
                        context = (
                            f"Previous query was '{st.session_state.last_query_id}'"
                            f" with: {st.session_state.last_filters}"
                        )

                if st.session_state.pending_query_id:
                    combined = (
                        f"{st.session_state.pending_context}. "
                        f"Clarification: {user_input}"
                    )
                    result = process_prompt(combined, context)
                else:
                    result = process_prompt(user_input, context)

            if result["status"] == "ready":
                st.session_state.pending_query_id = None
                st.session_state.pending_context  = ""
                handle_ready_result(result, user_input)

            elif result["status"] == "follow_up":
                st.session_state.pending_query_id = (
                    result.get("query_id") or st.session_state.pending_query_id
                )
                st.session_state.pending_context = user_input
                st.write(result["question"])
                st.session_state.messages.append({
                    "role": "assistant", "content": result["question"]
                })

            elif result["status"] == "no_match":
                st.session_state.pending_query_id = None
                with st.spinner("No pre-built query matched — generating custom SQL..."):
                    custom_result = process_custom_prompt(user_input, context)
                if custom_result["status"] == "ready":
                    custom_result["is_custom"] = True
                    handle_ready_result(custom_result, user_input)
                else:
                    error_msg = f"Could not answer this question: {custom_result['message']}"
                    st.write(error_msg)
                    st.session_state.messages.append({
                        "role": "assistant", "content": error_msg
                    })

            elif result["status"] == "error":
                error_msg = f"Something went wrong: {result['message']}"
                st.write(error_msg)
                st.session_state.messages.append({
                    "role": "assistant", "content": error_msg
                })

if __name__ == "__main__":
    main()
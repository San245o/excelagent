"""
Excel Copilot Agent — Streamlit UI
Upload an Excel/CSV file, chat with Gemini in natural language to
add/delete columns, transform data, and generate visualizations.
Original data is never modified; all operations run in a sandbox.
"""

import streamlit as st
import pandas as pd
import io
import os
from dotenv import load_dotenv

from agent import ask_gemini
from sandbox import execute_in_sandbox

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Excel Copilot Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    .stChatMessage { max-width: 100%; }
    .dataframe-container { border: 1px solid #e0e0e0; border-radius: 8px;
        padding: 8px; margin: 8px 0; }
    div[data-testid="stExpander"] details summary p {
        font-weight: 600; font-size: 0.9rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Session state defaults ───────────────────────────────────────────────────
defaults = {
    "original_df": None,
    "working_df": None,
    "chat_history": [],       # list of {"role", "content", ...}
    "gemini_history": [],     # raw Gemini message dicts for multi-turn
    "file_name": None,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("📊 Excel Copilot")
    st.caption("Upload a file, then chat to transform & visualize your data.")

    api_key = st.text_input(
        "Gemini API Key",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        help="Your Google AI API key for Gemini.",
    )

    uploaded_file = st.file_uploader(
        "Upload Excel or CSV",
        type=["xlsx", "xls", "csv"],
        help="Supports .xlsx, .xls, and .csv files.",
    )

    if uploaded_file is not None:
        file_changed = (st.session_state.file_name != uploaded_file.name)
        if file_changed:
            # Read the file
            if uploaded_file.name.endswith(".csv"):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file, engine="openpyxl")

            st.session_state.original_df = df.copy()
            st.session_state.working_df = df.copy()
            st.session_state.file_name = uploaded_file.name
            st.session_state.chat_history = []
            st.session_state.gemini_history = []

        st.success(f"Loaded **{st.session_state.file_name}**")
        st.markdown(
            f"**Rows:** {st.session_state.working_df.shape[0]}  \n"
            f"**Columns:** {st.session_state.working_df.shape[1]}"
        )

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Reset Data", use_container_width=True):
            if st.session_state.original_df is not None:
                st.session_state.working_df = st.session_state.original_df.copy()
                st.session_state.chat_history = []
                st.session_state.gemini_history = []
                st.rerun()
    with col2:
        if st.session_state.working_df is not None:
            buf = io.BytesIO()
            st.session_state.working_df.to_excel(buf, index=False, engine="xlsxwriter")
            st.download_button(
                "⬇ Download",
                data=buf.getvalue(),
                file_name=f"modified_{st.session_state.file_name or 'data.xlsx'}",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

    st.divider()
    st.markdown(
        "**Example prompts:**\n"
        "- Add a column 'Total' that sums Price and Tax\n"
        "- Delete the 'Notes' column\n"
        "- Show a bar chart of Sales by Region\n"
        "- Create a scatter plot of Age vs Salary\n"
        "- Filter rows where Status is 'Active'\n"
    )

# ── Main area ────────────────────────────────────────────────────────────────
if st.session_state.working_df is None:
    st.markdown("## 👋 Welcome to Excel Copilot")
    st.info("Upload an Excel or CSV file in the sidebar to get started.")
    st.stop()

# Show current DataFrame — auto-expand if data was just modified
_data_changed = (
    len(st.session_state.chat_history) > 0
    and st.session_state.chat_history[-1].get("role") == "assistant"
    and st.session_state.chat_history[-1].get("data_changed", False)
)
with st.expander("📋 Current Data Preview", expanded=_data_changed):
    st.dataframe(st.session_state.working_df, use_container_width=True, height=350)

# ── Chat display ─────────────────────────────────────────────────────────────
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        # Show code if present
        if msg.get("code"):
            with st.expander("🔍 Generated Code"):
                st.code(msg["code"], language="python")

        # Show stdout
        if msg.get("stdout"):
            with st.expander("📝 Output"):
                st.text(msg["stdout"])

        # Show data snapshot after modification
        if msg.get("data_snapshot") is not None:
            with st.expander("📊 Data After Change (first 5 rows)", expanded=True):
                st.dataframe(msg["data_snapshot"], use_container_width=True)

        # Show matplotlib figures
        for fig in msg.get("figures_matplotlib", []):
            st.pyplot(fig)

        # Show plotly figures
        for fig in msg.get("figures_plotly", []):
            st.plotly_chart(fig, use_container_width=True)

        # Show error
        if msg.get("error"):
            st.error(msg["error"])

# ── Chat input ───────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask me to transform or visualize your data..."):
    if not api_key:
        st.error("Please enter your Gemini API key in the sidebar.")
        st.stop()

    # Display user message
    st.session_state.chat_history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Generate code with Gemini
    with st.chat_message("assistant"):
        with st.spinner("🤖 Thinking..."):
            try:
                code = ask_gemini(
                    user_query=prompt,
                    df=st.session_state.working_df,
                    api_key=api_key,
                    conversation_history=st.session_state.gemini_history,
                )
            except Exception as e:
                error_msg = f"Gemini API error: {str(e)}"
                st.error(error_msg)
                st.session_state.chat_history.append(
                    {"role": "assistant", "content": error_msg, "error": error_msg}
                )
                st.stop()

        # Execute in sandbox with auto-retry on failure
        max_retries = 2
        for attempt in range(max_retries + 1):
            with st.spinner("⚙️ Executing..." if attempt == 0 else f"🔄 Retrying (attempt {attempt + 1})..."):
                result = execute_in_sandbox(code, st.session_state.working_df)

            if result.success or attempt == max_retries:
                break

            # Auto-retry: feed the error back to Gemini for a corrected version
            with st.spinner("🤖 Fixing code..."):
                retry_prompt = (
                    f"The previous code failed with this error:\n"
                    f"```\n{result.error}\n```\n\n"
                    f"Original request: {prompt}\n\n"
                    f"Please fix the code. Remember to use ONLY exact column names "
                    f"from the schema. Available columns: {list(st.session_state.working_df.columns)}"
                )
                try:
                    code = ask_gemini(
                        user_query=retry_prompt,
                        df=st.session_state.working_df,
                        api_key=api_key,
                        conversation_history=st.session_state.gemini_history,
                    )
                except Exception:
                    break  # give up on retry if API fails

        # Show generated code (final version)
        with st.expander("🔍 Generated Code", expanded=False):
            st.code(code, language="python")

        # Build assistant message
        assistant_msg = {
            "role": "assistant",
            "content": "",
            "code": code,
            "stdout": result.stdout,
            "figures_matplotlib": result.figures_matplotlib,
            "figures_plotly": result.figures_plotly,
            "error": result.error,
        }

        if result.success:
            # Detect changes before updating
            old_df = st.session_state.working_df
            new_df = result.dataframe
            old_shape = old_df.shape
            new_shape = new_df.shape

            # Detect column changes
            old_cols = set(old_df.columns)
            new_cols = set(new_df.columns)
            added_cols = new_cols - old_cols
            removed_cols = old_cols - new_cols

            # Detect value changes in shared columns
            shared_cols = old_cols & new_cols
            changed_cols = []

            try:
                if old_df.equals(new_df):
                    # Fast path: dataframes are exactly identical
                    pass
                else:
                    shared_cols_list = list(shared_cols)
                    if old_df[shared_cols_list].equals(new_df[shared_cols_list]):
                        # Fast path: shared columns are identical (e.g. only columns added/removed)
                        pass
                    else:
                        for col in shared_cols_list:
                            try:
                                if not old_df[col].equals(new_df[col]):
                                    changed_cols.append(col)
                            except Exception:
                                pass
            except Exception:
                # Fallback to safe iteration if fast paths fail
                for col in shared_cols:
                    if col in old_df.columns and col in new_df.columns:
                        try:
                            if not old_df[col].equals(new_df[col]):
                                changed_cols.append(col)
                        except Exception:
                            pass

            # Update working dataframe (original is untouched)
            st.session_state.working_df = new_df

            # Build detailed response text
            parts = ["✅ Done!"]
            if old_shape != new_shape:
                parts.append(f"Shape: {old_shape} → {new_shape}")
            if added_cols:
                parts.append(f"Added columns: **{', '.join(added_cols)}**")
            if removed_cols:
                parts.append(f"Removed columns: **{', '.join(removed_cols)}**")
            if changed_cols:
                parts.append(f"Modified columns: **{', '.join(changed_cols)}**")

            data_was_changed = bool(added_cols or removed_cols or changed_cols or old_shape != new_shape)

            if result.stdout.strip():
                with st.expander("📝 Output"):
                    st.text(result.stdout)

            # Show data snapshot for data modifications
            if data_was_changed:
                with st.expander("📊 Data After Change (first 5 rows)", expanded=True):
                    st.dataframe(new_df.head(5), use_container_width=True)
                assistant_msg["data_snapshot"] = new_df.head(5)
                assistant_msg["data_changed"] = True

            # Show figures
            for fig in result.figures_matplotlib:
                st.pyplot(fig)
            for fig in result.figures_plotly:
                st.plotly_chart(fig, use_container_width=True)

            if result.figures_plotly or result.figures_matplotlib:
                parts.append(
                    f"Generated {len(result.figures_plotly) + len(result.figures_matplotlib)} chart(s)."
                )

            response_text = " | ".join(parts)
            st.markdown(response_text)
            assistant_msg["content"] = response_text

        else:
            error_text = f"❌ Execution error:\n```\n{result.error}\n```"
            st.error(result.error)
            assistant_msg["content"] = error_text

        # Append to histories
        st.session_state.chat_history.append(assistant_msg)

        # Update Gemini conversation context
        st.session_state.gemini_history.append(
            {"role": "user", "parts": [{"text": prompt}]}
        )
        st.session_state.gemini_history.append(
            {"role": "model", "parts": [{"text": code}]}
        )

        st.rerun()

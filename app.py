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
import hashlib
try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    # Deployment environments may omit python-dotenv; continue without .env loading.
    def load_dotenv(*_args, **_kwargs):
        return False

from agent import ask_gemini, ask_gemini_for_dashboard, list_gemini_models
from sandbox import execute_in_sandbox
from formatting import create_styled_dataframe, highlight_changes

load_dotenv()


# ── Enhanced Markdown Rendering Helper ────────────────────────────────────────
def render_enhanced_markdown(text: str):
    """Render markdown with better formatting for code blocks, tables, and lists."""
    # Ensure proper spacing around elements
    lines = text.split("\n")
    enhanced_lines = []
    
    for i, line in enumerate(lines):
        # Add spacing before headers
        if line.startswith("#") and i > 0 and enhanced_lines[-1].strip():
            enhanced_lines.append("")
        # Add spacing around code blocks
        if line.strip().startswith("```"):
            if i > 0 and enhanced_lines[-1].strip():
                enhanced_lines.append("")
        
        enhanced_lines.append(line)
    
    enhanced_text = "\n".join(enhanced_lines)
    st.markdown(enhanced_text, unsafe_allow_html=True)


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
    /* Chat messages */
    .stChatMessage { max-width: 100%; }

    /* Dataframe styling */
    .dataframe-container { border: 1px solid #e0e0e0; border-radius: 8px;
        padding: 8px; margin: 8px 0; }

    /* Expander styling */
    div[data-testid="stExpander"] details summary p {
        font-weight: 600; font-size: 0.9rem; }

    /* Improved markdown tables */
    .stMarkdown table {
        border-collapse: collapse;
        width: 100%;
        margin: 12px 0;
        background-color: #0b1324;
        border: 1px solid #2c4268;
        border-radius: 8px;
        overflow: hidden;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
    }
    .stMarkdown table th {
        background-color: #11203d;
        color: #f5f9ff;
        padding: 12px 14px;
        text-align: left;
        border: 1px solid #2c4268;
        font-weight: 600;
        vertical-align: top;
        font-size: 0.95rem;
    }
    .stMarkdown table td {
        color: #dbe8ff;
        padding: 10px 14px;
        border: 1px solid #2c4268;
        vertical-align: top;
        white-space: normal;
        word-break: break-word;
        line-height: 1.5;
        font-size: 0.9rem;
    }
    /* Row highlighting with alternating colors */
    .stMarkdown table tr:nth-child(even) {
        background-color: #0a1429;
    }
    .stMarkdown table tr:nth-child(odd) {
        background-color: #0f1a32;
    }
    /* Hover effect for rows */
    .stMarkdown table tbody tr:hover {
        background-color: #1a2845 !important;
        transition: background-color 0.2s ease;
    }

    /* Code block styling */
    .stCodeBlock {
        border-radius: 6px;
        margin: 8px 0;
    }

    /* Markdown lists */
    .stMarkdown ul {
        margin-left: 20px;
        line-height: 1.8;
    }
    .stMarkdown ol {
        margin-left: 20px;
        line-height: 1.8;
    }
    .stMarkdown li {
        margin-bottom: 4px;
    }

    /* Headings */
    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
        margin-top: 20px;
        margin-bottom: 12px;
    }

    /* Bold and italic */
    .stMarkdown strong {
        font-weight: 600;
        color: #1f77b4;
    }

    /* Enhanced column name display */
    .stDataFrame [data-testid="column-header"] {
        font-weight: 600;
        background-color: #f0f2f6;
    }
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
    "file_signature": None,
    "selected_model": "gemini-3-flash-preview",
    "dashboard_result": None,
    "dashboard_thinking": "",
    "dashboard_code": "",
    "dashboard_error": "",
    "show_dashboard": False,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


@st.cache_data(show_spinner=False, ttl=600)
def get_available_gemini_models(api_key: str):
    return list_gemini_models(api_key)


def read_uploaded_dataframe(uploaded_file):
    file_bytes = uploaded_file.getvalue()
    if not file_bytes:
        raise ValueError("The uploaded file is empty.")

    file_signature = hashlib.sha256(file_bytes).hexdigest()
    extension = os.path.splitext(uploaded_file.name.lower())[1]

    if extension == ".csv":
        last_error = None
        for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding), file_signature
            except UnicodeDecodeError as exc:
                last_error = exc
        raise ValueError(
            "The CSV file could not be decoded. Save it as UTF-8 CSV and try again."
        ) from last_error

    if extension == ".xlsx":
        return pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl"), file_signature

    if extension == ".xls":
        return pd.read_excel(io.BytesIO(file_bytes), engine="xlrd"), file_signature

    raise ValueError("Unsupported file type. Please upload a .csv, .xlsx, or .xls file.")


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

    allowed_models = [
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite-preview",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]

    if st.session_state.selected_model not in allowed_models:
        st.session_state.selected_model = allowed_models[0]

    st.session_state.selected_model = st.selectbox(
        "Gemini Model",
        options=allowed_models,
        index=allowed_models.index(st.session_state.selected_model),
        help="Choose which Gemini model to use for code generation.",
    )

    uploaded_file = st.file_uploader(
        "Upload Excel or CSV",
        type=["xlsx", "xls", "csv"],
        help="Supports .xlsx, .xls, and .csv files.",
    )

    if uploaded_file is not None:
        try:
            file_signature = hashlib.sha256(uploaded_file.getvalue()).hexdigest()
            file_changed = (st.session_state.file_signature != file_signature)

            if file_changed:
                df, parsed_signature = read_uploaded_dataframe(uploaded_file)
                st.session_state.original_df = df.copy()
                st.session_state.working_df = df.copy()
                st.session_state.file_name = uploaded_file.name
                st.session_state.file_signature = parsed_signature
                st.session_state.chat_history = []
                st.session_state.gemini_history = []
                st.session_state.dashboard_result = None
                st.session_state.dashboard_thinking = ""
                st.session_state.dashboard_code = ""
                st.session_state.dashboard_error = ""
                st.session_state.show_dashboard = False

            st.success(f"Loaded **{st.session_state.file_name}**")
            st.markdown(
                f"**Rows:** {st.session_state.working_df.shape[0]}  \n"
                f"**Columns:** {st.session_state.working_df.shape[1]}"
            )
        except Exception as exc:
            st.session_state.original_df = None
            st.session_state.working_df = None
            st.session_state.file_name = None
            st.session_state.file_signature = None
            st.session_state.chat_history = []
            st.session_state.gemini_history = []
            st.session_state.dashboard_result = None
            st.session_state.dashboard_thinking = ""
            st.session_state.dashboard_code = ""
            st.session_state.dashboard_error = ""
            st.session_state.show_dashboard = False
            st.error(f"Could not read the uploaded file: {exc}")

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Reset Data", use_container_width=True):
            if st.session_state.original_df is not None:
                st.session_state.working_df = st.session_state.original_df.copy()
                st.session_state.chat_history = []
                st.session_state.gemini_history = []
                st.session_state.dashboard_result = None
                st.session_state.dashboard_thinking = ""
                st.session_state.dashboard_code = ""
                st.session_state.dashboard_error = ""
                st.session_state.show_dashboard = False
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
    
    # Auto-analyze button
    if st.session_state.working_df is not None:
        if st.button("🚀 Auto-Analyze Data", use_container_width=True):
            st.session_state.dashboard_result = None
            st.session_state.dashboard_thinking = ""
            st.session_state.dashboard_code = ""
            st.session_state.dashboard_error = ""
            st.session_state.show_dashboard = False
            if not api_key:
                st.error("Please enter your Gemini API key in the sidebar.")
            else:
                with st.spinner("✨ Letting the model analyze the first 5 rows and build a dashboard..."):
                    try:
                        thinking, code = ask_gemini_for_dashboard(
                            df=st.session_state.working_df,
                            api_key=api_key,
                            model_name=st.session_state.selected_model,
                        )
                        if not code.strip():
                            raise ValueError("Model returned empty dashboard code.")

                        result = execute_in_sandbox(code, st.session_state.working_df)

                        # One automatic repair pass if the first attempt fails.
                        if not result.success:
                            repaired_thinking, repaired_code = ask_gemini_for_dashboard(
                                df=st.session_state.working_df,
                                api_key=api_key,
                                model_name=st.session_state.selected_model,
                                error_feedback=result.error or "Unknown execution error",
                            )
                            if repaired_code.strip():
                                thinking = repaired_thinking or thinking
                                code = repaired_code
                                result = execute_in_sandbox(code, st.session_state.working_df)

                    except Exception as exc:
                        st.session_state.dashboard_error = f"Dashboard generation failed: {exc}"
                    else:
                        if result.success:
                            if not result.figures_plotly and not result.figures_matplotlib:
                                st.session_state.dashboard_error = (
                                    "Dashboard code executed but no charts were produced. "
                                    "Try a different model or click Auto-Analyze again."
                                )
                            else:
                                st.session_state.dashboard_result = result
                                st.session_state.dashboard_thinking = thinking
                                st.session_state.dashboard_code = code
                                st.session_state.show_dashboard = True
                        else:
                            st.session_state.dashboard_error = (
                                result.error or "Dashboard generation failed."
                            )

                if st.session_state.show_dashboard:
                    st.rerun()
    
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
    # Use enhanced formatting for better display
    create_styled_dataframe(st.session_state.working_df, height=350)

# ── Dashboard Display ────────────────────────────────────────────────────────
if st.session_state.show_dashboard and st.session_state.dashboard_result:
    dashboard = st.session_state.dashboard_result
    
    st.markdown("## 📊 Auto-Generated Dashboard")
    st.markdown("---")
    
    if st.session_state.dashboard_thinking:
        with st.expander("💭 Dashboard Reasoning", expanded=False):
            render_enhanced_markdown(st.session_state.dashboard_thinking)

    if dashboard.stdout:
        render_enhanced_markdown(dashboard.stdout)

    if dashboard.figures_plotly:
        cols = st.columns(2)
        for idx, fig in enumerate(dashboard.figures_plotly):
            with cols[idx % 2]:
                st.plotly_chart(fig, use_container_width=True)

    if dashboard.figures_matplotlib:
        cols = st.columns(2)
        for idx, fig in enumerate(dashboard.figures_matplotlib):
            with cols[idx % 2]:
                st.pyplot(fig)

    with st.expander("🔍 Dashboard Code", expanded=False):
        st.code(st.session_state.dashboard_code, language="python")
    
    st.markdown("---")
    if st.button("❌ Close Dashboard", use_container_width=True):
        st.session_state.show_dashboard = False
        st.rerun()

if st.session_state.dashboard_error:
    st.error(st.session_state.dashboard_error)

# ── Chat display ─────────────────────────────────────────────────────────────
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        # Show thinking process if present
        if msg.get("thinking"):
            with st.expander("💭 Model Thinking"):
                render_enhanced_markdown(msg["thinking"])

        # Show code if present
        if msg.get("code"):
            with st.expander("🔍 Generated Code"):
                st.code(msg["code"], language="python")

        # Show stdout
        if msg.get("stdout"):
            st.markdown("**📝 Output**")
            render_enhanced_markdown(msg["stdout"])

        # Show data snapshot after modification
        if msg.get("data_snapshot") is not None:
            with st.expander("📊 Data After Change (first 5 rows)", expanded=True):
                # Highlight changed columns if present
                highlight_cols = set(msg.get("changed_cols", []))
                create_styled_dataframe(
                    msg["data_snapshot"],
                    highlight_cols=highlight_cols,
                    height=250,
                )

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
                thinking, code = ask_gemini(
                    user_query=prompt,
                    df=st.session_state.working_df,
                    api_key=api_key,
                    model_name=st.session_state.selected_model,
                    conversation_history=st.session_state.gemini_history,
                )
            except Exception as e:
                error_msg = f"Gemini API error: {str(e)}"
                st.error(error_msg)
                st.session_state.chat_history.append(
                    {"role": "assistant", "content": error_msg, "error": error_msg}
                )
                st.stop()

        # Display thinking process if available
        if thinking:
            with st.expander("💭 Model Thinking", expanded=False):
                st.markdown(thinking)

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
                    _, code = ask_gemini(
                        user_query=retry_prompt,
                        df=st.session_state.working_df,
                        api_key=api_key,
                        model_name=st.session_state.selected_model,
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
            "thinking": thinking,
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
                st.markdown("**📝 Output**")
                render_enhanced_markdown(result.stdout)

            # Show data snapshot for data modifications
            if data_was_changed:
                with st.expander("📊 Data After Change (first 5 rows)", expanded=True):
                    # Highlight changed/added columns
                    highlight_cols = added_cols.union(set(changed_cols))
                    create_styled_dataframe(
                        new_df.head(5),
                        highlight_cols=highlight_cols,
                        height=250,
                    )
                assistant_msg["data_snapshot"] = new_df.head(5)
                assistant_msg["data_changed"] = True
                assistant_msg["changed_cols"] = changed_cols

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

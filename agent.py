"""
Gemini AI agent module.
Sends the user's natural-language request together with the DataFrame schema
to Google Gemini and returns executable Python code.
"""

import asyncio
from typing import List, Optional, Tuple

from google import genai
from google.genai import types
import pandas as pd


def _ensure_event_loop():
    """Ensure there is a running event loop in the current thread."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

SYSTEM_PROMPT = """\
You are an expert Python data analyst assistant embedded inside a Streamlit app.
The user has uploaded an Excel/CSV file which is available as a pandas DataFrame
called `df`.

Your job:
1. **THINK FIRST:** Analyze the user's request and the DataFrame schema.
   - What transformation or visualization is being requested?
   - What columns will you use?
   - What approach is best?
   Output your reasoning in <thinking> tags before generating code.

2. Read the user's natural-language instruction.
3. Produce the code section with ONLY valid Python code (no markdown fences).
4. The code must operate on the `df` variable and update it IN PLACE when the
   user asks to add/rename/delete columns or transform data.
5. For visualizations, create a Plotly figure stored in a variable called `fig`.
   - Use plotly.express (imported as `px`) or plotly.graph_objects (imported as `go`).
   - Always give charts a clear title.
6. If the user asks to print/show/list something, use `print()` with NICELY FORMATTED output:
   - For a list of items (e.g. column values, names), print each item on its own line
     prefixed with '- ' so it renders as markdown bullet points.
     Example: print('\n'.join(f'- {v}' for v in my_list))
   - For a single row or record, print a markdown table with a header row and
     a separator row, then the data row.
     Example:
       row = df.iloc[0]
       header = '| ' + ' | '.join(str(c) for c in row.index) + ' |'
       sep    = '| ' + ' | '.join(['---'] * len(row)) + ' |'
       vals   = '| ' + ' | '.join(str(v) for v in row.values) + ' |'
       print(header + '\n' + sep + '\n' + vals)
   - For multiple rows (e.g. a filtered subset or list), print a markdown table:
       subset = df[some_condition]
       print(subset.to_markdown(index=False))
     When showing filtered results, add a header like "### Found X matching rows:"
   - For a simple scalar value, print a short label and the value on one line.
   - NEVER print raw Python list/dict repr such as ['a', 'b', 'c'].
7. NEVER import pandas, plotly, or matplotlib — they are already imported as
   `pd`, `px`, `go`, and `plt`.
8. NEVER call `st.` anything — you are not in a Streamlit context.
9. NEVER read/write files — all data is in `df`.
10. Keep the code concise and correct.

CRITICAL RULES:
- You MUST use ONLY the EXACT column names provided in the schema below.
  Do NOT guess, abbreviate, or invent column names. Copy them character-for-character.
- Before using any column, verify it exists in the provided column list.
- If the user refers to a column ambiguously, pick the closest matching column
  from the schema and use its EXACT name.
- When dropping or filtering columns, always check `df.columns` first.

RESPONSE FORMAT:
<thinking>
Your reasoning about what to do, which columns to use, and your approach.
</thinking>

<code>
# Your Python code here
</code>
"""


AUTO_DASHBOARD_PROMPT = """\
You are designing a polished exploratory analytics dashboard for a Streamlit app.
The uploaded dataset is already available as a pandas DataFrame called `df`.

Your job:
1. First reason about the dataset from the schema and the first 5 rows.
2. Choose a dashboard layout with multiple complementary Plotly charts.
3. Create a concise narrative summary using print() in markdown.
4. Generate several Plotly figures that look intentional and useful for this dataset.

Requirements:
- Output reasoning inside <thinking> tags.
- Output Python code inside <code> tags.
- Use ONLY exact column names from the provided schema.
- Read the first 5 rows conceptually from the prompt context; do not read files.
- Do not mutate `df` unless a derived helper dataframe is needed.
- Prefer Plotly figures stored in distinct variables such as `fig_overview`, `fig_trend`, `fig_breakdown`, `fig_relationship`, `fig_distribution`.
- Create between 3 and 6 charts when possible.
- Use a mix of chart types when appropriate: bar, line, scatter, box, histogram, heatmap.
- If you use `size=` in `px.scatter`, ensure the size values are numeric, non-negative, and have no NaN values (fill missing values first).
- Always give charts strong titles and readable axis labels.
- If the dataset has only limited numeric structure, still produce the best possible categorical/profile dashboard.
- Do not use Streamlit APIs.
- Do not import pandas, plotly, or matplotlib; they are already available as `pd`, `px`, `go`, and `plt`.

RESPONSE FORMAT:
<thinking>
Explain what the first 5 rows suggest, what columns seem important, and why the selected dashboard is a good fit.
</thinking>

<code>
# valid Python only
</code>
"""


def build_schema_description(df: pd.DataFrame) -> str:
    """Return a compact text description of the DataFrame schema."""
    lines = [f"Shape: {df.shape[0]} rows × {df.shape[1]} columns", ""]
    lines.append("Columns:")
    for col in df.columns:
        dtype = df[col].dtype
        non_null = df[col].notna().sum()
        sample_vals = df[col].dropna().head(3).tolist()
        lines.append(
            f"  - {col} (dtype={dtype}, non_null={non_null}, "
            f"sample={sample_vals})"
        )
    lines.append("")
    lines.append(f"First 5 rows:\n{df.head(5).to_string()}")
    return "\n".join(lines)


def ask_gemini(
    user_query: str,
    df: pd.DataFrame,
    api_key: str,
    model_name: str = "gemini-3-flash-preview",
    conversation_history: Optional[List] = None,
) -> Tuple[str, str]:
    """
    Send the user query + DataFrame schema to Gemini and return thinking + code.

    Parameters
    ----------
    user_query : str
        The natural-language instruction from the user.
    df : pd.DataFrame
        The current working DataFrame (used only for schema extraction).
    api_key : str
        Google AI API key.
    conversation_history : list or None
        Previous messages for multi-turn context.

    Returns
    -------
    Tuple[str, str]
        (thinking_text, python_code) tuple.
    """
    _ensure_event_loop()
    client = genai.Client(api_key=api_key)

    schema_text = build_schema_description(df)

    user_message = (
        f"## Current DataFrame\n{schema_text}\n\n"
        f"## User Request\n{user_query}"
    )

    # Build messages list
    messages = []
    if conversation_history:
        messages.extend(conversation_history)
    messages.append({"role": "user", "parts": [{"text": user_message}]})

    response = client.models.generate_content(
        model=model_name,
        contents=messages,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.1,
            max_output_tokens=4096,
        ),
    )

    response_text = response.text.strip()

    # Parse <thinking> and <code> blocks
    thinking = ""
    code = ""
    
    # Extract thinking block
    if "<thinking>" in response_text and "</thinking>" in response_text:
        start = response_text.index("<thinking>") + len("<thinking>")
        end = response_text.index("</thinking>")
        thinking = response_text[start:end].strip()
    
    # Extract code block
    if "<code>" in response_text and "</code>" in response_text:
        start = response_text.index("<code>") + len("<code>")
        end = response_text.index("</code>")
        code = response_text[start:end].strip()
    else:
        # Fallback: if no tags, treat the whole response as code
        code = response_text
    
    # Strip markdown code fences if present
    if code.startswith("```"):
        lines = code.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        code = "\n".join(lines)

    return thinking, code


def ask_gemini_for_dashboard(
    df: pd.DataFrame,
    api_key: str,
    model_name: str = "gemini-3-flash-preview",
    error_feedback: Optional[str] = None,
) -> Tuple[str, str]:
    """Generate reasoning and Python code for an automatic dashboard."""
    _ensure_event_loop()
    client = genai.Client(api_key=api_key)

    schema_text = build_schema_description(df)
    user_message = (
        "## Current DataFrame\n"
        f"{schema_text}\n\n"
        "## Task\n"
        "Analyze this dataset automatically and build the best dashboard you can. "
        "Use the first 5 rows and schema to infer the most useful visual story."
    )

    if error_feedback:
        user_message += (
            "\n\n## Previous Attempt Failed\n"
            f"{error_feedback}\n\n"
            "Please fix the dashboard code so it runs successfully and still produces"
            " multiple high-quality charts."
        )

    response = client.models.generate_content(
        model=model_name,
        contents=[{"role": "user", "parts": [{"text": user_message}]}],
        config=types.GenerateContentConfig(
            system_instruction=AUTO_DASHBOARD_PROMPT,
            temperature=0.2,
            max_output_tokens=3072,
        ),
    )

    response_text = response.text.strip()
    thinking = ""
    code = ""

    if "<thinking>" in response_text and "</thinking>" in response_text:
        start = response_text.index("<thinking>") + len("<thinking>")
        end = response_text.index("</thinking>")
        thinking = response_text[start:end].strip()

    if "<code>" in response_text and "</code>" in response_text:
        start = response_text.index("<code>") + len("<code>")
        end = response_text.index("</code>")
        code = response_text[start:end].strip()
    else:
        code = response_text

    if code.startswith("```"):
        lines = code.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        code = "\n".join(lines)

    return thinking, code


def list_gemini_models(api_key: str) -> List[str]:
    """Return available Gemini model IDs that support text generation."""
    _ensure_event_loop()
    client = genai.Client(api_key=api_key)

    available = []
    for model in client.models.list():
        model_name = getattr(model, "name", "")
        if model_name.startswith("models/"):
            model_name = model_name.replace("models/", "", 1)

        supported_methods = getattr(model, "supported_actions", None)
        if supported_methods is None:
            supported_methods = getattr(model, "supported_generation_methods", [])

        supports_generate = any(
            method in ("generateContent", "generate_content")
            for method in supported_methods
        )
        if supports_generate and model_name.startswith("gemini"):
            available.append(model_name)

    return sorted(set(available))

"""
Sandbox executor module.
Executes AI-generated Python code in an isolated namespace,
capturing stdout, stderr, and any generated figures.
The original DataFrame is NEVER modified — a deep copy is used.
"""

import sys
import io
import copy
import traceback
from typing import Any, Dict, Optional, Tuple

import pandas as pd
import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go


def _apply_plotly_theme(fig: go.Figure) -> go.Figure:
    """Apply a consistent dark theme to generated Plotly figures."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#050b16",
        plot_bgcolor="#0b1324",
        font=dict(color="#e9f1ff"),
        title_font=dict(color="#f8fbff", size=24),
        legend=dict(
            bgcolor="rgba(5, 11, 22, 0.75)",
            bordercolor="#1f2a44",
            borderwidth=1,
            font=dict(color="#e9f1ff"),
        ),
        margin=dict(l=24, r=24, t=72, b=36),
    )

    # Make cartesian axes match the dark palette.
    fig.update_xaxes(
        gridcolor="#233250",
        zerolinecolor="#2a3b60",
        linecolor="#2a3b60",
        tickfont=dict(color="#d7e5ff"),
        title_font=dict(color="#d7e5ff"),
    )
    fig.update_yaxes(
        gridcolor="#233250",
        zerolinecolor="#2a3b60",
        linecolor="#2a3b60",
        tickfont=dict(color="#d7e5ff"),
        title_font=dict(color="#d7e5ff"),
    )

    # Remove bright default table styling.
    fig.update_traces(
        selector=dict(type="table"),
        header=dict(
            fill_color="#11203d",
            line_color="#2c4268",
            font=dict(color="#f5f9ff", size=13),
        ),
        cells=dict(
            fill_color="#0a1429",
            line_color="#2c4268",
            font=dict(color="#dbe8ff", size=12),
        ),
    )

    return fig


def _safe_px_scatter(original_scatter, *args, **kwargs):
    """Wrap px.scatter to sanitize invalid marker-size values (e.g., NaN)."""
    size_arg = kwargs.get("size")
    if size_arg is None:
        return original_scatter(*args, **kwargs)

    # Resolve data_frame passed either positionally or by keyword.
    data_frame = kwargs.get("data_frame")
    if data_frame is None and args:
        possible_df = args[0]
        if isinstance(possible_df, pd.DataFrame):
            data_frame = possible_df

    # If size references a DataFrame column name, fill NaN and clamp negative sizes.
    if isinstance(size_arg, str) and isinstance(data_frame, pd.DataFrame) and size_arg in data_frame.columns:
        safe_df = data_frame.copy()
        numeric_size = pd.to_numeric(safe_df[size_arg], errors="coerce").fillna(0)
        safe_df[size_arg] = numeric_size.clip(lower=0)

        if "data_frame" in kwargs:
            kwargs["data_frame"] = safe_df
            return original_scatter(*args, **kwargs)

        if args and isinstance(args[0], pd.DataFrame):
            new_args = (safe_df, *args[1:])
            return original_scatter(*new_args, **kwargs)

    # If size is a list/array-like, sanitize values directly.
    if not isinstance(size_arg, str):
        try:
            size_series = pd.to_numeric(pd.Series(size_arg), errors="coerce").fillna(0)
            kwargs["size"] = size_series.clip(lower=0).tolist()
        except Exception:
            # Fall back to original input if sanitization fails.
            pass

    return original_scatter(*args, **kwargs)


class SandboxResult:
    """Container for the result of a sandboxed code execution."""

    def __init__(
        self,
        success: bool,
        stdout: str = "",
        stderr: str = "",
        dataframe: Optional[pd.DataFrame] = None,
        figures_matplotlib: Optional[list] = None,
        figures_plotly: Optional[list] = None,
        error: Optional[str] = None,
    ):
        self.success = success
        self.stdout = stdout
        self.stderr = stderr
        self.dataframe = dataframe
        self.figures_matplotlib = figures_matplotlib or []
        self.figures_plotly = figures_plotly or []
        self.error = error


def execute_in_sandbox(code: str, df: pd.DataFrame) -> SandboxResult:
    """
    Execute *code* against a **deep copy** of *df* inside a restricted namespace.

    Returns a SandboxResult with the (possibly modified) copy and any figures.
    The caller's original *df* is never touched.
    """
    # Deep-copy so the original data is never mutated
    df_copy = copy.deepcopy(df)

    # Capture stdout / stderr
    old_stdout, old_stderr = sys.stdout, sys.stderr
    sys.stdout = io.StringIO()
    sys.stderr = io.StringIO()

    # Close any pre-existing matplotlib figures to start clean
    plt.close("all")

    # Build a restricted namespace with common data-science imports
    sandbox_globals: Dict[str, Any] = {
        "__builtins__": __builtins__,
        "pd": pd,
        "plt": plt,
        "px": px,
        "go": go,
        "df": df_copy,
    }

    original_scatter = px.scatter
    px.scatter = lambda *a, **k: _safe_px_scatter(original_scatter, *a, **k)

    try:
        exec(compile(code, "<sandbox>", "exec"), sandbox_globals)

        # Retrieve the (possibly modified) DataFrame
        result_df = sandbox_globals.get("df", df_copy)
        if not isinstance(result_df, pd.DataFrame):
            result_df = df_copy

        # Collect matplotlib figures
        mat_figs = [plt.figure(num) for num in plt.get_fignums()]

        # Collect plotly figures stored in well-known variable names
        plotly_figs = []
        for key in ("fig", "figure", "chart"):
            obj = sandbox_globals.get(key)
            if obj is not None and isinstance(obj, go.Figure):
                plotly_figs.append(obj)
        # Also scan for any go.Figure in the namespace
        for val in sandbox_globals.values():
            if isinstance(val, go.Figure) and val not in plotly_figs:
                plotly_figs.append(val)

        # Normalize all plotly figures to a cohesive color scheme.
        plotly_figs = [_apply_plotly_theme(fig) for fig in plotly_figs]

        stdout_val = sys.stdout.getvalue()
        stderr_val = sys.stderr.getvalue()

        return SandboxResult(
            success=True,
            stdout=stdout_val,
            stderr=stderr_val,
            dataframe=result_df,
            figures_matplotlib=mat_figs,
            figures_plotly=plotly_figs,
        )

    except KeyError as e:
        err_msg = traceback.format_exc()
        available = list(df_copy.columns)
        err_msg += (
            f"\n\nAvailable columns in the DataFrame:\n{available}\n"
            f"The code referenced a column that does not exist. "
            f"Please rephrase your request using one of the available column names above."
        )
        stdout_val = sys.stdout.getvalue()
        stderr_val = sys.stderr.getvalue()
        return SandboxResult(
            success=False,
            stdout=stdout_val,
            stderr=stderr_val + "\n" + err_msg,
            dataframe=df_copy,
            error=err_msg,
        )
    except Exception:
        err_msg = traceback.format_exc()
        stdout_val = sys.stdout.getvalue()
        stderr_val = sys.stderr.getvalue()
        return SandboxResult(
            success=False,
            stdout=stdout_val,
            stderr=stderr_val + "\n" + err_msg,
            dataframe=df_copy,
            error=err_msg,
        )
    finally:
        px.scatter = original_scatter
        sys.stdout = old_stdout
        sys.stderr = old_stderr

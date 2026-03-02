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
        sys.stdout = old_stdout
        sys.stderr = old_stderr

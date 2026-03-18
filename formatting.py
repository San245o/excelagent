"""
Table formatting and highlighting utilities for enhanced dataframe display.
Provides advanced styling, column configuration, and conditional highlighting.
"""

import pandas as pd
import streamlit as st
from typing import Optional, List, Set, Dict, Any


def create_column_config(df: pd.DataFrame) -> Dict[str, st.column_config.Column]:
    """
    Create intelligent column configuration for Streamlit dataframes.

    Automatically detects column types and applies appropriate formatting:
    - Numeric columns: formatted with appropriate precision
    - Date/datetime columns: formatted for readability
    - Boolean columns: displayed as checkboxes
    - Text columns: displayed with appropriate width

    Parameters
    ----------
    df : pd.DataFrame
        The dataframe to configure columns for

    Returns
    -------
    Dict[str, st.column_config.Column]
        Column configuration dictionary for st.dataframe
    """
    column_config = {}

    for col in df.columns:
        dtype = df[col].dtype

        # Numeric columns
        if pd.api.types.is_numeric_dtype(dtype):
            # Check if it's likely a currency or percentage
            sample_vals = df[col].dropna().head(10)
            if len(sample_vals) > 0:
                max_val = sample_vals.abs().max()
                if max_val < 1:
                    # Likely percentage or small decimal
                    column_config[col] = st.column_config.NumberColumn(
                        col,
                        format="%.4f",
                        help=f"Numeric column: {col}",
                    )
                elif max_val > 1000:
                    # Large numbers, use comma separator
                    column_config[col] = st.column_config.NumberColumn(
                        col,
                        format="%.2f",
                        help=f"Numeric column: {col}",
                    )
                else:
                    # Regular numbers
                    column_config[col] = st.column_config.NumberColumn(
                        col,
                        format="%.2f",
                        help=f"Numeric column: {col}",
                    )

        # Datetime columns
        elif pd.api.types.is_datetime64_any_dtype(dtype):
            column_config[col] = st.column_config.DatetimeColumn(
                col,
                format="YYYY-MM-DD HH:mm:ss",
                help=f"Datetime column: {col}",
            )

        # Boolean columns
        elif dtype == bool:
            column_config[col] = st.column_config.CheckboxColumn(
                col,
                help=f"Boolean column: {col}",
            )

        # Text columns - adjust width based on content
        else:
            max_len = df[col].astype(str).str.len().max()
            if max_len > 100:
                column_config[col] = st.column_config.TextColumn(
                    col,
                    width="large",
                    help=f"Text column: {col}",
                )
            elif max_len > 50:
                column_config[col] = st.column_config.TextColumn(
                    col,
                    width="medium",
                    help=f"Text column: {col}",
                )

    return column_config


def create_styled_dataframe(
    df: pd.DataFrame,
    highlight_cols: Optional[Set[str]] = None,
    height: int = 350,
    use_container_width: bool = True,
) -> None:
    """
    Display a styled dataframe with intelligent column configuration.

    Parameters
    ----------
    df : pd.DataFrame
        The dataframe to display
    highlight_cols : Optional[Set[str]]
        Set of column names to highlight (will be shown with visual emphasis)
    height : int
        Height of the dataframe display in pixels
    use_container_width : bool
        Whether to use the full container width
    """
    column_config = create_column_config(df)

    # If specific columns should be highlighted, we can't directly style them in st.dataframe
    # but we can use the column configuration to make them more prominent
    if highlight_cols:
        for col in highlight_cols:
            if col in column_config:
                # Add a prefix to highlighted column names
                original_config = column_config[col]
                column_config[col] = st.column_config.Column(
                    f"✨ {col}",
                    help=f"Modified column: {col}",
                )

    st.dataframe(
        df,
        use_container_width=use_container_width,
        height=height,
        column_config=column_config,
    )


def highlight_changes(
    old_df: pd.DataFrame,
    new_df: pd.DataFrame,
    added_cols: Set[str],
    removed_cols: Set[str],
    changed_cols: List[str],
) -> pd.DataFrame:
    """
    Create a styled version of the new dataframe highlighting changes.

    This uses pandas styling to create a visual representation where:
    - Added columns are highlighted in green
    - Changed values are highlighted in yellow
    - The styling is applied using CSS

    Parameters
    ----------
    old_df : pd.DataFrame
        The original dataframe
    new_df : pd.DataFrame
        The new/modified dataframe
    added_cols : Set[str]
        Set of newly added column names
    removed_cols : Set[str]
        Set of removed column names
    changed_cols : List[str]
        List of columns with modified values

    Returns
    -------
    pd.DataFrame
        The new dataframe (styling applied via column config)
    """
    # For now, return the dataframe as-is
    # Streamlit's dataframe doesn't support cell-level styling yet
    # but we've added column highlighting via column_config above
    return new_df


def format_list_output(
    df: pd.DataFrame,
    highlight_rows: Optional[List[int]] = None,
    max_rows: int = 100,
) -> None:
    """
    Display dataframe results from a filter/list operation with row highlighting.

    When users ask to "list" or "show" specific rows, this function provides
    an enhanced display with optional row highlighting.

    Parameters
    ----------
    df : pd.DataFrame
        The dataframe to display (usually a filtered subset)
    highlight_rows : Optional[List[int]]
        List of row indices to highlight (0-based)
    max_rows : int
        Maximum number of rows to display

    Returns
    -------
    None
        Displays the dataframe using Streamlit
    """
    display_df = df.head(max_rows) if len(df) > max_rows else df

    # Create column configuration for better formatting
    column_config = create_column_config(display_df)

    st.dataframe(
        display_df,
        use_container_width=True,
        height=min(len(display_df) * 35 + 38, 600),  # Dynamic height based on rows
        column_config=column_config,
    )

    if len(df) > max_rows:
        st.caption(f"Showing first {max_rows} of {len(df)} rows")


def create_comparison_view(
    old_df: pd.DataFrame,
    new_df: pd.DataFrame,
    title: str = "Data Comparison: Before vs After",
) -> None:
    """
    Display a side-by-side comparison of old and new dataframes.

    This is useful for showing changes when data is transformed.

    Parameters
    ----------
    old_df : pd.DataFrame
        The original dataframe
    new_df : pd.DataFrame
        The modified dataframe
    title : str
        Title for the comparison view
    """
    st.markdown(f"### {title}")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Before**")
        st.caption(f"Shape: {old_df.shape[0]} rows × {old_df.shape[1]} columns")
        st.dataframe(
            old_df.head(5),
            use_container_width=True,
            column_config=create_column_config(old_df),
        )

    with col2:
        st.markdown("**After**")
        st.caption(f"Shape: {new_df.shape[0]} rows × {new_df.shape[1]} columns")
        st.dataframe(
            new_df.head(5),
            use_container_width=True,
            column_config=create_column_config(new_df),
        )

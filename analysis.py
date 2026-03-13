"""
Auto-analysis module for generating beautiful dashboards from data.
Automatically detects column types and creates appropriate visualizations.
"""

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import List, Dict, Tuple


def identify_numeric_cols(df: pd.DataFrame) -> List[str]:
    """Return list of numeric columns."""
    return df.select_dtypes(include=[np.number]).columns.tolist()


def identify_categorical_cols(df: pd.DataFrame) -> List[str]:
    """Return list of categorical columns (object dtype or low cardinality)."""
    cat_cols = []
    for col in df.columns:
        if df[col].dtype == "object" or df[col].nunique() <= 20:
            cat_cols.append(col)
    return cat_cols


def identify_datetime_cols(df: pd.DataFrame) -> List[str]:
    """Return list of datetime columns."""
    dt_cols = []
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            dt_cols.append(col)
    return dt_cols


def create_summary_stats(df: pd.DataFrame) -> go.Figure:
    """Create a summary statistics table."""
    numeric_cols = identify_numeric_cols(df)
    
    stats_data = {
        "Column": [],
        "Type": [],
        "Count": [],
        "Missing": [],
        "Mean": [],
        "Std": [],
        "Min": [],
        "Max": [],
    }
    
    for col in df.columns:
        stats_data["Column"].append(col)
        stats_data["Type"].append(str(df[col].dtype))
        stats_data["Count"].append(len(df[col]))
        stats_data["Missing"].append(df[col].isna().sum())
        
        if col in numeric_cols:
            stats_data["Mean"].append(f"{df[col].mean():.2f}")
            stats_data["Std"].append(f"{df[col].std():.2f}")
            stats_data["Min"].append(f"{df[col].min():.2f}")
            stats_data["Max"].append(f"{df[col].max():.2f}")
        else:
            stats_data["Mean"].append("N/A")
            stats_data["Std"].append("N/A")
            stats_data["Min"].append("N/A")
            stats_data["Max"].append("N/A")
    
    fig = go.Figure(
        data=[
            go.Table(
                header=dict(
                    values=list(stats_data.keys()),
                    fill_color="#1f77b4",
                    align="center",
                    font=dict(color="white", size=11),
                ),
                cells=dict(
                    values=[stats_data[k] for k in stats_data.keys()],
                    fill_color="#f0f2f6",
                    align="center",
                    font=dict(size=10),
                ),
            )
        ]
    )
    fig.update_layout(
        title="📊 Data Summary Statistics",
        height=400,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig


def create_correlation_heatmap(df: pd.DataFrame) -> go.Figure:
    """Create a correlation heatmap for numeric columns."""
    numeric_cols = identify_numeric_cols(df)
    
    if len(numeric_cols) < 2:
        # Not enough numeric columns
        return None
    
    corr_matrix = df[numeric_cols].corr()
    
    fig = go.Figure(
        data=go.Heatmap(
            z=corr_matrix.values,
            x=corr_matrix.columns,
            y=corr_matrix.columns,
            colorscale="RdBu",
            zmid=0,
            text=np.round(corr_matrix.values, 2),
            texttemplate="%{text}",
            textfont={"size": 10},
            colorbar=dict(title="Correlation"),
        )
    )
    fig.update_layout(
        title="🔥 Correlation Heatmap",
        height=500,
        width=600,
        margin=dict(l=100, r=20, t=50, b=100),
    )
    return fig


def create_distribution_plots(df: pd.DataFrame) -> List[go.Figure]:
    """Create distribution plots for numeric columns."""
    numeric_cols = identify_numeric_cols(df)
    figures = []
    
    for col in numeric_cols[:6]:  # Limit to 6 columns
        fig = go.Figure()
        
        # Histogram
        fig.add_trace(
            go.Histogram(
                x=df[col].dropna(),
                name="Distribution",
                nbinsx=30,
                marker_color="rgba(31, 119, 180, 0.7)",
                opacity=0.7,
            )
        )
        
        # Add KDE line (approximate with box)
        fig.add_trace(
            go.Box(
                x=df[col].dropna(),
                name="Box Plot",
                marker_color="rgba(255, 127, 14, 0.5)",
                y=[col] * len(df[col]),
                orientation="h",
                yaxis="y2",
            )
        )
        
        fig.update_layout(
            title=f"📈 Distribution: {col}",
            xaxis_title=col,
            yaxis_title="Frequency",
            height=300,
            showlegend=True,
            hovermode="x unified",
            margin=dict(l=50, r=20, t=50, b=40),
        )
        figures.append(fig)
    
    return figures


def create_categorical_plots(df: pd.DataFrame) -> List[go.Figure]:
    """Create bar charts for categorical columns."""
    cat_cols = identify_categorical_cols(df)
    figures = []
    
    for col in cat_cols[:5]:  # Limit to 5 columns
        value_counts = df[col].value_counts().head(15)
        
        fig = px.bar(
            x=value_counts.values,
            y=value_counts.index,
            orientation="h",
            labels={"x": "Frequency", "y": col},
            title=f"📊 {col} Distribution",
            color=value_counts.values,
            color_continuous_scale="Viridis",
        )
        fig.update_layout(
            height=300,
            margin=dict(l=150, r=20, t=50, b=40),
            showlegend=False,
        )
        figures.append(fig)
    
    return figures


def create_scatter_plots(df: pd.DataFrame) -> List[go.Figure]:
    """Create scatter plots for numeric column pairs."""
    numeric_cols = identify_numeric_cols(df)
    figures = []
    cat_cols = identify_categorical_cols(df)
    
    if len(numeric_cols) < 2:
        return figures
    
    # Create up to 3 scatter plots
    pairs = [
        (numeric_cols[0], numeric_cols[1]),
        (numeric_cols[0], numeric_cols[-1]) if len(numeric_cols) > 2 else None,
        (numeric_cols[1], numeric_cols[-1]) if len(numeric_cols) > 2 else None,
    ]
    
    for pair in pairs:
        if pair is None or pair[0] == pair[1]:
            continue
        
        color_col = cat_cols[0] if cat_cols else None
        
        fig = px.scatter(
            df,
            x=pair[0],
            y=pair[1],
            color=color_col,
            size_max=200,
            title=f"🔵 {pair[0]} vs {pair[1]}",
            hover_data={pair[0]: ":.2f", pair[1]: ":.2f"},
            opacity=0.7,
        )
        
        fig.update_layout(
            height=350,
            width=500,
            margin=dict(l=60, r=20, t=50, b=40),
        )
        figures.append(fig)
    
    return figures


def create_time_series_plots(df: pd.DataFrame) -> List[go.Figure]:
    """Create time series plots if datetime columns exist."""
    dt_cols = identify_datetime_cols(df)
    numeric_cols = identify_numeric_cols(df)
    figures = []
    
    if not dt_cols or not numeric_cols:
        return figures
    
    dt_col = dt_cols[0]
    
    for num_col in numeric_cols[:3]:  # Limit to 3 plots
        # Sort by datetime
        df_sorted = df.sort_values(dt_col)
        
        fig = px.line(
            df_sorted,
            x=dt_col,
            y=num_col,
            title=f"📈 {num_col} Over Time",
            markers=True,
        )
        
        fig.update_layout(
            height=300,
            margin=dict(l=50, r=20, t=50, b=40),
        )
        figures.append(fig)
    
    return figures


def create_missing_data_plot(df: pd.DataFrame) -> go.Figure:
    """Create a visualization of missing data."""
    missing_counts = df.isna().sum()
    missing_counts = missing_counts[missing_counts > 0].sort_values(ascending=True)
    
    if len(missing_counts) == 0:
        return None
    
    fig = px.bar(
        x=missing_counts.values,
        y=missing_counts.index,
        orientation="h",
        labels={"x": "Missing Count", "y": "Column"},
        title="❌ Missing Data",
        color=missing_counts.values,
        color_continuous_scale="Reds",
    )
    
    fig.update_layout(
        height=300,
        margin=dict(l=150, r=20, t=50, b=40),
        showlegend=False,
    )
    return fig


def generate_dashboard(df: pd.DataFrame) -> Dict:
    """
    Generate a complete dashboard with multiple visualizations.
    
    Returns a dictionary with:
    - summary: Summary stats as a figure
    - distributions: List of distribution plots
    - categoricals: List of categorical plots
    - scatters: List of scatter plots
    - correlation: Correlation heatmap (or None)
    - time_series: List of time series plots
    - missing: Missing data plot (or None)
    """
    
    dashboard = {
        "summary": create_summary_stats(df),
        "distributions": create_distribution_plots(df),
        "categoricals": create_categorical_plots(df),
        "scatters": create_scatter_plots(df),
        "correlation": create_correlation_heatmap(df),
        "time_series": create_time_series_plots(df),
        "missing": create_missing_data_plot(df),
    }
    
    return dashboard

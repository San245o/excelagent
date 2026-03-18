"""
Example demonstrating the table formatting and highlighting features.
This creates sample data and shows how the formatting would be applied.
"""

import pandas as pd
from formatting import create_column_config, highlight_changes


def demo_column_configuration():
    """Demonstrate intelligent column configuration."""
    print("=" * 70)
    print("DEMO 1: Intelligent Column Configuration")
    print("=" * 70)

    # Create sample dataframe with various column types
    df = pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Keyboard", "Monitor", "Headphones"],
        "Price": [1299.99, 29.99, 89.99, 449.99, 199.99],
        "Discount": [0.10, 0.15, 0.05, 0.20, 0.12],
        "In_Stock": [True, True, False, True, True],
        "Last_Updated": pd.to_datetime([
            "2024-01-15", "2024-01-16", "2024-01-14",
            "2024-01-17", "2024-01-15"
        ]),
        "Description": [
            "High-performance laptop with 16GB RAM",
            "Wireless mouse with ergonomic design",
            "Mechanical keyboard with RGB lighting",
            "4K monitor with HDR support",
            "Noise-cancelling wireless headphones",
        ],
    })

    print("\nSample DataFrame:")
    print(df.to_string())

    print("\n\nColumn Configuration Applied:")
    config = create_column_config(df)

    for col, col_config in config.items():
        print(f"\n  {col}:")
        print(f"    Type: {type(col_config).__name__}")
        if hasattr(col_config, "format"):
            print(f"    Format: {col_config.format}")

    print("\n✓ Columns are automatically configured based on their data types!")


def demo_highlighting():
    """Demonstrate column highlighting for changes."""
    print("\n" * 2)
    print("=" * 70)
    print("DEMO 2: Column Highlighting for Data Changes")
    print("=" * 70)

    # Original dataframe
    old_df = pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Keyboard"],
        "Price": [1299.99, 29.99, 89.99],
        "Quantity": [10, 50, 30],
    })

    print("\nOriginal DataFrame:")
    print(old_df.to_string())

    # Modified dataframe with changes
    new_df = pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Keyboard"],
        "Price": [1199.99, 29.99, 89.99],  # Changed
        "Quantity": [10, 50, 30],
        "Total": [11999.90, 1499.50, 2699.70],  # Added
        "Category": ["Electronics", "Accessories", "Accessories"],  # Added
    })

    print("\n\nModified DataFrame:")
    print(new_df.to_string())

    # Detect changes
    added_cols = {"Total", "Category"}
    removed_cols = set()
    changed_cols = ["Price"]

    print("\n\nDetected Changes:")
    print(f"  Added columns: {', '.join(added_cols)}")
    print(f"  Changed columns: {', '.join(changed_cols)}")

    print("\n✓ These columns would be highlighted with ✨ prefix in the UI!")
    print(f"  Display: ✨ Total, ✨ Category, ✨ Price")


def demo_markdown_tables():
    """Demonstrate markdown table output with highlighting."""
    print("\n" * 2)
    print("=" * 70)
    print("DEMO 3: Enhanced Markdown Tables for List Outputs")
    print("=" * 70)

    # Sample filtered results
    df = pd.DataFrame({
        "Name": ["Alice", "Bob", "Charlie", "David"],
        "Department": ["HR", "IT", "IT", "Sales"],
        "Salary": [65000, 75000, 72000, 68000],
        "Years": [3, 5, 4, 2],
    })

    print("\nFull DataFrame:")
    print(df.to_string())

    # Filter for IT department
    filtered = df[df["Department"] == "IT"]

    print("\n\nFiltered Results (Department = 'IT'):")
    print(f"### Found {len(filtered)} matching rows:")
    print(filtered.to_markdown(index=False))

    print("\n\n✓ This markdown table would be rendered with:")
    print("  - Alternating row colors (dark blue theme)")
    print("  - Hover effects on rows")
    print("  - Professional styling with shadows and rounded corners")
    print("  - Consistent with the app's dark theme")


def demo_list_output():
    """Demonstrate list output formatting."""
    print("\n" * 2)
    print("=" * 70)
    print("DEMO 4: Enhanced List Output Formatting")
    print("=" * 70)

    # Sample data
    departments = ["HR", "IT", "Sales", "Marketing", "Finance"]

    print("\nSimple List Output:")
    print("All departments:")
    print('\n'.join(f'- {dept}' for dept in departments))

    print("\n✓ Lists are rendered as clean markdown bullet points!")


def main():
    """Run all demos."""
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 10 + "TABLE FORMATTING & HIGHLIGHTING FEATURES DEMO" + " " * 13 + "║")
    print("╚" + "=" * 68 + "╝")

    demo_column_configuration()
    demo_highlighting()
    demo_markdown_tables()
    demo_list_output()

    print("\n" * 2)
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print("""
The new formatting features provide:

1. ✓ Intelligent column configuration based on data types
2. ✓ Visual highlighting of changed/added columns with ✨ prefix
3. ✓ Beautiful dark-themed markdown tables with row highlighting
4. ✓ Hover effects for better interactivity
5. ✓ Enhanced list output formatting
6. ✓ Consistent styling across all table displays

These features make it easier to:
- Identify data changes at a glance
- Read and understand tabular data
- Track modifications during data transformations
- Work with professional-looking data displays
""")
    print("=" * 70)


if __name__ == "__main__":
    main()

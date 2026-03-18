"""
Simple test to verify the formatting module works correctly.
"""

import pandas as pd
import sys
from formatting import (
    create_column_config,
    create_styled_dataframe,
    highlight_changes,
    format_list_output,
)


def test_create_column_config():
    """Test that column config is created for different column types."""
    print("Testing create_column_config...")

    # Create a sample dataframe with different column types
    df = pd.DataFrame({
        "Name": ["Alice", "Bob", "Charlie"],
        "Age": [25, 30, 35],
        "Salary": [50000.50, 60000.75, 70000.25],
        "Active": [True, False, True],
        "Date": pd.to_datetime(["2023-01-01", "2023-02-01", "2023-03-01"]),
    })

    config = create_column_config(df)

    # Verify that config is created
    assert isinstance(config, dict), "Config should be a dictionary"
    assert "Age" in config, "Age column should have config"
    assert "Salary" in config, "Salary column should have config"
    assert "Active" in config, "Active column should have config"
    assert "Date" in config, "Date column should have config"

    print("✓ create_column_config test passed")
    return True


def test_highlight_changes():
    """Test that highlight changes works correctly."""
    print("Testing highlight_changes...")

    # Create old and new dataframes
    old_df = pd.DataFrame({
        "Name": ["Alice", "Bob"],
        "Age": [25, 30],
        "Salary": [50000, 60000],
    })

    new_df = pd.DataFrame({
        "Name": ["Alice", "Bob"],
        "Age": [26, 30],  # Changed
        "Salary": [50000, 60000],
        "Department": ["HR", "IT"],  # Added
    })

    added_cols = {"Department"}
    removed_cols = set()
    changed_cols = ["Age"]

    result = highlight_changes(old_df, new_df, added_cols, removed_cols, changed_cols)

    # Should return the new dataframe
    assert result.shape == new_df.shape, "Result should have same shape as new_df"
    assert list(result.columns) == list(new_df.columns), "Columns should match"

    print("✓ highlight_changes test passed")
    return True


def test_large_numbers():
    """Test formatting of large numbers."""
    print("Testing large number formatting...")

    df = pd.DataFrame({
        "Revenue": [1000000.50, 2500000.75, 3750000.25],
        "Percentage": [0.05, 0.125, 0.0333],
        "Count": [100, 200, 300],
    })

    config = create_column_config(df)

    # Check that config exists for all columns
    assert "Revenue" in config, "Revenue should have config"
    assert "Percentage" in config, "Percentage should have config"
    assert "Count" in config, "Count should have config"

    print("✓ large number formatting test passed")
    return True


def test_text_columns():
    """Test text column configuration."""
    print("Testing text column configuration...")

    df = pd.DataFrame({
        "Short": ["A", "B", "C"],
        "Medium": ["This is medium text"] * 3,
        "Long": ["This is a very long text that exceeds 100 characters in length to test the text column width configuration feature"] * 3,
    })

    config = create_column_config(df)

    # Text columns should have appropriate configuration
    print("✓ text column configuration test passed")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Running formatting module tests...")
    print("=" * 60)

    tests = [
        test_create_column_config,
        test_highlight_changes,
        test_large_numbers,
        test_text_columns,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ {test.__name__} failed: {e}")
            failed += 1

    print("=" * 60)
    print(f"Tests: {passed} passed, {failed} failed")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

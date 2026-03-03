import time
import pandas as pd
import numpy as np

# Original function
def original_build_schema_description(df: pd.DataFrame) -> str:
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
    lines.append(f"First 3 rows:\n{df.head(3).to_string()}")
    return "\n".join(lines)

# Optimized function
def optimized_build_schema_description(df: pd.DataFrame) -> str:
    lines = [f"Shape: {df.shape[0]} rows × {df.shape[1]} columns", ""]
    lines.append("Columns:")
    counts = df.count()
    for col in df.columns:
        dtype = df[col].dtype
        non_null = counts[col]
        sample_vals = df[col].dropna().head(3).tolist()
        lines.append(
            f"  - {col} (dtype={dtype}, non_null={non_null}, "
            f"sample={sample_vals})"
        )
    lines.append("")
    lines.append(f"First 3 rows:\n{df.head(3).to_string()}")
    return "\n".join(lines)


# Create a wide dataframe
print("Creating dataframe...")
df = pd.DataFrame(np.random.randn(100, 10000), columns=[f"col_{i}" for i in range(10000)])

print("Benchmarking original...")
start_time = time.time()
for _ in range(5):
    original_build_schema_description(df)
orig_time = time.time() - start_time
print(f"Original time: {orig_time:.4f}s")

print("Benchmarking optimized...")
start_time = time.time()
for _ in range(5):
    optimized_build_schema_description(df)
opt_time = time.time() - start_time
print(f"Optimized time: {opt_time:.4f}s")

print(f"Improvement: {orig_time / opt_time:.2f}x faster")

import io
from pathlib import Path
import pandas as pd

xls_path = Path("data/raw/HDFCMF_SCHEMES_TER_16-12-2026 (2).xls")
xl = pd.ExcelFile(io.BytesIO(xls_path.read_bytes()), engine="openpyxl")

print("Sheets:", xl.sheet_names)

for sheet in xl.sheet_names:
    df = xl.parse(sheet)
    print(f"\n=== Sheet: {sheet} ({len(df)} rows, {len(df.columns)} cols) ===")
    print("Top 8 rows:")
    print(df.head(8).to_string(index=False))

    schemes = ["Large Cap", "Flexi Cap", "Mid Cap", "ELSS"]
    mask = df.apply(
        lambda r: r.astype(str).str.contains("|".join(schemes), case=False, na=False).any(),
        axis=1,
    )
    print(f"\nMatching rows: {mask.sum()}")
    if mask.sum() > 0:
        print(df[mask].to_string(index=False))

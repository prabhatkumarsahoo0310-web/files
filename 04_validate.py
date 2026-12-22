"""Step 4: compare the SQL answers with the Python answers."""
from pathlib import Path
import sys
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "outputs"
sql_file = OUT / "answers_sql.csv"
if not sql_file.exists():
    sys.exit("Export the final grid of 03_questions.sql to outputs/answers_sql.csv first.")

sql = pd.read_csv(sql_file)
py = pd.read_csv(OUT / "answers_python.csv")
both = sql.merge(py, on=["q", "metric"], how="outer", suffixes=("_sql", "_python"))
both["difference"] = (both["value_sql"] - both["value_python"]).abs()
both["match"] = both["difference"] <= 0.01   # allows rounding only; missing rows fail
both.to_csv(OUT / "validation.csv", index=False)
print(both.to_string(index=False))
print(f"\n{both['match'].sum()} of {len(both)} values match")
sys.exit(0 if both["match"].all() else 1)

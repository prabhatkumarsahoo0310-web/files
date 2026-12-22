# Zippto Night Owl
Should a 10-minute grocery app keep midnight-to-4 AM delivery? SQL + Python analysis of 16 weeks of orders (India AI Open, Round 2).

**Finding:** night orders lose ₹21.52 each after store cost, and the free-delivery lift fades from 36.6% to 0% in 8 weeks. See [the report](reports/final_report.md) and [the answer table](reports/answer_table.md).

## Structure
- `sql/` MySQL 8 scripts: load, clean, 12 questions
- `src/` Python: independent cleaning and answers, experiment analysis, validation
- `outputs/` results and charts
- `reports/` final report and answer table
- `data/` not committed; add the competition files here

## Run
1. Copy the dataset into `data/`.
2. In MySQL Workbench run `sql/01_load.sql` (edit the folder paths), `02_clean.sql`, `03_questions.sql`.
3. Export the last result grid to `outputs/answers_sql.csv`.
4. In a terminal:
```
pip install -r requirements.txt
python src/01_clean.py
python src/02_answers.py
python src/03_experiment.py
python src/04_validate.py
```

## Cleaning rules
Delivered orders only; one row per `order_id`; test orders removed; 13 city spellings mapped to 4; `legacy_pos` timestamps converted from UTC to IST; refunds joined to the original order.

# Step-by-step guide (beginner)

## Your question: one tool or separate? Connect them? Which first?
- **One folder for everything.** Open it in VS Code. Use MySQL Workbench only to run the SQL.
- **Jupyter is not needed.** Plain `.py` files in VS Code are easier to run and to show on GitHub.
- **No SQL-to-Python connection is needed.** Both read the same raw files and calculate separately. That avoids passwords and connector errors, and makes the comparison a real check.
- **Order, step by step:**
  1. SQL first: load the raw data, so you can look at it with simple queries.
  2. SQL: clean it (cities, time zone, duplicates, test orders).
  3. SQL: answer the 12 questions and export one CSV.
  4. Python second: clean the raw files again and answer the same questions.
  5. Python: compare the two sets of answers.
  6. Python: analyse the experiment, then read the report.
  7. GitHub last.

## 1. Install
MySQL Server 8 and MySQL Workbench, Python 3.10 or newer (tick "Add to PATH"), VS Code with the Python extension, and Git.

## 2. Folders
Download the project zip and extract it to `C:\zippto-night-owl`. Copy the 9 competition files into `C:\zippto-night-owl\data`.

```
zippto-night-owl/
  README.md  requirements.txt  .gitignore
  data/      the 9 competition files
  sql/       01_load.sql  02_clean.sql  03_questions.sql
  src/       01_clean.py  02_answers.py  03_experiment.py  04_validate.py
  outputs/   answers_sql.csv (you export), Python results, charts
  reports/   final_report.md  answer_table.md
```

## 3. SQL in Workbench
1. Edit your connection, open **Advanced**, and in **Others** add `OPT_LOCAL_INFILE=1`. Reconnect.
2. In Edit > Preferences > SQL Editor, set the read timeout to 600 seconds.
3. File > Open SQL Script > `sql/01_load.sql`. If your folder differs, change the 4 paths. Click the lightning icon. Expect **340249, 28, 42000, 24**.
4. Run `02_clean.sql`. Expect **316981**.
5. Run `03_questions.sql`. On the last result grid click **Export**, choose CSV, and save as `outputs/answers_sql.csv`.

Errors: "Loading local data is disabled" means step 1 or 3 was missed. "File not found" means a wrong path (use `/`).

## 4. Python in VS Code
File > Open Folder > `zippto-night-owl`, then Terminal > New Terminal:
```
pip install -r requirements.txt
python src/01_clean.py
python src/02_answers.py
python src/03_experiment.py
```
On Mac use `pip3` and `python3`.

## 5. Validate
```
python src/04_validate.py
```
You should see **24 of 24 values match**. It writes `outputs/validation.csv`.

By hand instead: open both answer CSVs side by side in Excel, sort by `q` then `metric`, and use `=ABS(C2-F2)<=0.01` (adjust cells to your layout).

If something differs, check in this order: row counts after cleaning, time zone, duplicates, then whether refunds use the order time.

Note: matching results show the two codes agree. They do not prove the assumptions are right, so read "Assumptions and limits" in the report.

## 6. Report
Read `reports/final_report.md` and rewrite it in your own words. Be ready to explain every number.

## 7. GitHub
1. Check the competition rules: public or private repo, whether data may be shared, and whether AI help must be declared. The data is excluded by `.gitignore`.
2. In VS Code open **Source Control** and click **Publish to GitHub**. Sign in and choose the repository type.
3. If asked for your name and email, run:
```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```
4. On GitHub, check that the README, report and charts open, that `answers_sql.csv` and `validation.csv` are there, and that the data files are not.
5. Submit the repository link. For a private repo, give the organisers access.

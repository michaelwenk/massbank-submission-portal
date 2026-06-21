from pathlib import Path
from app.massbank.record_generator import generate_records_from_csv

print("Running from:", Path.cwd())
print("CSV exists:", Path("test_data/MassBank_submission_test.csv").exists())


files = generate_records_from_csv(
    csv_path="test_data/MassBank_submission_test.csv",
    contributor="TEST",
    github_username="anjuraj15"
)

print(files)
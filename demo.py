from http import client
from urllib import response
from openai import OpenAI
import os
os.environ["MPLCONFIGDIR"] = os.path.join(os.getcwd(), "mpl_cache")
"""
student_marks_cli.py

Single-file CLI for Student Marks Analyzer.
- Uses only stdlib csv + optional matplotlib for charts.
- Rule-based improvement advisor included (no external API needed).
- Default input/output files are relative to script folder.
"""

import csv
from pathlib import Path
import sys

# -------------------------
# Configuration / Defaults
# -------------------------
INPUT_CSV = Path("data/marks_sample.csv")
OUTPUT_CSV = Path("data/marks_cleaned.csv")
CHART_DIR = Path("data/charts")
DEFAULT_MAX_MARKS = 100

# -------------------------
# Utilities
# -------------------------
def safe_float(x):
    try:
        return float(x)
    except Exception:
        return 0.0

def grade_from_percent(p):
    if p >= 90:
        return "S"
    elif p >= 80:
        return "A"
    elif p >= 70:
        return "B"
    elif p >= 60:
        return "C"
    elif p >= 50:
        return "D"
    else:
        return "E"

# -------------------------
# Data functions
# -------------------------
#(shreyas)
def load_csv(path: Path):
    if not path.exists():
        print(f"[ERROR] Input CSV not found at {path}")
        return [], []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    return rows, fieldnames
# gagan
def deduplicate_by_roll(rows, roll_field_candidates=("Rollno", "rollno", "Roll No", "RollNo")):
    seen = set()
    out = []
    for r in rows:
        rid = None
        for cand in roll_field_candidates:
            if cand in r and r[cand] != "":
                rid = r[cand]
                break
        # fallback to keep row if no roll id found
        if rid is None:
            out.append(r)
        else:
            if rid not in seen: 
                seen.add(rid)
                out.append(r)
    return out
# gagan
def detect_subject_columns(fieldnames):
    skip = {"Name", "name", "NAME", "Rollno", "rollno", "Roll No", "RollNo", "ROLLNO","combination","Combination","COMBINATION"}
    return [f for f in fieldnames if f not in skip]
#hrutik
def compute_marks(rows, subject_cols, max_marks_each):
    processed = []
    for r in rows:
        total = 0.0
        for s in subject_cols:
            total += safe_float(r.get(s, 0))
        avg = total / max(1, len(subject_cols))
        percent = (total / (max_marks_each * len(subject_cols))) * 100 if len(subject_cols) else 0.0
        percent = round(percent, 2)
        r_out = dict(r)  # copy to avoid mutating original, though ok
        r_out["Total"] = round(total, 2)
        r_out["Average"] = round(avg, 2)
        r_out["Percent(%)"] = percent
        r_out["Grade"] = grade_from_percent(percent)
        processed.append(r_out)
    # sort by percent desc (hrutik)
    processed.sort(key=lambda x: float(x.get("Percent(%)", 0)), reverse=True)
    return processed
#(gagan , anmol)
def write_output_csv(rows, original_fieldnames, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_fields = list(original_fieldnames) + ["Total", "Average", "Percent(%)", "Grade"]
    with out_path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=final_fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"[INFO] Output written to {out_path}")

# -------------------------
# CLI menu: marks operations (anmol / gagan)
# -------------------------
def marks_menu(out_rows):
    if not out_rows:
        print("[WARN] No processed records available. Run '1' (Load & Process) first.")
        return
    while True:
        print("\n========= MARKS MENU =========")
        print("1. Show everyone's marks")
        print("2. Show highest scorer")
        print("3. Show lowest scorer")
        print("4. Show Top 3 students")
        print("5. Show class average")
        print("6. Show full table (first 20 rows)")
        print("7. Back to main menu")
        print("==============================")
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            print("\n--- Everyone's Marks ---")
            for r in out_rows:
                name = r.get("Name") or r.get("name") or "Unknown"
                roll = r.get("Rollno") or r.get("rollno") or ""
                print(f"{name} ({roll}): {r.get('Percent(%)')}%  Grade: {r.get('Grade')}")
        elif choice == "2":
            highest = max(out_rows, key=lambda x: float(x["Percent(%)"]))
            name = highest.get("Name") or highest.get("name") or "Unknown"
            print("\n--- Highest Scorer ---")
            print(f"{name} ({highest.get('Rollno')}) : {highest.get('Percent(%)')}%  Grade: {highest.get('Grade')}")
        elif choice == "3":
            lowest = min(out_rows, key=lambda x: float(x["Percent(%)"]))
            name = lowest.get("Name") or lowest.get("name") or "Unknown"
            print("\n--- Lowest Scorer ---")
            print(f"{name} ({lowest.get('Rollno')}) : {lowest.get('Percent(%)')}%  Grade: {lowest.get('Grade')}")
        elif choice == "4":
            top3 = out_rows[:3]
            print("\n--- Top 3 Students ---")
            for i, r in enumerate(top3, start=1):
                name = r.get("Name") or r.get("name") or "Unknown"
                print(f"Rank {i}: {name} ({r.get('Rollno')}) - {r.get('Percent(%)')}%  Grade: {r.get('Grade')}")
        elif choice == "5":
            avg = sum(float(r["Percent(%)"]) for r in out_rows) / max(1, len(out_rows))
            avg = round(avg, 2)
            print(f"\n--- Class Average: {avg}% ---")
        elif choice == "6":
            print("\n--- Full Table (first 20) ---")
            for r in out_rows[:20]:
                print(r)
        elif choice == "7":
            break
        else:
            print("Invalid choice. Try again.")

# -------------------------
# Charts (optional) (anmol)
# -------------------------
def generate_charts(out_rows):
    try:
        import matplotlib.pyplot as plt
    except Exception:
        print("[WARN] matplotlib not installed. Install it (pip install matplotlib) to generate charts.")
        return
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    # Pie chart: grade distribution  (anmol)
    from collections import Counter
    grades = [r.get("Grade", "E") for r in out_rows]
    grade_counts = Counter(grades)
    labels = list(grade_counts.keys())
    sizes = [grade_counts[g] for g in labels]
    # Pie
    plt.figure()
    plt.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
    plt.axis("equal")
    pie_path = CHART_DIR / "grade_distribution.png"
    plt.title("Grade Distribution")
    plt.tight_layout()
    plt.savefig(pie_path)
    plt.close()
    print(f"[INFO] Saved pie chart → {pie_path}")

    # Bar chart: top 10 students marks (anmol)
    top_n = out_rows[:10]
    names = [r.get("Name") or r.get("name") or "" for r in top_n]
    marks = [float(r.get("Percent(%)", 0)) for r in top_n]
    plt.figure(figsize=(8,4))
    plt.bar(names, marks)
    plt.xticks(rotation=45, ha="right")
    plt.ylabel("Percent(%)")
    plt.title("Top 10 Students (by percent)")
    plt.tight_layout()
    bar_path = CHART_DIR / "top10_marks.png"
    plt.savefig(bar_path)
    plt.close()
    print(f"[INFO] Saved bar chart → {bar_path}")
def subject(sub):
    if sub == "Chemistry" or sub == "chemistry" or sub == "CHEMISTRY":
        return "Chemistry"
    elif sub == "Epd" or sub=="epd" or sub=="EPD":
        return "Electronic Principles and Device"
    elif sub == "Statics" or sub=="statics" or sub=="STATICS":
        return "Mechanics Statics"
    elif sub == "Python":
        return "Python programming"
    elif sub == "Maths" or sub=="maths" or sub=="MATHS":
        return "Engineering Mathematics"
    elif sub == "Constitution" or sub=="constitution" or sub=="CONSTITUTION":
        return "Constitution of India"
    else:
        return "No such subject found"

def main():
    rows = []
    fieldnames = []
    subject_cols = []
    processed = []

    while True:
        print("\n===============================")
        print("    Student Marks Analyzer     ")
        print("===============================")
        print("1. Load CSV & Process (clean, compute marks)")
        print("2. Marks menu (view highest/lowest/top/avg)")
        print("3. Save processed CSV")
        print("4. Generate charts (requires matplotlib)")
        print("5. Improvement advisor (rule-based)")
        print("6. Exit")
        print("===============================")
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            # Load CSV
            path_input = input(f"Enter CSV path (press Enter to use '{INPUT_CSV}'): ").strip()
            path = Path(path_input) if path_input else INPUT_CSV
            rows, fieldnames = load_csv(path)
            if not rows:
                continue
            rows = deduplicate_by_roll(rows)
            subject_cols = detect_subject_columns(fieldnames)
            if not subject_cols:
                print("[WARN] Could not detect subject columns automatically. Detected fields:")
                print(fieldnames)
                custom = input("Enter comma-separated subject column names: ").strip()
                subject_cols = [c.strip() for c in custom.split(",") if c.strip()]
            try:
                max_marks = int(input(f"Enter maximum marks per subject (default {DEFAULT_MAX_MARKS}): ").strip() or DEFAULT_MAX_MARKS)
            except ValueError:
                max_marks = DEFAULT_MAX_MARKS
            processed = compute_marks(rows, subject_cols, max_marks)
            print(f"[INFO] Processed {len(processed)} records. Subjects used: {subject_cols}")

        elif choice == "2":
            if not processed:
                print("[WARN] No processed data. Run option 1 first.")
                continue
            marks_menu(processed)

        elif choice == "3":
            if not processed:
                print("[WARN] No processed data to save. Run option 1 first.")
                continue
            out_path_input = input(f"Enter output CSV path (press Enter to use '{OUTPUT_CSV}'): ").strip()
            out_path = Path(out_path_input) if out_path_input else OUTPUT_CSV
            write_output_csv(processed, fieldnames, out_path)

        elif choice == "4":
            if not processed:
                print("[WARN] No processed data. Run option 1 first.")
                continue
            generate_charts(processed)

        elif choice == "5":
            if not processed:
                print("[WARN] No processed data. Run option 1 first.")
                continue
            # choose a student or show all below threshold
            subchoice = input("A) Advice for a student by Rollno  B) Advice for all below threshold (A/B): ").strip().lower()
            if subchoice == "a":
                rid = input("Enter student's Rollno: ").strip()
                found = None
                for r in processed:
                    if (r.get("Rollno") == rid) or (r.get("rollno") == rid):
                        found = r
                        break
                if not found:
                    print("[WARN] Student not found.")
                    continue
                subj = input("Enter subject name : ").strip() 
                score = float(found.get("Percent(%)", 0))
                # rule_based_advice(subj, score)
                client = OpenAI()
                query ="Consider if you are academic advisor and a student has subjects Chemistry,Electronic Principles and Device,Mechanics Statics,Python,Engineering Mathematics And Constitution of India ,Cyber Law and Professional  {} student scoring {}%".format("for",score)
                response = client.responses.create(
                            model="gpt-4.1-mini",
                            input=query
                )
                print("Result:")
                print(response.output_text)
            else:
                try:
                    threshold = float(input("Enter threshold percent (e.g., 50): ").strip() or "50")
                except ValueError:
                    threshold = 50.0
                below = [r for r in processed if float(r.get("Percent(%)", 0)) < threshold]
                if not below:
                    print("No students below threshold.")
                else:
                    print(f"Found {len(below)} students below {threshold}%")
                    for r in below:
                        name = r.get("Name") or r.get("name") or "Unknown"
                        print('''While giving Subject names use one of the following names exactly:

                                        >For Mechanics statics type subject as "Statics" or "statics" or "STATICS"
                                            
                                        >For Electronic Principles and Device type subject as "Epd" or "epd" or "EPD"
                                            
                                        >For Engineering Mathematics type subject as "Maths" or "maths" or "MATHS"
                                            
                                        >For Python type subject as "Python" or "python" or "PYTHON"
                                            
                                        >For Constitution of India,Cyber Law and Professional Ethics type subject as "Constitution" or "constitution" or "CONSTITUTION"
                                            
                                        >For Engineering Chemistry type subject as "Chemistry" or "chemistry" or "CHEMISTRY"''')
                        subj = input(f"Enter subject name for {name} (or press Enter for 'General'): ").strip() or "General"
                        score = float(r.get("Percent(%)", 0))
                        # rule_based_advice(subj, score)
                        client = OpenAI()
                        query ="Consider if you are academic advisor give advise for following subject{} {} student scoring {} marks".format(subject(subj),"for",score)
                        response = client.responses.create(
                            model="gpt-4.1-mini",
                            input=query
                        )
                        print("\n \nResult:\n")
                        print(response.output_text)

        elif choice == "6":
            print("Thank You!")
            break

        else:
            print("Invalid choice. Try again.")

if __name__ == "__main__":
    # ensure data folder exists and sample file guidance (hrutik , shreyas , gagan)
    if not INPUT_CSV.exists():
        print(f"[INFO] Sample input CSV not found at '{INPUT_CSV}'. Create it or provide your CSV when prompted.")
        Path("data").mkdir(parents=True, exist_ok=True)
        # create a tiny sample to help teammates run quickly
        sample = [
            {"Name": "Ananya", "Rollno": "1", "Math": "87", "Constitution": "78", "epd": "92", "Python": "85", "Chemistry": "92", "Statics": "80"},
            {"Name": "Rahul",  "Rollno": "2", "Math": "92", "Constitution": "81", "epd": "85", "Python": "90", "Chemistry": "94", "Statics": "82" },
            {"Name": "Meera",  "Rollno": "3", "Math": "76", "Constitution": "69", "epd": "71", "Python": "83", "Chemistry": "85", "Statics": "73"},
            {"Name": "Roshan", "Rollno": "4", "Math": "78", "Constitution": "80", "epd": "78", "Python": "92", "Chemistry": "70", "Statics": "75"},
            {"Name": "Mohan",  "Rollno": "5", "Math": "90", "Constitution": "85", "epd": "80", "Python": "95", "Chemistry": "83", "Statics": "84"},
            {"Name": "Manan",  "Rollno": "6", "Math": "85", "Constitution": "75", "epd": "84", "Python": "84", "Chemistry": "96", "Statics": "81"},
            {"Name": "Aryan",  "Rollno": "7", "Math": "80", "Constitution": "76", "epd": "72", "Python": "88", "Chemistry": "84", "Statics": "78"},
            {"Name": "Aditi",  "Rollno": "8", "Math": "74", "Constitution": "90", "epd": "90", "Python": "91", "Chemistry": "93", "Statics": "69"},
            {"Name": "Diya",   "Rollno": "9", "Math": "76", "Constitution": "88", "epd": "76", "Python": "79", "Chemistry": "80", "Statics": "72"},
            {"Name": "Shreya", "Rollno": "10","Math": "88", "Constitution": "84", "epd": "87", "Python": "81", "Chemistry": "89", "Statics": "83"},
        ]
        sample_fields = ["Name", "Rollno", "Math", "English", "Science"]
        with INPUT_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=sample_fields)
            w.writeheader()
            w.writerows(sample)
        print(f"[INFO] Wrote sample CSV to {INPUT_CSV}")

main()
import subprocess
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

def run(script):
    print(f"\n========== RUNNING {script} ==========", flush=True)
    subprocess.run([sys.executable, script], check=True)

def main():
    load_dotenv(Path(".env"))
    run("main.py")
    run("main_phase3.py")
    run("final_validation.py")
    run("cost_report.py")
    # Google Sheets is optional; upload only when configured and credentials exist.
    if os.getenv("GOOGLE_SPREADSHEET_ID", "").strip() and Path(os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/service_account.json")).exists():
        run("upload_to_sheets.py")
    else:
        print("\nGoogle Sheets upload skipped (optional configuration not complete).")
    print("\nWORKFLOW COMPLETED SUCCESSFULLY")

if __name__ == "__main__":
    main()

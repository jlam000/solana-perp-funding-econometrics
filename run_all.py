import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    "scripts/02_build_panel.py",
    "scripts/03_econometrics.py",
    "scripts/04_robustness.py",
    "scripts/05_full_diagnostics.py",
    "scripts/09_deepen_journal_analysis.py",
    "scripts/06_make_figures.py",
    "scripts/07_export_paper.py",
]

def main():
    for rel in SCRIPTS:
        script_path = ROOT / rel
        print(f"\n{'='*60}\nRunning {rel}\n{'='*60}")
        res = subprocess.run([sys.executable, str(script_path)], cwd=str(ROOT))
        if res.returncode != 0:
            raise SystemExit(f"Failed on {rel} with exit code {res.returncode}")
    print("\nAll replication scripts completed successfully.")

if __name__ == "__main__":
    main()

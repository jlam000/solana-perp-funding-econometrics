import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(ROOT_DIR, "data", "processed")
FIG_DIR = os.path.join(ROOT_DIR, "figures")
PAPER_DIR = os.path.join(ROOT_DIR, "paper")
PRIVATE_DIR = os.path.join(ROOT_DIR, "_private")

for _d in (RAW_DIR, PROCESSED_DIR, FIG_DIR, PAPER_DIR):
    os.makedirs(_d, exist_ok=True)

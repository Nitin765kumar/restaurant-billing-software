"""
Entry point for Restaurant Billing app.
Run:  python app.py
"""

import os
import sys
from tkinter import Tk

# Ensure local packages import correctly
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Create required folders
os.makedirs(os.path.join(BASE_DIR, "db"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)

from ui.main_ui import BillingApp  # noqa: E402


def main():
    root = Tk()
    app = BillingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

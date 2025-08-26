1. #  Restaurant Billing System

A desktop-based Restaurant Billing Application built with **Python**, featuring a clean **Tkinter UI**, **SQLite** backend, and powerful billing capabilities.

---

##  Features
- **User Authentication** — Login system to secure access for cashiers/admins.
- **Table-based Billing** — Supports multiple tables and takeaway orders.
- **GST & Discount Calculations** — Apply discounts and GST (5%) easily.
- **Auto-save Transactions** — Bills are saved into both SQLite DB and a CSV (`sales_report.csv`).
- **PDF Bill Export** — Bills can be saved or shared as PDF using ReportLab.
- **Live Clock Display** — Real-time clock in the interface for convenience.

---

##  Installation

1. **Clone the Repo**  
   ```bash
   git clone https://github.com/Nitin765kumar/restaurant-billing-software.git
   cd restaurant-billing-software

2. Create & Activate Virtual Environment

python -m venv venv
.\venv\Scripts\activate       # Windows
source venv/bin/activate      # macOS / Linux

3. Install Dependencies

pip install -r requirements.txt

4. Uses -

python app.py

5. Folder Structure -
restaurant-billing-software/
├── app.py
├── ui/
│   └── main_ui.py
├── utils/
│   ├── db_utils.py
│   └── export_utils.py
├── data/
│   └── sales_report.csv
├── requirements.txt
└── README.md

6. Project Summary -

| Module                | Functionality                                  |
| --------------------- | ---------------------------------------------- |
| **db\_utils.py**      | Handles SQLite database interactions           |
| **main\_ui.py**       | User interface controls, cart & billing logic  |
| **export\_utils.py**  | Manages bill-to-PDF exports                    |
| **sales\_report.csv** | Sales log (auto-generated from billing events) |

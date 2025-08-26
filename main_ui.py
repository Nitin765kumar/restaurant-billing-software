import os
import csv
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from utils.export_utils import export_bill_to_pdf


from utils.db_utils import init_db, save_sale
from utils.calculator import safe_eval

# ---------- Paths ----------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MENU_CSV = os.path.join(PROJECT_ROOT, "data", "menu.csv")
DB_PATH = os.path.join(PROJECT_ROOT, "db", "restaurant.db")
SALES_CSV = os.path.join(PROJECT_ROOT, "data", "sales_report.csv")
DRAFT_DIR = os.path.join(PROJECT_ROOT, "data", "drafts")

# ---------- Auto-backup interval (ms) ----------
AUTO_BACKUP_MS = 30_000  # 30 seconds


# ---------- Helpers ----------
def load_menu(path: str):
    items = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            first = f.readline()
            has_header = "item" in first.lower() and "price" in first.lower()
            f.seek(0)
            rdr = csv.reader(f)
            if has_header:
                next(rdr, None)
            for row in rdr:
                if len(row) >= 2:
                    name = row[0].strip()
                    try:
                        price = float(row[1])
                        items.append((name, price))
                    except ValueError:
                        pass
    if not items:
        items = [
            ("Burger", 50.0), ("Pizza", 120.0), ("Pasta", 100.0),
            ("Coke", 30.0), ("Fries", 20.0),
            ("Paneer Butter Masala", 180.0),
            ("Dal Tadka", 120.0), ("Tandoori Roti", 15.0),
        ]
    return items


# ---------- App ----------
class BillingApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Restaurant Billing Software")
        self.root.geometry("1300x780")
        self.root.minsize(1100, 700)
        self.root.configure(bg="#F6F7FB")

        init_db(DB_PATH)
        self.menu_items = load_menu(MENU_CSV)

        # State that survives between tables
        self.apply_gst = tk.BooleanVar(value=True)
        self.discount_pct = tk.DoubleVar(value=0.0)
        self.payment_mode = tk.StringVar(value="Cash")

        # Per-table carts (simple dine-in table management)
        self.table_names = ["Table 1", "Table 2", "Table 3", "Takeaway"]
        self.carts = {t: {} for t in self.table_names}
        self.active_table = tk.StringVar(value=self.table_names[0])

        # Build UI (after login)
        self.root.withdraw()
        self._build_login()

    # ---------- Login ----------
    def _build_login(self):
        self.login_win = tk.Toplevel(self.root)
        self.login_win.title("Login - Restaurant Billing")
        self.login_win.geometry("360x220+450+220")
        self.login_win.resizable(False, False)
        self.login_win.configure(bg="white")
        self.login_win.grab_set()

        tk.Label(self.login_win, text="Restaurant Billing Login",
                 font=("Segoe UI", 14, "bold"), bg="white").pack(pady=(16, 6))

        wrap = tk.Frame(self.login_win, bg="white")
        wrap.pack(fill="x", padx=18, pady=6)

        tk.Label(wrap, text="Username", bg="white").grid(row=0, column=0, sticky="w")
        self._u = tk.StringVar()
        tk.Entry(wrap, textvariable=self._u).grid(row=1, column=0, sticky="ew")

        tk.Label(wrap, text="Password", bg="white").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self._p = tk.StringVar()
        tk.Entry(wrap, textvariable=self._p, show="*").grid(row=3, column=0, sticky="ew")

        wrap.grid_columnconfigure(0, weight=1)

        btns = tk.Frame(self.login_win, bg="white")
        btns.pack(fill="x", padx=18, pady=10)
        tk.Button(btns, text="Login", bg="#198754", fg="white", width=10,
                  command=self._attempt_login).pack(side="left")
        tk.Button(btns, text="Exit", bg="#dc3545", fg="white", width=10,
                  command=self.root.quit).pack(side="right")

        tk.Label(self.login_win, text="Default: admin / admin", bg="white",
                 fg="#6c757d").pack(pady=(2, 0))

    def _attempt_login(self):
        if (self._u.get().strip(), self._p.get().strip()) == ("admin", "admin"):
            self.login_win.destroy()
            self._build_main_ui()
            self.root.deiconify()
        else:
            messagebox.showerror("Login failed", "Invalid username or password.")

    # ---------- Main UI ----------
    def _build_main_ui(self):
        # Topbar
        top = tk.Frame(self.root, bg="#0f2740", height=56)
        top.pack(side="top", fill="x")
        tk.Label(top, text="Restaurant Billing Software", bg="#0f2740",
                 fg="white", font=("Segoe UI", 20, "bold")).pack(side="left", padx=16)

        # Table tabs + clock
        tabs = tk.Frame(top, bg="#0f2740")
        tabs.pack(side="right", padx=12)
        for t in self.table_names:
            tk.Radiobutton(
                tabs, text=t, value=t, variable=self.active_table,
                indicatoron=False, selectcolor="#198754",
                bg="#0f2740", fg="white", activebackground="#0f2740",
                relief="ridge", padx=10, pady=4,
                command=self._refresh_cart_view
            ).pack(side="left", padx=4)

        self.clock = tk.Label(top, text="", bg="#0f2740", fg="white",
                              font=("Segoe UI", 11))
        self.clock.pack(side="right", padx=(8, 16))
        self._tick()

        # Main grid container
        main = tk.Frame(self.root, bg="#F6F7FB", padx=12, pady=10)
        main.pack(fill="both", expand=True)

        # Uniform columns for perfect alignment
        for c in (0, 1, 2):
            main.grid_columnconfigure(c, weight=1, uniform="col")
        main.grid_rowconfigure(0, weight=3)   # top row
        main.grid_rowconfigure(1, weight=2)   # bottom row (bill summary)

        # ----- Left: Menu -----
        lf = tk.LabelFrame(main, text="Menu Items", font=("Segoe UI", 12, "bold"),
                           bg="white", padx=8, pady=8)
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))
        lf.grid_rowconfigure(0, weight=1)
        lf.grid_columnconfigure(0, weight=1)

        self.menu_tree = ttk.Treeview(lf, show="headings", columns=("item", "price"))
        self.menu_tree.heading("item", text="Item")
        self.menu_tree.heading("price", text="Price (₹)")
        self.menu_tree.column("item", width=200, anchor="w")
        self.menu_tree.column("price", width=80, anchor="e")
        self.menu_tree.grid(row=0, column=0, sticky="nsew")
        mscroll = ttk.Scrollbar(lf, orient="vertical", command=self.menu_tree.yview)
        self.menu_tree.configure(yscroll=mscroll.set)
        mscroll.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        for n, p in self.menu_items:
            self.menu_tree.insert("", "end", values=(n, f"{p:.2f}"))

        ctrl = tk.Frame(lf, bg="white")
        ctrl.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ctrl.grid_columnconfigure(5, weight=1)
        tk.Label(ctrl, text="Qty:", bg="white").grid(row=0, column=0, sticky="w")
        self.qty_var = tk.IntVar(value=1)
        tk.Spinbox(ctrl, from_=1, to=50, textvariable=self.qty_var,
                   width=5).grid(row=0, column=1, padx=(6, 12))
        tk.Button(ctrl, text="Add", bg="#0d6efd", fg="white",
                  command=self._add_selected).grid(row=0, column=2)
        tk.Button(ctrl, text="Clear", bg="#dc3545", fg="white",
                  command=self._clear_cart).grid(row=0, column=3, padx=6)
        tk.Button(ctrl, text="Exit", bg="#fd7e14", fg="black",
                  command=self.root.quit).grid(row=0, column=4)
        # Demo menu
        dmb = tk.Menubutton(ctrl, text="Load Demo ▾", relief="raised")
        demo = tk.Menu(dmb, tearoff=0)
        demo.add_command(label="Multiple items", command=lambda: self._load_demo(0))
        demo.add_command(label="GST only", command=lambda: self._load_demo(1))
        demo.add_command(label="GST + Discount", command=lambda: self._load_demo(2))
        demo.add_command(label="UPI sample", command=lambda: self._load_demo(3))
        dmb.configure(menu=demo)
        dmb.grid(row=0, column=5, sticky="e")

        # ----- Center: Cart -----
        cf = tk.LabelFrame(main, text="Cart", font=("Segoe UI", 12, "bold"),
                           bg="white", padx=8, pady=8)
        cf.grid(row=0, column=1, sticky="nsew", padx=8, pady=(0, 8))
        cf.grid_rowconfigure(0, weight=1)
        cf.grid_columnconfigure(0, weight=1)

        self.cart_tree = ttk.Treeview(cf, show="headings",
                                      columns=("item", "qty", "price", "total"))
        for col, text, w, anc in [
            ("item", "Item", 240, "w"),
            ("qty", "Qty", 60, "center"),
            ("price", "Price (₹)", 90, "e"),
            ("total", "Total (₹)", 100, "e"),
        ]:
            self.cart_tree.heading(col, text=text)
            self.cart_tree.column(col, width=w, anchor=anc)
        self.cart_tree.grid(row=0, column=0, sticky="nsew")
        cscroll = ttk.Scrollbar(cf, orient="vertical", command=self.cart_tree.yview)
        self.cart_tree.configure(yscroll=cscroll.set)
        cscroll.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        # ----- Right: Calculator + Billing Options (fills height) -----
        rf = tk.Frame(main, bg="#F6F7FB")
        rf.grid(row=0, column=2, sticky="nsew", padx=(8, 0), pady=(0, 8))
        rf.grid_rowconfigure(0, weight=0)
        rf.grid_rowconfigure(1, weight=1)
        rf.grid_columnconfigure(0, weight=1)

        calc = tk.LabelFrame(rf, text="Calculator", font=("Segoe UI", 12, "bold"),
                             bg="white", padx=8, pady=8)
        calc.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        for i in range(4):
            calc.grid_columnconfigure(i, weight=1)

        self.calc_entry = tk.Entry(calc, font=("Segoe UI", 14),
                                   justify="right", bd=3, relief="sunken")
        self.calc_entry.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 8))

        keypad = [
            ("7", 1, 0), ("8", 1, 1), ("9", 1, 2), ("/", 1, 3),
            ("4", 2, 0), ("5", 2, 1), ("6", 2, 2), ("*", 2, 3),
            ("1", 3, 0), ("2", 3, 1), ("3", 3, 2), ("-", 3, 3),
            ("0", 4, 0), (".", 4, 1), ("=", 4, 2), ("+", 4, 3),
            ("AC", 5, 0), ("DEL", 5, 1)
        ]
        for txt, r, c in keypad:
            tk.Button(calc, text=txt, font=("Segoe UI", 11, "bold"),
                      command=lambda t=txt: self._calc_press(t)).grid(
                row=r, column=c, sticky="nsew", padx=6, pady=6
            )

        options = tk.LabelFrame(rf, text="Billing Options", font=("Segoe UI", 12, "bold"),
                                bg="white", padx=10, pady=10)
        options.grid(row=1, column=0, sticky="nsew")
        for c in (0, 1, 2):
            options.grid_columnconfigure(c, weight=1)

        tk.Checkbutton(options, text="Apply GST (5%)", variable=self.apply_gst,
                       bg="white").grid(row=0, column=0, sticky="w")
        tk.Label(options, text="Discount %:", bg="white").grid(row=0, column=1, sticky="e")
        tk.Entry(options, textvariable=self.discount_pct, width=8).grid(row=0, column=2, sticky="w")

        tk.Label(options, text="Payment:", bg="white").grid(row=1, column=0, sticky="w", pady=(8, 0))
        tk.Radiobutton(options, text="Cash", variable=self.payment_mode, value="Cash",
                       bg="white").grid(row=1, column=1, sticky="w", pady=(8, 0))
        tk.Radiobutton(options, text="UPI", variable=self.payment_mode, value="UPI",
                       bg="white").grid(row=1, column=2, sticky="w", pady=(8, 0))

        # ----- Bottom: Bill Summary (full width) -----
        bf = tk.LabelFrame(main, text="BILL SUMMARY", font=("Segoe UI", 14, "bold"),
                           bg="white", padx=8, pady=8)
        bf.grid(row=1, column=0, columnspan=3, sticky="nsew")
        bf.grid_rowconfigure(0, weight=1)
        bf.grid_columnconfigure(0, weight=1)

        self.bill_text = tk.Text(bf, height=10, wrap="word", font=("Consolas", 11), bg="#fffef6")
        self.bill_text.grid(row=0, column=0, sticky="nsew")
        bscroll = ttk.Scrollbar(bf, orient="vertical", command=self.bill_text.yview)
        self.bill_text.configure(yscroll=bscroll.set)
        bscroll.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        btns = tk.Frame(bf, bg="white")
        btns.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        for i in range(5):
            btns.grid_columnconfigure(i, weight=1)

        tk.Button(btns, text="Generate Bill", bg="#6f42c1", fg="white",
                  font=("Segoe UI", 11, "bold"), command=self._generate_bill)\
            .grid(row=0, column=0, sticky="ew", padx=6)
        tk.Button(btns, text="Save Bill", bg="#20c997", fg="white",
                  font=("Segoe UI", 11, "bold"), command=self._save_bill)\
            .grid(row=0, column=1, sticky="ew", padx=6)
        tk.Button(btns, text="Print", bg="#0d6efd", fg="white",
                  font=("Segoe UI", 11, "bold"), command=self._print_bill)\
            .grid(row=0, column=2, sticky="ew", padx=6)
        tk.Button(btns, text="Clear Bill", bg="#dc3545", fg="white",
                  font=("Segoe UI", 11, "bold"), command=lambda: self.bill_text.delete("1.0", "end"))\
            .grid(row=0, column=3, sticky="ew", padx=6)
        tk.Button(btns, text="Exit", bg="#fd7e14", fg="black",
                  font=("Segoe UI", 11, "bold"), command=self.root.quit)\
            .grid(row=0, column=4, sticky="ew", padx=6)

        self._refresh_cart_view()
        self._welcome_bill()

        # ensure data directories
        os.makedirs(os.path.dirname(SALES_CSV), exist_ok=True)
        os.makedirs(DRAFT_DIR, exist_ok=True)
        # start auto-backup timer
        self._schedule_auto_backup()

    # ---------- Calculator ----------
    def _calc_press(self, t: str):
        if t == "AC":
            self.calc_entry.delete(0, "end")
        elif t == "DEL":
            cur = self.calc_entry.get()
            self.calc_entry.delete(0, "end")
            self.calc_entry.insert(0, cur[:-1])
        elif t == "=":
            expr = self.calc_entry.get().strip()
            ok, val = safe_eval(expr)
            if ok:
                self.calc_entry.delete(0, "end")
                self.calc_entry.insert(0, str(val))
            else:
                messagebox.showerror("Calc Error", "Invalid expression")
        else:
            self.calc_entry.insert("end", t)

    # ---------- Cart actions ----------
    def _active_cart(self):
        return self.carts[self.active_table.get()]

    def _add_selected(self):
        sel = self.menu_tree.selection()
        if not sel:
            messagebox.showwarning("Select item", "Please select a menu item")
            return
        name, price = self.menu_tree.item(sel[0], "values")
        price = float(price)
        try:
            qty = int(self.qty_var.get())
            qty = max(1, qty)
        except Exception:
            qty = 1

        cart = self._active_cart()
        cart[name] = {"price": price, "qty": cart.get(name, {"qty": 0})["qty"] + qty}
        self._refresh_cart_view()

    def _clear_cart(self):
        if messagebox.askyesno("Confirm", f"Clear items for {self.active_table.get()}?"):
            self.carts[self.active_table.get()] = {}
            self._refresh_cart_view()
            self._welcome_bill()

    def _refresh_cart_view(self):
        # populate tree for current table
        for iid in self.cart_tree.get_children():
            self.cart_tree.delete(iid)
        for name, d in self._active_cart().items():
            total = d["price"] * d["qty"]
            self.cart_tree.insert("", "end",
                                  values=(name, d["qty"], f"{d['price']:.2f}", f"{total:.2f}"))

    # ---------- Billing ----------
    def _welcome_bill(self):
        self.bill_text.delete("1.0", "end")
        self.bill_text.insert("end", "\tWelcome to Restaurant\n")
        self.bill_text.insert("end", "-" * 48 + "\n")

    def _generate_bill(self):
        cart = self._active_cart()
        if not cart:
            messagebox.showwarning("Empty", "Cart is empty.")
            return

        self._welcome_bill()
        subtotal = 0.0
        self.bill_text.insert("end", f"{'Item':18} {'Qty':>3} {'Price':>10} {'Total':>10}\n")
        self.bill_text.insert("end", "-" * 48 + "\n")
        for name, d in cart.items():
            line = d["price"] * d["qty"]
            subtotal += line
            self.bill_text.insert("end", f"{name:18} {d['qty']:>3} {d['price']:>10.2f} {line:>10.2f}\n")

        disc = float(self.discount_pct.get() or 0.0)
        disc_amt = subtotal * (disc / 100.0)
        after_disc = max(0.0, subtotal - disc_amt)
        gst_amt = after_disc * 0.05 if self.apply_gst.get() else 0.0
        grand = after_disc + gst_amt

        self.bill_text.insert("end", "-" * 48 + "\n")
        self.bill_text.insert("end", f"{'Subtotal':>33} {subtotal:>10.2f}\n")
        if disc_amt > 0:
            self.bill_text.insert("end", f"Discount {disc:.1f}%{'>':>22} -{disc_amt:>9.2f}\n")
        if self.apply_gst.get():
            self.bill_text.insert("end", f"{'GST (5%)':>33} +{gst_amt:>9.2f}\n")
        self.bill_text.insert("end", f"{'Grand Total':>33} {grand:>10.2f}\n")
        self.bill_text.insert("end", "-" * 48 + "\n")

        # Save sale in DB
        bill_meta = {
            "table": self.active_table.get(),
            "payment": self.payment_mode.get(),
            "subtotal": round(subtotal, 2),
            "discount_pct": round(disc, 2),
            "gst_applied": int(self.apply_gst.get()),
            "total": round(grand, 2),
        }
        save_sale(DB_PATH, bill_meta, cart)

        # --- Auto-save to CSV (append) ---
        try:
            os.makedirs(os.path.dirname(SALES_CSV), exist_ok=True)
            file_exists = os.path.exists(SALES_CSV)
            with open(SALES_CSV, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["DateTime", "Table", "Payment", "Subtotal",
                                     "Discount%", "GSTApplied(0/1)", "Total"])
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    bill_meta["table"],
                    bill_meta["payment"],
                    bill_meta["subtotal"],
                    bill_meta["discount_pct"],
                    bill_meta["gst_applied"],
                    bill_meta["total"],
                ])
        except Exception as e:
            messagebox.showerror("Auto-Save Error", f"Could not save sales report:\n{e}")

    def _save_bill(self):
        txt = self.bill_text.get("1.0", "end").strip()
        if not txt:
            messagebox.showwarning("Nothing to save", "Generate bill first.")
            return
        fname = f"Bill_{datetime.now():%Y%m%d_%H%M%S}.txt"
        path = filedialog.asksaveasfilename(
            title="Save Bill", defaultextension=".txt",
            initialfile=fname, filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(txt)
            messagebox.showinfo("Saved", f"Bill saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    def _print_bill(self):
        # Simple Windows print (best-effort). Others: user can open the saved file and print.
        txt = self.bill_text.get("1.0", "end").strip()
        if not txt:
            messagebox.showwarning("Nothing to print", "Generate bill first.")
            return
        tmp = os.path.join(PROJECT_ROOT, f"_tmp_print_{datetime.now():%H%M%S}.txt")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(txt)
            if os.name == "nt":
                os.startfile(tmp, "print")
                messagebox.showinfo("Print", "Sent to default printer.")
            else:
                messagebox.showinfo("Print", f"Saved to {tmp}. Please print manually.")
        except Exception as e:
            messagebox.showerror("Print Error", str(e))
            export_bill_to_pdf(bill_meta, cart)


    # ---------- Demos ----------
    def _load_demo(self, idx: int):
        cart = {}
        if idx == 0:
            cart = {"Burger": {"price": 50.0, "qty": 2},
                    "Pasta": {"price": 100.0, "qty": 1},
                    "Coke": {"price": 30.0, "qty": 2}}
            self.apply_gst.set(True); self.discount_pct.set(0.0); self.payment_mode.set("Cash")
        elif idx == 1:
            cart = {"Pizza": {"price": 120.0, "qty": 1},
                    "Fries": {"price": 20.0, "qty": 2}}
            self.apply_gst.set(True); self.discount_pct.set(0.0); self.payment_mode.set("Cash")
        elif idx == 2:
            cart = {"Paneer Butter Masala": {"price": 180.0, "qty": 2},
                    "Tandoori Roti": {"price": 15.0, "qty": 6}}
            self.apply_gst.set(True); self.discount_pct.set(10.0); self.payment_mode.set("Cash")
        elif idx == 3:
            cart = {"Dal Tadka": {"price": 120.0, "qty": 1},
                    "Coke": {"price": 30.0, "qty": 1}}
            self.apply_gst.set(True); self.discount_pct.set(5.0); self.payment_mode.set("UPI")
        self.carts[self.active_table.get()] = cart
        self._refresh_cart_view()

    # ---------- Clock ----------
    def _tick(self):
        self.clock.config(text=datetime.now().strftime("%H:%M:%S"))
        self.root.after(1000, self._tick)

    # ---------- Auto-backup (draft) ----------
    def _schedule_auto_backup(self):
        self.root.after(AUTO_BACKUP_MS, self._auto_backup)

    def _auto_backup(self):
        try:
            os.makedirs(DRAFT_DIR, exist_ok=True)
            txt = self.bill_text.get("1.0", "end").strip()
            if txt:  # only if something is written
                active = self.active_table.get().replace(" ", "_")
                fname = f"{active}_draft.txt"
                path = os.path.join(DRAFT_DIR, fname)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f"# Draft saved at {datetime.now():%Y-%m-%d %H:%M:%S}\n\n")
                    f.write(txt)
        except Exception as e:
            # silent fail but inform once
            print("Auto-backup error:", e)
        finally:
            self._schedule_auto_backup()


# ---------- Launcher ----------
if __name__ == "__main__":
    root = tk.Tk()
    app = BillingApp(root)
    root.mainloop()

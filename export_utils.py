from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from datetime import datetime

def export_bill_to_pdf(bill_meta, cart, filename="bill_demo.pdf"):
    c = canvas.Canvas(filename, pagesize=A4)
    width, height = A4

    # Title
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width/2, height-50, "Restaurant Bill")

    # Bill Metadata
    c.setFont("Helvetica", 12)
    y = height - 100
    for key, value in bill_meta.items():
        c.drawString(50, y, f"{key}: {value}")
        y -= 20

    # Table header
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Item")
    c.drawString(200, y, "Qty")
    c.drawString(250, y, "Price")
    y -= 20

    # Cart items
    c.setFont("Helvetica", 12)
    for item, (qty, price) in cart.items():
        c.drawString(50, y, item)
        c.drawString(200, y, str(qty))
        c.drawString(250, y, f"{price:.2f}")
        y -= 20

    c.save()
    print("✅ PDF bill generated: bill_demo.pdf")


# --- DEMO Run ---
if __name__ == "__main__":
    bill_meta = {
        "Date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Table": "T1",
        "Payment": "Cash",
        "Subtotal": 500,
        "Discount %": 10,
        "GST": "Yes",
        "Total": 472.5
    }

    cart = {
        "Paneer Butter Masala": (2, 240),
        "Roti": (5, 125),
        "Pepsi": (2, 70)
    }

    export_bill_to_pdf(bill_meta, cart)

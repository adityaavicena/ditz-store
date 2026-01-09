from flask import Flask, render_template, request, redirect, send_file
import sqlite3
from datetime import datetime
import random
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import os

app = Flask(__name__)
NAMA_TOKO = "DITZ STORE"

# ================= DATABASE =================
def get_db():
    return sqlite3.connect("toko.db")

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS produk (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nama TEXT,
        harga INTEGER,
        stok INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice TEXT,
        tanggal TEXT,
        total INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice TEXT,
        produk TEXT,
        harga INTEGER,
        qty INTEGER,
        subtotal INTEGER
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ================= ROUTES =================

@app.route("/")
def index():
    conn = get_db()
    c = conn.cursor()
    produk = c.execute("SELECT * FROM produk").fetchall()
    conn.close()
    return render_template("index.html", produk=produk, toko=NAMA_TOKO)

@app.route("/produk")
def produk():
    conn = get_db()
    c = conn.cursor()
    data = c.execute("SELECT * FROM produk").fetchall()
    conn.close()
    return render_template("produk.html", data=data, toko=NAMA_TOKO)

@app.route("/add_produk", methods=["POST"])
def add_produk():
    nama = request.form["nama"]
    harga = int(request.form["harga"])
    stok = int(request.form["stok"])

    conn = get_db()
    c = conn.cursor()
    c.execute("INSERT INTO produk VALUES (NULL,?,?,?)", (nama, harga, stok))
    conn.commit()
    conn.close()
    return redirect("/produk")

@app.route("/kasir", methods=["POST"])
def kasir():
    items = request.form.getlist("produk_id")
    qtys = request.form.getlist("qty")

    invoice = f"INV-{random.randint(10000,99999)}"
    tanggal = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    conn = get_db()
    c = conn.cursor()

    total = 0

    for i in range(len(items)):
        pid = int(items[i])
        qty = int(qtys[i])

        if qty <= 0:
            continue

        p = c.execute("SELECT nama,harga,stok FROM produk WHERE id=?", (pid,)).fetchone()
        if not p:
            continue

        nama, harga, stok = p

        if stok < qty:
            continue

        subtotal = harga * qty
        total += subtotal

        c.execute("INSERT INTO items VALUES (NULL,?,?,?,?,?)",
                  (invoice, nama, harga, qty, subtotal))

        c.execute("UPDATE produk SET stok = stok - ? WHERE id=?", (qty, pid))

    if total == 0:
        conn.close()
        return redirect("/")

    c.execute("INSERT INTO invoices VALUES (NULL,?,?,?)", (invoice, tanggal, total))

    conn.commit()
    conn.close()

    return redirect(f"/cetak/{invoice}")

# ================= CETAK PDF =================
@app.route("/cetak/<inv>")
def cetak(inv):
    conn = get_db()
    c = conn.cursor()

    items = c.execute("SELECT produk,harga,qty,subtotal FROM items WHERE invoice=?", (inv,)).fetchall()
    data = c.execute("SELECT tanggal,total FROM invoices WHERE invoice=?", (inv,)).fetchone()
    conn.close()

    if not data:
        return "Invoice tidak ditemukan"

    tanggal, total = data

    if not os.path.exists("invoices"):
        os.makedirs("invoices")

    file_path = f"invoices/{inv}.pdf"

    pdf = canvas.Canvas(file_path, pagesize=A4)
    w, h = A4

    # ===== HEADER =====
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(50, h-50, NAMA_TOKO)

    # Logo
    try:
        pdf.drawImage("static/logo.png", w-150, h-90, width=80, height=80, mask='auto')
    except:
        pass

    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, h-80, f"Invoice : {inv}")
    pdf.drawString(50, h-95, f"Tanggal : {tanggal}")

    pdf.line(50, h-110, w-50, h-110)

    # ===== TABLE HEADER =====
    y = h - 140
    pdf.setFont("Helvetica-Bold", 10)

    pdf.drawString(60, y, "No")
    pdf.drawString(100, y, "Nama Produk")
    pdf.drawString(300, y, "Harga")
    pdf.drawString(370, y, "Qty")
    pdf.drawString(420, y, "Subtotal")

    pdf.line(50, y-5, w-50, y-5)

    # ===== TABLE CONTENT =====
    pdf.setFont("Helvetica", 10)
    y -= 25

    no = 1
    for item in items:
        nama, harga, qty, subtotal = item

        pdf.drawString(60, y, str(no))
        pdf.drawString(100, y, nama[:25])
        pdf.drawString(300, y, f"Rp {harga:,}".replace(",", "."))
        pdf.drawString(370, y, str(qty))
        pdf.drawString(420, y, f"Rp {subtotal:,}".replace(",", "."))

        y -= 20
        no += 1

        if y < 100:
            pdf.showPage()
            y = h - 100

    # ===== TOTAL =====
    pdf.line(300, y-10, w-50, y-10)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(300, y-30, "TOTAL:")
    pdf.drawString(420, y-30, f"Rp {total:,}".replace(",", "."))

    # ===== FOOTER =====
    pdf.setFont("Helvetica-Oblique", 10)
    pdf.drawString(50, 80, "Terima kasih sudah berbelanja di " + NAMA_TOKO)
    pdf.drawString(50, 65, "Barang yang sudah dibeli tidak dapat dikembalikan.")

    pdf.save()

    return send_file(file_path, as_attachment=True)

# ================= HISTORY =================
@app.route("/history")
def history():
    conn = get_db()
    c = conn.cursor()
    data = c.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("history.html", data=data, toko=NAMA_TOKO)

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    conn = get_db()
    c = conn.cursor()
    total = c.execute("SELECT SUM(total) FROM invoices").fetchone()[0]
    jumlah = c.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    conn.close()
    return render_template("dashboard.html", total=total or 0, jumlah=jumlah, toko=NAMA_TOKO)

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True, port=5050)

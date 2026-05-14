# 💍 Girvi Manager

Web-based Girvi (Pawn Loan) Management System built with Python Flask + SQLite.

---

## 📋 Features

- ✅ Customer management with per-customer interest rates
- ✅ Girvi loan entry with auto Girvi Number (GRV-YYYY-XXXX)
- ✅ Month-based loan duration (1–36 months)
- ✅ Real-time outstanding calculator (principal + interest)
- ✅ Partial payment with interest-first adjustment
- ✅ Full redemption
- ✅ 2-copy slip print on entry (Customer + Pouch)
- ✅ Redemption receipt print
- ✅ Overdue auto-flagging
- ✅ Search by Girvi No / Customer Name
- ✅ Dashboard with key stats
- ✅ Settings — shop name, address, defaults

---

## 🚀 Setup & Run

### Windows

```bash
# 1. Install Python (https://python.org)
# 2. Open Command Prompt in this folder

pip install -r requirements.txt
python app.py
```

Then open browser: **http://localhost:5000**

### Android (Termux)

```bash
pkg update && pkg install python
pip install flask python-dateutil
python app.py
```

Then open browser: **http://localhost:5000**

---

## 📁 File Structure

```
girvi_app/
├── app.py               ← Main Flask app
├── girvi.db             ← SQLite database (auto-created)
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── customers.html
│   ├── new_girvi.html
│   ├── loans.html
│   ├── loan_detail.html
│   └── settings.html
└── static/
    ├── css/style.css
    └── js/main.js
```

---

## 🖨️ Printing

- Slips print in 72mm thermal format (fits thermal printer)
- Use browser print → select your thermal printer
- A5 paper also works — slips print side by side

---

## 📝 First Time Setup

1. Go to **Settings** → Enter your shop name, address, phone
2. Go to **Customers** → Add your first customer
3. Go to **New Girvi** → Enter loan details → Print 2 slips

---

## 💰 Interest Calculation

```
Daily Interest = (Principal × Rate%) / 30
Total Interest = Daily Interest × Days Elapsed
Total Payable  = Principal + Total Interest

Partial Payment → Interest adjusted first, then Principal
```

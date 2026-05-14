from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
import sqlite3
import os
import hashlib
import secrets
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
DB_PATH = os.path.join(os.path.dirname(__file__), 'girvi.db')

# ─────────────────────────────────────────────
# DB HELPERS
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT UNIQUE NOT NULL,
            password   TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS customers (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            naam          TEXT NOT NULL,
            father_name   TEXT,
            phone         TEXT,
            aadhaar       TEXT,
            address       TEXT,
            interest_rate REAL NOT NULL DEFAULT 3.0,
            created_at    TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS girvi_loans (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            girvi_number   TEXT UNIQUE NOT NULL,
            customer_id    INTEGER NOT NULL REFERENCES customers(id),
            loan_amount    REAL NOT NULL,
            interest_rate  REAL NOT NULL,
            loan_date      TEXT NOT NULL,
            duration_months INTEGER NOT NULL DEFAULT 3,
            due_date       TEXT NOT NULL,
            status         TEXT NOT NULL DEFAULT 'ACTIVE',
            item_type      TEXT,
            metal          TEXT,
            purity         TEXT,
            weight         REAL,
            pieces         INTEGER DEFAULT 1,
            description    TEXT,
            created_at     TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS payments (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id            INTEGER NOT NULL REFERENCES girvi_loans(id),
            payment_date       TEXT NOT NULL,
            amount_paid        REAL NOT NULL,
            interest_adjusted  REAL NOT NULL DEFAULT 0,
            principal_adjusted REAL NOT NULL DEFAULT 0,
            remarks            TEXT,
            created_at         TEXT DEFAULT (datetime('now','localtime'))
        );

        INSERT OR IGNORE INTO settings VALUES ('shop_name',    'Aapki Jewellery Shop');
        INSERT OR IGNORE INTO settings VALUES ('shop_address', 'Shop Address, City');
        INSERT OR IGNORE INTO settings VALUES ('shop_phone',   '9800000000');
        INSERT OR IGNORE INTO settings VALUES ('default_interest_rate', '3.0');
        INSERT OR IGNORE INTO settings VALUES ('default_duration_months', '3');
        """)
    # Create default admin if no users exist
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()['c']
        if count == 0:
            pwd_hash = hashlib.sha256('admin123'.encode()).hexdigest()
            conn.execute("INSERT INTO users (username, password) VALUES (?,?)", ('admin', pwd_hash))

def get_setting(key):
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row['value'] if row else None

def next_girvi_number():
    year = datetime.now().year
    prefix = f"GRV-{year}-"
    with get_db() as conn:
        row = conn.execute(
            "SELECT girvi_number FROM girvi_loans WHERE girvi_number LIKE ? ORDER BY id DESC LIMIT 1",
            (prefix + '%',)
        ).fetchone()
    if row:
        last_num = int(row['girvi_number'].split('-')[-1])
        return f"{prefix}{last_num+1:04d}"
    return f"{prefix}0001"

def calc_outstanding(loan_id, as_of_date=None):
    """Returns dict with principal, interest, total, days"""
    if as_of_date is None:
        as_of_date = date.today()
    elif isinstance(as_of_date, str):
        as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()

    with get_db() as conn:
        loan = conn.execute("SELECT * FROM girvi_loans WHERE id=?", (loan_id,)).fetchone()
        payments = conn.execute(
            "SELECT * FROM payments WHERE loan_id=? ORDER BY payment_date", (loan_id,)
        ).fetchall()

    if not loan:
        return None

    loan_date = datetime.strptime(loan['loan_date'], '%Y-%m-%d').date()
    rate = loan['interest_rate']
    principal = loan['loan_amount']
    daily_rate = rate / 30 / 100

    # Replay all payments to get current principal
    running_principal = loan['loan_amount']
    for p in payments:
        running_principal -= p['principal_adjusted']

    # Interest from loan_date to today
    days = (as_of_date - loan_date).days

    # Recalculate interest accounting for payments
    interest_accrued = 0.0
    prev_date = loan_date
    current_principal = loan['loan_amount']

    for p in payments:
        pdate = datetime.strptime(p['payment_date'], '%Y-%m-%d').date()
        d = (pdate - prev_date).days
        interest_accrued += current_principal * daily_rate * d
        interest_accrued -= p['interest_adjusted']
        if interest_accrued < 0:
            interest_accrued = 0
        current_principal -= p['principal_adjusted']
        prev_date = pdate

    # From last payment to today
    d = (as_of_date - prev_date).days
    interest_accrued += current_principal * daily_rate * d

    total = current_principal + interest_accrued
    return {
        'principal': round(current_principal, 2),
        'interest': round(interest_accrued, 2),
        'total': round(total, 2),
        'days': days,
        'daily_rate': daily_rate
    }

# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username=? AND password=?", (username, pwd_hash)
            ).fetchone()
        if user:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid username or password'
    return render_template('login.html', error=error, shop_name=get_setting('shop_name') or 'Girvi Manager')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/settings/change-password', methods=['POST'])
@login_required
def change_password():
    data = request.json
    old_hash = hashlib.sha256(data['old_password'].encode()).hexdigest()
    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (session['username'], old_hash)
        ).fetchone()
    if not user:
        return jsonify({'success': False, 'error': 'Current password incorrect'})
    new_hash = hashlib.sha256(data['new_password'].encode()).hexdigest()
    with get_db() as conn:
        conn.execute("UPDATE users SET password=? WHERE username=?", (new_hash, session['username']))
    return jsonify({'success': True})

@app.route('/settings/add-user', methods=['POST'])
@login_required
def add_user():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    if not username or not password:
        return jsonify({'success': False, 'error': 'Username and password required'})
    pwd_hash = hashlib.sha256(password.encode()).hexdigest()
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO users (username, password) VALUES (?,?)", (username, pwd_hash))
        return jsonify({'success': True})
    except:
        return jsonify({'success': False, 'error': 'Username already exists'})

@app.route('/settings/users')
@login_required
def get_users():
    with get_db() as conn:
        users = conn.execute("SELECT id, username, created_at FROM users").fetchall()
    return jsonify([dict(u) for u in users])

@app.route('/settings/delete-user/<int:uid>', methods=['POST'])
@login_required
def delete_user(uid):
    with get_db() as conn:
        conn.execute("DELETE FROM users WHERE id=? AND username != ?", (uid, session['username']))
    return jsonify({'success': True})

# ─────────────────────────────────────────────
# ROUTES — DASHBOARD
# ─────────────────────────────────────────────
@app.route('/')
@login_required
def dashboard():
    with get_db() as conn:
        active = conn.execute("SELECT COUNT(*) as c FROM girvi_loans WHERE status='ACTIVE'").fetchone()['c']
        overdue = conn.execute("SELECT COUNT(*) as c FROM girvi_loans WHERE status='OVERDUE'").fetchone()['c']
        redeemed_today = conn.execute(
            "SELECT COUNT(*) as c FROM girvi_loans WHERE status='REDEEMED' AND DATE(created_at)=DATE('now','localtime')"
        ).fetchone()['c']
        today_collection = conn.execute(
            "SELECT COALESCE(SUM(amount_paid),0) as s FROM payments WHERE DATE(payment_date)=DATE('now','localtime')"
        ).fetchone()['s']

        recent_loans = conn.execute("""
            SELECT gl.*, c.naam, c.phone FROM girvi_loans gl
            JOIN customers c ON c.id=gl.customer_id
            ORDER BY gl.id DESC LIMIT 5
        """).fetchall()

    # Check overdue
    today_str = date.today().isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE girvi_loans SET status='OVERDUE' WHERE status='ACTIVE' AND due_date < ?",
            (today_str,)
        )

    settings = {
        'shop_name': get_setting('shop_name'),
        'shop_address': get_setting('shop_address'),
    }
    return render_template('dashboard.html',
        active=active, overdue=overdue,
        redeemed_today=redeemed_today,
        today_collection=today_collection,
        recent_loans=recent_loans,
        settings=settings
    )

# ─────────────────────────────────────────────
# ROUTES — CUSTOMERS
# ─────────────────────────────────────────────
@app.route('/customers')
@login_required
def customers():
    q = request.args.get('q', '')
    with get_db() as conn:
        if q:
            rows = conn.execute(
                "SELECT * FROM customers WHERE naam LIKE ? OR phone LIKE ? ORDER BY naam",
                (f'%{q}%', f'%{q}%')
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM customers ORDER BY naam").fetchall()
    return render_template('customers.html', customers=rows, q=q,
                           settings={'shop_name': get_setting('shop_name')})

@app.route('/customers/add', methods=['POST'])
@login_required
def add_customer():
    data = request.json
    with get_db() as conn:
        conn.execute("""
            INSERT INTO customers (naam, father_name, phone, aadhaar, address, interest_rate)
            VALUES (?,?,?,?,?,?)
        """, (data['naam'], data.get('father_name',''), data.get('phone',''), data.get('aadhaar',''),
              data.get('address',''), float(data.get('interest_rate', 3.0))))
    return jsonify({'success': True})

@app.route('/customers/<int:cid>', methods=['GET'])
@login_required
def get_customer(cid):
    with get_db() as conn:
        c = conn.execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone()
        loans = conn.execute("""
            SELECT * FROM girvi_loans WHERE customer_id=? ORDER BY id DESC
        """, (cid,)).fetchall()
    if not c:
        return jsonify({'error': 'Not found'}), 404
    loans_data = []
    for l in loans:
        out = calc_outstanding(l['id'])
        loans_data.append({**dict(l), 'outstanding': out['total'] if out else 0})
    return jsonify({'customer': dict(c), 'loans': loans_data})

@app.route('/customers/<int:cid>/edit', methods=['POST'])
@login_required
def edit_customer(cid):
    data = request.json
    with get_db() as conn:
        conn.execute("""
            UPDATE customers SET naam=?, father_name=?, phone=?, aadhaar=?, address=?, interest_rate=?
            WHERE id=?
        """, (data['naam'], data.get('father_name',''), data.get('phone',''), data.get('aadhaar',''),
              data.get('address',''), float(data.get('interest_rate', 3.0)), cid))
    return jsonify({'success': True})

@app.route('/api/customers/search')
@login_required
def api_customer_search():
    q = request.args.get('q', '')
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, naam, phone, interest_rate FROM customers WHERE naam LIKE ? OR phone LIKE ? LIMIT 10",
            (f'%{q}%', f'%{q}%')
        ).fetchall()
    return jsonify([dict(r) for r in rows])

# ─────────────────────────────────────────────
# ROUTES — GIRVI LOANS
# ─────────────────────────────────────────────
@app.route('/loans')
@login_required
def loans():
    status = request.args.get('status', 'ALL')
    q = request.args.get('q', '')
    with get_db() as conn:
        base = """
            SELECT gl.*, c.naam, c.phone FROM girvi_loans gl
            JOIN customers c ON c.id=gl.customer_id
            WHERE 1=1
        """
        params = []
        if status != 'ALL':
            base += " AND gl.status=?"
            params.append(status)
        if q:
            base += " AND (gl.girvi_number LIKE ? OR c.naam LIKE ?)"
            params += [f'%{q}%', f'%{q}%']
        base += " ORDER BY gl.id DESC"
        rows = conn.execute(base, params).fetchall()

    loans_data = []
    for l in rows:
        out = calc_outstanding(l['id'])
        loans_data.append({**dict(l), 'outstanding': out['total'] if out else 0})

    return render_template('loans.html', loans=loans_data, status=status, q=q,
                           settings={'shop_name': get_setting('shop_name')})

@app.route('/loans/new', methods=['GET'])
@login_required
def new_loan():

    default_rate = get_setting('default_interest_rate') or '3.0'
    default_dur  = get_setting('default_duration_months') or '3'
    girvi_no = next_girvi_number()
    return render_template('new_girvi.html',
        girvi_number=girvi_no,
        default_rate=default_rate,
        default_dur=default_dur,
        today=date.today().isoformat(),
        settings={'shop_name': get_setting('shop_name')}
    )

@app.route('/loans/new', methods=['POST'])
@login_required
def create_loan():
    data = request.json
    loan_date = datetime.strptime(data['loan_date'], '%Y-%m-%d').date()
    duration  = int(data['duration_months'])
    due_date  = loan_date + relativedelta(months=duration)
    girvi_no  = next_girvi_number()

    with get_db() as conn:
        conn.execute("""
            INSERT INTO girvi_loans
            (girvi_number, customer_id, loan_amount, interest_rate, loan_date,
             duration_months, due_date, status, item_type, metal, purity,
             weight, pieces, description)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            girvi_no,
            int(data['customer_id']),
            float(data['loan_amount']),
            float(data['interest_rate']),
            data['loan_date'],
            duration,
            due_date.isoformat(),
            'ACTIVE',
            data.get('item_type',''),
            data.get('metal',''),
            data.get('purity',''),
            float(data.get('weight', 0)),
            int(data.get('pieces', 1)),
            data.get('description','')
        ))
        loan_id = conn.execute("SELECT last_insert_rowid() as id").fetchone()['id']

    return jsonify({'success': True, 'loan_id': loan_id, 'girvi_number': girvi_no})

@app.route('/loans/<int:lid>')
@login_required
def loan_detail(lid):
    with get_db() as conn:
        loan = conn.execute("""
            SELECT gl.*, c.naam, c.father_name, c.phone, c.aadhaar, c.address
            FROM girvi_loans gl JOIN customers c ON c.id=gl.customer_id
            WHERE gl.id=?
        """, (lid,)).fetchone()
        payments = conn.execute(
            "SELECT * FROM payments WHERE loan_id=? ORDER BY payment_date", (lid,)
        ).fetchall()
    if not loan:
        return "Not found", 404
    out = calc_outstanding(lid)
    shop = {
        'name': get_setting('shop_name'),
        'address': get_setting('shop_address'),
        'phone': get_setting('shop_phone'),
    }
    return render_template('loan_detail.html',
        loan=dict(loan), payments=[dict(p) for p in payments],
        outstanding=out, today=date.today().isoformat(),
        shop=shop, settings={'shop_name': get_setting('shop_name')}
    )

@app.route('/loans/<int:lid>/outstanding')
@login_required
def get_outstanding(lid):

    as_of = request.args.get('date', date.today().isoformat())
    out = calc_outstanding(lid, as_of)
    return jsonify(out)

@app.route('/loans/<int:lid>/payment', methods=['POST'])
@login_required
def add_payment(lid):
    data = request.json
    amount = float(data['amount'])
    out = calc_outstanding(lid)

    # Adjust interest first, then principal
    int_adj = min(amount, out['interest'])
    prin_adj = amount - int_adj

    with get_db() as conn:
        conn.execute("""
            INSERT INTO payments (loan_id, payment_date, amount_paid,
                interest_adjusted, principal_adjusted, remarks)
            VALUES (?,?,?,?,?,?)
        """, (lid, data['payment_date'], amount, int_adj, prin_adj,
              data.get('remarks', '')))

    # Check if fully redeemed
    new_out = calc_outstanding(lid)
    if new_out['total'] <= 0.5:
        with get_db() as conn:
            conn.execute("UPDATE girvi_loans SET status='REDEEMED' WHERE id=?", (lid,))
        return jsonify({'success': True, 'redeemed': True, 'outstanding': new_out})

    return jsonify({'success': True, 'redeemed': False, 'outstanding': new_out})

@app.route('/loans/<int:lid>/redeem', methods=['POST'])
@login_required
def redeem_loan(lid):
    data = request.json
    out = calc_outstanding(lid)
    amount = out['total']

    with get_db() as conn:
        conn.execute("""
            INSERT INTO payments (loan_id, payment_date, amount_paid,
                interest_adjusted, principal_adjusted, remarks)
            VALUES (?,?,?,?,?,?)
        """, (lid, data['payment_date'], amount,
              out['interest'], out['principal'], 'Full Redemption'))
        conn.execute("UPDATE girvi_loans SET status='REDEEMED' WHERE id=?", (lid,))

    return jsonify({'success': True})

# ─────────────────────────────────────────────
# ROUTES — PRINT DATA
# ─────────────────────────────────────────────
@app.route('/loans/<int:lid>/slip-data')
@login_required
def slip_data(lid):
    with get_db() as conn:
        loan = conn.execute("""
            SELECT gl.*, c.naam, c.father_name, c.phone, c.aadhaar, c.address
            FROM girvi_loans gl JOIN customers c ON c.id=gl.customer_id
            WHERE gl.id=?
        """, (lid,)).fetchone()
    if not loan:
        return jsonify({'error': 'Not found'}), 404
    shop = {
        'name': get_setting('shop_name'),
        'address': get_setting('shop_address'),
        'phone': get_setting('shop_phone'),
    }
    return jsonify({'loan': dict(loan), 'shop': shop})

@app.route('/loans/<int:lid>/receipt-data')
@login_required
def receipt_data(lid):
    with get_db() as conn:
        loan = conn.execute("""
            SELECT gl.*, c.naam, c.father_name, c.phone, c.aadhaar
            FROM girvi_loans gl JOIN customers c ON c.id=gl.customer_id
            WHERE gl.id=?
        """, (lid,)).fetchone()
        payments = conn.execute(
            "SELECT * FROM payments WHERE loan_id=? ORDER BY payment_date", (lid,)
        ).fetchall()
    out = calc_outstanding(lid)
    shop = {
        'name': get_setting('shop_name'),
        'address': get_setting('shop_address'),
        'phone': get_setting('shop_phone'),
    }
    return jsonify({
        'loan': dict(loan),
        'payments': [dict(p) for p in payments],
        'outstanding': out,
        'shop': shop,
        'today': date.today().isoformat()
    })

# ─────────────────────────────────────────────
# ROUTES — SETTINGS
# ─────────────────────────────────────────────
@app.route('/settings', methods=['GET'])
@login_required
def settings_page():
    s = {
        'shop_name': get_setting('shop_name'),
        'shop_address': get_setting('shop_address'),
        'shop_phone': get_setting('shop_phone'),
        'default_interest_rate': get_setting('default_interest_rate'),
        'default_duration_months': get_setting('default_duration_months'),
    }
    return render_template('settings.html', s=s,
                           settings={'shop_name': get_setting('shop_name')})

@app.route('/settings', methods=['POST'])
@login_required
def save_settings():
    data = request.json
    with get_db() as conn:
        for key, val in data.items():
            conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, val))
    return jsonify({'success': True})

# ─────────────────────────────────────────────
# SEARCH API
# ─────────────────────────────────────────────
@app.route('/api/search')
@login_required
def api_search():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    with get_db() as conn:
        rows = conn.execute("""
            SELECT gl.id, gl.girvi_number, gl.status, gl.loan_amount,
                   gl.loan_date, gl.due_date, c.naam, c.phone
            FROM girvi_loans gl JOIN customers c ON c.id=gl.customer_id
            WHERE gl.girvi_number LIKE ? OR c.naam LIKE ? OR c.phone LIKE ?
            ORDER BY gl.id DESC LIMIT 15
        """, (f'%{q}%', f'%{q}%', f'%{q}%')).fetchall()
    return jsonify([dict(r) for r in rows])

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)

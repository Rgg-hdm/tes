import os, sqlite3, secrets, hmac
from contextlib import contextmanager
from inference import calculate_scores
from knowledge_base import install
import json
import re
def re_email(value): return len(value)<=254 and bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value))
from datetime import datetime
from functools import wraps
from io import BytesIO
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1", MAX_CONTENT_LENGTH=1024*1024)

@app.context_processor
def security_context():
    return {"csrf_token": session.setdefault("csrf", secrets.token_hex(32))}

@app.before_request
def protect():
    if request.method == "POST":
        token = session.get("csrf", "")
        if not token or not hmac.compare_digest(token, request.form.get("csrf_token", "")):
            abort(400)
    if session.get("user_id"):
        with db() as con:
            user = con.execute("SELECT name,role FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if not user: session.clear()
        else: session.update(name=user["name"], role=user["role"])

@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn: yield conn
    finally: conn.close()

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gejala(
            id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL, deskripsi TEXT DEFAULT '', aktif INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS penyakit(
            id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL, deskripsi TEXT DEFAULT '', saran TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS aturan(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            penyakit_id INTEGER NOT NULL, gejala_id INTEGER NOT NULL,
            cf_pakar REAL NOT NULL CHECK(cf_pakar >= 0 AND cf_pakar <= 1),
            UNIQUE(penyakit_id, gejala_id),
            FOREIGN KEY(penyakit_id) REFERENCES penyakit(id) ON DELETE CASCADE,
            FOREIGN KEY(gejala_id) REFERENCES gejala(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS konsultasi(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            tanggal TEXT NOT NULL, hasil TEXT NOT NULL, nilai_cf REAL NOT NULL,
            catatan TEXT DEFAULT '',
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS konsultasi_detail(
            id INTEGER PRIMARY KEY AUTOINCREMENT, konsultasi_id INTEGER NOT NULL,
            gejala_id INTEGER NOT NULL, bobot_user REAL NOT NULL,
            FOREIGN KEY(konsultasi_id) REFERENCES konsultasi(id) ON DELETE CASCADE,
            FOREIGN KEY(gejala_id) REFERENCES gejala(id)
        );
        CREATE TABLE IF NOT EXISTS aktivitas(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            aktivitas TEXT NOT NULL, waktu TEXT NOT NULL
        );
        """)
        admin = con.execute("SELECT id FROM users WHERE email=?", ("admin@asma.local",)).fetchone()
        if not admin and os.environ.get("ADMIN_PASSWORD"):
            if len(os.environ["ADMIN_PASSWORD"]) < 12: raise ValueError("ADMIN_PASSWORD minimal 12 karakter")
            con.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                ("Administrator","admin@asma.local",generate_password_hash(os.environ["ADMIN_PASSWORD"]),"admin",datetime.now().isoformat(timespec="seconds")))
        install(con)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapper

def log_activity(message):
    with db() as con:
        con.execute("INSERT INTO aktivitas(user_id,aktivitas,waktu) VALUES(?,?,?)",
                    (session.get("user_id"), message, datetime.now().isoformat(timespec="seconds")))

@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "current_role": session.get("role")}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name, email = request.form.get("name","").strip(), request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if not name or len(name)>120 or not re_email(email) or not 8 <= len(password) <= 128:
            flash("Lengkapi data. Kata sandi minimal 8 karakter.", "danger")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                        (name,email,generate_password_hash(password),"user",datetime.now().isoformat(timespec="seconds")))
                flash("Registrasi berhasil. Silakan login.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Email sudah terdaftar.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email, password = request.form.get("email","").strip().lower(), request.form.get("password","")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and check_password_hash(user["password"],password):
            session.clear()
            session.update(user_id=user["id"],name=user["name"],role=user["role"])
            log_activity("Login")
            return redirect(url_for("admin_dashboard" if user["role"]=="admin" else "user_dashboard"))
        flash("Email atau kata sandi salah.", "danger")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    log_activity("Logout")
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def user_dashboard():
    with db() as con:
        total = con.execute("SELECT COUNT(*) FROM konsultasi WHERE user_id=?",(session["user_id"],)).fetchone()[0]
        recent = con.execute("SELECT * FROM konsultasi WHERE user_id=? ORDER BY id DESC LIMIT 5",(session["user_id"],)).fetchall()
    return render_template("user/dashboard.html",total=total,recent=recent)

@app.route("/konsultasi", methods=["GET","POST"])
@login_required
def konsultasi():
    with db() as con:
        gejala = con.execute("SELECT * FROM gejala WHERE aktif=1 ORDER BY kode").fetchall()
        if request.method == "POST":
            if request.form.get("darurat") != "tidak":
                flash("Jika sesak berat, sulit berbicara, atau bibir membiru, segera ke IGD. Jangan menunggu hasil sistem.", "danger")
                return render_template("user/konsultasi.html",gejala=gejala)
            selected = []
            for g in gejala:
                val = request.form.get(f"g_{g['id']}")
                if val:
                    try: weight = float(val)
                    except ValueError: weight = 0
                    if 0 < weight <= 1: selected.append((g,weight))
            if not selected:
                flash("Pilih minimal satu gejala dan tingkat keyakinannya.", "warning")
                return render_template("user/konsultasi.html",gejala=gejala)
            rules = con.execute("""SELECT a.cf_pakar,p.id,p.nama,p.saran,g.id AS gid,g.kode,g.nama AS gejala,a.referensi_id
                FROM aturan a JOIN penyakit p ON p.id=a.penyakit_id
                JOIN gejala g ON g.id=a.gejala_id""").fetchall()
            scores = calculate_scores(selected, rules)
            if not scores:
                flash("Belum ada aturan yang cocok dengan gejala terpilih.", "warning")
                return render_template("user/konsultasi.html",gejala=gejala)
            best_id = max(scores,key=scores.get)
            best = next(r for r in rules if r["id"]==best_id)
            cf = scores[best_id]
            cursor = con.execute("INSERT INTO konsultasi(user_id,tanggal,hasil,nilai_cf,catatan) VALUES(?,?,?,?,?)",
                (session["user_id"],datetime.now().isoformat(timespec="seconds"),best["nama"],cf,
                 json.dumps({"scores": [{"nama": next(r["nama"] for r in rules if r["id"]==pid), "cf": value} for pid,value in sorted(scores.items(),key=lambda x:-x[1])], "steps": [{"penyakit":r["nama"],"gejala":r["gejala"],"pakar":r["cf_pakar"],"user":w,"cf":w*r["cf_pakar"],"sumber":r["referensi_id"]} for g,w in selected for r in rules if r["gid"]==g["id"]]})))
            kid = cursor.lastrowid
            con.executemany("INSERT INTO konsultasi_detail(konsultasi_id,gejala_id,bobot_user) VALUES(?,?,?)",
                [(kid,g["id"],w) for g,w in selected])
            con.execute("INSERT INTO aktivitas(user_id,aktivitas,waktu) VALUES(?,?,?)", (session["user_id"], "Melakukan konsultasi", datetime.now().isoformat(timespec="seconds")))
            return redirect(url_for("hasil", konsultasi_id=kid))
    return render_template("user/konsultasi.html",gejala=gejala)

@app.route('/referensi')
def referensi():
    with db() as con:
        rows=con.execute('SELECT * FROM referensi').fetchall()
    return render_template('referensi.html',rows=rows)

@app.route("/hasil/<int:konsultasi_id>")
@login_required
def hasil(konsultasi_id):
    with db() as con:
        item = con.execute("SELECT * FROM konsultasi WHERE id=? AND user_id=?",(konsultasi_id,session["user_id"])).fetchone()
        if not item: abort(404)
        details = con.execute("""SELECT g.kode,g.nama,kd.bobot_user FROM konsultasi_detail kd
            JOIN gejala g ON g.id=kd.gejala_id WHERE kd.konsultasi_id=?""",(konsultasi_id,)).fetchall()
    try: trace=json.loads(item["catatan"])
    except (ValueError,TypeError): trace={}
    return render_template("user/hasil.html",item=item,details=details,trace=trace)

@app.route("/riwayat")
@login_required
def riwayat():
    with db() as con:
        items=con.execute("SELECT * FROM konsultasi WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return render_template("user/riwayat.html",items=items)

@app.route("/profil", methods=["GET","POST"])
@login_required
def profil():
    with db() as con:
        if request.method=="POST":
            name=request.form.get("name","").strip()
            if name and len(name)<=120:
                con.execute("UPDATE users SET name=? WHERE id=?",(name,session["user_id"]))
                session["name"]=name
                flash("Profil diperbarui.","success")
        user=con.execute("SELECT name,email,created_at FROM users WHERE id=?",(session["user_id"],)).fetchone()
    return render_template("user/profil.html",user=user)

@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    with db() as con:
        stats = {
            "users":con.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0],
            "gejala":con.execute("SELECT COUNT(*) FROM gejala").fetchone()[0],
            "penyakit":con.execute("SELECT COUNT(*) FROM penyakit").fetchone()[0],
            "konsultasi":con.execute("SELECT COUNT(*) FROM konsultasi").fetchone()[0]
        }
    return render_template("admin/dashboard.html",stats=stats)

@app.route("/admin/users")
@login_required
@admin_required
def admin_users():
    with db() as con: rows=con.execute("SELECT id,name,email,role,created_at FROM users ORDER BY id DESC").fetchall()
    return render_template("admin/users.html",rows=rows)

@app.route("/admin/gejala", methods=["GET","POST"])
@login_required
@admin_required
def admin_gejala():
    with db() as con:
        if request.method=="POST":
            try:
                con.execute("INSERT INTO gejala(kode,nama,deskripsi) VALUES(?,?,?)",
                    (request.form["kode"].strip().upper(),request.form["nama"].strip(),request.form.get("deskripsi","").strip()))
                flash("Gejala ditambahkan.","success")
            except (sqlite3.IntegrityError,KeyError): flash("Kode gejala sudah digunakan atau data tidak lengkap.","danger")
            return redirect(url_for("admin_gejala"))
        rows=con.execute("SELECT * FROM gejala ORDER BY kode").fetchall()
    return render_template("admin/gejala.html",rows=rows)

@app.route("/admin/gejala/<int:gid>/hapus",methods=["POST"])
@login_required
@admin_required
def hapus_gejala(gid):
    with db() as con:
        try: con.execute("DELETE FROM gejala WHERE id=?",(gid,)); flash("Gejala dihapus.","success")
        except sqlite3.IntegrityError: flash("Gejala sudah dipakai pada riwayat konsultasi dan tidak dapat dihapus.","danger")
    return redirect(url_for("admin_gejala"))

@app.route("/admin/penyakit", methods=["GET","POST"])
@login_required
@admin_required
def admin_penyakit():
    with db() as con:
        if request.method=="POST":
            try:
                con.execute("INSERT INTO penyakit(kode,nama,deskripsi,saran) VALUES(?,?,?,?)",
                    (request.form["kode"].upper(),request.form["nama"],request.form.get("deskripsi",""),request.form.get("saran","")))
                flash("Data kondisi ditambahkan.","success")
            except sqlite3.IntegrityError: flash("Kode sudah digunakan.","danger")
            return redirect(url_for("admin_penyakit"))
        rows=con.execute("SELECT * FROM penyakit ORDER BY kode").fetchall()
    return render_template("admin/penyakit.html",rows=rows)

@app.route("/admin/aturan", methods=["GET","POST"])
@login_required
@admin_required
def admin_aturan():
    with db() as con:
        if request.method=="POST":
            try:
                con.execute("INSERT INTO aturan(penyakit_id,gejala_id,cf_pakar) VALUES(?,?,?)",
                    (int(request.form["penyakit_id"]),int(request.form["gejala_id"]),float(request.form["cf_pakar"])))
                flash("Aturan ditambahkan.","success")
            except (sqlite3.IntegrityError,ValueError): flash("Aturan duplikat atau input tidak valid.","danger")
            return redirect(url_for("admin_aturan"))
        rows=con.execute("""SELECT a.id,p.nama AS penyakit,g.kode,g.nama AS gejala,a.cf_pakar,a.referensi_id,a.status_validasi
            FROM aturan a JOIN penyakit p ON p.id=a.penyakit_id JOIN gejala g ON g.id=a.gejala_id ORDER BY p.kode,g.kode""").fetchall()
        penyakit=con.execute("SELECT * FROM penyakit").fetchall()
        gejala=con.execute("SELECT * FROM gejala").fetchall()
    return render_template("admin/aturan.html",rows=rows,penyakit=penyakit,gejala=gejala)

@app.route("/admin/aturan/<int:aid>/hapus",methods=["POST"])
@login_required
@admin_required
def hapus_aturan(aid):
    with db() as con: con.execute("DELETE FROM aturan WHERE id=?",(aid,))
    return redirect(url_for("admin_aturan"))

@app.route("/admin/konsultasi")
@login_required
@admin_required
def admin_konsultasi():
    with db() as con:
        rows=con.execute("""SELECT k.*,u.name FROM konsultasi k JOIN users u ON u.id=k.user_id ORDER BY k.id DESC""").fetchall()
    return render_template("admin/konsultasi.html",rows=rows)

@app.route("/admin/aktivitas")
@login_required
@admin_required
def admin_aktivitas():
    with db() as con:
        rows=con.execute("""SELECT a.*,u.name FROM aktivitas a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 200""").fetchall()
    return render_template("admin/aktivitas.html",rows=rows)

@app.route("/admin/laporan")
@login_required
@admin_required
def admin_laporan():
    with db() as con:
        rows=con.execute("""SELECT k.*,u.name,u.email FROM konsultasi k JOIN users u ON u.id=k.user_id ORDER BY k.id DESC""").fetchall()
    return render_template("admin/laporan.html",rows=rows)

@app.route("/admin/export/xlsx")
@login_required
@admin_required
def export_xlsx():
    from openpyxl import Workbook
    with db() as con:
        rows=con.execute("""SELECT k.id,k.tanggal,u.name,u.email,k.hasil,k.nilai_cf,k.catatan
            FROM konsultasi k JOIN users u ON u.id=k.user_id ORDER BY k.id DESC""").fetchall()
    wb=Workbook(); ws=wb.active; ws.title="Laporan Konsultasi"
    ws.append(["ID","Tanggal","Nama","Email","Hasil prototipe","CF","Catatan"])
    for r in rows: ws.append(list(r))
    out=BytesIO(); wb.save(out); out.seek(0)
    return send_file(out,as_attachment=True,download_name="laporan_konsultasi.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/admin/export/pdf")
@login_required
@admin_required
def export_pdf():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    with db() as con:
        rows=con.execute("""SELECT k.id,k.tanggal,u.name,k.hasil,k.nilai_cf
            FROM konsultasi k JOIN users u ON u.id=k.user_id ORDER BY k.id DESC""").fetchall()
    out=BytesIO(); doc=SimpleDocTemplate(out,pagesize=landscape(A4))
    data=[["ID","Tanggal","Pengguna","Hasil prototipe","CF"]]+[[r[0],r[1],r[2],r[3],f"{r[4]*100:.1f}%"] for r in rows]
    table=Table(data,repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#17324d")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.grey),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#eef3f7")]),
        ("PADDING",(0,0),(-1,-1),7)]))
    styles=getSampleStyleSheet()
    doc.build([Paragraph("Laporan Konsultasi - Prototype Sistem Pakar Asma",styles["Title"]),Spacer(1,16),table])
    out.seek(0)
    return send_file(out,as_attachment=True,download_name="laporan.pdf",mimetype="application/pdf")

@app.errorhandler(403)
def forbidden(e): return render_template("base.html", standalone_message="Akses ditolak. Halaman ini khusus administrator."),403

@app.route("/admin/master/<kind>/<int:rid>/edit", methods=["GET","POST"])
@login_required
@admin_required
def edit_master(kind,rid):
    fields = {"gejala": ["kode","nama","deskripsi","aktif"], "penyakit": ["kode","nama","deskripsi","saran"], "aturan": ["penyakit_id","gejala_id","cf_pakar"], "users": ["name","email"]}.get(kind)
    if not fields: abort(404)
    with db() as con:
        row=con.execute(f"SELECT * FROM {kind} WHERE id=?",(rid,)).fetchone()
        if not row: abort(404)
        if request.method == "POST":
            try:
                values=[request.form.get(f, "").strip() for f in fields]
                if kind in ("gejala","penyakit"):
                    values[0]=values[0].upper()
                    if not values[0] or not values[1]: raise ValueError()
                if kind=="gejala" and values[3] not in ("0","1"): raise ValueError()
                if kind=="aturan":
                    values=[int(values[0]),int(values[1]),float(values[2])]
                    if not 0<=values[2]<=1: raise ValueError()
                if kind=="users" and (not values[0] or not re_email(values[1])): raise ValueError()
                con.execute(f"UPDATE {kind} SET "+",".join(f+"=?" for f in fields)+" WHERE id=?",(*values,rid))
                if kind=="aturan": con.execute("UPDATE aturan SET referensi_id=NULL,status_validasi='Perubahan manual; belum divalidasi' WHERE id=?",(rid,))
                if kind in ("gejala","penyakit"): con.execute(f"UPDATE aturan SET referensi_id=NULL,status_validasi='Perubahan manual; belum divalidasi' WHERE {kind}_id=?",(rid,))
                flash("Data diperbarui.","success")
                return redirect(url_for("admin_"+kind))
            except (ValueError,sqlite3.IntegrityError): flash("Data tidak valid atau duplikat.","danger")
        return render_template("admin/edit.html",kind=kind,row=row,fields=fields,gejala=con.execute("SELECT * FROM gejala").fetchall(),penyakit=con.execute("SELECT * FROM penyakit").fetchall())

@app.route("/admin/master/<kind>/<int:rid>/hapus",methods=["POST"])
@login_required
@admin_required
def delete_master(kind,rid):
    if kind not in ("gejala","penyakit","aturan","users"): abort(404)
    with db() as con:
        if kind=="users" and con.execute("SELECT id FROM users WHERE id=? AND role='admin'",(rid,)).fetchone(): abort(403)
        try:
            con.execute(f"DELETE FROM {kind} WHERE id=?",(rid,))
            flash("Data dihapus.","success")
        except sqlite3.IntegrityError: flash("Data terkait riwayat tidak dapat dihapus.","warning")
    return redirect(url_for("admin_"+kind))

@app.errorhandler(400)
@app.errorhandler(404)
def request_error(e):
    return render_template("base.html",standalone_message="Permintaan tidak valid atau halaman tidak ditemukan."),e.code

init_db()
if __name__ == "__main__":
    app.run(debug=False)

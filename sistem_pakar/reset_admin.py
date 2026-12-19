from getpass import getpass
from app import db
from werkzeug.security import generate_password_hash
password=getpass('Password admin baru (minimal 12 karakter): ')
if len(password)<8: raise SystemExit('Password terlalu pendek')
with db() as con:
    con.execute("UPDATE users SET password=? WHERE email='admin@asma.local' AND role='admin'",(generate_password_hash(password),))
    if not con.execute("SELECT changes()").fetchone()[0]:
        from datetime import datetime
        con.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",('Administrator','admin@asma.local',generate_password_hash(password),'admin',datetime.now().isoformat(timespec='seconds')))
print('Password admin diperbarui.')

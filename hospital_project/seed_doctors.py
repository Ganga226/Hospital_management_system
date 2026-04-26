import sqlite3
from werkzeug.security import generate_password_hash  # ✅ NEW
conn = sqlite3.connect("my_hospital.db")
# (Optional) Clear old doctors
conn.execute("DELETE FROM users WHERE role='doctor'")
# ✅ Hash passwords
doctors = [
    ("Ravi", "ravi@doc.com", generate_password_hash("123"), "doctor"),
    ("Nandu", "nandu@doc.com", generate_password_hash("123"), "doctor"),
    ("Mokshitha", "mokshitha@doc.com", generate_password_hash("123"), "doctor"),
    ("Ganga", "ganga@doc.com", generate_password_hash("123"), "doctor"),
    ("Harsha", "harsha@doc.com", generate_password_hash("123"), "doctor"),
    ("Madhu", "madhu@doc.com", generate_password_hash("123"), "doctor"),
    ("Murali", "murali@doc.com", generate_password_hash("123"), "doctor"),
    ("Lakshmi", "lakshmi@doc.com", generate_password_hash("123"), "doctor"),
    ("Purnima", "purnima@doc.com", generate_password_hash("123"), "doctor"),
    ("Kundana", "kundana@doc.com", generate_password_hash("123"), "doctor"),
    ("Bavana", "bavana@doc.com", generate_password_hash("123"), "doctor"),
    ("Devansh", "devansh@doc.com", generate_password_hash("123"), "doctor"),
    ("Sunitha", "sunitha@doc.com", generate_password_hash("123"), "doctor"),
    ("Bhagya", "bhagya@doc.com", generate_password_hash("123"), "doctor"),
    ("naresh", "naresh@doc.com", generate_password_hash("123"), "doctor"),
]
conn.executemany("""
INSERT INTO users (name, email, password, role)
VALUES (?, ?, ?, ?)
""", doctors)
conn.commit()
conn.close()
print("✅ 15 doctors added successfully with hashed passwords")

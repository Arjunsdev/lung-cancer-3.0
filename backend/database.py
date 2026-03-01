import sqlite3
import uuid
from datetime import datetime
from typing import List, Dict, Optional

DB_NAME = "radiology.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # Patients table — uses patient_uid (UUID string) as the canonical public key
    c.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_uid TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Migration: add patient_uid to existing DB if column doesn't exist
    try:
        c.execute("ALTER TABLE patients ADD COLUMN patient_uid TEXT")
        # Backfill existing rows with UUIDs
        c.execute("SELECT id FROM patients WHERE patient_uid IS NULL")
        rows = c.fetchall()
        for row in rows:
            new_uid = "PT-" + str(uuid.uuid4())[:8].upper()
            c.execute("UPDATE patients SET patient_uid = ? WHERE id = ?", (new_uid, row["id"]))
    except sqlite3.OperationalError:
        pass  # Column already exists

    # Studies/Analysis Results table
    c.execute('''
        CREATE TABLE IF NOT EXISTS studies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            study_date DATE,
            nodules_detected BOOLEAN,
            tumor_size_pixels INTEGER,
            malignancy_probability REAL,
            classification TEXT,
            confidence REAL,
            growth_percentage REAL,
            report_path TEXT,
            image_path TEXT,
            gradcam_path TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients (id)
        )
    ''')
    
    conn.commit()
    conn.close()


def create_patient(name: str, age: int) -> Dict:
    """Creates a brand-new patient with a unique Patient UID. Returns patient dict."""
    conn = get_db_connection()
    c = conn.cursor()

    patient_uid = "PT-" + str(uuid.uuid4())[:8].upper()
    c.execute(
        'INSERT INTO patients (patient_uid, name, age) VALUES (?, ?, ?)',
        (patient_uid, name, age)
    )
    patient_id = c.lastrowid
    conn.commit()
    conn.close()
    return {"id": patient_id, "patient_uid": patient_uid, "name": name, "age": age}


def get_patient_by_uid(patient_uid: str) -> Optional[Dict]:
    """Fetch a patient by their unique UID."""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM patients WHERE patient_uid = ?', (patient_uid,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def update_patient_age(patient_uid: str, age: int):
    """Update a returning patient's age."""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('UPDATE patients SET age = ? WHERE patient_uid = ?', (age, patient_uid))
    conn.commit()
    conn.close()


def save_analysis_result(patient_id: int, result: Dict) -> int:
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''
        INSERT INTO studies (
            patient_id, study_date, nodules_detected, tumor_size_pixels,
            malignancy_probability, classification, confidence, growth_percentage,
            image_path, gradcam_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        patient_id,
        datetime.now().date(),
        result.get('nodules_detected', False),
        result.get('tumor_size', 0),
        result.get('malignancy_prob', 0.0),
        result.get('classification', 'Unknown'),
        result.get('confidence', 0.0),
        result.get('growth_percentage', 0.0),
        result.get('image_path', ''),
        result.get('gradcam_path', '')
    ))
    
    study_id = c.lastrowid
    conn.commit()
    conn.close()
    return study_id


def get_patient_history(patient_uid: str) -> List[Dict]:
    """Get all studies for a patient identified by their UID."""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('SELECT id FROM patients WHERE patient_uid = ?', (patient_uid,))
    patient = c.fetchone()
    
    if not patient:
        conn.close()
        return []
    
    c.execute('''
        SELECT * FROM studies 
        WHERE patient_id = ? 
        ORDER BY study_date DESC
    ''', (patient['id'],))
    
    rows = c.fetchall()
    history = [dict(row) for row in rows]
    conn.close()
    return history


def get_last_study(patient_id: int) -> Optional[Dict]:
    """Get the most recent study for a patient (before current one)."""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''
        SELECT * FROM studies 
        WHERE patient_id = ? 
        ORDER BY study_date DESC, id DESC
        LIMIT 1
    ''', (patient_id,))
    
    row = c.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None


def get_study_by_id(study_id: int) -> Optional[Dict]:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM studies WHERE id = ?', (study_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def get_patient(patient_id: int) -> Optional[Dict]:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM patients WHERE id = ?', (patient_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


if __name__ == "__main__":
    init_db()
    print("Database initialized.")

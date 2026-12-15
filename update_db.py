import sqlite3

def update_database():
    conn = sqlite3.connect('kibungo_school.db')
    c = conn.cursor()

    # Orodha ya majedwali na safu (columns) zake mpya
    schema_updates = {
        'schools': [
            ("reg_number", "TEXT"),
            ("level", "TEXT DEFAULT 'O-Level'"),
            ("region", "TEXT DEFAULT 'MOROGORO'"),
            ("district", "TEXT DEFAULT 'MOROGORO DC'"),
            ("division", "TEXT DEFAULT ''"),
            ("ward", "TEXT DEFAULT 'KIBUNGO JUU'"),
            ("latitude", "REAL DEFAULT -6.8235"),
            ("longitude", "REAL DEFAULT 37.6612")
        ],
        'users': [
            ("school_id", "INTEGER"),
            ("status", "TEXT DEFAULT 'Active'")
        ],
        'subjects': [
            ("school_id", "INTEGER"),
            ("category", "TEXT DEFAULT 'CORE'")
        ],
        'students': [
            ("school_id", "INTEGER"),
            ("prems_number", "TEXT DEFAULT ''"),
            ("first_name", "TEXT DEFAULT ''"),
            ("middle_name", "TEXT DEFAULT ''"),
            ("last_name", "TEXT DEFAULT ''"),
            ("dob", "TEXT DEFAULT ''"),
            ("umri", "TEXT DEFAULT ''"),
            ("birth_cert_no", "TEXT DEFAULT ''"),
            ("place_of_birth", "TEXT DEFAULT ''"),
            ("form_level", "TEXT DEFAULT 'HAJAPANGIWA'"),
            ("stream", "TEXT DEFAULT '-'"),
            ("combination", "TEXT DEFAULT 'GENERAL'"),
            ("is_repeater", "TEXT DEFAULT 'HAPANA'"),
            ("orphan_status", "TEXT DEFAULT 'HAPANA'"),
            ("region", "TEXT DEFAULT ''"),
            ("district", "TEXT DEFAULT ''"),
            ("ward", "TEXT DEFAULT ''"),
            ("village", "TEXT DEFAULT ''"),
            ("sub_village", "TEXT DEFAULT ''"),
            ("distance_km", "REAL DEFAULT 0.0"),
            ("home_address", "TEXT DEFAULT ''"),
            ("parent_name", "TEXT DEFAULT ''"),
            ("parent_phone", "TEXT DEFAULT ''"),
            ("transfer_from", "TEXT DEFAULT ''"),
            ("status", "TEXT DEFAULT 'ACTIVE'")
        ],
        'teachers': [
            ("school_id", "INTEGER"),
            ("nin", "TEXT"),
            ("email", "TEXT DEFAULT ''"),
            ("phone", "TEXT DEFAULT ''"),
            ("subject", "TEXT DEFAULT ''"),
            ("employment_type", "TEXT DEFAULT 'PERMANENT'"),
            ("roles", "TEXT DEFAULT 'SUBJECT TEACHER'"),
            ("status", "TEXT DEFAULT 'VERIFIED'")
        ]
    }

    for table, columns in schema_updates.items():
        # Pata majina ya safu zilizopo tayari kwenye jedwali
        c.execute(f"PRAGMA table_info({table})")
        existing_cols = [row[1] for row in c.fetchall()]

        if existing_cols:  # Kama jedwali lipo
            for col_name, col_def in columns:
                if col_name not in existing_cols:
                    try:
                        c.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
                        print(f"Imeongeza safu '{col_name}' kwenye jedwali la '{table}'")
                    except Exception as e:
                        print(f"Hitilafu kwenye {table}.{col_name}: {e}")

    conn.commit()
    conn.close()
    print("\nImekamilika! Database yako imesasishwa na data zote zimebaki salama.")

if __name__ == '__main__':
    update_database()

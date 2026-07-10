import sys
sys.path.insert(0, '/opt/otoservis')
from app import app, db
from sqlalchemy import text

with app.app_context():
    conn = db.engine.connect()

    def safe_alter(sql):
        try:
            conn.execute(text(sql))
            conn.commit()
            print('OK:', sql[:70])
        except Exception as e:
            msg = str(e).lower()
            if 'duplicate column' in msg or 'already exists' in msg:
                print('SKIP:', sql[:70])
            else:
                print('ERR:', e)

    # Parts tablosu - yeni sutunlar
    safe_alter("ALTER TABLE parts ADD COLUMN category VARCHAR(60) DEFAULT 'Diger'")
    safe_alter("ALTER TABLE parts ADD COLUMN unit VARCHAR(20) DEFAULT 'Adet'")
    safe_alter("ALTER TABLE parts ADD COLUMN compatible_vehicles TEXT")
    safe_alter("ALTER TABLE parts ADD COLUMN notes TEXT")

    # Vehicles tablosu - yeni sutunlar
    safe_alter("ALTER TABLE vehicles ADD COLUMN oil_type VARCHAR(50)")
    safe_alter("ALTER TABLE vehicles ADD COLUMN oil_brand VARCHAR(50)")
    safe_alter("ALTER TABLE vehicles ADD COLUMN next_oil_change_km INTEGER")
    safe_alter("ALTER TABLE vehicles ADD COLUMN tire_size VARCHAR(30)")
    safe_alter("ALTER TABLE vehicles ADD COLUMN battery_info VARCHAR(100)")
    safe_alter("ALTER TABLE vehicles ADD COLUMN engine_cc VARCHAR(20)")
    safe_alter("ALTER TABLE vehicles ADD COLUMN turbo BOOLEAN DEFAULT 0")
    safe_alter("ALTER TABLE vehicles ADD COLUMN notes TEXT")
    safe_alter("ALTER TABLE vehicles ADD COLUMN qr_token VARCHAR(36)")

    conn.close()

    # Yeni tablolari olustur (VehiclePhoto, WorkOrderPhoto vs)
    db.create_all()

    # Upload klasorlerini olustur
    import os
    for folder in ['/opt/otoservis/static/uploads/vehicles',
                   '/opt/otoservis/static/uploads/workorders']:
        os.makedirs(folder, exist_ok=True)

    print('Tum tablolar ve klasorler guncellendi!')

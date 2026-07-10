"""
constants.py  —  Uygulama genelinde sabit listeler.
"""

PART_CATEGORIES = [
    'Yağ & Filtreler', 'Fren Sistemi', 'Süspansiyon & Direksiyon',
    'Motor Parçaları', 'Elektrik & Elektronik', 'Egzoz Sistemi',
    'Soğutma Sistemi', 'Şanzıman & Kavrama', 'Lastik & Jant',
    'Kaporta & Boya', 'Akü & Şarj', 'Klima Sistemi',
    'İç Döşeme & Cam', 'Yakıt Sistemi', 'Diğer',
]

COMMON_SERVICES = [
    'Motor Yağı Değişimi', 'Yağ Filtresi Değişimi', 'Hava Filtresi Değişimi',
    'Polen Filtresi Değişimi', 'Yakıt Filtresi Değişimi',
    'Fren Balata Değişimi (Ön)', 'Fren Balata Değişimi (Arka)',
    'Fren Disk Değişimi (Ön)', 'Fren Disk Değişimi (Arka)',
    'Fren Hidroliği Değişimi', 'El Freni Ayarı',
    'Akü Değişimi', 'Akü Şarjı', 'Şarj Dinamosu Kontrolü',
    'Buji Değişimi', 'Ateşleme Bobini Değişimi',
    'Triger Seti Değişimi', 'Triger Kayışı Değişimi',
    'Amortisör Değişimi (Ön)', 'Amortisör Değişimi (Arka)',
    'Rot Balans', 'Aks Rotları Değişimi', 'Rot Başı Değişimi',
    'Lastik Değişimi', 'Lastik Tamiri', 'Balans Ayarı',
    'Far Ayarı', 'Far Ampul Değişimi', 'Stop Ampul Değişimi',
    'Klima Gazı Dolumu', 'Klima Filtresi Değişimi', 'Klima Bakımı',
    'Radyatör Temizliği', 'Antifriz Değişimi', 'Termostat Değişimi',
    'Genel Bakım & Kontrol', 'Vites Yağı Değişimi',
    'Silecek Değişimi', 'Cam Suyu Doldurma',
    'Motor Yıkama', 'Şase Boyası',
]

REMINDER_PRESETS = [
    ('Yağ Bakımı',       180),
    ('Lastik Değişimi',  180),
    ('Genel Bakım',      365),
    ('Periyodik Bakım',  365),
    ('Akü Kontrolü',     365),
    ('Fren Kontrolü',    365),
    ('Triger Değişimi',  730),
    ('Klima Bakımı',     365),
    ('Egzoz Muayene',    365),
    ('Diğer',             90),
]

import os
import re
import uuid
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from app.extensions import db, limiter
from app.models import User, Customer, Appointment, Notification, Vehicle
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.forms import to_datetime
from app.utils.validators import validate_name, validate_text, validate_username, validate_phone, validate_plate, collect_errors

auth_bp = Blueprint('auth', __name__)


def _gallery_images():
    """static/img/gallery/ klasöründeki tüm görselleri (adına göre sıralı) döndürür.
    Yeni fotoğraf eklendiğinde galeride otomatik görünür — kod değişikliği gerekmez."""
    allowed = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
    gallery_dir = os.path.join(current_app.static_folder, 'img', 'gallery')
    try:
        files = [
            f for f in os.listdir(gallery_dir)
            if os.path.splitext(f)[1].lower() in allowed
        ]
    except FileNotFoundError:
        files = []
    files.sort()
    return [url_for('static', filename=f'img/gallery/{f}') for f in files]


@auth_bp.route('/')
def index():
    # Kök adres HER ZAMAN tanıtım sayfasını gösterir (müşteriye açık ana sayfa).
    # Oturum açık olsa bile önce tanıtım sayfası görünür; panele "Giriş Yap"
    # butonuyla geçilir.
    return render_template('public/landing.html', gallery_images=_gallery_images())


@auth_bp.route('/randevu-talebi', methods=['POST'])
@limiter.limit("5 per minute")
def public_appointment_request():
    """Tanıtım sayfasındaki randevu formu — giriş gerektirmez."""
    name         = request.form.get('name', '').strip()
    phone        = request.form.get('phone', '').strip()
    vehicle_info = request.form.get('vehicle_info', '').strip()
    service_type = request.form.get('service_type', '').strip()
    preferred    = request.form.get('preferred_datetime', '')
    message      = request.form.get('message', '').strip()

    errors = collect_errors(
        validate_name(name, 'Ad soyad'),
        validate_phone(phone),
        validate_text(vehicle_info, 'Araç bilgisi', max_length=120),
        validate_text(message, 'Mesaj', max_length=500),
    )
    if errors:
        for e in errors:
            flash(e, 'danger')
        return redirect(url_for('auth.index') + '#randevu')

    apt_dt = to_datetime(preferred) or (datetime.utcnow() + timedelta(days=1))

    customer = Customer.query.filter(
        Customer.phone == phone, Customer.deleted_at == None,
    ).first()
    if not customer:
        customer = Customer(name=name, phone=phone, notes='Web sitesi randevu formundan oluşturuldu')
        db.session.add(customer)
        db.session.flush()

    notes_parts = []
    if vehicle_info:
        notes_parts.append(f'Araç: {vehicle_info}')
    if message:
        notes_parts.append(message)

    apt = Appointment(
        customer_id          = customer.id,
        appointment_datetime  = apt_dt,
        service_type          = service_type or None,
        notes                 = ' | '.join(notes_parts) or None,
        status                = 'scheduled',
    )
    db.session.add(apt)
    db.session.flush()
    db.session.add(Notification(
        message           = f'Web sitesinden yeni randevu talebi: {customer.name} ({customer.phone})',
        notification_type = 'appointment',
        link              = '/randevular',
    ))
    log_action('OLUŞTUR', 'appointments', apt.id, 'Web sitesi randevu formu')
    db.session.commit()
    current_app.logger.info("Web randevu talebi: %s — IP: %s", customer.phone, request.remote_addr)
    flash('Randevu talebiniz alındı! En kısa sürede sizinle iletişime geçeceğiz.', 'success')
    return redirect(url_for('auth.index') + '#randevu')


def _normalize_phone(value: str) -> str:
    """Telefonu yalnızca rakamlara indirger; ülke kodu / baştaki 0 farklarını
    yok saymak için son 10 haneyi döndürür (05457181333, +905457181333,
    5457181333 hepsi aynı sayılır)."""
    digits = re.sub(r'\D', '', value or '')
    return digits[-10:] if len(digits) >= 10 else digits


@auth_bp.route('/servis-sorgula', methods=['POST'])
@limiter.limit("10 per minute")
def service_lookup():
    """Plaka + kayıtlı telefon ile halka açık servis geçmişi sorgulama.
    QR kodu kaybolsa bile müşteri kendi aracının servis kaydına ulaşabilir."""
    plate = request.form.get('plate', '').strip().upper().replace(' ', '')
    phone = request.form.get('phone', '').strip()

    # Plakanın kayıtlı olup olmadığını sızdırmamak için her hatada aynı mesaj.
    generic_err = 'Plaka ve telefon eşleşmedi. Bilgilerinizi kontrol edip tekrar deneyin.'

    if validate_plate(plate) or validate_phone(phone):
        flash(generic_err, 'lookup')
        return redirect(url_for('auth.index') + '#servis-sorgu')

    vehicle = Vehicle.query.filter(
        Vehicle.plate == plate, Vehicle.deleted_at == None,
    ).first()

    phone_ok = (
        vehicle is not None
        and vehicle.customer is not None
        and _normalize_phone(phone)
        and _normalize_phone(phone) == _normalize_phone(vehicle.customer.phone)
    )
    if not phone_ok:
        current_app.logger.info(
            "Servis sorgu başarısız: plaka=%s — IP: %s", plate, request.remote_addr
        )
        flash(generic_err, 'lookup')
        return redirect(url_for('auth.index') + '#servis-sorgu')

    # Eski araçlarda token olmayabilir — halka açık sayfa için üret.
    if not vehicle.qr_token:
        vehicle.qr_token = str(uuid.uuid4())
        db.session.commit()

    current_app.logger.info(
        "Servis sorgu başarılı: plaka=%s — IP: %s", plate, request.remote_addr
    )
    return redirect(url_for('vehicles.public', token=vehicle.qr_token))


@auth_bp.route('/giris', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    """
    Rate limit: dakikada 10 istek.
    Brute-force saldırılarına karşı koruma.
    """
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip().lower()
        password = request.form.get('password', '')

        # ── Temel input kontrolü ────────────────────────────────
        if not username or not password:
            flash('Kullanıcı adı ve şifre zorunludur.', 'danger')
            return render_template('login.html')

        if len(username) > 80 or len(password) > 256:
            flash('Geçersiz giriş bilgisi.', 'danger')
            current_app.logger.warning(
                "Login: aşırı uzun input — IP: %s", request.remote_addr
            )
            return render_template('login.html')

        # ── Kullanıcı doğrulama ─────────────────────────────────
        user = User.query.filter(
            db.func.lower(User.username) == username,
            User.deleted_at == None,
        ).first()

        if user and user.is_active and user.check_password(password):
            session.permanent = True
            session['user_id']   = user.id
            session['user_name'] = user.name
            session['user_role'] = user.role
            log_action('GİRİŞ', 'users', user.id, f'{user.name} giriş yaptı')
            db.session.commit()
            current_app.logger.info(
                "Başarılı giriş: %s — IP: %s", user.username, request.remote_addr
            )
            flash(f'Hoş geldiniz, {user.name}!', 'success')
            return redirect(url_for('dashboard.index'))

        # Hatalı giriş — IP loglama (güvenlik izleme)
        current_app.logger.warning(
            "Başarısız giriş: '%s' — IP: %s", username, request.remote_addr
        )
        flash('Kullanıcı adı veya şifre hatalı.', 'danger')

    return render_template('login.html')


@auth_bp.route('/cikis')
def logout():
    if 'user_id' in session:
        current_app.logger.info(
            "Çıkış: user_id=%s — IP: %s", session['user_id'], request.remote_addr
        )
        log_action('ÇIKIŞ', 'users', session['user_id'])
        db.session.commit()
    session.clear()
    flash('Çıkış yapıldı.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/kullanici-adi-degistir', methods=['POST'])
@login_required
@limiter.limit("5 per minute")
def change_username():
    """Kullanıcının kendi kullanıcı adını değiştirmesi (mevcut şifre teyidiyle)."""
    user = User.query.get(session['user_id'])
    current      = request.form.get('current_password', '')
    new_username = request.form.get('new_username', '').strip()

    errors = []
    if not user.check_password(current):
        errors.append('Mevcut şifreniz yanlış.')
    uerr = validate_username(new_username)
    if uerr:
        errors.append(uerr)
    # Benzersizlik (büyük/küçük harf duyarsız, kendisi hariç)
    if not errors and new_username.lower() != user.username.lower():
        clash = User.query.filter(
            db.func.lower(User.username) == new_username.lower(),
            User.id != user.id,
            User.deleted_at == None,
        ).first()
        if clash:
            errors.append('Bu kullanıcı adı zaten kullanılıyor.')

    if errors:
        for e in errors:
            flash(e, 'danger')
        return redirect(url_for('auth.change_password'))

    old = user.username
    user.username = new_username
    log_action('KULLANICI_ADI_DEĞİŞTİR', 'users', user.id, f'{old} → {new_username}')
    db.session.commit()
    current_app.logger.info("Kullanıcı adı değişti: %s → %s", old, new_username)
    flash('Kullanıcı adınız güncellendi.', 'success')
    return redirect(url_for('auth.change_password'))


@auth_bp.route('/sifre-degistir', methods=['GET', 'POST'])
@login_required
@limiter.limit("5 per minute")
def change_password():
    user = User.query.get(session['user_id'])

    if request.method == 'POST':
        current = request.form.get('current_password', '')
        new_pw  = request.form.get('new_password',     '').strip()
        confirm = request.form.get('confirm_password', '').strip()

        # ── Validation ─────────────────────────────────────────
        errors = []
        if not user.check_password(current):
            errors.append('Mevcut şifreniz yanlış.')
        if len(new_pw) < 6:
            errors.append('Yeni şifre en az 6 karakter olmalı.')
        elif len(new_pw) > 128:
            errors.append('Şifre en fazla 128 karakter olabilir.')
        elif new_pw != confirm:
            errors.append('Şifreler eşleşmiyor.')
        elif user.check_password(new_pw):
            errors.append('Yeni şifre mevcut şifreden farklı olmalı.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('change_password.html', user=user)

        user.set_password(new_pw)
        user.must_change_password = False
        session.pop('must_change_password', None)
        log_action('ŞİFRE_DEĞİŞTİR', 'users', user.id, 'Şifre değiştirildi')
        db.session.commit()
        current_app.logger.info("Şifre değiştirildi: user_id=%s", user.id)
        flash('Şifreniz başarıyla güncellendi.', 'success')
        return redirect(url_for('dashboard.index'))

    return render_template('change_password.html', user=user)

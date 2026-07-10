import uuid
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Vehicle, VehiclePhoto, WorkOrder, Customer
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.uploads import save_upload, delete_upload
from app.services.qr_service import generate_qr_png
from app.utils.forms import to_int as _to_int, to_date as _to_date
from app.utils.validators import validate_plate

vehicles_bp = Blueprint('vehicles', __name__)


def _apply_vehicle_form(v, form):
    """Form alanlarını araç nesnesine uygular (teknik alanlar dahil)."""
    v.plate          = form.get('plate', '').strip().upper().replace(' ', '')
    v.brand          = form.get('brand', '').strip()
    v.model          = form.get('model', '').strip()
    v.package        = form.get('package', '').strip() or None
    v.year           = _to_int(form.get('year'))
    v.mileage        = _to_int(form.get('mileage'))
    v.chassis_no     = form.get('chassis_no', '').strip() or None
    v.engine_no      = form.get('engine_no',  '').strip() or None
    v.fuel_type      = form.get('fuel_type')   or None
    v.transmission   = form.get('transmission') or None
    v.color          = form.get('color', '').strip() or None
    v.owner_name     = form.get('owner_name', '').strip() or None
    v.insurance_info = form.get('insurance_info', '').strip() or None
    v.inspection_date = _to_date(form.get('inspection_date'))
    # Teknik & bakım bilgileri
    v.oil_type           = form.get('oil_type', '').strip() or None
    v.oil_brand          = form.get('oil_brand', '').strip() or None
    v.next_oil_change_km = _to_int(form.get('next_oil_change_km'))
    v.tire_size          = form.get('tire_size', '').strip() or None
    v.battery_info       = form.get('battery_info', '').strip() or None
    v.engine_cc          = form.get('engine_cc', '').strip() or None
    v.turbo              = bool(form.get('turbo'))
    v.notes              = form.get('notes', '').strip() or None


@vehicles_bp.route('/araclar')
@login_required
def list():
    q     = request.args.get('q', '').strip()
    query = Vehicle.query.filter(Vehicle.deleted_at == None)
    if q:
        query = query.filter(or_(
            Vehicle.plate.ilike(f'%{q}%'),
            Vehicle.brand.ilike(f'%{q}%'),
            Vehicle.model.ilike(f'%{q}%'),
            Vehicle.chassis_no.ilike(f'%{q}%'),
        ))
    vehicles_list = query.order_by(Vehicle.created_at.desc()).all()
    return render_template('vehicles/index.html', vehicles=vehicles_list, q=q)


@vehicles_bp.route('/araclar/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def new():
    customers_list = Customer.query.filter(Customer.deleted_at == None).order_by(Customer.name).all()
    if request.method == 'POST':
        plate       = request.form.get('plate', '').strip().upper().replace(' ', '')
        customer_id = _to_int(request.form.get('customer_id'))

        # Zorunlu alan doğrulamaları (eksikse 500 yerine kullanıcıya mesaj)
        if not customer_id or not Customer.query.filter_by(id=customer_id, deleted_at=None).first():
            flash('Lütfen geçerli bir müşteri seçin.', 'danger')
            return render_template('vehicles/form.html', vehicle=None, customers=customers_list)
        if not plate:
            flash('Plaka zorunludur.', 'danger')
            return render_template('vehicles/form.html', vehicle=None, customers=customers_list)
        plate_err = validate_plate(plate)
        if plate_err:
            flash(plate_err, 'danger')
            return render_template('vehicles/form.html', vehicle=None, customers=customers_list)

        # Plaka DB seviyesinde UNIQUE — silinmiş (soft-delete) kayıt da plakayı işgal eder.
        # Bu yüzden silinmişler dahil tüm kayıtları kontrol et.
        existing = Vehicle.query.filter_by(plate=plate).first()
        if existing and existing.deleted_at is None:
            flash('Bu plaka zaten kayıtlı.', 'danger')
            return redirect(url_for('vehicles.detail', id=existing.id))

        try:
            if existing:
                # Aynı plakalı silinmiş araç var → geri canlandır ve güncelle
                existing.deleted_at = None
                existing.customer_id = customer_id
                if not existing.qr_token:
                    existing.qr_token = str(uuid.uuid4())
                _apply_vehicle_form(existing, request.form)
                v = existing
                log_action('GERİ YÜKLE', 'vehicles', v.id, f'Araç geri yüklendi: {v.plate}')
            else:
                v = Vehicle(customer_id=customer_id, qr_token=str(uuid.uuid4()))
                _apply_vehicle_form(v, request.form)
                db.session.add(v)
                db.session.flush()
                log_action('OLUŞTUR', 'vehicles', v.id, f'Araç: {v.plate}')
            db.session.commit()
        except IntegrityError:
            # Çift gönderim / yarış durumu: aynı plaka eşzamanlı eklenmiş olabilir
            db.session.rollback()
            dup = Vehicle.query.filter_by(plate=plate, deleted_at=None).first()
            if dup:
                flash('Bu plaka zaten kayıtlı.', 'info')
                return redirect(url_for('vehicles.detail', id=dup.id))
            flash('Araç kaydedilemedi, lütfen tekrar deneyin.', 'danger')
            return render_template('vehicles/form.html', vehicle=None, customers=customers_list)
        flash(f'{v.plate} plakalı araç eklendi.', 'success')
        return redirect(url_for('vehicles.detail', id=v.id))
    preselect_customer = request.args.get('customer_id')
    return render_template('vehicles/form.html', vehicle=None,
                           customers=customers_list, preselect_customer=preselect_customer)


@vehicles_bp.route('/araclar/<int:id>')
@login_required
def detail(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    work_orders = WorkOrder.query.filter_by(vehicle_id=id, deleted_at=None)\
        .order_by(WorkOrder.created_at.desc()).all()
    return render_template('vehicles/detail.html', vehicle=v, work_orders=work_orders)


@vehicles_bp.route('/araclar/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def edit(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    customers_list = Customer.query.filter(Customer.deleted_at == None).order_by(Customer.name).all()
    if request.method == 'POST':
        plate       = request.form.get('plate', '').strip().upper().replace(' ', '')
        customer_id = _to_int(request.form.get('customer_id'))

        if not customer_id or not Customer.query.filter_by(id=customer_id, deleted_at=None).first():
            flash('Lütfen geçerli bir müşteri seçin.', 'danger')
            return render_template('vehicles/form.html', vehicle=v, customers=customers_list)
        if not plate:
            flash('Plaka zorunludur.', 'danger')
            return render_template('vehicles/form.html', vehicle=v, customers=customers_list)
        plate_err = validate_plate(plate)
        if plate_err:
            flash(plate_err, 'danger')
            return render_template('vehicles/form.html', vehicle=v, customers=customers_list)

        existing = Vehicle.query.filter(
            Vehicle.plate == plate, Vehicle.id != id, Vehicle.deleted_at == None
        ).first()
        if existing:
            flash('Bu plaka başka bir araçta kayıtlı.', 'danger')
            return render_template('vehicles/form.html', vehicle=v, customers=customers_list)

        v.customer_id = customer_id
        _apply_vehicle_form(v, request.form)
        try:
            log_action('GÜNCELLE', 'vehicles', v.id, f'Araç güncellendi: {v.plate}')
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Bu plaka başka bir araçta kayıtlı.', 'danger')
            return render_template('vehicles/form.html', vehicle=v, customers=customers_list)
        flash('Araç bilgileri güncellendi.', 'success')
        return redirect(url_for('vehicles.detail', id=v.id))
    return render_template('vehicles/form.html', vehicle=v, customers=customers_list)


@vehicles_bp.route('/araclar/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin')
def delete(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    v.deleted_at = datetime.utcnow()
    log_action('SİL', 'vehicles', v.id, f'Araç silindi: {v.plate}')
    db.session.commit()
    flash(f'{v.plate} plakalı araç silindi.', 'info')
    return redirect(url_for('vehicles.list'))


@vehicles_bp.route('/araclar/<int:id>/foto-yukle', methods=['POST'])
@login_required
def photo_upload(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    files      = request.files.getlist('photo')
    photo_type = request.form.get('photo_type', 'general')
    caption    = request.form.get('caption', '')
    uploaded   = 0
    for file in files:
        filename = save_upload(file, 'vehicles', id)
        if filename:
            db.session.add(VehiclePhoto(
                vehicle_id = id,
                filename   = filename,
                caption    = caption,
                photo_type = photo_type,
            ))
            uploaded += 1
    if uploaded:
        db.session.commit()
        flash(f'{uploaded} fotoğraf yüklendi.', 'success')
    else:
        flash('Geçerli fotoğraf bulunamadı. (PNG, JPG, WEBP kabul edilir)', 'danger')
    return redirect(url_for('vehicles.detail', id=id))


@vehicles_bp.route('/araclar/<int:id>/foto-sil/<int:photo_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def photo_delete(id, photo_id):
    photo = VehiclePhoto.query.filter_by(id=photo_id, vehicle_id=id).first_or_404()
    delete_upload('vehicles', id, photo.filename)
    db.session.delete(photo)
    db.session.commit()
    flash('Fotoğraf silindi.', 'info')
    return redirect(url_for('vehicles.detail', id=id))


# ── QR ──────────────────────────────────────────────────────────

@vehicles_bp.route('/arac/<token>')
def public(token):
    """Giriş gerektirmeyen halka açık servis geçmişi."""
    v = Vehicle.query.filter_by(qr_token=token, deleted_at=None).first_or_404()
    work_orders = WorkOrder.query.filter_by(vehicle_id=v.id, deleted_at=None)\
        .order_by(WorkOrder.created_at.desc()).all()
    return render_template('vehicles/public.html', vehicle=v, work_orders=work_orders)


@vehicles_bp.route('/araclar/<int:id>/qr.png')
@login_required
def qr_image(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    if not v.qr_token:
        v.qr_token = str(uuid.uuid4())
        db.session.commit()
    return generate_qr_png(v.qr_token)


@vehicles_bp.route('/araclar/<int:id>/qr-etiket')
@login_required
def qr_label(id):
    v = Vehicle.query.filter_by(id=id, deleted_at=None).first_or_404()
    if not v.qr_token:
        v.qr_token = str(uuid.uuid4())
        db.session.commit()
    base_url = current_app.config.get('BASE_URL', 'https://mentesotomotiv.com')
    return render_template('vehicles/qr_label.html', vehicle=v, base_url=base_url)

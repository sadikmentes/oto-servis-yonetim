import uuid
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from sqlalchemy import or_, func
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import (WorkOrder, WorkOrderOperation, WorkOrderPart, WorkOrderPhoto,
                        WorkOrderPayment, Vehicle, Customer, User, Part,
                        StockMovement, Notification)
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.uploads import save_upload, delete_upload
from app.services.numbering import generate_order_no
from app.services.stock_service import check_stock_alerts
from app.utils.forms import to_int, to_float, to_datetime
from app.utils.validators import validate_plate, validate_name, validate_phone, collect_errors

work_orders_bp = Blueprint('work_orders', __name__)


def _safe_next(default_endpoint='work_orders.list', **default_kwargs):
    """Form'dan gelen 'next' değerini güvenli (site içi/göreli) ise döndürür."""
    nxt = request.form.get('next', '')
    if nxt.startswith('/') and not nxt.startswith('//'):
        return nxt
    return url_for(default_endpoint, **default_kwargs)


@work_orders_bp.route('/is-emirleri')
@login_required
def list():
    q    = request.args.get('q', '').strip()
    role = session.get('user_role')
    uid  = session.get('user_id')

    # Aktif iş emirleri = tamamlanmamış olanlar (Bekliyor + Parça Bekliyor)
    query = WorkOrder.query.filter(
        WorkOrder.deleted_at == None,
        WorkOrder.status     != 'completed',
    )
    if role == 'technician':
        query = query.filter(WorkOrder.technician_id == uid)
    if q:
        query = query.join(Vehicle,  WorkOrder.vehicle_id  == Vehicle.id)\
                     .join(Customer, WorkOrder.customer_id == Customer.id)\
                     .filter(or_(
                         Vehicle.plate.ilike(f'%{q}%'),
                         Customer.name.ilike(f'%{q}%'),
                         Customer.phone.ilike(f'%{q}%'),
                         WorkOrder.order_no.ilike(f'%{q}%'),
                     ))
    orders   = query.order_by(WorkOrder.created_at.desc()).all()
    statuses = [*WorkOrder.STATUS_MAP.items()]
    return render_template('work_orders/index.html',
                           orders=orders, statuses=statuses, q=q)


@work_orders_bp.route('/biten-isler')
@login_required
def completed():
    q    = request.args.get('q', '').strip()
    role = session.get('user_role')
    uid  = session.get('user_id')

    query = WorkOrder.query.filter(
        WorkOrder.deleted_at == None,
        WorkOrder.status     == 'completed',
    )
    if role == 'technician':
        query = query.filter(WorkOrder.technician_id == uid)
    if q:
        query = query.join(Vehicle,  WorkOrder.vehicle_id  == Vehicle.id)\
                     .join(Customer, WorkOrder.customer_id == Customer.id)\
                     .filter(or_(
                         Vehicle.plate.ilike(f'%{q}%'),
                         Customer.name.ilike(f'%{q}%'),
                         Customer.phone.ilike(f'%{q}%'),
                         WorkOrder.order_no.ilike(f'%{q}%'),
                     ))
    orders = query.order_by(
        WorkOrder.actual_delivery.desc().nullslast(),
        WorkOrder.updated_at.desc(),
    ).all()
    return render_template('work_orders/completed.html', orders=orders, q=q)


@work_orders_bp.route('/is-emirleri/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist', 'technician')
def new():
    technicians = User.query.filter_by(role='technician', deleted_at=None, is_active=True).all()

    if request.method == 'POST':
        plate = request.form.get('plate', '').strip().upper().replace(' ', '')
        if not plate:
            flash('Plaka zorunludur.', 'danger')
            return render_template('work_orders/form.html', work_order=None, technicians=technicians)

        # Plaka formatını doğrula (eksik/hatalı plaka kabul edilmez)
        plate_err = validate_plate(plate)
        if plate_err:
            flash(plate_err, 'danger')
            return render_template('work_orders/form.html', work_order=None, technicians=technicians)

        # Plaka DB'de UNIQUE — silinmiş (soft-delete) kayıt da plakayı işgal eder.
        # Bu yüzden silinmişler DAHİL ara; yoksa aynı plakayı INSERT edince çöker.
        vehicle = Vehicle.query.filter_by(plate=plate).first()

        if vehicle and vehicle.deleted_at is not None:
            # Aynı plakalı silinmiş araç → geri canlandır (yeni kayıt ekleme!)
            vehicle.deleted_at = None
            if not vehicle.qr_token:
                vehicle.qr_token = str(uuid.uuid4())

        # ── Müşteriyi formdan çöz (varsa) ────────────────────────────
        customer    = None
        customer_id = to_int(request.form.get('existing_customer_id'))
        if customer_id:
            customer = Customer.query.filter_by(id=customer_id, deleted_at=None).first()
        if not customer:
            c_name  = request.form.get('customer_name',  '').strip()
            c_phone = request.form.get('customer_phone', '').strip()
            if c_name and c_phone:
                # Yeni müşteri bilgilerini doğrula (ad harf, telefon rakam)
                cerrs = collect_errors(
                    validate_name(c_name, 'Ad Soyad'),
                    validate_phone(c_phone),
                )
                if cerrs:
                    for e in cerrs:
                        flash(e, 'danger')
                    return render_template('work_orders/form.html', work_order=None, technicians=technicians)
                # Aynı telefonla kayıt varsa onu kullan, yoksa yeni müşteri aç
                customer = Customer.query.filter_by(phone=c_phone, deleted_at=None).first()
                if not customer:
                    customer = Customer(
                        name  = c_name, phone = c_phone,
                        email = request.form.get('customer_email', '').strip() or None,
                    )
                    db.session.add(customer)
                    db.session.flush()

        if vehicle:
            # Araç kayıtlı. Farklı bir müşteri girildiyse aracın sahibini güncelle
            # (araç el değiştirdi). Müşteri girilmediyse mevcut sahibi kullan.
            if customer and customer.id != vehicle.customer_id:
                vehicle.customer_id = customer.id
            else:
                customer = vehicle.customer
        else:
            # Yeni araç — müşteri zorunlu
            if not customer:
                flash('Yeni müşteri için ad ve telefon zorunludur.', 'danger')
                return render_template('work_orders/form.html',
                                      work_order=None, technicians=technicians)
            vehicle = Vehicle(
                plate      = plate,
                brand      = request.form.get('brand', '').strip() or 'Bilinmiyor',
                model      = request.form.get('model', '').strip() or 'Bilinmiyor',
                year       = to_int(request.form.get('year')),
                fuel_type  = request.form.get('fuel_type') or None,
                mileage    = to_int(request.form.get('mileage_in')),
                customer_id = customer.id,
                qr_token    = str(uuid.uuid4()),
            )
            db.session.add(vehicle)
            db.session.flush()

        mileage_in = to_int(request.form.get('mileage_in'))
        if mileage_in:
            vehicle.mileage = mileage_in

        wo = WorkOrder(
            order_no        = generate_order_no(),
            vehicle_id      = vehicle.id,
            customer_id     = vehicle.customer_id,
            technician_id   = to_int(request.form.get('technician_id')),
            receptionist_id = session['user_id'],
            status          = 'waiting',
            complaint       = request.form.get('complaint', '').strip() or None,
            notes           = request.form.get('notes',     '').strip() or None,
            mileage_in      = mileage_in,
        )
        wo.estimated_delivery = to_datetime(request.form.get('estimated_delivery'))

        db.session.add(wo)
        db.session.flush()

        for photo in request.files.getlist('photos'):
            filename = save_upload(photo, 'workorders', wo.id)
            if filename:
                db.session.add(WorkOrderPhoto(
                    work_order_id = wo.id, filename = filename,
                    photo_type    = 'before', caption = 'Araç teslim alımı',
                ))

        vehicle.last_service_date = date.today()

        if wo.technician_id:
            db.session.add(Notification(
                user_id           = wo.technician_id,
                message           = f'Yeni iş emri: {wo.order_no} – {vehicle.plate}',
                notification_type = 'workorder',
                link              = f'/is-emirleri/{wo.id}',
            ))

        log_action('OLUŞTUR', 'work_orders', wo.id, f'{wo.order_no} – {vehicle.plate}')
        try:
            db.session.commit()
        except IntegrityError:
            # Çift gönderim / eşzamanlı kayıt — 500 yerine kullanıcıya bilgi ver
            db.session.rollback()
            flash('İş emri kaydedilemedi (olası çift gönderim). Lütfen tekrar deneyin.', 'danger')
            return render_template('work_orders/form.html', work_order=None, technicians=technicians)
        flash(f'İş emri {wo.order_no} oluşturuldu.', 'success')
        return redirect(url_for('work_orders.detail', id=wo.id))

    preselect_vehicle = None
    pid = to_int(request.args.get('vehicle_id'))
    if pid:
        preselect_vehicle = Vehicle.query.get(pid)
    return render_template('work_orders/form.html', work_order=None,
                           technicians=technicians, preselect_vehicle=preselect_vehicle)


@work_orders_bp.route('/is-emirleri/<int:id>')
@login_required
def detail(id):
    role = session.get('user_role')
    uid  = session.get('user_id')
    wo   = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    if role == 'technician' and wo.technician_id != uid:
        flash('Bu iş emrine erişim yetkiniz yok.', 'danger')
        return redirect(url_for('work_orders.list'))
    parts_list  = Part.query.filter(Part.deleted_at == None, Part.stock_quantity > 0).order_by(Part.name).all()
    technicians = User.query.filter_by(role='technician', deleted_at=None, is_active=True).all()
    statuses    = [*WorkOrder.STATUS_MAP.items()]
    return render_template('work_orders/detail.html', wo=wo,
                           parts_list=parts_list, technicians=technicians, statuses=statuses)


@work_orders_bp.route('/is-emirleri/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def edit(id):
    wo             = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    customers_list = Customer.query.filter(Customer.deleted_at == None).order_by(Customer.name).all()
    technicians    = User.query.filter_by(role='technician', deleted_at=None, is_active=True).all()
    def _render_form():
        return render_template('work_orders/form.html', work_order=wo,
                               customers=customers_list, technicians=technicians)

    if request.method == 'POST':
        veh  = wo.vehicle
        cust = wo.customer

        # ── Plaka değişikliği (yalnızca tam düzenleme formunda gelir) ──
        # Usta kartı 'plate' göndermez → atlanır.
        if 'plate' in request.form and veh:
            new_plate = request.form.get('plate', '').strip().upper().replace(' ', '')
            if new_plate and new_plate != veh.plate:
                perr = validate_plate(new_plate)
                if perr:
                    flash(perr, 'danger')
                    return _render_form()
                clash = Vehicle.query.filter(
                    Vehicle.plate == new_plate,
                    Vehicle.id != veh.id,
                    Vehicle.deleted_at == None,
                ).first()
                if clash:
                    flash('Bu plaka başka bir araçta kayıtlı.', 'danger')
                    return _render_form()
                veh.plate = new_plate

        # ── Müşteri ad/telefon değişikliği (yalnızca tam düzenleme formunda) ──
        if 'customer_name' in request.form and cust:
            c_name  = request.form.get('customer_name', '').strip()
            c_phone = request.form.get('customer_phone', '').strip()
            cerrs = collect_errors(
                validate_name(c_name, 'Ad Soyad'),
                validate_phone(c_phone),
            )
            if cerrs:
                for e in cerrs:
                    flash(e, 'danger')
                return _render_form()
            cust.name  = c_name
            cust.phone = c_phone

        # technician_id / mileage_in / estimated_delivery hem tam düzenleme
        # formundan hem detaydaki "Usta Ataması" kartından gönderilir.
        wo.technician_id = to_int(request.form.get('technician_id'))
        wo.mileage_in    = to_int(request.form.get('mileage_in'))
        if 'estimated_delivery' in request.form:
            wo.estimated_delivery = to_datetime(request.form.get('estimated_delivery'))

        # Aşağıdaki alanlar SADECE tam düzenleme formunda bulunur. Usta kartı
        # bunları göndermediği için, yalnızca form alanı mevcutsa güncelle —
        # aksi halde usta atayınca şikayet/not silinirdi.
        if 'complaint' in request.form:
            wo.complaint = request.form.get('complaint', '').strip() or None
        if 'notes' in request.form:
            wo.notes = request.form.get('notes', '').strip() or None

        # Araç teknik bilgileri tam düzenleme formundan güncellenir
        if veh and 'brand' in request.form:
            brand = request.form.get('brand', '').strip()
            model = request.form.get('model', '').strip()
            if brand:
                veh.brand = brand
            if model:
                veh.model = model
            veh.year      = to_int(request.form.get('year')) or veh.year
            veh.fuel_type = request.form.get('fuel_type') or veh.fuel_type
            color = request.form.get('color', '').strip()
            if color:
                veh.color = color
            if wo.mileage_in:
                veh.mileage = wo.mileage_in

        wo.updated_at    = datetime.utcnow()
        log_action('GÜNCELLE', 'work_orders', wo.id, f'İş emri güncellendi: {wo.order_no}')
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Bu plaka başka bir araçta kayıtlı.', 'danger')
            return _render_form()
        flash('İş emri güncellendi.', 'success')
        return redirect(url_for('work_orders.detail', id=wo.id))
    return _render_form()


@work_orders_bp.route('/is-emirleri/<int:id>/durum', methods=['POST'])
@login_required
def status(id):
    role = session.get('user_role')
    uid  = session.get('user_id')
    wo   = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    if role == 'technician' and wo.technician_id != uid:
        return jsonify({'error': 'Yetkisiz'}), 403
    new_status = request.form.get('status')
    if new_status in WorkOrder.STATUS_MAP:
        old_status   = wo.status
        wo.status    = new_status
        wo.updated_at = datetime.utcnow()
        if new_status == 'completed':
            wo.actual_delivery = datetime.utcnow()
        else:
            wo.actual_delivery = None
        log_action('DURUM', 'work_orders', wo.id, f'{old_status} → {new_status}')
        db.session.commit()
        if new_status == 'completed':
            flash(f'İş emri tamamlandı: {wo.order_no} – {wo.vehicle.plate}.', 'success')
            return redirect(url_for('dashboard.index'))
        flash(f'Durum güncellendi: {wo.status_display}', 'success')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/operasyon-ekle', methods=['POST'])
@login_required
def add_operation(id):
    role = session.get('user_role')
    uid  = session.get('user_id')
    wo   = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    if role == 'technician' and wo.technician_id != uid:
        flash('Yetkisiz işlem.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    desc = request.form.get('description', '').strip()
    if not desc:
        flash('Açıklama zorunludur.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    labor = 0
    parts = 0
    if role != 'technician':
        # 0 ile 999999,99 arası sınırla (6 basamaklı tutar); geçersiz → 0
        labor = min(max(to_float(request.form.get('labor_cost'), 0) or 0, 0), 999999.99)
        parts = min(max(to_float(request.form.get('parts_cost'), 0) or 0, 0), 999999.99)
    # Yeni işlem en alta eklenir (mevcut en yüksek sıradan bir fazla)
    max_order = db.session.query(func.max(WorkOrderOperation.sort_order))\
        .filter_by(work_order_id=id).scalar()
    db.session.add(WorkOrderOperation(
        work_order_id = id,
        description   = desc,
        labor_cost    = labor,
        parts_cost    = parts,
        sort_order    = (max_order or 0) + 1,
        created_by_id = uid,
    ))
    wo.updated_at = datetime.utcnow()
    log_action('İŞLEM EKLE', 'work_order_operations', id, desc)
    db.session.commit()
    flash('İşlem eklendi.', 'success')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/operasyon-duzenle/<int:op_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def edit_operation(id, op_id):
    """Mevcut bir işlemi silmeden düzenle (açıklama + ücretler)."""
    op   = WorkOrderOperation.query.filter_by(id=op_id, work_order_id=id).first_or_404()
    desc = request.form.get('description', '').strip()
    if not desc:
        flash('Açıklama zorunludur.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    op.description = desc
    op.labor_cost  = min(max(to_float(request.form.get('labor_cost'), 0) or 0, 0), 999999.99)
    op.parts_cost  = min(max(to_float(request.form.get('parts_cost'), 0) or 0, 0), 999999.99)
    wo = WorkOrder.query.filter_by(id=id, deleted_at=None).first()
    if wo:
        wo.updated_at = datetime.utcnow()
    log_action('İŞLEM DÜZENLE', 'work_order_operations', op_id, desc)
    db.session.commit()
    flash('İşlem güncellendi.', 'success')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/operasyon-tasi/<int:op_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def move_operation(id, op_id):
    """İşlemi listede yukarı/aşağı taşı (sort_order yeniden düzenlenir)."""
    direction = request.form.get('direction')
    ops = WorkOrderOperation.query.filter_by(work_order_id=id)\
        .order_by(WorkOrderOperation.sort_order, WorkOrderOperation.id).all()

    idx = next((i for i, o in enumerate(ops) if o.id == op_id), None)
    if idx is None:
        flash('İşlem bulunamadı.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))

    # Sıra değerlerini normalize et (eski/eşit değerlere karşı güvence)
    for i, o in enumerate(ops):
        o.sort_order = i

    target = idx - 1 if direction == 'up' else idx + 1 if direction == 'down' else None
    if target is not None and 0 <= target < len(ops):
        ops[idx].sort_order, ops[target].sort_order = ops[target].sort_order, ops[idx].sort_order
        log_action('İŞLEM SIRALA', 'work_order_operations', op_id, direction)

    db.session.commit()
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/operasyon-sil/<int:op_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def delete_operation(id, op_id):
    op = WorkOrderOperation.query.filter_by(id=op_id, work_order_id=id).first_or_404()
    db.session.delete(op)
    log_action('İŞLEM SİL', 'work_order_operations', op_id)
    db.session.commit()
    flash('İşlem silindi.', 'info')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/parca-ekle', methods=['POST'])
@login_required
def add_part(id):
    role = session.get('user_role')
    uid  = session.get('user_id')
    wo   = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    if role == 'technician' and wo.technician_id != uid:
        flash('Yetkisiz işlem.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    part_id = to_int(request.form.get('part_id'))
    qty     = to_int(request.form.get('quantity'), 1)
    if qty < 1:
        qty = 1
    if not part_id:
        flash('Parça seçimi zorunludur.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    part = Part.query.get(part_id)
    if not part:
        flash('Parça bulunamadı.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    if part.stock_quantity < qty:
        flash(f'Yetersiz stok. Mevcut: {part.stock_quantity}', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    db.session.add(WorkOrderPart(
        work_order_id = id,
        part_id       = part.id,
        quantity      = qty,
        unit_price    = part.sale_price,
    ))
    part.stock_quantity -= qty
    db.session.add(StockMovement(
        part_id       = part.id,
        movement_type = 'out',
        quantity      = qty,
        reference     = wo.order_no,
        notes         = f'İş emri: {wo.order_no}',
        user_id       = uid,
    ))
    wo.updated_at = datetime.utcnow()
    check_stock_alerts()
    log_action('PARÇA EKLE', 'work_order_parts', id, f'{part.name} x{qty}')
    db.session.commit()
    flash(f'{part.name} eklendi.', 'success')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/parca-sil/<int:wop_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def delete_part(id, wop_id):
    wop = WorkOrderPart.query.filter_by(id=wop_id, work_order_id=id).first_or_404()
    wop.part.stock_quantity += wop.quantity
    db.session.add(StockMovement(
        part_id       = wop.part_id,
        movement_type = 'in',
        quantity      = wop.quantity,
        reference     = f'İptal – IS{id}',
        user_id       = session['user_id'],
    ))
    db.session.delete(wop)
    log_action('PARÇA SİL', 'work_order_parts', wop_id)
    db.session.commit()
    flash('Parça kaldırıldı, stok iade edildi.', 'info')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin')
def delete(id):
    wo = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    wo.deleted_at = datetime.utcnow()
    log_action('SİL', 'work_orders', id, f'{wo.order_no} silindi')
    db.session.commit()
    flash('İş emri silindi.', 'info')
    return redirect(_safe_next('work_orders.list'))


@work_orders_bp.route('/is-emirleri/<int:id>/foto-yukle', methods=['POST'])
@login_required
def photo_upload(id):
    wo         = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    files      = request.files.getlist('photo')
    photo_type = request.form.get('photo_type', 'general')
    caption    = request.form.get('caption', '')
    uploaded   = 0
    for file in files:
        filename = save_upload(file, 'workorders', id)
        if filename:
            db.session.add(WorkOrderPhoto(
                work_order_id = id,
                filename      = filename,
                photo_type    = photo_type,
                caption       = caption,
            ))
            uploaded += 1
    if uploaded:
        db.session.commit()
        flash(f'{uploaded} fotoğraf yüklendi.', 'success')
    else:
        flash('Geçerli fotoğraf seçilmedi.', 'danger')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/foto-sil/<int:photo_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist', 'technician')
def photo_delete(id, photo_id):
    photo = WorkOrderPhoto.query.filter_by(id=photo_id, work_order_id=id).first_or_404()
    delete_upload('workorders', id, photo.filename)
    db.session.delete(photo)
    db.session.commit()
    flash('Fotoğraf silindi.', 'info')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/odeme-ekle', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def add_payment(id):
    """İş emrine (fatura kesilmeden önce) avans/parçalı ödeme kaydeder."""
    wo = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    # Fatura kesilmişse ödeme fatura üzerinden alınır (tek kaynak)
    if wo.invoice:
        flash('Bu iş emri faturalandı. Ödemeyi fatura ekranından ekleyin.', 'warning')
        return redirect(url_for('finance.invoice_detail', id=wo.invoice.id))
    amount = to_float(request.form.get('amount'), 0) or 0
    if amount <= 0:
        flash('Geçerli bir tutar girin.', 'danger')
        return redirect(url_for('work_orders.detail', id=id))
    amount = min(amount, 9999999.99)
    method = request.form.get('method', 'cash')
    if method not in ('cash', 'card', 'transfer'):
        method = 'cash'
    category = request.form.get('category', 'labor')
    if category not in ('labor', 'parts'):
        category = 'labor'
    db.session.add(WorkOrderPayment(
        work_order_id = id,
        amount        = amount,
        method        = method,
        category      = category,
        notes         = request.form.get('notes', '').strip() or None,
        user_id       = session['user_id'],
    ))
    wo.updated_at = datetime.utcnow()
    log_action('ÖDEME ALMA', 'work_order_payments', id, f'{amount} TL ({category}/{method})')
    db.session.commit()
    flash(f'{amount:,.2f} TL ödeme alındı.', 'success')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/odeme-sil/<int:pay_id>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def delete_payment(id, pay_id):
    pay = WorkOrderPayment.query.filter_by(id=pay_id, work_order_id=id).first_or_404()
    db.session.delete(pay)
    log_action('ÖDEME SİL', 'work_order_payments', pay_id, f'{pay.amount} TL silindi')
    db.session.commit()
    flash('Ödeme kaydı silindi.', 'info')
    return redirect(url_for('work_orders.detail', id=id))


@work_orders_bp.route('/is-emirleri/<int:id>/belge')
@login_required
def print_doc(id):
    wo = WorkOrder.query.filter_by(id=id, deleted_at=None).first_or_404()
    return render_template('work_orders/print.html', wo=wo)

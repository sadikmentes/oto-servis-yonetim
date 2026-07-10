from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from sqlalchemy import or_
from app.extensions import db
from app.models import Customer, WorkOrder
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.validators import validate_name, validate_phone, validate_email, validate_text, collect_errors

customers_bp = Blueprint('customers', __name__)


@customers_bp.route('/musteriler')
@login_required
def list():
    q     = request.args.get('q', '').strip()[:100]   # max 100 karakter arama
    query = Customer.query.filter(Customer.deleted_at == None)
    if q:
        query = query.filter(or_(
            Customer.name.ilike(f'%{q}%'),
            Customer.phone.ilike(f'%{q}%'),
            Customer.email.ilike(f'%{q}%'),
        ))
    customers_list = query.order_by(Customer.name).all()
    return render_template('customers/index.html', customers=customers_list, q=q)


@customers_bp.route('/musteriler/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def new():
    if request.method == 'POST':
        name    = request.form.get('name',    '').strip()
        phone   = request.form.get('phone',   '').strip()
        email   = request.form.get('email',   '').strip()
        address = request.form.get('address', '').strip()
        tc_no   = request.form.get('tc_no',   '').strip()
        notes   = request.form.get('notes',   '').strip()

        # ── Validation ─────────────────────────────────────────
        errors = collect_errors(
            validate_name(name, 'Ad Soyad'),
            validate_phone(phone),
            validate_email(email) if email else None,
            validate_text(address, 'Adres',  max_length=300),
            validate_text(notes,   'Notlar', max_length=1000),
        )
        if tc_no and len(tc_no) not in (0, 11):
            errors.append('TC Kimlik No 11 haneli olmalıdır.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('customers/form.html', customer=None)

        c = Customer(
            name    = name,
            phone   = phone,
            email   = email   or None,
            address = address or None,
            tc_no   = tc_no   or None,
            notes   = notes   or None,
        )
        db.session.add(c)
        db.session.flush()
        log_action('OLUŞTUR', 'customers', c.id, f'Müşteri: {c.name}')
        db.session.commit()
        current_app.logger.info("Müşteri oluşturuldu: id=%s name=%s", c.id, c.name)
        flash(f'{c.name} müşterisi eklendi.', 'success')
        return redirect(url_for('customers.detail', id=c.id))

    return render_template('customers/form.html', customer=None)


@customers_bp.route('/musteriler/<int:id>')
@login_required
def detail(id):
    c = Customer.query.filter_by(id=id, deleted_at=None).first_or_404()
    work_orders = WorkOrder.query.filter_by(customer_id=id, deleted_at=None)\
        .order_by(WorkOrder.created_at.desc()).all()
    return render_template('customers/detail.html', customer=c, work_orders=work_orders)


@customers_bp.route('/musteriler/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def edit(id):
    c = Customer.query.filter_by(id=id, deleted_at=None).first_or_404()

    if request.method == 'POST':
        name    = request.form.get('name',    '').strip()
        phone   = request.form.get('phone',   '').strip()
        email   = request.form.get('email',   '').strip()
        address = request.form.get('address', '').strip()
        tc_no   = request.form.get('tc_no',   '').strip()
        notes   = request.form.get('notes',   '').strip()

        errors = collect_errors(
            validate_name(name, 'Ad Soyad'),
            validate_phone(phone),
            validate_email(email) if email else None,
            validate_text(address, 'Adres',  max_length=300),
            validate_text(notes,   'Notlar', max_length=1000),
        )
        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('customers/form.html', customer=c)

        c.name    = name
        c.phone   = phone
        c.email   = email   or None
        c.address = address or None
        c.tc_no   = tc_no   or None
        c.notes   = notes   or None
        log_action('GÜNCELLE', 'customers', c.id, f'Müşteri güncellendi: {c.name}')
        db.session.commit()
        flash('Müşteri bilgileri güncellendi.', 'success')
        return redirect(url_for('customers.detail', id=c.id))

    return render_template('customers/form.html', customer=c)


@customers_bp.route('/musteriler/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin')
def delete(id):
    c = Customer.query.filter_by(id=id, deleted_at=None).first_or_404()
    c.deleted_at = datetime.utcnow()
    log_action('SİL', 'customers', c.id, f'Müşteri silindi: {c.name}')
    db.session.commit()
    current_app.logger.info("Müşteri silindi: id=%s name=%s", c.id, c.name)
    flash(f'{c.name} müşterisi silindi.', 'info')
    return redirect(url_for('customers.list'))

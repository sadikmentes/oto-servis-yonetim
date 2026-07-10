from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.extensions import db
from app.models import Appointment, Customer, Notification
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.forms import to_int, to_datetime

appointments_bp = Blueprint('appointments', __name__)


@appointments_bp.route('/randevular')
@login_required
def list():
    today = date.today()
    now   = datetime.now()
    upcoming = Appointment.query.filter(
        Appointment.appointment_datetime >= now,
        Appointment.status.in_(['scheduled', 'confirmed']),
    ).order_by(Appointment.appointment_datetime).all()
    past = Appointment.query.filter(
        Appointment.appointment_datetime < now,
    ).order_by(Appointment.appointment_datetime.desc()).limit(20).all()

    tomorrow = today + timedelta(days=1)
    week_end = today + timedelta(days=7)
    groups   = {'today': [], 'tomorrow': [], 'this_week': [], 'later': []}
    for apt in upcoming:
        d = apt.appointment_datetime.date()
        if d == today:
            groups['today'].append(apt)
        elif d == tomorrow:
            groups['tomorrow'].append(apt)
        elif d <= week_end:
            groups['this_week'].append(apt)
        else:
            groups['later'].append(apt)

    return render_template('appointments/index.html',
                           upcoming=upcoming, past=past, today=today, groups=groups)


@appointments_bp.route('/randevular/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def new():
    customers_list = Customer.query.filter(Customer.deleted_at == None).order_by(Customer.name).all()
    if request.method == 'POST':
        customer_id = to_int(request.form.get('customer_id'))
        apt_dt      = to_datetime(request.form.get('appointment_datetime'))
        if not customer_id or not apt_dt:
            flash('Müşteri ve geçerli tarih zorunludur.', 'danger')
            return render_template('appointments/form.html',
                                   appointment=None, customers=customers_list)
        if not Customer.query.filter_by(id=customer_id, deleted_at=None).first():
            flash('Geçerli bir müşteri seçin.', 'danger')
            return render_template('appointments/form.html',
                                   appointment=None, customers=customers_list)
        apt = Appointment(
            customer_id          = customer_id,
            vehicle_id           = to_int(request.form.get('vehicle_id')),
            appointment_datetime = apt_dt,
            duration_minutes     = to_int(request.form.get('duration_minutes'), 60),
            service_type         = request.form.get('service_type', '').strip() or None,
            notes                = request.form.get('notes', '').strip() or None,
            status               = 'scheduled',
            created_by_id        = session['user_id'],
        )
        db.session.add(apt)
        db.session.flush()
        db.session.add(Notification(
            message           = f'Yeni randevu: {apt.customer.name} – '
                                f'{apt.appointment_datetime.strftime("%d.%m.%Y %H:%M")}',
            notification_type = 'appointment',
            link              = '/randevular',
        ))
        log_action('OLUŞTUR', 'appointments', apt.id)
        db.session.commit()
        flash('Randevu oluşturuldu.', 'success')
        return redirect(url_for('appointments.list'))
    return render_template('appointments/form.html', appointment=None, customers=customers_list)


@appointments_bp.route('/randevular/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def edit(id):
    apt            = Appointment.query.get_or_404(id)
    customers_list = Customer.query.filter(Customer.deleted_at == None).order_by(Customer.name).all()
    if request.method == 'POST':
        customer_id = to_int(request.form.get('customer_id'))
        apt_dt      = to_datetime(request.form.get('appointment_datetime'))
        if not customer_id or not apt_dt:
            flash('Müşteri ve geçerli tarih zorunludur.', 'danger')
            return render_template('appointments/form.html',
                                   appointment=apt, customers=customers_list)
        if not Customer.query.filter_by(id=customer_id, deleted_at=None).first():
            flash('Geçerli bir müşteri seçin.', 'danger')
            return render_template('appointments/form.html',
                                   appointment=apt, customers=customers_list)
        apt.customer_id          = customer_id
        apt.vehicle_id           = to_int(request.form.get('vehicle_id'))
        apt.appointment_datetime = apt_dt
        apt.duration_minutes     = to_int(request.form.get('duration_minutes'), 60)
        apt.service_type         = request.form.get('service_type', '').strip() or None
        apt.notes                = request.form.get('notes', '').strip() or None
        apt.status               = request.form.get('status', 'scheduled')
        log_action('GÜNCELLE', 'appointments', id)
        db.session.commit()
        flash('Randevu güncellendi.', 'success')
        return redirect(url_for('appointments.list'))
    return render_template('appointments/form.html', appointment=apt, customers=customers_list)


@appointments_bp.route('/randevular/<int:id>/durum/<string:status>', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def set_status(id, status):
    if status not in ('scheduled', 'confirmed', 'completed', 'cancelled'):
        flash('Geçersiz durum.', 'danger')
        return redirect(url_for('appointments.list'))
    apt        = Appointment.query.get_or_404(id)
    apt.status = status
    log_action('GÜNCELLE', 'appointments', id, f'durum={status}')
    db.session.commit()
    flash('Randevu durumu güncellendi.', 'success')
    return redirect(url_for('appointments.list'))


@appointments_bp.route('/randevular/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def delete(id):
    apt = Appointment.query.get_or_404(id)
    db.session.delete(apt)
    log_action('SİL', 'appointments', id)
    db.session.commit()
    flash('Randevu silindi.', 'info')
    return redirect(url_for('appointments.list'))

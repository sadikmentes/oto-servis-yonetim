from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.extensions import db
from app.models import ServiceReminder, Vehicle
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.forms import to_int, to_date
from app.constants import REMINDER_PRESETS

reminders_bp = Blueprint('reminders', __name__)


@reminders_bp.route('/hatirlatmalar')
@login_required
def list():
    show_done = request.args.get('done') == '1'
    q = ServiceReminder.query
    if show_done:
        q    = q.filter(ServiceReminder.is_completed == True)
        items = q.order_by(ServiceReminder.completed_at.desc()).limit(100).all()
    else:
        q    = q.filter(ServiceReminder.is_completed == False)
        items = q.order_by(ServiceReminder.due_date.asc()).all()

    overdue_count  = ServiceReminder.query.filter(
        ServiceReminder.is_completed == False,
        ServiceReminder.due_date     <  date.today(),
    ).count()
    upcoming_count = ServiceReminder.query.filter(
        ServiceReminder.is_completed == False,
        ServiceReminder.due_date     >= date.today(),
    ).count()

    return render_template('reminders/index.html',
        reminders      = items,
        show_done      = show_done,
        overdue_count  = overdue_count,
        upcoming_count = upcoming_count,
        presets        = REMINDER_PRESETS,
    )


@reminders_bp.route('/hatirlatmalar/yeni', methods=['POST'])
@login_required
@role_required('admin', 'receptionist', 'technician')
def new():
    vehicle_id   = to_int(request.form.get('vehicle_id'))
    wo_id        = to_int(request.form.get('work_order_id'))
    service_type = request.form.get('service_type', '').strip()
    duration_days = to_int(request.form.get('duration_days'), 0)
    custom_date  = request.form.get('due_date', '').strip()
    notes        = request.form.get('notes', '').strip() or None

    if not vehicle_id:
        flash('Araç seçimi zorunlu.', 'danger')
        return redirect(request.referrer or url_for('reminders.list'))
    vehicle = Vehicle.query.filter_by(id=vehicle_id, deleted_at=None).first_or_404()

    if custom_date:
        due = to_date(custom_date)
        if not due:
            flash('Geçersiz tarih.', 'danger')
            return redirect(request.referrer or url_for('reminders.list'))
    elif duration_days > 0:
        due = date.today() + timedelta(days=duration_days)
    else:
        flash('Süre veya tarih girilmeli.', 'danger')
        return redirect(request.referrer or url_for('reminders.list'))

    if not service_type:
        flash('Servis türü zorunlu.', 'danger')
        return redirect(request.referrer or url_for('reminders.list'))

    rem = ServiceReminder(
        vehicle_id    = vehicle.id,
        customer_id   = vehicle.customer_id,
        work_order_id = wo_id,
        service_type  = service_type,
        due_date      = due,
        notes         = notes,
        created_by_id = session['user_id'],
    )
    db.session.add(rem)
    log_action('OLUŞTUR', 'service_reminders', None,
               f'{service_type} – {vehicle.plate} – {due}')
    db.session.commit()
    flash(f'Hatırlatma eklendi: {service_type} ({due.strftime("%d.%m.%Y")})', 'success')
    return redirect(request.referrer or url_for('reminders.list'))


@reminders_bp.route('/hatirlatmalar/<int:id>/tamam', methods=['POST'])
@login_required
def complete(id):
    rem              = ServiceReminder.query.get_or_404(id)
    rem.is_completed = True
    rem.completed_at = datetime.utcnow()
    log_action('TAMAMLA', 'service_reminders', id, rem.service_type)
    db.session.commit()
    flash('Hatırlatma tamamlandı.', 'success')
    return redirect(request.referrer or url_for('reminders.list'))


@reminders_bp.route('/hatirlatmalar/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def delete(id):
    rem = ServiceReminder.query.get_or_404(id)
    db.session.delete(rem)
    log_action('SİL', 'service_reminders', id, rem.service_type)
    db.session.commit()
    flash('Hatırlatma silindi.', 'info')
    return redirect(request.referrer or url_for('reminders.list'))

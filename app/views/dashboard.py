import json
from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, session
from sqlalchemy import func
from app.extensions import db
from app.models import WorkOrder, Appointment, Part, ServiceReminder, WorkOrderOperation
from app.utils.decorators import login_required
from app.services.stock_service import calc_revenue, calc_parts_cost

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/panel')
@login_required
def index():
    today      = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end   = datetime.combine(today, datetime.max.time())
    role = session.get('user_role')
    uid  = session.get('user_id')

    today_vehicles = WorkOrder.query.filter(
        WorkOrder.created_at.between(today_start, today_end),
        WorkOrder.deleted_at == None,
    ).count()

    pending = WorkOrder.query.filter(
        WorkOrder.status != 'completed',
        WorkOrder.deleted_at == None,
    ).count()

    completed_today = WorkOrder.query.filter(
        WorkOrder.status == 'completed',
        WorkOrder.updated_at.between(today_start, today_end),
        WorkOrder.deleted_at == None,
    ).count()

    if role == 'technician':
        recent_orders = WorkOrder.query.filter(
            WorkOrder.technician_id == uid,
            WorkOrder.deleted_at    == None,
            WorkOrder.status        != 'completed',
        ).order_by(WorkOrder.created_at.desc()).limit(10).all()
    else:
        recent_orders = WorkOrder.query.filter(
            WorkOrder.deleted_at == None,
            WorkOrder.status     != 'completed',
        ).order_by(WorkOrder.created_at.desc()).limit(10).all()

    upcoming_appointments = Appointment.query.filter(
        Appointment.appointment_datetime >= datetime.now(),
        Appointment.status.in_(['scheduled', 'confirmed']),
    ).order_by(Appointment.appointment_datetime).limit(5).all()

    critical_parts = Part.query.filter(
        Part.deleted_at == None,
        Part.stock_quantity <= Part.critical_stock_level,
    ).all()

    monthly_revenue     = 0
    monthly_parts_cost  = 0
    daily_revenue_data  = []
    monthly_chart_data  = []
    top_operations      = []

    if role in ('admin', 'receptionist'):
        ms = datetime.combine(today.replace(day=1), datetime.min.time())
        me = datetime.combine(today, datetime.max.time())
        # Ciro = sadece işçilik; parça maliyeti ayrı gösterilir
        monthly_revenue    = calc_revenue(ms, me)
        monthly_parts_cost = calc_parts_cost(ms, me)

        if role == 'admin':
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                ds  = datetime.combine(day, datetime.min.time())
                de  = datetime.combine(day, datetime.max.time())
                # Günlük ciro = işçilik (parça hariç)
                daily_revenue_data.append({'date': day.strftime('%d/%m'),
                                           'revenue': calc_revenue(ds, de)})

            for i in range(5, -1, -1):
                m_off = today.replace(day=1) - timedelta(days=i * 30)
                m     = m_off.replace(day=1)
                m_ms  = datetime.combine(m, datetime.min.time())
                m_last = (m.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                m_me  = datetime.combine(m_last, datetime.max.time())
                monthly_chart_data.append({'month': m.strftime('%b %Y'),
                                           'revenue': calc_revenue(m_ms, m_me)})

            top_ops_q = db.session.query(
                WorkOrderOperation.description,
                func.count(WorkOrderOperation.id).label('cnt'),
                func.sum(WorkOrderOperation.labor_cost).label('total'),
            ).group_by(WorkOrderOperation.description)\
             .order_by(func.count(WorkOrderOperation.id).desc()).limit(5).all()
            top_operations = [
                {'name': r.description, 'count': r.cnt, 'total': float(r.total or 0)}
                for r in top_ops_q
            ]

    overdue_count = 0
    if role != 'technician':
        overdue_count = WorkOrder.query.filter(
            WorkOrder.estimated_delivery < datetime.utcnow(),
            WorkOrder.status    != 'completed',
            WorkOrder.deleted_at == None,
        ).count()

    upcoming_reminders = ServiceReminder.query.filter(
        ServiceReminder.is_completed == False,
        ServiceReminder.due_date     <= today + timedelta(days=30),
    ).order_by(ServiceReminder.due_date.asc()).limit(6).all()

    overdue_reminders_count = ServiceReminder.query.filter(
        ServiceReminder.is_completed == False,
        ServiceReminder.due_date     < today,
    ).count()

    return render_template('dashboard.html',
        today_vehicles       = today_vehicles,
        pending              = pending,
        completed_today      = completed_today,
        monthly_revenue      = monthly_revenue,
        monthly_parts_cost   = monthly_parts_cost,
        recent_orders        = recent_orders,
        upcoming_appointments = upcoming_appointments,
        critical_parts       = critical_parts,
        overdue_count        = overdue_count,
        upcoming_reminders   = upcoming_reminders,
        overdue_reminders_count = overdue_reminders_count,
        daily_revenue_data   = json.dumps(daily_revenue_data),
        monthly_chart_data   = json.dumps(monthly_chart_data),
        top_operations       = json.dumps(top_operations),
    )

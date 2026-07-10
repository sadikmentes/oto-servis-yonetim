from datetime import date, datetime, timedelta
from flask import Blueprint, render_template
from sqlalchemy import func, extract
from app.extensions import db
from app.models import (Vehicle, WorkOrder, WorkOrderOperation, WorkOrderPart,
                        Part, User, Invoice, AuditLog)
from app.utils.decorators import login_required, role_required
from app.services.stock_service import calc_revenue, calc_parts_cost, calc_labor_collection

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/raporlar')
@login_required
@role_required('admin')
def index():
    today = date.today()

    # En çok iş gören araç modelleri
    top_models = db.session.query(
        Vehicle.brand, Vehicle.model,
        func.count(WorkOrder.id).label('cnt'),
    ).join(WorkOrder, Vehicle.id == WorkOrder.vehicle_id)\
     .filter(WorkOrder.deleted_at == None)\
     .group_by(Vehicle.brand, Vehicle.model)\
     .order_by(func.count(WorkOrder.id).desc()).limit(10).all()

    # En çok yapılan işlemler
    top_operations = db.session.query(
        WorkOrderOperation.description,
        func.count(WorkOrderOperation.id).label('cnt'),
        func.sum(WorkOrderOperation.labor_cost).label('revenue'),
    ).group_by(WorkOrderOperation.description)\
     .order_by(func.count(WorkOrderOperation.id).desc()).limit(10).all()

    # En çok kullanılan parçalar
    top_parts = db.session.query(
        Part.name,
        func.sum(WorkOrderPart.quantity).label('qty'),
        func.sum(WorkOrderPart.quantity * WorkOrderPart.unit_price).label('revenue'),
    ).join(Part, WorkOrderPart.part_id == Part.id)\
     .group_by(Part.name)\
     .order_by(func.sum(WorkOrderPart.quantity).desc()).limit(10).all()

    # Teknisyen performansı
    tech_perf = db.session.query(
        User.name,
        func.count(WorkOrder.id).label('cnt'),
        func.sum(WorkOrderOperation.labor_cost).label('revenue'),
    ).join(WorkOrder, User.id == WorkOrder.technician_id)\
     .join(WorkOrderOperation, WorkOrder.id == WorkOrderOperation.work_order_id)\
     .filter(WorkOrder.deleted_at == None)\
     .group_by(User.name)\
     .order_by(func.count(WorkOrder.id).desc()).all()

    # Aylık özet (son 6 ay)
    # CİRO = sadece işçilik (parça satışı ciroya dahil DEĞİL).
    # Parça alış maliyeti ayrı sütun/panelde gösterilir.
    monthly_summary = []
    total_revenue   = 0.0
    total_parts_cost = 0.0
    for i in range(5, -1, -1):
        d  = (today.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        ms = datetime.combine(d, datetime.min.time())
        last_day = (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        me = datetime.combine(last_day, datetime.max.time())

        rev   = calc_revenue(ms, me)         # işçilik cirosu
        pcost = calc_parts_cost(ms, me)      # parça alış maliyeti
        total_revenue    += rev
        total_parts_cost += pcost

        order_cnt = WorkOrder.query.filter(
            extract('year',  WorkOrder.created_at) == d.year,
            extract('month', WorkOrder.created_at) == d.month,
            WorkOrder.deleted_at == None,
        ).count()
        monthly_summary.append({
            'month':      d.strftime('%B %Y'),
            'revenue':    rev,
            'parts_cost': pcost,
            'orders':     order_cnt,
        })

    # İşçilik bazlı tahsilat: anında ciroya giren tahsilat + beklenen ödeme
    labor_coll = calc_labor_collection()

    audit_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(50).all()

    return render_template('reports/index.html',
        top_models       = top_models,
        top_operations   = top_operations,
        top_parts        = top_parts,
        tech_perf        = tech_perf,
        monthly_summary  = monthly_summary,
        total_revenue    = total_revenue,
        total_parts_cost = total_parts_cost,
        collected_labor  = labor_coll['collected_labor'],
        expected_labor   = labor_coll['expected_labor'],
        audit_logs       = audit_logs,
    )

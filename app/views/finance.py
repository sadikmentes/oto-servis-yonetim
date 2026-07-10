from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.extensions import db
from app.models import WorkOrder, Invoice, Payment
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.services.stock_service import calc_revenue
from app.services.numbering import generate_invoice_no
from app.utils.forms import to_float

finance_bp = Blueprint('finance', __name__)


@finance_bp.route('/finans')
@login_required
@role_required('admin', 'receptionist')
def index():
    today       = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end   = datetime.combine(today, datetime.max.time())
    week_start  = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
    month_start = datetime.combine(today.replace(day=1), datetime.min.time())

    today_rev  = calc_revenue(today_start, today_end)
    week_rev   = calc_revenue(week_start,  today_end)
    month_rev  = calc_revenue(month_start, today_end)
    total_rev  = calc_revenue()

    recent_completed = WorkOrder.query.filter(
        WorkOrder.status     == 'completed',
        WorkOrder.deleted_at == None,
    ).order_by(
        WorkOrder.actual_delivery.desc().nullslast(),
        WorkOrder.updated_at.desc(),
    ).limit(30).all()

    return render_template('finance/index.html',
        today_rev        = today_rev,
        week_rev         = week_rev,
        month_rev        = month_rev,
        total_rev        = total_rev,
        recent_completed = recent_completed,
    )


@finance_bp.route('/finans/fatura-olustur/<int:wo_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'receptionist')
def create_invoice(wo_id):
    wo = WorkOrder.query.filter_by(id=wo_id, deleted_at=None).first_or_404()
    if wo.invoice:
        flash('Bu iş emri için zaten fatura oluşturulmuş.', 'warning')
        return redirect(url_for('finance.invoice_detail', id=wo.invoice.id))
    if request.method == 'POST':
        labor    = to_float(request.form.get('labor_total'), 0)
        parts    = to_float(request.form.get('parts_total'), 0)
        tax      = to_float(request.form.get('tax_rate'),   20)
        discount = to_float(request.form.get('discount'),    0)
        subtotal = labor + parts
        total    = subtotal + subtotal * (tax / 100) - discount
        inv = Invoice(
            invoice_no    = generate_invoice_no(),
            work_order_id = wo_id,
            customer_id   = wo.customer_id,
            labor_total   = labor,
            parts_total   = parts,
            tax_rate      = tax,
            discount      = discount,
            total_amount  = total,
            paid_amount   = 0,
            status        = 'pending',
            notes         = request.form.get('notes', ''),
        )
        db.session.add(inv)
        db.session.flush()

        # ── İş emrinde alınan avans/parçalı ödemeleri faturaya devret ──
        # Ödemeler tek kaynakta (fatura) toplansın diye iş emri ödemeleri
        # faturaya taşınır (kopyalanıp iş emrinden silinir → çift sayım olmaz).
        prepaid = 0
        for wp in list(wo.payments):
            db.session.add(Payment(
                invoice_id = inv.id,
                amount     = wp.amount,
                method     = wp.method,
                category   = wp.category or 'labor',
                notes      = ((wp.notes + ' ') if wp.notes else '') + '(iş emrinden devreden avans)',
                user_id    = wp.user_id,
                created_at = wp.created_at,
            ))
            prepaid += wp.amount or 0
            db.session.delete(wp)
        if prepaid > 0:
            inv.paid_amount = min(prepaid, total)
            inv.status = 'paid' if (total > 0 and inv.paid_amount >= total) else 'partial'

        log_action('FATURA OLUŞTUR', 'invoices', inv.id, inv.invoice_no)
        db.session.commit()
        flash(f'Fatura {inv.invoice_no} oluşturuldu.', 'success')
        return redirect(url_for('finance.invoice_detail', id=inv.id))
    return render_template('finance/create_invoice.html', wo=wo)


@finance_bp.route('/finans/fatura/<int:id>')
@login_required
@role_required('admin', 'receptionist')
def invoice_detail(id):
    inv = Invoice.query.get_or_404(id)
    return render_template('finance/invoice_detail.html', invoice=inv)


@finance_bp.route('/finans/fatura/<int:id>/odeme', methods=['POST'])
@login_required
@role_required('admin', 'receptionist')
def add_payment(id):
    inv    = Invoice.query.get_or_404(id)
    amount = to_float(request.form.get('amount'), 0)
    if amount <= 0:
        flash('Geçerli bir tutar girin.', 'danger')
        return redirect(url_for('finance.invoice_detail', id=id))
    category = request.form.get('category', 'labor')
    if category not in ('labor', 'parts'):
        category = 'labor'
    db.session.add(Payment(
        invoice_id = id,
        amount     = amount,
        method     = request.form.get('method', 'cash'),
        category   = category,
        notes      = request.form.get('notes', ''),
        user_id    = session['user_id'],
    ))
    inv.paid_amount += amount
    if inv.paid_amount >= inv.total_amount:
        inv.status      = 'paid'
        inv.paid_amount = inv.total_amount
    else:
        inv.status = 'partial'
    log_action('ÖDEME', 'payments', id, f'{amount} TL ödeme alındı')
    db.session.commit()
    flash(f'{amount:,.2f} TL ödeme alındı.', 'success')
    return redirect(url_for('finance.invoice_detail', id=id))

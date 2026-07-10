from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.extensions import db
from app.models import User
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/admin/kullanicilar')
@login_required
@role_required('admin')
def users():
    users_list = User.query.filter(User.deleted_at == None).order_by(User.name).all()
    return render_template('admin/users.html', users=users_list)


@admin_bp.route('/admin/kullanicilar/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def user_new():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        if User.query.filter_by(username=username).first():
            flash('Bu kullanıcı adı zaten kullanılıyor.', 'danger')
            return render_template('admin/user_form.html', user=None)
        u = User(
            username = username,
            name     = request.form.get('name',  '').strip(),
            role     = request.form.get('role',  'receptionist'),
            email    = request.form.get('email', '').strip() or None,
            phone    = request.form.get('phone', '').strip() or None,
        )
        u.set_password(request.form.get('password', 'sifre123'))
        db.session.add(u)
        db.session.flush()
        log_action('OLUŞTUR', 'users', u.id, f'Kullanıcı: {u.username}')
        db.session.commit()
        flash(f'{u.name} kullanıcısı oluşturuldu.', 'success')
        return redirect(url_for('admin.users'))
    return render_template('admin/user_form.html', user=None)


@admin_bp.route('/admin/kullanicilar/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def user_edit(id):
    u = User.query.filter_by(id=id, deleted_at=None).first_or_404()
    if request.method == 'POST':
        u.name      = request.form.get('name',  '').strip()
        u.role      = request.form.get('role',  u.role)
        u.email     = request.form.get('email', '').strip() or None
        u.phone     = request.form.get('phone', '').strip() or None
        u.is_active = 'is_active' in request.form
        pw = request.form.get('password', '').strip()
        if pw:
            u.set_password(pw)
        log_action('GÜNCELLE', 'users', u.id, f'Kullanıcı güncellendi: {u.username}')
        db.session.commit()
        flash('Kullanıcı güncellendi.', 'success')
        return redirect(url_for('admin.users'))
    return render_template('admin/user_form.html', user=u)


@admin_bp.route('/admin/kullanicilar/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin')
def user_delete(id):
    if id == session['user_id']:
        flash('Kendinizi silemezsiniz.', 'danger')
        return redirect(url_for('admin.users'))
    u = User.query.filter_by(id=id, deleted_at=None).first_or_404()
    u.deleted_at = datetime.utcnow()
    u.is_active  = False
    log_action('SİL', 'users', id, f'Kullanıcı silindi: {u.username}')
    db.session.commit()
    flash(f'{u.name} silindi.', 'info')
    return redirect(url_for('admin.users'))


@admin_bp.route('/admin/kullanicilar/<int:id>/sifre-sifirla', methods=['POST'])
@login_required
@role_required('admin')
def reset_password(id):
    u      = User.query.filter_by(id=id, deleted_at=None).first_or_404()
    new_pw = request.form.get('new_password', '').strip()
    if len(new_pw) < 6:
        flash('Şifre en az 6 karakter olmalı.', 'danger')
    else:
        u.set_password(new_pw)
        log_action('ŞİFRE_SIFIRLA', 'users', u.id, f'{u.username} şifresi sıfırlandı')
        db.session.commit()
        flash(f'{u.name} şifresi güncellendi.', 'success')
    return redirect(url_for('admin.users'))

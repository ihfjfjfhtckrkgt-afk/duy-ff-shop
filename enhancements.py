import os, shutil
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, send_file
from flask_login import login_required, current_user
from sqlalchemy import func
from app import db, User, Transaction, Stock, Notification, admin_required

bp = Blueprint('extra', __name__)

class Profile(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey('user.id'),unique=True,nullable=False)
    points=db.Column(db.Integer,default=0,nullable=False); total_spent=db.Column(db.Integer,default=0,nullable=False)
    referral_code=db.Column(db.String(16),unique=True,nullable=False); referred_by=db.Column(db.Integer,db.ForeignKey('user.id'))
    last_checkin=db.Column(db.Date)
class Coupon(db.Model):
    id=db.Column(db.Integer,primary_key=True); code=db.Column(db.String(32),unique=True,nullable=False)
    percent=db.Column(db.Integer,default=0); amount=db.Column(db.Integer,default=0); max_uses=db.Column(db.Integer,default=0); used=db.Column(db.Integer,default=0); active=db.Column(db.Boolean,default=True)
class CouponUse(db.Model):
    id=db.Column(db.Integer,primary_key=True); coupon_id=db.Column(db.Integer,db.ForeignKey('coupon.id')); user_id=db.Column(db.Integer,db.ForeignKey('user.id')); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class ChatMessage(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey('user.id')); sender=db.Column(db.String(10)); body=db.Column(db.String(2000)); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Complaint(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey('user.id')); subject=db.Column(db.String(120)); body=db.Column(db.String(2000)); status=db.Column(db.String(20),default='open'); refund_amount=db.Column(db.Integer,default=0); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Notice(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey('user.id')); body=db.Column(db.String(255)); is_read=db.Column(db.Boolean,default=False); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Audit(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey('user.id')); event=db.Column(db.String(80)); detail=db.Column(db.String(255)); created_at=db.Column(db.DateTime,default=datetime.utcnow)

def profile(uid):
    p=Profile.query.filter_by(user_id=uid).first()
    if not p:
        p=Profile(user_id=uid,referral_code=os.urandom(4).hex().upper()); db.session.add(p); db.session.commit()
    return p

@bp.route('/account')
@login_required
def account():
    p=profile(current_user.id); tier='Đồng'
    if p.total_spent>=1000000: tier='Kim cương'
    elif p.total_spent>=500000: tier='Vàng'
    elif p.total_spent>=100000: tier='Bạc'
    notices=Notice.query.filter_by(user_id=current_user.id).order_by(Notice.id.desc()).limit(20).all()
    return render_template('extra_account.html',p=p,tier=tier,notices=notices)

@bp.route('/checkin',methods=['POST'])
@login_required
def checkin():
    p=profile(current_user.id)
    if p.last_checkin==date.today(): flash('Bạn đã điểm danh hôm nay.','error')
    else:
        p.last_checkin=date.today(); p.points+=10; db.session.add(Notice(user_id=current_user.id,body='Điểm danh thành công: +10 điểm.')); db.session.commit(); flash('Bạn nhận 10 điểm!','success')
    return redirect(url_for('extra.account'))

@bp.route('/leaderboard')
def leaderboard():
    rows=Profile.query.order_by(Profile.total_spent.desc(),Profile.points.desc()).limit(50).all()
    return render_template('extra_leaderboard.html',rows=rows)

@bp.route('/support',methods=['GET','POST'])
@login_required
def support():
    if request.method=='POST':
        body=request.form.get('body','').strip()[:2000]
        if body: db.session.add(ChatMessage(user_id=current_user.id,sender='user',body=body)); db.session.commit(); flash('Đã gửi tin nhắn cho Admin.','success')
        return redirect(url_for('extra.support'))
    messages=ChatMessage.query.filter_by(user_id=current_user.id).order_by(ChatMessage.id.asc()).all()
    return render_template('extra_support.html',messages=messages)

@bp.route('/admin/support')
@admin_required
def support_admin():
    ids=db.session.query(ChatMessage.user_id).distinct().all(); users=[db.session.get(User,x[0]) for x in ids]
    return render_template('extra_admin_support.html',users=users)
@bp.route('/admin/support/<int:uid>',methods=['GET','POST'])
@admin_required
def support_reply(uid):
    u=db.session.get(User,uid)
    if not u: abort(404)
    if request.method=='POST':
        body=request.form.get('body','').strip()[:2000]
        if body: db.session.add(ChatMessage(user_id=uid,sender='admin',body=body)); db.session.add(Notice(user_id=uid,body='Admin đã trả lời tin nhắn hỗ trợ.')); db.session.commit()
        return redirect(url_for('extra.support_reply',uid=uid))
    messages=ChatMessage.query.filter_by(user_id=uid).order_by(ChatMessage.id.asc()).all()
    return render_template('extra_support.html',messages=messages,admin_mode=True,customer=u)

@bp.route('/complaints',methods=['GET','POST'])
@login_required
def complaints():
    if request.method=='POST':
        s=request.form.get('subject','').strip()[:120]; b=request.form.get('body','').strip()[:2000]
        if s and b: db.session.add(Complaint(user_id=current_user.id,subject=s,body=b)); db.session.commit(); flash('Đã gửi khiếu nại.','success')
        return redirect(url_for('extra.complaints'))
    rows=Complaint.query.filter_by(user_id=current_user.id).order_by(Complaint.id.desc()).all()
    return render_template('extra_complaints.html',rows=rows)
@bp.route('/admin/complaints')
@admin_required
def complaints_admin(): return render_template('extra_admin_complaints.html',rows=Complaint.query.order_by(Complaint.id.desc()).all())
@bp.route('/admin/complaints/<int:cid>/<action>',methods=['POST'])
@admin_required
def complaint_action(cid,action):
    c=db.session.get(Complaint,cid)
    if not c or action not in ('resolve','reject','refund'): abort(404)
    if action=='refund' and c.status!='refunded':
        try: amount=max(0,min(10000000,int(request.form.get('amount','0'))))
        except ValueError: amount=0
        if amount:
            u=db.session.get(User,c.user_id); u.balance+=amount; db.session.add(Transaction(user_id=u.id,amount=amount,kind='refund',note=f'Hoàn tiền khiếu nại #{cid}')); c.refund_amount=amount; c.status='refunded'; db.session.add(Notice(user_id=u.id,body=f'Đã hoàn {amount:,}đ cho khiếu nại #{cid}.'))
    elif action=='resolve': c.status='resolved'
    else: c.status='rejected'
    db.session.commit(); return redirect(url_for('extra.complaints_admin'))

@bp.route('/notifications')
@login_required
def notifications():
    rows=Notice.query.filter_by(user_id=current_user.id).order_by(Notice.id.desc()).limit(50).all()
    for n in rows: n.is_read=True
    db.session.commit(); return render_template('extra_notifications.html',rows=rows)

@bp.route('/coupon/apply',methods=['POST'])
@login_required
def coupon_apply():
    from flask import session
    code=request.form.get('code','').strip().upper(); c=Coupon.query.filter_by(code=code,active=True).first()
    if not c or (c.max_uses and c.used>=c.max_uses) or CouponUse.query.filter_by(coupon_id=c.id,user_id=current_user.id).first(): flash('Mã không hợp lệ hoặc đã sử dụng.','error')
    else: session['active_coupon']=c.code; flash('Đã áp dụng mã giảm giá cho lượt tiếp theo.','success')
    return redirect(url_for('index'))

@bp.route('/admin/coupon',methods=['POST'])
@admin_required
def coupon_create():
    code=request.form.get('code','').strip().upper()
    try: percent=max(0,min(90,int(request.form.get('percent','0')))); amount=max(0,min(1000000,int(request.form.get('amount','0')))); uses=max(0,int(request.form.get('uses','0')))
    except ValueError: percent=amount=uses=0
    if len(code)<3 or Coupon.query.filter_by(code=code).first(): flash('Mã không hợp lệ hoặc đã tồn tại.','error')
    else: db.session.add(Coupon(code=code,percent=percent,amount=amount,max_uses=uses)); db.session.commit(); flash('Đã tạo mã giảm giá.','success')
    return redirect(url_for('admin'))

@bp.route('/admin/finance')
@admin_required
def finance():
    revenue=db.session.query(func.coalesce(func.sum(-Transaction.amount),0)).filter(Transaction.amount<0).scalar() or 0
    refunds=db.session.query(func.coalesce(func.sum(Transaction.amount),0)).filter(Transaction.kind=='refund').scalar() or 0
    costs=db.session.query(func.coalesce(func.sum(Stock.cost_price),0)).filter(Stock.sold.is_(True)).scalar() or 0
    return render_template('extra_finance.html',revenue=revenue,refunds=refunds,costs=costs,profit=revenue-refunds-costs)

@bp.route('/admin/backup')
@admin_required
def backup():
    uri=db.engine.url
    if uri.get_backend_name()!='sqlite': abort(400)
    path=uri.database
    if not path or not os.path.exists(path): abort(404)
    os.makedirs('backups',exist_ok=True); stamp=datetime.utcnow().strftime('%Y%m%d-%H%M%S'); target=os.path.join('backups',f'shop-{stamp}.db'); shutil.copy2(path,target)
    return send_file(target,as_attachment=True,download_name=f'duy-ff-shop-backup-{stamp}.db')

@bp.app_context_processor
def inject_extra():
    if current_user.is_authenticated and not current_user.is_admin:
        return {'extra_unread':Notice.query.filter_by(user_id=current_user.id,is_read=False).count()}
    return {'extra_unread':0}

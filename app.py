import os, json, secrets, random
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, abort, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import requests

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change-this-before-deploying-' + secrets.token_hex(16))
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///shop.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    balance = db.Column(db.Integer, default=0, nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def set_password(self, p): self.password_hash = generate_password_hash(p)
    def check_password(self, p): return check_password_hash(self.password_hash, p)

class Prize(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mode = db.Column(db.String(16), nullable=False) # wheel / blindbox
    name = db.Column(db.String(80), nullable=False)
    stock_category = db.Column(db.String(40), nullable=False, default='none')
    weight = db.Column(db.Float, nullable=False, default=1)
    active = db.Column(db.Boolean, default=True)

class Stock(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(40), nullable=False)
    account_login = db.Column(db.String(160), nullable=False)
    account_password = db.Column(db.String(160), nullable=False)
    note = db.Column(db.String(255), default='')
    sold = db.Column(db.Boolean, default=False, nullable=False)
    sold_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    sold_at = db.Column(db.DateTime)
    cost_price = db.Column(db.Integer, default=0, nullable=False)

class Topup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    transfer_code = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(16), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(32), nullable=False)
    note = db.Column(db.String(255), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class DrawLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    mode = db.Column(db.String(16), nullable=False)
    prize_name = db.Column(db.String(80), nullable=False)
    stock_id = db.Column(db.Integer, db.ForeignKey('stock.id'))
    cost = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(uid): return db.session.get(User, int(uid))

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*a, **kw):
        if not current_user.is_admin: abort(403)
        return fn(*a, **kw)
    return wrapped

def setting(key, default):
    row = db.session.get(SiteSetting, key)
    return row.value if row else default

class SiteSetting(db.Model):
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(255), nullable=False)

def set_setting(key, value):
    row = db.session.get(SiteSetting, key)
    if row: row.value = str(value)
    else: db.session.add(SiteSetting(key=key, value=str(value)))

def init_db():
    db.create_all()
    from sqlalchemy import inspect, text
    if 'cost_price' not in {c['name'] for c in inspect(db.engine).get_columns('stock')}:
        db.session.execute(text('ALTER TABLE stock ADD COLUMN cost_price INTEGER NOT NULL DEFAULT 0'))
        db.session.commit()
    admin_name = os.getenv('ADMIN_USERNAME', 'admin')
    admin_pass = os.getenv('ADMIN_PASSWORD', 'ChangeMe123!')
    if not User.query.filter_by(username=admin_name).first():
        u = User(username=admin_name, is_admin=True); u.set_password(admin_pass); db.session.add(u)
    if not Prize.query.first():
        defaults = [
          ('wheel','Acc VIP','vip',5),('wheel','Acc hiếm','rare',15),('wheel','Acc thường','normal',50),('wheel','Chúc may mắn lần sau','none',30),
          ('blindbox','Acc VIP','vip',5),('blindbox','Acc hiếm','rare',20),('blindbox','Acc thường','normal',65),('blindbox','Quà an ủi','none',10)]
        for mode,name,cat,w in defaults: db.session.add(Prize(mode=mode,name=name,stock_category=cat,weight=w))
    for k,v in [('wheel_price','10000'),('blindbox_price','20000'),('bank_name','Vietcombank'),('bank_owner','TRUONG THE HUY'),('bank_account','1068952268')]:
        if not db.session.get(SiteSetting,k): set_setting(k,v)
    db.session.commit()

@app.context_processor
def inject_globals():
    return {'wheel_price': int(setting('wheel_price','10000')), 'blindbox_price': int(setting('blindbox_price','20000'))}

@app.route('/')
def index():
    wheel = Prize.query.filter_by(mode='wheel',active=True).all()
    blind = Prize.query.filter_by(mode='blindbox',active=True).all()
    return render_template('index.html', wheel=wheel, blind=blind)

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name=request.form.get('username','').strip(); pw=request.form.get('password','')
        if len(name)<3 or len(name)>40 or len(pw)<8: flash('Tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự.','error')
        elif User.query.filter_by(username=name).first(): flash('Tên đăng nhập đã tồn tại.','error')
        else:
            u=User(username=name); u.set_password(pw); db.session.add(u); db.session.commit()
            from enhancements import Profile, Notice
            ref=(request.args.get('ref') or request.form.get('referral_code','')).strip().upper()
            inviter=Profile.query.filter_by(referral_code=ref).first() if ref else None
            profile=Profile(user_id=u.id,referral_code=secrets.token_hex(4).upper(),referred_by=inviter.user_id if inviter else None)
            db.session.add(profile)
            if inviter:
                inviter.points+=50; db.session.add(Notice(user_id=inviter.user_id,body=f'Có người đăng ký bằng mã giới thiệu của bạn. +50 điểm.'))
            db.session.commit(); login_user(u); return redirect(url_for('index'))
    return render_template('auth.html', title='Tạo tài khoản', register=True)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        if session.get('login_block_until',0)>datetime.utcnow().timestamp():
            flash('Bạn thử đăng nhập quá nhiều lần. Hãy đợi một lúc.','error'); return render_template('auth.html',title='Đăng nhập',register=False)

        u=User.query.filter_by(username=request.form.get('username','').strip()).first()
        if u and u.check_password(request.form.get('password','')): session['login_failures']=0; login_user(u); return redirect(url_for('admin') if u.is_admin else url_for('index'))
        session['login_failures']=session.get('login_failures',0)+1
        if session['login_failures']>=5: session['login_block_until']=datetime.utcnow().timestamp()+300; session['login_failures']=0
        flash('Thông tin đăng nhập không đúng.','error')
    return render_template('auth.html', title='Đăng nhập', register=False)

@app.route('/logout')
@login_required
def logout(): logout_user(); return redirect(url_for('index'))

@app.route('/topup', methods=['GET','POST'])
@login_required
def topup():
    if request.method=='POST':
        try: amount=int(request.form.get('amount','0'))
        except ValueError: amount=0
        code=request.form.get('transfer_code','').strip().upper()
        if amount<10000 or amount>10000000 or len(code)<4: flash('Số tiền tối thiểu 10.000đ và mã chuyển khoản tối thiểu 4 ký tự.','error')
        else:
            db.session.add(Topup(user_id=current_user.id,amount=amount,transfer_code=code)); db.session.commit(); flash('Đã gửi yêu cầu. Số dư chỉ tăng sau khi admin xác nhận giao dịch thực tế.','success'); return redirect(url_for('topup'))
    history=Topup.query.filter_by(user_id=current_user.id).order_by(Topup.id.desc()).limit(20).all()
    return render_template('topup.html', history=history, bank_owner=setting('bank_owner','TRUONG THE HUY'), bank_account=setting('bank_account','1068952268'))

@app.route('/draw/<mode>', methods=['POST'])
@login_required
def draw(mode):
    if mode not in ('wheel','blindbox'): abort(404)
    price=int(setting('wheel_price' if mode=='wheel' else 'blindbox_price','10000' if mode=='wheel' else '20000'))
    coupon_code=session.pop('active_coupon',None)
    coupon=None
    if coupon_code:
        from enhancements import Coupon, CouponUse
        coupon=Coupon.query.filter_by(code=coupon_code,active=True).first()
        if coupon and (coupon.max_uses and coupon.used>=coupon.max_uses or CouponUse.query.filter_by(coupon_id=coupon.id,user_id=current_user.id).first()): coupon=None
        if coupon:
            price=max(1000,price-(price*coupon.percent//100)-coupon.amount)
            coupon.used+=1; db.session.add(CouponUse(coupon_id=coupon.id,user_id=current_user.id))
    prizes=Prize.query.filter_by(mode=mode,active=True).all()
    if not prizes: flash('Chưa có phần thưởng.','error'); return redirect(url_for('index'))
    if current_user.balance<price: flash('Số dư không đủ. Hãy nạp tiền trước.','error'); return redirect(url_for('topup'))
    available=[]
    for p in prizes:
        if p.stock_category=='none' or Stock.query.filter_by(category=p.stock_category,sold=False).first(): available.append(p)
    if not available: flash('Kho acc đang hết.','error'); return redirect(url_for('index'))
    current_user.balance-=price
    chosen=random.choices(available,weights=[max(0.0001,p.weight) for p in available],k=1)[0]
    item=None
    if chosen.stock_category!='none':
        item=Stock.query.filter_by(category=chosen.stock_category,sold=False).with_for_update().first()
        if item: item.sold=True; item.sold_to=current_user.id; item.sold_at=datetime.utcnow()
        else: chosen=next((p for p in available if p.stock_category=='none'),chosen)
    db.session.add(Transaction(user_id=current_user.id,amount=-price,kind=mode,note=chosen.name))
    db.session.add(DrawLog(user_id=current_user.id,mode=mode,prize_name=chosen.name,stock_id=item.id if item else None,cost=price))
    from enhancements import Profile, Notice
    prof=Profile.query.filter_by(user_id=current_user.id).first()
    if prof: prof.total_spent+=price; prof.points+=max(1,price//10000)
    db.session.add(Notice(user_id=current_user.id,body=f'Kết quả {mode}: {chosen.name}.'))
    db.session.commit()
    if item and item.sold_to==current_user.id: flash(f'Chúc mừng! {chosen.name} — tài khoản: {item.account_login} | Mật khẩu: {item.account_password}','success')
    else: flash(f'Kết quả: {chosen.name}. Chúc bạn may mắn lần sau!','success')
    return redirect(url_for('index'))

@app.route('/history')
@login_required
def history():
    logs=DrawLog.query.filter_by(user_id=current_user.id).order_by(DrawLog.id.desc()).all()
    tx=Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.id.desc()).all()
    return render_template('history.html', logs=logs, tx=tx)

@app.route('/admin')
@admin_required
def admin():
    users=User.query.order_by(User.id.desc()).limit(50).all(); pending=Topup.query.filter_by(status='pending').order_by(Topup.id.asc()).all()
    prizes=Prize.query.order_by(Prize.mode,Prize.id).all(); stocks=Stock.query.order_by(Stock.id.desc()).limit(30).all()
    return render_template('admin.html',users=users,pending=pending,prizes=prizes,stocks=stocks)

@app.route('/admin/topup/<int:tid>/<action>',methods=['POST'])
@admin_required
def review_topup(tid,action):
    t=db.session.get(Topup,tid)
    if not t or t.status!='pending' or action not in ('approve','reject'): abort(404)
    if action=='approve':
        t.status='approved'; u=db.session.get(User,t.user_id); u.balance+=t.amount; db.session.add(Transaction(user_id=u.id,amount=t.amount,kind='topup',note=f'Nạp tiền #{t.id}'))
        from enhancements import Notice
        db.session.add(Notice(user_id=u.id,body=f'Yêu cầu nạp tiền #{t.id} đã được duyệt: +{t.amount:,}đ.'))
    else: t.status='rejected'
    db.session.commit(); flash('Đã cập nhật yêu cầu nạp tiền.','success'); return redirect(url_for('admin'))

@app.route('/admin/prize/<int:pid>',methods=['POST'])
@admin_required
def edit_prize(pid):
    p=db.session.get(Prize,pid)
    if not p: abort(404)
    p.weight=max(0.0,min(100.0,float(request.form.get('weight','0')))); p.name=request.form.get('name',p.name).strip()[:80]
    p.active=request.form.get('active')=='on'; db.session.commit(); flash('Đã lưu phần thưởng. Tỷ lệ hiển thị được tính theo tổng trọng số đang bật.','success'); return redirect(url_for('admin'))

@app.route('/admin/settings',methods=['POST'])
@admin_required
def edit_settings():
    for key in ('wheel_price','blindbox_price'):
        try: val=max(1000,min(10000000,int(request.form.get(key,'0'))))
        except ValueError: val=10000
        set_setting(key,val)
    db.session.commit(); flash('Đã lưu giá.','success'); return redirect(url_for('admin'))

@app.route('/admin/stock',methods=['POST'])
@admin_required
def add_stock():
    category=request.form.get('category','normal'); login=request.form.get('account_login','').strip(); password=request.form.get('account_password','').strip()
    if category not in ('vip','rare','normal') or not login or not password: flash('Thiếu thông tin acc.','error')
    else: db.session.add(Stock(category=category,account_login=login,account_password=password,note=request.form.get('note','')[:255],cost_price=max(0,int(request.form.get('cost_price','0') or 0)))); db.session.commit(); flash('Đã thêm acc vào kho.','success')
    return redirect(url_for('admin'))

@app.route('/api/chat',methods=['POST'])
def chat():
    msg=(request.json or {}).get('message','').strip()[:1500]
    if not msg: return jsonify(reply='Bạn muốn shop hỗ trợ vấn đề gì?')
    key=os.getenv('OPENAI_API_KEY')
    if not key: return jsonify(reply='Xin chào! Mình là trợ lý shop. Hiện AI chưa được kết nối API nên bạn có thể hỏi về cách đăng ký, nạp tiền, mua acc hoặc liên hệ admin để được hỗ trợ nhé.')
    try:
        r=requests.post(os.getenv('OPENAI_BASE_URL','https://api.openai.com/v1')+'/chat/completions',headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':os.getenv('OPENAI_MODEL','gpt-4o-mini'),'messages':[{'role':'system','content':'Bạn là trợ lý CSKH shop Free Fire. Trả lời tiếng Việt, lịch sự, không tự xác nhận thanh toán, không tiết lộ thông tin tài khoản khách khác. Hướng dẫn khách xem trạng thái nạp trong website; chỉ admin mới xác nhận chuyển khoản.'},{'role':'user','content':msg}],'temperature':0.4},timeout=25)
        r.raise_for_status(); answer=r.json()['choices'][0]['message']['content']
        return jsonify(reply=answer[:4000])
    except Exception: return jsonify(reply='AI đang bận. Vui lòng thử lại hoặc liên hệ admin shop.')

@app.errorhandler(403)
def forbidden(e): return render_template('message.html',title='Không có quyền',message='Khu vực chỉ dành cho quản trị viên.'),403

import enhancements
app.register_blueprint(enhancements.bp)
import v3_features
app.register_blueprint(v3_features.v3)

with app.app_context(): init_db()

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT','5000')),debug=False)

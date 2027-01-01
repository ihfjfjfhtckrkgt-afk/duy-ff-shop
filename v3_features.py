"""DUY FF SHOP V3 add-on. Integrations are opt-in and require credentials."""
import os, secrets, requests
from datetime import datetime, timedelta
from flask import Blueprint, request, redirect, url_for, flash, jsonify, render_template_string, abort
from flask_login import login_required, current_user
from sqlalchemy import func
from app import app, db, User, Stock, Transaction, DrawLog, admin_required

v3=Blueprint("v3",__name__)

class Catalog(db.Model):
    id=db.Column(db.Integer,primary_key=True); stock_id=db.Column(db.Integer,db.ForeignKey("stock.id"),unique=True)
    title=db.Column(db.String(100),nullable=False); rank=db.Column(db.String(40),default=""); skins=db.Column(db.String(255),default="")
    price=db.Column(db.Integer,default=0); description=db.Column(db.String(500),default=""); active=db.Column(db.Boolean,default=True)
class FlashSale(db.Model):
    id=db.Column(db.Integer,primary_key=True); title=db.Column(db.String(100)); discount_percent=db.Column(db.Integer,default=0)
    starts_at=db.Column(db.DateTime); ends_at=db.Column(db.DateTime); active=db.Column(db.Boolean,default=True)
class Review(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id")); stock_id=db.Column(db.Integer,db.ForeignKey("stock.id"))
    stars=db.Column(db.Integer); body=db.Column(db.String(1000)); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Badge(db.Model):
    id=db.Column(db.Integer,primary_key=True); code=db.Column(db.String(40),unique=True); title=db.Column(db.String(80)); description=db.Column(db.String(255))
class UserBadge(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id")); badge_id=db.Column(db.Integer,db.ForeignKey("badge.id")); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class StaffRole(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id"),unique=True); role=db.Column(db.String(20),default="support")
class RiskEvent(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id")); score=db.Column(db.Integer); reason=db.Column(db.String(255)); created_at=db.Column(db.DateTime,default=datetime.utcnow)
class PaymentEvent(db.Model):
    id=db.Column(db.Integer,primary_key=True); provider=db.Column(db.String(40)); external_id=db.Column(db.String(100),unique=True); amount=db.Column(db.Integer); status=db.Column(db.String(20)); created_at=db.Column(db.DateTime,default=datetime.utcnow)

def staff_required(fn):
    from functools import wraps
    @wraps(fn)
    @login_required
    def w(*a,**kw):
        if not current_user.is_admin and not StaffRole.query.filter_by(user_id=current_user.id).first(): abort(403)
        return fn(*a,**kw)
    return w

@v3.route("/market")
def market():
    rows=Catalog.query.filter_by(active=True).all()
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Chợ acc FF</h2><p>Danh mục acc do shop đăng bán. Chỉ hiển thị acc còn hàng.</p><div class="grid">{% for c in rows %}<article class="card"><h3>{{c.title}}</h3><p>Rank: {{c.rank}} · Skin: {{c.skins}}</p><p>{{c.description}}</p><b>{{'{:,}'.format(c.price)}}đ</b></article>{% else %}<p>Chưa có acc được đăng bán.</p>{% endfor %}</div>{% endblock %}""",rows=rows)

@v3.route("/reviews/<int:stock_id>",methods=["GET","POST"])
@login_required
def review(stock_id):
    item=db.session.get(Stock,stock_id)
    if not item or item.sold_to!=current_user.id: abort(403)
    if request.method=="POST":
        if Review.query.filter_by(user_id=current_user.id,stock_id=stock_id).first(): flash("Bạn đã đánh giá acc này.","error")
        else:
            try: stars=max(1,min(5,int(request.form.get("stars","5"))))
            except ValueError: stars=5
            db.session.add(Review(user_id=current_user.id,stock_id=stock_id,stars=stars,body=request.form.get("body","")[:1000])); db.session.commit(); flash("Cảm ơn đánh giá của bạn!","success")
        return redirect(url_for("v3.market"))
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Đánh giá acc</h2><form method="post"><label>Số sao</label><select name="stars">{% for n in range(5,0,-1) %}<option>{{n}}</option>{% endfor %}</select><textarea name="body" maxlength="1000" placeholder="Chia sẻ trải nghiệm"></textarea><button>Gửi đánh giá</button></form>{% endblock %}""")

@v3.route("/admin/v3/catalog",methods=["GET","POST"])
@admin_required
def catalog_admin():
    if request.method=="POST":
        sid=int(request.form.get("stock_id","0")); s=db.session.get(Stock,sid)
        if s and not s.sold and not Catalog.query.filter_by(stock_id=sid).first():
            db.session.add(Catalog(stock_id=sid,title=request.form.get("title","Acc FF")[:100],rank=request.form.get("rank","")[:40],skins=request.form.get("skins","")[:255],price=max(0,int(request.form.get("price","0"))),description=request.form.get("description","")[:500])); db.session.commit()
    rows=Catalog.query.all()
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Quản lý chợ acc</h2><form method="post"><input name="stock_id" type="number" placeholder="ID acc trong kho" required><input name="title" placeholder="Tên acc"><input name="rank" placeholder="Rank"><input name="skins" placeholder="Skin / trang phục"><input name="price" type="number" placeholder="Giá"><input name="description" placeholder="Mô tả"><button>Đăng acc</button></form>{% for c in rows %}<p>#{{c.id}} · {{c.title}} · {{c.price}}đ</p>{% endfor %}{% endblock %}""",rows=rows)

@v3.route("/admin/v3/flash-sale",methods=["GET","POST"])
@admin_required
def flash_sale():
    if request.method=="POST":
        try:
            start=datetime.fromisoformat(request.form["starts_at"]); end=datetime.fromisoformat(request.form["ends_at"]); pct=max(1,min(90,int(request.form["percent"])))
            if end<=start: raise ValueError()
            db.session.add(FlashSale(title=request.form.get("title","Flash Sale")[:100],discount_percent=pct,starts_at=start,ends_at=end)); db.session.commit(); flash("Đã tạo Flash Sale.","success")
        except Exception: flash("Thông tin thời gian hoặc phần trăm không hợp lệ.","error")
    rows=FlashSale.query.order_by(FlashSale.id.desc()).all()
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Flash Sale</h2><form method="post"><input name="title" placeholder="Tên chương trình"><input name="percent" type="number" min="1" max="90" placeholder="% giảm"><label>Bắt đầu</label><input name="starts_at" type="datetime-local" required><label>Kết thúc</label><input name="ends_at" type="datetime-local" required><button>Tạo</button></form>{% for x in rows %}<p>{{x.title}} · {{x.discount_percent}}% · {{x.ends_at}}</p>{% endfor %}{% endblock %}""",rows=rows)

@v3.route("/api/v3/flash-sale")
def flash_api():
    now=datetime.utcnow(); x=FlashSale.query.filter_by(active=True).filter(FlashSale.starts_at<=now,FlashSale.ends_at>now).order_by(FlashSale.ends_at).first()
    return jsonify(active=bool(x),title=x.title if x else "",discount=x.discount_percent if x else 0,ends_at=x.ends_at.isoformat()+"Z" if x else None,seconds_left=max(0,int((x.ends_at-now).total_seconds())) if x else 0)

@v3.route("/admin/v3/staff",methods=["GET","POST"])
@admin_required
def staff():
    if request.method=="POST":
        u=User.query.filter_by(username=request.form.get("username","")).first()
        if u and not u.is_admin:
            r=StaffRole.query.filter_by(user_id=u.id).first() or StaffRole(user_id=u.id)
            r.role=request.form.get("role","support") if request.form.get("role") in ("support","catalog","finance") else "support"
            db.session.add(r); db.session.commit()
    rows=StaffRole.query.all()
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Nhân viên</h2><form method="post"><input name="username" placeholder="Tên tài khoản đã đăng ký"><select name="role"><option>support</option><option>catalog</option><option>finance</option></select><button>Cấp quyền</button></form>{% for r in rows %}<p>User #{{r.user_id}} · {{r.role}}</p>{% endfor %}<p>V3 hiện chỉ cho Admin cấp vai trò; quyền ghi dữ liệu nhạy cảm vẫn cần kiểm soát riêng.</p>{% endblock %}""",rows=rows)

@v3.route("/admin/v3/analytics")
@admin_required
def analytics():
    users=User.query.count(); active=User.query.filter(User.created_at>=datetime.utcnow()-timedelta(days=30)).count()
    spend=db.session.query(func.coalesce(func.sum(-Transaction.amount),0)).filter(Transaction.amount<0).scalar() or 0
    return render_template_string("""{% extends 'base.html' %}{% block content %}<h2>Thống kê khách hàng</h2><div class="grid"><article class="card"><h3>{{users}}</h3><p>Tổng tài khoản</p></article><article class="card"><h3>{{active}}</h3><p>Đăng ký 30 ngày</p></article><article class="card"><h3>{{'{:,}'.format(spend)}}đ</h3><p>Tổng chi tiêu ghi nhận</p></article></div>{% endblock %}""",users=users,active=active,spend=spend)

@v3.route("/api/v3/ai-advisor",methods=["POST"])
def advisor():
    q=(request.json or {}).get("message","")[:1200]
    key=os.getenv("OPENAI_API_KEY")
    if not key: return jsonify(reply="DUY AI đang ở chế độ dự phòng. Bạn cho biết ngân sách, rank hoặc loại skin mong muốn; shop sẽ gợi ý khi dữ liệu chợ acc được cập nhật.")
    try:
        rr=requests.post(os.getenv("OPENAI_BASE_URL","https://api.openai.com/v1")+"/chat/completions",headers={"Authorization":"Bearer "+key},json={"model":os.getenv("OPENAI_MODEL","gpt-4o-mini"),"messages":[{"role":"system","content":"Bạn là DUY AI, tư vấn chọn acc game. Không bịa tồn kho, giá hay bảo đảm giao dịch; nhắc khách xem danh sách hiện tại trên /market."},{"role":"user","content":q}],"temperature":0.3},timeout=20); rr.raise_for_status()
        return jsonify(reply=rr.json()["choices"][0]["message"]["content"][:3000])
    except Exception: return jsonify(reply="DUY AI tạm bận, bạn thử lại sau nhé.")

def risk_score(user_id, amount, frequency):
    score=0; reasons=[]
    if amount>=5000000: score+=35; reasons.append("Giao dịch giá trị cao")
    if frequency>=8: score+=40; reasons.append("Tần suất giao dịch cao")
    if amount<=0: score+=100; reasons.append("Giá trị bất thường")
    if score:
        db.session.add(RiskEvent(user_id=user_id,score=score,reason=", ".join(reasons))); db.session.commit()
    return score,reasons

@v3.route("/api/v3/payment/webhook/<provider>",methods=["POST"])
def payment_webhook(provider):
    # Fail closed: only accept provider events after signature verification is configured.
    secret=os.getenv((provider.upper()+"_WEBHOOK_SECRET").replace("-","_"))
    if not secret: abort(503)
    supplied=request.headers.get("X-Webhook-Secret","")
    import hmac
    if not hmac.compare_digest(supplied,secret): abort(401)
    payload=request.get_json(silent=True) or {}; ext=str(payload.get("id",""))[:100]
    try: amount=int(payload.get("amount",0))
    except: amount=0
    if not ext or amount<=0 or PaymentEvent.query.filter_by(external_id=ext).first(): return jsonify(ok=False),400
    # Webhook is logged pending; mapping bank transfer to a user and crediting wallet
    # must be implemented against the selected provider's signed event schema.
    db.session.add(PaymentEvent(provider=provider,external_id=ext,amount=amount,status="received")); db.session.commit()
    return jsonify(ok=True,status="received")

def telegram_notify(text):
    token=os.getenv("TELEGRAM_BOT_TOKEN"); chat=os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return False
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",json={"chat_id":chat,"text":text[:3500]},timeout=10).raise_for_status(); return True
    except Exception: return False

def notify_new_order(user_id, description, amount):
    return telegram_notify(f"DUY FF SHOP - Đơn mới\nKhách: #{user_id}\n{description}\nGiá trị: {amount:,}đ")

def award_badges(user_id):
    from enhancements import Profile
    p=Profile.query.filter_by(user_id=user_id).first()
    if not p: return
    rules=[("first-purchase","Khách mới","Hoàn thành lượt mua đầu tiên",p.total_spent>0),("points-100","Tích điểm","Đạt 100 điểm",p.points>=100),("vip-gold","VIP Vàng","Chi tiêu từ 500.000đ",p.total_spent>=500000)]
    for code,title,desc,ok in rules:
        b=Badge.query.filter_by(code=code).first()
        if not b: b=Badge(code=code,title=title,description=desc); db.session.add(b); db.session.flush()
        if ok and not UserBadge.query.filter_by(user_id=user_id,badge_id=b.id).first(): db.session.add(UserBadge(user_id=user_id,badge_id=b.id))

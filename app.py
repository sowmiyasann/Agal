from flask import Flask, send_from_directory, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from datetime import datetime, timezone
import os

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

db = SQLAlchemy(app)


# USER TABLE
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="customer")


# BOOKING TABLE
class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )
    service = db.Column(db.String(100), nullable=False)
    provider = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(500), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Pending")
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


# SERVICE PROVIDER TABLE
class Provider(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        unique=True,
        nullable=False
    )

    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    village = db.Column(db.String(100), nullable=False)
    skills = db.Column(db.String(200), nullable=False)
    experience = db.Column(db.String(100), nullable=False)
    verification_status = db.Column(
        db.String(30),
        default="Pending"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


# CREATE DATABASE TABLES
with app.app_context():
    db.create_all()


# HOME PAGE
@app.route("/")
def home():
    return send_from_directory("templates", "index.html")


# TEST DATABASE
@app.route("/test-db")
def test_db():
    db.session.execute(text("SELECT 1"))
    return "Database Connected Successfully!"


# REGISTRATION
@app.route("/api/register", methods=["POST"])
def register():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    name = data.get("name", "")
    phone = data.get("phone", "")
    password = data.get("password", "")

    if not all(isinstance(v, str) for v in (name, phone, password)):
        return jsonify({"message": "Invalid input"}), 400

    name = name.strip()
    phone = phone.strip()

    if not name or len(name) > 100:
        return jsonify({"message": "Invalid name"}), 400

    if len(phone) != 10 or not phone.isascii() or not phone.isdigit():
        return jsonify({"message": "Invalid phone number"}), 400

    if not 8 <= len(password) <= 128:
        return jsonify({"message": "Invalid password length"}), 400

    if User.query.filter_by(phone=phone).first():
        return jsonify({"message": "User already exists"}), 409

    role = data.get("role", "customer")
    if role not in ("customer", "learner", "provider"):
        return jsonify({"message": "Invalid account type"}), 400

    user = User(
        name=name,
        phone=phone,
        password_hash=generate_password_hash(password),
        role=role
    )

    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "User already exists"}), 409

    return jsonify({
        "message": "Registration successful"
    }), 201


# LOGIN
@app.route("/api/login", methods=["POST"])
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    phone = data.get("phone", "")
    password = data.get("password", "")

    if not isinstance(phone, str) or not isinstance(password, str):
        return jsonify({"message": "Invalid input"}), 400

    user = User.query.filter_by(phone=phone.strip()).first()

    if not user or not check_password_hash(
        user.password_hash, password
    ):
        return jsonify({"message": "Invalid credentials"}), 401

    session.clear()
    session["user_id"] = user.id

    return jsonify({
        "message": "Login successful",
        "name": user.name,
        "role": user.role
    })


# LOGOUT
@app.route("/api/logout", methods=["POST"])
def logout():

    session.clear()

    return jsonify({
        "message": "Logout successful"
    })


# CURRENT USER
@app.route("/api/me")
def current_user():

    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None

    if not user:
        session.clear()
        return jsonify({"message": "Not logged in"}), 401

    return jsonify({
        "id": user.id,
        "name": user.name,
        "role": user.role
    })


# CREATE BOOKING
@app.route("/api/bookings", methods=["POST"])
def create_booking():

    user_id = session.get("user_id")

    if not user_id or not db.session.get(User, user_id):
        return jsonify({"message": "Please login first"}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    limits = {
        "service": 100,
        "provider": 100,
        "address": 500,
        "date": 20,
        "time": 50
    }

    for field, limit in limits.items():

        value = data.get(field)

        if not isinstance(value, str):
            return jsonify({"message": f"Invalid {field}"}), 400

        if not value.strip() or len(value) > limit:
            return jsonify({"message": f"Invalid {field}"}), 400

    description = data.get("description", "")

    if not isinstance(description, str) or len(description) > 2000:
        return jsonify({"message": "Invalid description"}), 400

    booking = Booking(
        user_id=user_id,
        service=data["service"].strip(),
        provider=data["provider"].strip(),
        address=data["address"].strip(),
        date=data["date"].strip(),
        time=data["time"].strip(),
        description=description,
        status="Pending"
    )

    db.session.add(booking)
    db.session.commit()

    return jsonify({
        "message": "Booking successful",
        "booking_id": booking.id,
        "status": booking.status
    }), 201


# VIEW BOOKINGS
@app.route("/api/bookings", methods=["GET"])
def get_bookings():

    user_id = session.get("user_id")

    if not user_id or not db.session.get(User, user_id):
        return jsonify({"message": "Please login first"}), 401

    bookings = Booking.query.filter_by(
        user_id=user_id
    ).order_by(Booking.id.desc()).all()

    return jsonify([
        {
            "id": booking.id,
            "service": booking.service,
            "provider": booking.provider,
            "address": booking.address,
            "date": booking.date,
            "time": booking.time,
            "description": booking.description,
            "status": booking.status
        }
        for booking in bookings
    ])


# REGISTER SERVICE PROVIDER
@app.route("/api/providers/register", methods=["POST"])
def register_provider():

    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None

    if not user:
        return jsonify({
            "message": "Please login first"
        }), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    limits = {
        "village": 100,
        "skills": 200,
        "experience": 100
    }

    for field, limit in limits.items():
        value = data.get(field)

        if not isinstance(value, str):
            return jsonify({"message": f"Invalid {field}"}), 400

        if not value.strip() or len(value) > limit:
            return jsonify({"message": f"Invalid {field}"}), 400

    existing = Provider.query.filter_by(user_id=user.id).first()

    if existing:
        return jsonify({
            "message": "Provider application already exists"
        }), 409

    provider = Provider(
        user_id=user.id,
        name=user.name,
        phone=user.phone,
        village=data["village"].strip(),
        skills=data["skills"].strip(),
        experience=data["experience"].strip(),
        verification_status="Pending"
    )

    db.session.add(provider)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "message": "Provider application already exists"
        }), 409

    return jsonify({
        "message": "Provider application submitted successfully",
        "provider_id": provider.id,
        "status": provider.verification_status
    }), 201


# VIEW OWN PROVIDER APPLICATION
@app.route("/api/providers/me", methods=["GET"])
def provider_profile():

    user_id = session.get("user_id")

    if not user_id or not db.session.get(User, user_id):
        return jsonify({"message": "Please login first"}), 401

    provider = Provider.query.filter_by(user_id=user_id).first()

    if not provider:
        return jsonify({
            "message": "No provider application found"
        }), 404

    return jsonify({
        "id": provider.id,
        "name": provider.name,
        "village": provider.village,
        "skills": provider.skills,
        "experience": provider.experience,
        "status": provider.verification_status
    })


# VIEW APPROVED SERVICE PROVIDERS
@app.route("/api/providers", methods=["GET"])
def get_providers():

    providers = Provider.query.filter_by(
        verification_status="Approved"
    ).all()

    return jsonify([
        {
            "id": provider.id,
            "name": provider.name,
            "village": provider.village,
            "skills": provider.skills,
            "experience": provider.experience,
            "status": provider.verification_status
        }
        for provider in providers
    ])


# START SERVER
# ADMIN AUTHORIZATION
def is_admin():
    user_id = session.get("user_id")

    if not user_id:
        return False

    user = db.session.get(User, user_id)

    return user is not None and user.role == "admin"


# ADMIN - VIEW ALL PROVIDERS
@app.route("/api/admin/providers", methods=["GET"])
def admin_providers():

    if not is_admin():
        return jsonify({"message": "Access denied"}), 403

    providers = Provider.query.order_by(Provider.id.desc()).all()

    return jsonify([
        {
            "id": p.id,
            "name": p.name,
            "phone": p.phone,
            "village": p.village,
            "skills": p.skills,
            "experience": p.experience,
            "status": p.verification_status
        }
        for p in providers
    ])


# ADMIN - APPROVE OR REJECT PROVIDER
@app.route("/api/admin/providers/<int:provider_id>", methods=["PATCH"])
def update_provider(provider_id):

    if not is_admin():
        return jsonify({"message": "Access denied"}), 403

    provider = db.session.get(Provider, provider_id)

    if not provider:
        return jsonify({"message": "Provider not found"}), 404

    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    status = data.get("status")

    if status not in ("Approved", "Rejected"):
        return jsonify({"message": "Invalid status"}), 400

    provider.verification_status = status

    db.session.commit()

    return jsonify({
        "message": "Provider status updated successfully",
        "provider_id": provider.id,
        "status": provider.verification_status
    })


# ADMIN - VIEW ALL BOOKINGS
@app.route("/api/admin/bookings", methods=["GET"])
def admin_bookings():

    if not is_admin():
        return jsonify({"message": "Access denied"}), 403

    bookings = Booking.query.order_by(Booking.id.desc()).all()

    return jsonify([
        {
            "id": b.id,
            "user_id": b.user_id,
            "service": b.service,
            "provider": b.provider,
            "address": b.address,
            "date": b.date,
            "time": b.time,
            "description": b.description,
            "status": b.status
        }
        for b in bookings
    ])
# Additional prototype tables; existing tables are unchanged.
class CommunityTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    helper_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(150), nullable=False)
    area = db.Column(db.String(100), nullable=False)
    town = db.Column(db.String(100), nullable=False)
    kind = db.Column(db.String(40), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='Open', nullable=False)
    rating = db.Column(db.Integer)

class CommunityTaskDetails(db.Model):
    task_id = db.Column(db.Integer, db.ForeignKey('community_task.id'), primary_key=True)
    address = db.Column(db.String(500), nullable=False)
    instructions = db.Column(db.String(2000), nullable=False)
    preferred_time = db.Column(db.String(100), nullable=False)

class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    course = db.Column(db.String(150), nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'course'),)

class WaterSchedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    village = db.Column(db.String(100), nullable=False)
    area = db.Column(db.String(100), nullable=False)
    arrival = db.Column(db.String(100), nullable=False)
    point = db.Column(db.String(150), nullable=False)
    source = db.Column(db.String(150), nullable=False)
    updated = db.Column(db.String(40), nullable=False)
    __table_args__ = (db.UniqueConstraint('village', 'area'),)

class BookingAssignment(db.Model):
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('provider.id'), nullable=False)
    rating = db.Column(db.Integer)

with app.app_context():
    db.create_all()


def uid():
    n = session.get('user_id')
    return n if n and db.session.get(User, n) else None


def fields(limits):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    if any(not isinstance(data.get(k), str) or not data[k].strip() or len(data[k]) > v for k,v in limits.items()):
        return None
    return {k:data[k].strip() for k in limits}


def error(message, code=400):
    return jsonify(message=message), code

def approved_task_provider(n):
    return Provider.query.filter_by(user_id=n, verification_status='Approved').first()

@app.route('/api/tasks/profile')
def task_profile():
    n = uid()
    if not n: return error('Please login first',401)
    u = db.session.get(User,n)
    return jsonify(name=u.name,phone=u.phone,can_accept=bool(approved_task_provider(n)))

@app.route('/api/tasks', methods=['GET','POST'])
def community_tasks():
    n = uid()
    if not n: return error('Please login first',401)
    if request.method == 'GET':
        approved = bool(approved_task_provider(n))
        rows = []
        for t in CommunityTask.query.order_by(CommunityTask.id.desc()).all():
            mine, helping = t.owner_id == n, t.helper_id == n
            if not (mine or helping or t.status == 'Open'): continue
            item = dict(id=t.id,title=t.title,area=t.area,town=t.town,kind=t.kind,points=t.points,status=t.status,mine=mine,helping=helping,can_accept=approved and not mine and t.status=='Open')
            details = db.session.get(CommunityTaskDetails,t.id)
            if mine or helping:
                owner = db.session.get(User,t.owner_id)
                item['customer'] = dict(name=owner.name,phone=owner.phone) if owner else None
                item['address'] = details.address if details else None
                item['instructions'] = details.instructions if details else None
                item['preferred_time'] = details.preferred_time if details else None
                if t.helper_id:
                    helper = db.session.get(User,t.helper_id)
                    provider = Provider.query.filter_by(user_id=t.helper_id).first()
                    if helper:
                        item['provider'] = dict(name=helper.name,phone=helper.phone,village=provider.village if provider else None,skills=provider.skills if provider else None,status=provider.verification_status if provider else 'Not verified')
            rows.append(item)
        return jsonify(rows)
    d=fields(dict(title=150,area=100,town=100,kind=40,address=500,instructions=2000,preferred_time=100))
    p=(request.get_json(silent=True) or {}).get('points') if d else None
    if not d or d['kind'] not in ('Grocery collection','Other errands') or type(p) is not int or not 1<=p<=500: return error('Invalid task')
    if request.get_json().get('consent') is not True: return error('Confirm contact sharing')
    extra={k:d.pop(k) for k in ('address','instructions','preferred_time')}
    t=CommunityTask(owner_id=n,points=p,**d); db.session.add(t); db.session.flush()
    db.session.add(CommunityTaskDetails(task_id=t.id,**extra)); db.session.commit()
    return jsonify(id=t.id,message='Task posted'),201

@app.route('/api/tasks/<int:tid>',methods=['PATCH'])
def task_action(tid):
    n=uid()
    if not n: return error('Please login first',401)
    t=CommunityTask.query.filter_by(id=tid).with_for_update().first()
    if not t: return error('Task not found',404)
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return error('Invalid request')
    action=d.get('action')
    if action=='accept' and t.status=='Open' and t.owner_id!=n:
        if not approved_task_provider(n): return error('Only approved providers can accept tasks',403)
        if d.get('consent') is not True: return error('Confirm contact sharing')
        t.helper_id=n; t.status='Accepted'
    elif action=='submit' and t.status=='Accepted' and t.helper_id==n:
        if not approved_task_provider(n): return error('Provider approval required',403)
        t.status='Review'
    elif action=='verify' and t.status=='Review' and t.owner_id==n and type(d.get('rating')) is int and 1<=d['rating']<=5:
        t.status='Completed'; t.rating=d['rating']
    else: return error('Action not permitted',409)
    db.session.commit(); return jsonify(status=t.status)

@app.route('/api/learner/join', methods=['POST'])
def join_learner():
    n = uid()
    if not n: return error('Please login first', 401)
    u = db.session.get(User, n)
    if u.role == 'customer':
        u.role = 'learner'
        db.session.commit()
    return jsonify(role=u.role)

@app.route('/api/enrollments',methods=['GET','POST'])
def enrollments():
    n=uid()
    if not n: return error('Please login first',401)
    if request.method=='GET': return jsonify([e.course for e in Enrollment.query.filter_by(user_id=n)])
    d=fields(dict(course=150))
    if not d or d['course'] not in ['Basic Electrical Maintenance', 'Plumbing Fundamentals', 'Cooking and Food Preparation', 'Household Cleaning Techniques', 'Childcare Fundamentals', 'Elderly Care', 'Basic First Aid', 'Sewing and Tailoring', 'Digital Literacy', 'Small Business Skills']: return error('Invalid course')
    db.session.add(Enrollment(user_id=n,**d))
    try: db.session.commit()
    except IntegrityError: db.session.rollback()
    return jsonify(message='Enrollment saved')

@app.route('/api/water',methods=['GET','POST'])
def water():
    if request.method=='GET':
        q=WaterSchedule.query.filter_by(village=request.args.get('village',''),area=request.args.get('area',''))
        return jsonify([dict(village=w.village,area=w.area,arrival=w.arrival,point=w.point,source=w.source,updated=w.updated) for w in q])
    if not is_admin(): return error('Access denied',403)
    d=fields(dict(village=100,area=100,arrival=100,point=150,source=150))
    if not d: return error('Invalid schedule')
    w=WaterSchedule.query.filter_by(village=d['village'],area=d['area']).first()
    if not w: w=WaterSchedule(); db.session.add(w)
    for k,v in d.items(): setattr(w,k,v)
    w.updated=datetime.now(timezone.utc).isoformat(); db.session.commit()
    return jsonify(message='Schedule published')

@app.route('/api/admin/bookings/<int:bid>',methods=['PATCH'])
def assign_booking(bid):
    if not is_admin(): return error('Access denied',403)
    b=Booking.query.filter_by(id=bid).with_for_update().first()
    if not b: return error('Booking not found',404)
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return error('Invalid request')
    a=db.session.get(BookingAssignment,bid)
    if d.get('action')=='assign' and b.status=='Pending' and type(d.get('provider_id')) is int:
        p=db.session.get(Provider,d['provider_id'])
        if not p or p.verification_status!='Approved' or p.user_id==b.user_id: return error('Choose an approved provider other than the customer')
        if p.skills.casefold()!=b.service.casefold(): return error('Provider skill must match service')
        db.session.add(BookingAssignment(booking_id=bid,provider_id=p.id)); b.provider=p.name; b.status='Assigned'
    elif d.get('action')=='verify' and a and b.status=='Review': b.status='Completed'
    else: return error('Action not permitted',409)
    db.session.commit(); return jsonify(status=b.status)

@app.route('/api/provider/jobs',methods=['GET'])
def provider_jobs():
    n=uid()
    if not n: return error('Please login first',401)
    p=Provider.query.filter_by(user_id=n,verification_status='Approved').first()
    if not p: return jsonify([])
    return jsonify([dict(id=b.id,service=b.service,date=b.date,time=b.time,status=b.status) for b in Booking.query.join(BookingAssignment,Booking.id==BookingAssignment.booking_id).filter(BookingAssignment.provider_id==p.id)])

@app.route('/api/bookings/<int:bid>',methods=['PATCH'])
def booking_action(bid):
    n=uid()
    if not n: return error('Please login first',401)
    b=Booking.query.filter_by(id=bid).with_for_update().first(); a=db.session.get(BookingAssignment,bid)
    d=request.get_json(silent=True)
    if not b or not a: return error('Assignment not found',404)
    if not isinstance(d,dict): return error('Invalid request')
    p=db.session.get(Provider,a.provider_id)
    if d.get('action')=='submit' and p.user_id==n and p.verification_status=='Approved' and b.status=='Assigned': b.status='Review'
    elif d.get('action')=='rate' and b.user_id==n and b.status=='Completed' and a.rating is None and type(d.get('rating')) is int and 1<=d['rating']<=5: a.rating=d['rating']
    else: return error('Action not permitted',409)
    db.session.commit(); return jsonify(status=b.status)

@app.route('/api/rewards')
def rewards():
    n=uid()
    if not n: return error('Please login first',401)
    total=sum(t.points*(0.8+0.2*(t.rating or 0)/5) for t in CommunityTask.query.filter_by(helper_id=n,status='Completed'))
    p=Provider.query.filter_by(user_id=n).first()
    if p:
        total+=sum(80+4*(a.rating or 0) for a in BookingAssignment.query.join(Booking,Booking.id==BookingAssignment.booking_id).filter(BookingAssignment.provider_id==p.id,Booking.status=='Completed'))
    return jsonify(points=round(total,2))

if __name__ == "__main__":
    app.run(port=5002)

from flask import Flask, send_from_directory, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from datetime import datetime, timezone, date
import os

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.getenv("RENDER_EXTERNAL_URL"))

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


# Additional table: no alteration of existing provider or booking tables.
class ProviderServiceSelection(db.Model):
    provider_id = db.Column(db.Integer, db.ForeignKey('provider.id'), primary_key=True)
    services = db.Column(db.Text, nullable=False)
    pending = db.Column(db.Text, nullable=False, default='')


SERVICE_NAMES = (
    'Cooking', 'House Cleaning', 'Plumbing', 'Electrical Repairs', 'Childcare',
    'Elderly Care', 'Academic Tuition', 'Tailoring', 'Goorkha / Night Security',
    'Dishwashing', 'Clothes Washing', 'Subject-based Learning', 'Homework Assistance',
    'Grocery Collection', 'Bike Transportation', 'Government Water Vehicle Updates',
)


def service_key(value):
    key = ' '.join(value.strip().casefold().split())
    # Older applications and the service catalogue use different spellings.
    compact = ''.join(c for c in key if c.isalnum())
    if compact in {'nightsecurity', 'goorka', 'goorkha', 'ghoorka', 'ghoorkha',
                   'gorkha', 'goorkaservice', 'goorkhaservice', 'ghoorkaservice',
                   'ghoorkhaservice', 'gorkhaservice', 'goorkanightsecurity',
                   'goorkhanightsecurity', 'ghoorkanightsecurity', 'ghoorkhanightsecurity',
                   'gorkhanightsecurity', 'nightwatch', 'nightwatchservice'}:
        return 'goorkha / night security'
    return key


def split_services(value):
    if not isinstance(value, str):
        return []
    return [x.strip() for x in value.replace(';', ',').split(',') if x.strip()]


def merge_services(*groups):
    known = {service_key(v): v for v in SERVICE_NAMES}
    result = {}
    for group in groups:
        for name in group:
            key = service_key(name)
            if key:
                result.setdefault(key, known.get(key, name.strip()))
    return list(result.values())


def provider_skills(p):
    row = db.session.get(ProviderServiceSelection, p.id)
    return ', '.join(merge_services(split_services(row.services if row else p.skills)))


def pending_skills(p):
    row = db.session.get(ProviderServiceSelection, p.id)
    return row.pending if row else ''


def save_services(p, current, pending=()):
    row = db.session.get(ProviderServiceSelection, p.id)
    if row is None:
        row = ProviderServiceSelection(provider_id=p.id, services='', pending='')
        db.session.add(row)
    row.services = ', '.join(current)
    row.pending = ', '.join(pending)
    # Retain a compatible legacy summary without truncating a service name.
    legacy = []
    for name in current:
        if len(', '.join(legacy + [name])) <= 200:
            legacy.append(name)
    p.skills = ', '.join(legacy)
    return row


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
        "phone": user.phone,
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
        "phone": user.phone,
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
        "location": 100,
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

    if not isinstance(description, str) or not description.strip() or len(description) > 2000:
        return jsonify({"message": "Invalid description"}), 400

    if data.get("consent") is not True:
        return error("Confirm sharing details with the assigned provider and administrator")
    try:
        date.fromisoformat(data["date"])
        datetime.strptime(data["time"], "%H:%M")
    except ValueError:
        return error("Choose a valid date and time")
    booking = Booking(
        user_id=user_id,
        service=data["service"].strip(),
        provider="Unassigned",
        address=data["address"].strip(),
        date=data["date"].strip(),
        time=data["time"].strip(),
        description=description,
        status="Pending"
    )

    db.session.add(booking)
    db.session.flush()
    db.session.add(BookingDetails(booking_id=booking.id, location=data["location"].strip()))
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

    return jsonify([booking_payload(b) for b in bookings])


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

    for field, limit in {"village": 100, "experience": 100}.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            return error(f"Invalid {field}")

    raw = data.get('skills')
    if isinstance(raw, str):
        raw = split_services(raw)
    if not isinstance(raw, list) or not 1 <= len(raw) <= len(SERVICE_NAMES):
        return error('Select at least one service')
    allowed = {service_key(x) for x in SERVICE_NAMES}
    if any(not isinstance(x, str) or len(x) > 100 or service_key(x) not in allowed for x in raw):
        return error('Invalid service selection')
    selected = merge_services(raw)
    # Serialize applications for this account to prevent concurrent duplicate updates.
    User.query.filter_by(id=user.id).with_for_update().first()
    existing = Provider.query.filter_by(user_id=user.id).with_for_update().first()
    if existing:
        current = split_services(provider_skills(existing))
        pending = split_services(pending_skills(existing))
        if existing.verification_status == 'Approved':
            existing_keys = {service_key(x) for x in current}
            additions = [x for x in merge_services(pending, selected) if service_key(x) not in existing_keys]
            save_services(existing, current, additions)
            message = 'Additional services submitted for approval' if additions else 'Selected services already approved'
        else:
            save_services(existing, merge_services(current, pending, selected))
            existing.village = data['village'].strip()
            existing.experience = data['experience'].strip()
            existing.verification_status = 'Pending'
            message = 'Provider application updated; pending verification'
        db.session.commit()
        return jsonify(message=message, provider_id=existing.id, provider_code=provider_code(existing), status=existing.verification_status,
                       skills=provider_skills(existing), pending_skills=pending_skills(existing)), 200

    provider = Provider(user_id=user.id, name=user.name, phone=user.phone,
                        village=data['village'].strip(), skills=selected[0],
                        experience=data['experience'].strip(), verification_status='Pending')
    db.session.add(provider)
    try:
        db.session.flush()
        save_services(provider, selected)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error('Provider application already exists; try again', 409)
    return jsonify(message='Provider application submitted successfully', provider_id=provider.id, provider_code=provider_code(provider),
                   status=provider.verification_status, skills=provider_skills(provider), pending_skills=''), 201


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
        "provider_code": provider_code(provider),
        "name": provider.name,
        "village": provider.village,
        "skills": provider_skills(provider),
        "experience": provider.experience,
        "pending_skills": pending_skills(provider),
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
        "provider_code": provider_code(provider),
            "name": provider.name,
            "village": provider.village,
            "skills": provider_skills(provider),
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
            "provider_code": provider_code(p),
            "name": p.name,
            "phone": p.phone,
            "village": p.village,
            "skills": provider_skills(p),
            "pending_skills": pending_skills(p),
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

    provider = Provider.query.filter_by(id=provider_id).with_for_update().first()

    if not provider:
        return jsonify({"message": "Provider not found"}), 404

    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({"message": "Invalid request"}), 400

    status = data.get("status")

    if status not in ("Approved", "Rejected"):
        return jsonify({"message": "Invalid status"}), 400

    if data.get('scope') == 'additional_services':
        pending = split_services(pending_skills(provider))
        if provider.verification_status != 'Approved' or not pending:
            return error('No additional services awaiting approval', 409)
        current = split_services(provider_skills(provider))
        save_services(provider, merge_services(current, pending) if status == 'Approved' else current)
    elif data.get('scope') not in (None, 'profile'):
        return error('Invalid approval scope')
    else:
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

    return jsonify([booking_payload(b) for b in bookings])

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

class BookingDetails(db.Model):
    booking_id = db.Column(db.Integer, db.ForeignKey("booking.id"), primary_key=True)
    location = db.Column(db.String(100), nullable=False)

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


def provider_details(p):
    if not p: return None
    return dict(id=p.id, provider_code=provider_code(p), name=p.name, phone=p.phone, village=p.village, skills=provider_skills(p), status=p.verification_status)


def account_details(n):
    u = db.session.get(User, n) if n else None
    return dict(name=u.name, phone=u.phone) if u else None


def booking_payload(b):
    a = db.session.get(BookingAssignment, b.id)
    p = db.session.get(Provider, a.provider_id) if a else None
    extra = db.session.get(BookingDetails, b.id)
    return dict(id=b.id, user_id=b.user_id, service=b.service, provider=p.name if p else 'Unassigned',
                assigned_provider=provider_details(p), customer=account_details(b.user_id),
                location=extra.location if extra else None, address=b.address, date=b.date, time=b.time,
                description=b.description, status=b.status, rating=a.rating if a else None)


def task_payload(t, n, admin=False):
    mine, helping = t.owner_id == n, t.helper_id == n
    assigned = t.status in ('Accepted', 'Review', 'Completed')
    item = dict(id=t.id,title=t.title,area=t.area,town=t.town,kind=t.kind,points=t.points,status=t.status,
                mine=mine,helping=helping,can_accept=bool(approved_task_provider(n)) and not mine and t.status=='Open',rating=t.rating,owner_id=t.owner_id if admin else None)
    if admin or mine or (helping and assigned):
        details = db.session.get(CommunityTaskDetails,t.id)
        item.update(customer=account_details(t.owner_id),address=details.address if details else None,
                    instructions=details.instructions if details else None,preferred_time=details.preferred_time if details else None)
        if t.helper_id and (admin or assigned):
            item['provider'] = provider_details(Provider.query.filter_by(user_id=t.helper_id).first())
    return item

@app.route('/api/tasks/profile')
def task_profile():
    n = uid()
    if not n: return error('Please login first',401)
    return jsonify(**account_details(n),can_accept=bool(approved_task_provider(n)))

@app.route('/api/tasks', methods=['GET','POST'])
def community_tasks():
    n = uid()
    if not n: return error('Please login first',401)
    if request.method == 'GET':
        return jsonify([task_payload(t,n) for t in CommunityTask.query.order_by(CommunityTask.id.desc()).all()
                        if t.owner_id==n or t.helper_id==n or t.status=='Open'])
    d=fields(dict(title=150,area=100,town=100,kind=40,address=500,instructions=2000,preferred_time=100))
    p=(request.get_json(silent=True) or {}).get('points') if d else None
    if not d or d['kind'] not in ('Grocery collection','Other errands') or type(p) is not int or not 1<=p<=500: return error('Complete every task field and enter valid points')
    if request.get_json().get('consent') is not True: return error('Confirm contact sharing')
    try:
        datetime.strptime(d['preferred_time'], '%Y-%m-%dT%H:%M')
    except ValueError: return error('Choose a valid date and time')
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
        if not approved_task_provider(n): return error('Only approved providers can request tasks',403)
        if d.get('consent') is not True: return error('Confirm contact sharing')
        t.helper_id=n; t.status='Pending approval'
    elif action=='submit' and t.status=='Accepted' and t.helper_id==n:
        if not approved_task_provider(n): return error('Provider approval required',403)
        t.status='Review'
    elif action=='verify' and t.status=='Review' and t.owner_id==n and type(d.get('rating')) is int and 1<=d['rating']<=5:
        t.status='Completed'; t.rating=d['rating']
    else: return error('Action not permitted',409)
    db.session.commit(); return jsonify(status=t.status)

@app.route('/api/admin/tasks',methods=['GET'])
def admin_tasks():
    if not is_admin(): return error('Access denied',403)
    return jsonify([task_payload(t,uid(),True) for t in CommunityTask.query.order_by(CommunityTask.id.desc()).all()])

@app.route('/api/admin/tasks/<int:tid>',methods=['PATCH'])
def admin_task_action(tid):
    if not is_admin(): return error('Access denied',403)
    t=CommunityTask.query.filter_by(id=tid).with_for_update().first()
    if not t: return error('Task not found',404)
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return error('Invalid request')
    if d.get('action')=='approve' and t.status=='Pending approval':
        if not approved_task_provider(t.helper_id): return error('Provider approval required',409)
        t.status='Accepted'
    elif d.get('action')=='reopen' and t.status=='Pending approval':
        t.helper_id=None; t.status='Open'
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

def skill_matches(skill, service):
    return any(service_key(name) == service_key(service) for name in split_services(skill))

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
        if not skill_matches(provider_skills(p),b.service): return error('Provider skill must match service')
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
    return jsonify([booking_payload(b) for b in Booking.query.join(BookingAssignment,Booking.id==BookingAssignment.booking_id).filter(BookingAssignment.provider_id==p.id).order_by(Booking.id.desc())])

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

@app.after_request
def prevent_private_cache(response):
    if request.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

# AGAL wearable monitoring: additive tables, no destructive migration.
import secrets
import math
import hashlib
import hmac
from datetime import timedelta

HOUSEHOLD_ALERT_SERVICES = {'cooking', 'house cleaning', 'plumbing', 'electrical repairs', 'dishwashing', 'clothes washing'}

def provider_code(p):
    return f'AGAL{p.id:03d}'

class SafetyDevice(db.Model):
    device_id = db.Column(db.String(40), primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('provider.id'), unique=True, nullable=False)
    key_hash = db.Column(db.String(64), nullable=False)
    distance = db.Column(db.Float)
    pressure = db.Column(db.Float)
    last_seen = db.Column(db.DateTime)

class SafetySession(db.Model):
    provider_id = db.Column(db.Integer, db.ForeignKey('provider.id'), primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False)
    household = db.Column(db.Boolean, nullable=False)
    started_at = db.Column(db.DateTime, nullable=False)

with app.app_context():
    db.create_all()

def safety_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def safety_context(p):
    s = db.session.get(SafetySession, p.id)
    b = db.session.get(Booking, s.booking_id) if s else None
    a = db.session.get(BookingAssignment, b.id) if b else None
    active = bool(b and a and a.provider_id == p.id and b.status == 'Assigned' and p.verification_status == 'Approved')
    return s if active else None, b if active else None

def safety_row(p):
    d = SafetyDevice.query.filter_by(provider_id=p.id).first()
    s,b = safety_context(p)
    fresh = bool(d and d.last_seen and 0 <= (safety_now()-d.last_seen).total_seconds() <= 20)
    current = bool(fresh and s and d.last_seen >= s.started_at)
    enabled = bool(s and s.household and service_key(b.service) in HOUSEHOLD_ALERT_SERVICES)
    distance = d.distance if current else None
    alert = bool(enabled and distance is not None and distance <= 30)
    return dict(provider_id=p.id, provider_code=provider_code(p), name=p.name, device_id=d.device_id if d else None,
                online=fresh, booking_id=b.id if b else None, service=b.service if b else None,
                enabled=enabled, distance=distance, pressure=d.pressure if current else None,
                alert=alert, rapid=bool(alert and distance <= 10),
                updated_at=d.last_seen.isoformat()+'Z' if d and d.last_seen else None)

@app.route('/api/safety/admin', methods=['GET'])
def safety_admin():
    if not is_admin(): return error('Access denied',403)
    return jsonify([safety_row(p) for p in Provider.query.order_by(Provider.id).all()])

@app.route('/api/safety/admin/device/<int:pid>', methods=['POST'])
def safety_register_device(pid):
    if not is_admin(): return error('Access denied',403)
    p=db.session.get(Provider,pid)
    if not p or p.verification_status!='Approved': return error('Approved provider required',409)
    key=secrets.token_urlsafe(32)
    d=SafetyDevice.query.filter_by(provider_id=pid).first()
    if not d:
        d=SafetyDevice(device_id=f'AGAL-DEV-{pid:03d}',provider_id=pid,key_hash='')
        db.session.add(d)
    d.key_hash=hashlib.sha256(key.encode()).hexdigest()
    d.distance=d.pressure=d.last_seen=None
    db.session.commit()
    return jsonify(device_id=d.device_id, device_key=key)

@app.route('/api/safety/me', methods=['GET','POST'])
def safety_me():
    n=uid()
    if not n: return error('Please login first',401)
    p=Provider.query.filter_by(user_id=n).first()
    if not p: return error('Provider not found',404)
    if request.method=='POST':
        data=request.get_json(silent=True)
        if not isinstance(data,dict): return error('Invalid request')
        old=db.session.get(SafetySession,p.id)
        if data.get('action')=='stop':
            if old: db.session.delete(old)
        elif data.get('action')=='start':
            bid=data.get('booking_id')
            if type(bid) is not int or type(data.get('household')) is not bool: return error('Invalid request')
            b=db.session.get(Booking,bid); a=db.session.get(BookingAssignment,bid)
            if not b or not a or a.provider_id!=p.id or b.status!='Assigned' or p.verification_status!='Approved': return error('Assignment unavailable',409)
            if old and safety_context(p)[0] and old.booking_id!=bid: return error('Stop current session first',409)
            if not old:
                old=SafetySession(provider_id=p.id,booking_id=bid,household=data['household'],started_at=safety_now()); db.session.add(old)
            else:
                old.booking_id=bid; old.household=data['household']; old.started_at=safety_now()
        else: return error('Invalid action')
        db.session.commit()
    row=safety_row(p)
    row['jobs']=[dict(id=b.id,service=b.service) for b in Booking.query.join(BookingAssignment,Booking.id==BookingAssignment.booking_id).filter(BookingAssignment.provider_id==p.id,Booking.status=='Assigned')]
    return jsonify(row)

@app.route('/api/safety/readings', methods=['POST'])
def safety_ingest():
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or not isinstance(data.get('device_id'),str): return error('Invalid request')
    d=db.session.get(SafetyDevice,data['device_id'])
    key=request.headers.get('X-Sensor-Key','')
    if not d or not hmac.compare_digest(d.key_hash,hashlib.sha256(key.encode()).hexdigest()): return error('Access denied',401)
    p=db.session.get(Provider,d.provider_id)
    if not p or p.verification_status!='Approved': return error('Access denied',403)
    try:
        distance=float(data['distance']) if data['distance'] is not None else None
        pressure=float(data['pressure'])
        if (distance is not None and (not math.isfinite(distance) or not 2<=distance<=450)) or not math.isfinite(pressure) or not 0<=pressure<=100: raise ValueError()
    except (KeyError,ValueError,TypeError,OverflowError): return error('Invalid readings')
    s,b=safety_context(p)
    d.last_seen=safety_now(); d.distance=distance if s else None; d.pressure=pressure if s else None
    db.session.commit()
    return jsonify(received=True)


if __name__ == "__main__":
    app.run(port=5002)

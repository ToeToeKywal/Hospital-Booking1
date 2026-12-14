import os
import re
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change-this-secret-key')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
database_url = os.getenv('DATABASE_URL', '').strip()
if not database_url or not database_url.startswith('mysql+pymysql://'):
    raise RuntimeError('MySQL DATABASE_URL is required. Configure it in the .env file.')
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 280,
    'pool_timeout': 30,
}
db = SQLAlchemy(app)

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(app.static_folder, 'favicon.svg', mimetype='image/svg+xml')

class Hospital(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    address = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    opening_hours = db.Column(db.String(120), default='Mon–Sat · 08:00–18:00')

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='staff')
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    hospital = db.relationship('Hospital', backref='staff_members')

class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    specialist = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(50), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False)
    hospital = db.relationship('Hospital', backref='doctors')

class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    weekday = db.Column(db.String(15), nullable=False)
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)
    doctor = db.relationship('Doctor', backref='schedules')

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    appointment_no = db.Column(db.String(40), unique=True, nullable=False)
    token_number = db.Column(db.Integer, nullable=False)
    patient_name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False, default='Not specified')
    address = db.Column(db.String(255), nullable=False, default='Not provided')
    phone = db.Column(db.String(50), nullable=False)
    complaint = db.Column(db.Text, nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False)
    appointment_date = db.Column(db.Date, nullable=False)
    session = db.Column(db.String(20), nullable=False, default='Morning')
    status = db.Column(db.String(20), nullable=False, default='Waiting')
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    appointment_time = db.Column(db.String(5), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    doctor = db.relationship('Doctor')
    hospital = db.relationship('Hospital')
    staff = db.relationship('User')


def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_globals():
    return {'current_user': current_user(), 'today': date.today()}

@app.before_request
def remember_last_page():
    user = current_user()
    is_api_request = request.path.startswith('/api/') or request.accept_mimetypes.best == 'application/json'
    if user and request.method == 'GET' and not is_api_request and request.endpoint not in {'static', 'home', 'login', 'logout'}:
        session['last_path'] = request.full_path.rstrip('?')

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash('Please sign in to continue.', 'warning')
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user() or current_user().role != 'admin':
            flash('Admin access is required for this action.', 'danger')
            return redirect(url_for('dashboard'))
        return view(*args, **kwargs)
    return wrapped

def scoped(query, hospital_column):
    user = current_user()
    return query if user and user.role == 'admin' else query.filter(hospital_column == user.hospital_id)

@app.template_global()
def clean_doctor_name(name):
    name = re.sub(r'^(?:dr\.\s*)+', '', (name or '').strip(), flags=re.IGNORECASE)
    return f'Dr. {name}' if name else 'Doctor'

@app.route('/')
def home():
    user = current_user()
    last_path = session.get('last_path')
    if last_path and last_path.startswith('/api/'):
        last_path = url_for('dashboard')
        session['last_path'] = last_path
    if user and last_path and last_path != request.path:
        return redirect(last_path)
    hospitals = Hospital.query.all()
    return render_template('home.html', hospitals=hospitals)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user():
        return redirect(session.get('last_path') or url_for('dashboard'))
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username'].strip()).first()
        if user and user.is_active and user.password == request.form['password']:
            session['user_id'] = user.id
            session.permanent = True
            session['last_path'] = url_for('dashboard')
            flash(f'Welcome back, {user.full_name}.', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear(); flash('You have been safely logged out.', 'success'); return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    doctors = scoped(Doctor.query, Doctor.hospital_id).count()
    bookings_query = scoped(Booking.query.filter_by(is_archived=False), Booking.hospital_id)
    bookings_today = bookings_query.filter(Booking.appointment_date == date.today()).count()
    staff_count = User.query.filter_by(role='staff').count() if user.role == 'admin' else User.query.filter_by(role='staff', hospital_id=user.hospital_id).count()
    bookings = bookings_query.order_by(Booking.appointment_date.asc(), Booking.token_number.asc()).limit(8).all()
    hospitals = Hospital.query.order_by(Hospital.code).all() if user.role == 'admin' else [user.hospital]
    hospital_stats = []
    for hospital in hospitals:
        count = Booking.query.filter_by(hospital_id=hospital.id, appointment_date=date.today(), is_archived=False).count()
        hospital_stats.append({'hospital': hospital, 'doctors': Doctor.query.filter_by(hospital_id=hospital.id).count(), 'staff': User.query.filter_by(role='staff', hospital_id=hospital.id).count(), 'bookings': count, 'remaining': max(0, Doctor.query.filter_by(hospital_id=hospital.id).count() * 15 - count)})
    return render_template('dashboard.html', doctors=doctors, bookings_today=bookings_today, staff_count=staff_count, bookings=bookings, hospital_stats=hospital_stats)

@app.route('/doctors')
@login_required
def doctors():
    doctors = scoped(Doctor.query, Doctor.hospital_id).order_by(Doctor.name).all()
    schedules = Schedule.query.join(Doctor).filter(Doctor.id.in_([d.id for d in doctors])).all() if doctors else []
    hospitals = Hospital.query.order_by(Hospital.name).all()
    selected_date = datetime.strptime(request.args.get('date'), '%Y-%m-%d').date() if request.args.get('date') else date.today()
    booking_counts = {d.id: Booking.query.filter_by(doctor_id=d.id, appointment_date=selected_date, is_archived=False).count() for d in doctors}
    return render_template('doctors.html', doctors=doctors, schedules=schedules, hospitals=hospitals, booking_counts=booking_counts, selected_date=selected_date)

@app.route('/doctors/<int:doctor_id>/details')
@login_required
def doctor_details(doctor_id):
    doctor = db.session.get(Doctor, doctor_id)
    user = current_user()
    if not doctor or (user.role != 'admin' and doctor.hospital_id != user.hospital_id):
        flash('Doctor details are not available for this hospital.', 'danger')
        return redirect(url_for('doctors'))
    selected_date = datetime.strptime(request.args.get('date'), '%Y-%m-%d').date() if request.args.get('date') else date.today()
    bookings = scoped(Booking.query.filter_by(is_archived=False), Booking.hospital_id).filter(
        Booking.doctor_id == doctor.id,
        Booking.appointment_date == selected_date
    ).order_by(Booking.token_number.asc()).all()
    return render_template('doctor_detail.html', doctor=doctor, bookings=bookings,
                           booking_count=len(bookings), remaining=max(0, 15-len(bookings)), selected_date=selected_date)

@app.route('/admin/doctor/save', methods=['POST'])
@admin_required
def save_doctor():
    doctor_id = request.form.get('doctor_id')
    doctor = db.session.get(Doctor, doctor_id) if doctor_id else Doctor()
    doctor.name, doctor.specialist, doctor.phone, doctor.address = [request.form.get(k, '').strip() for k in ('name','specialist','phone','address')]
    doctor.hospital_id = int(request.form['hospital_id'])
    db.session.add(doctor); db.session.commit(); flash('Doctor saved successfully.', 'success'); return redirect(url_for('doctors'))

@app.route('/admin/doctor/delete/<int:doctor_id>', methods=['POST'])
@admin_required
def delete_doctor(doctor_id):
    doctor = db.session.get(Doctor, doctor_id)
    if doctor: db.session.delete(doctor); db.session.commit(); flash('Doctor removed.', 'success')
    return redirect(url_for('doctors'))

@app.route('/admin/schedule/save', methods=['POST'])
@admin_required
def save_schedule():
    schedule_id = request.form.get('schedule_id')
    item = db.session.get(Schedule, schedule_id) if schedule_id else Schedule()
    if schedule_id and not item:
        flash('Schedule not found.', 'danger'); return redirect(url_for('doctors'))
    item.doctor_id = int(request.form['doctor_id']); item.weekday = request.form['weekday']; item.start_time = request.form['start_time']
    item.end_time = {'09:00': '12:00', '13:00': '16:00'}.get(item.start_time, request.form.get('end_time', ''))
    if not item.end_time or item.start_time >= item.end_time:
        flash('Use 09:00 for 12:00 end, or 13:00 for 16:00 end.', 'danger'); return redirect(url_for('doctors'))
    db.session.add(item); db.session.commit(); flash('Schedule added.', 'success'); return redirect(url_for('doctors'))

@app.route('/admin/schedule/delete/<int:schedule_id>', methods=['POST'])
@admin_required
def delete_schedule(schedule_id):
    item = db.session.get(Schedule, schedule_id)
    if item: db.session.delete(item); db.session.commit(); flash('Schedule removed.', 'success')
    return redirect(url_for('doctors'))

@app.route('/staff')
@admin_required
def staff():
    users = User.query.filter_by(role='staff').order_by(User.full_name).all(); hospitals = Hospital.query.all()
    return render_template('staff.html', users=users, hospitals=hospitals)

@app.route('/admin/staff/save', methods=['POST'])
@admin_required
def save_staff():
    user_id = request.form.get('user_id'); user = db.session.get(User, user_id) if user_id else User()
    if user_id and (not user or user.role != 'staff'):
        flash('Staff account not found.', 'danger'); return redirect(url_for('staff'))
    user.username, user.full_name = request.form['username'].strip(), request.form['full_name'].strip()
    user.hospital_id, user.role = int(request.form['hospital_id']), 'staff'; user.is_active = True
    if request.form.get('password'): user.password = request.form['password']
    elif not user_id:
        flash('Password is required for a new staff account.', 'danger'); return redirect(url_for('staff'))
    db.session.add(user); db.session.commit(); flash('Staff account saved successfully.', 'success'); return redirect(url_for('staff'))

@app.route('/admin/staff/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_staff(user_id):
    user = db.session.get(User, user_id)
    if user and user.role == 'staff': db.session.delete(user); db.session.commit(); flash('Staff account removed.', 'success')
    return redirect(url_for('staff'))

@app.route('/bookings')
@login_required
def bookings():
    query = scoped(Booking.query.filter_by(is_archived=False), Booking.hospital_id)
    if request.args.get('date'): query = query.filter(Booking.appointment_date == datetime.strptime(request.args['date'], '%Y-%m-%d').date())
    if request.args.get('doctor_id'): query = query.filter(Booking.doctor_id == int(request.args['doctor_id']))
    if request.args.get('q'): query = query.filter(Booking.patient_name.ilike(f"%{request.args['q']}%"))
    items = query.order_by(Booking.appointment_date.desc(), Booking.token_number.asc()).all()
    return render_template('bookings.html', bookings=items)

@app.route('/booking/<int:booking_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_booking(booking_id):
    booking = db.session.get(Booking, booking_id)
    user = current_user()
    if user.role != 'staff':
        flash('Admin has view-only access to patient bookings.', 'warning')
        return redirect(url_for('bookings'))
    if not booking or (user.role != 'admin' and booking.hospital_id != user.hospital_id):
        flash('Booking is not available for this hospital.', 'danger')
        return redirect(url_for('bookings'))
    if request.method == 'POST':
        phone = request.form['phone'].strip()
        duplicate = Booking.query.filter(
            Booking.phone == phone,
            Booking.appointment_date == booking.appointment_date,
            Booking.id != booking.id
        ).first()
        if duplicate:
            flash(f'This patient already has another booking for this date with token {duplicate.token_number}.', 'warning')
            return render_template('booking_edit.html', booking=booking)
        booking.patient_name = request.form['patient_name'].strip()
        booking.age = int(request.form['age'])
        booking.gender = request.form.get('gender', 'Not specified')
        booking.phone = phone
        booking.address = request.form['address'].strip()
        booking.complaint = request.form.get('complaint', '').strip() or 'To be discussed with doctor'
        db.session.commit()
        flash(f'Token {booking.token_number} booking updated successfully.', 'success')
        return redirect(url_for('bookings'))
    return render_template('booking_edit.html', booking=booking)

@app.route('/booking/<int:booking_id>/status/<status>', methods=['POST'])
@login_required
def update_booking_status(booking_id, status):
    allowed = {'Waiting', 'Called', 'Skipped', 'Returned', 'Completed'}
    if status not in allowed:
        flash('Invalid queue status.', 'danger')
        return redirect(url_for('bookings'))
    booking = db.session.get(Booking, booking_id)
    user = current_user()
    if user.role != 'staff':
        flash('Only Staff can manage the patient queue.', 'warning')
        return redirect(request.referrer or url_for('bookings'))
    if not booking or (user.role != 'admin' and booking.hospital_id != user.hospital_id):
        flash('Booking is not available for this hospital.', 'danger')
        return redirect(url_for('bookings'))
    if booking.is_archived:
        flash('Archived bookings cannot be moved in the queue.', 'warning')
        return redirect(request.referrer or url_for('bookings'))
    transitions = {
        'Waiting': {'Called', 'Skipped'},
        'Called': {'Completed', 'Skipped'},
        'Skipped': {'Returned'},
        'Returned': {'Called'},
        'Completed': set(),
    }
    if status not in transitions.get(booking.status, set()):
        flash(f'Token {booking.token_number} cannot move from {booking.status} to {status}.', 'warning')
        return redirect(request.referrer or url_for('bookings'))
    booking.status = status
    db.session.commit()
    flash(f'Token {booking.token_number} status changed to {status}.', 'success')
    return redirect(request.referrer or url_for('bookings'))

@app.route('/api/bookings/statuses')
@login_required
def booking_statuses():
    items = scoped(Booking.query.filter_by(is_archived=False), Booking.hospital_id).all()
    return jsonify({'statuses': {str(item.id): item.status for item in items}})

@app.route('/booking/<int:booking_id>/archive', methods=['POST'])
@login_required
def archive_booking(booking_id):
    booking = db.session.get(Booking, booking_id)
    user = current_user()
    if user.role != 'staff':
        flash('Only Staff can archive patient bookings.', 'warning')
        return redirect(request.referrer or url_for('bookings'))
    if not booking or (user.role != 'admin' and booking.hospital_id != user.hospital_id):
        flash('Booking is not available for this hospital.', 'danger')
        return redirect(url_for('bookings'))
    booking.is_archived = True
    db.session.commit()
    flash(f'Token {booking.token_number} was archived. The record remains in the database.', 'success')
    return redirect(request.referrer or url_for('bookings'))

@app.route('/booking/<int:booking_id>/print')
@login_required
def print_booking(booking_id):
    booking = db.session.get(Booking, booking_id); user = current_user()
    if not booking or (user.role != 'admin' and booking.hospital_id != user.hospital_id): return redirect(url_for('bookings'))
    schedules = Schedule.query.filter_by(doctor_id=booking.doctor_id, weekday=booking.appointment_date.strftime('%A')).order_by(Schedule.start_time).all()
    schedule_text = ', '.join(f'{s.start_time} - {s.end_time}' for s in schedules) or booking.session
    return render_template('booking_slip.html', booking=booking, schedule_text=schedule_text)

@app.route('/patient-history')
@login_required
def patient_history():
    phone = request.args.get('phone', '').strip()
    query = scoped(Booking.query.filter_by(is_archived=False), Booking.hospital_id)
    history = query.filter(Booking.phone == phone).order_by(Booking.appointment_date.desc()).all() if phone else []
    return render_template('patient_history.html', history=history, phone=phone)

@app.route('/admin/staff/toggle/<int:user_id>', methods=['POST'])
@admin_required
def toggle_staff(user_id):
    user = db.session.get(User, user_id)
    if user and user.role == 'staff': user.is_active = not user.is_active; db.session.commit(); flash('Staff status updated.', 'success')
    return redirect(url_for('staff'))

@app.route('/booking/new', methods=['GET', 'POST'])
@login_required
def new_booking():
    if current_user().role != 'staff':
        flash('Only Staff can create patient bookings.', 'warning')
        return redirect(url_for('bookings'))
    doctors = scoped(Doctor.query, Doctor.hospital_id).order_by(Doctor.name).all()
    doctor_counts = {d.id: Booking.query.filter_by(doctor_id=d.id, appointment_date=date.today(), is_archived=False).count() for d in doctors}
    if request.method == 'POST':
        doctor = db.session.get(Doctor, int(request.form['doctor_id']))
        user = current_user()
        if not doctor or (user.role != 'admin' and doctor.hospital_id != user.hospital_id):
            flash('Invalid doctor selection.', 'danger'); return redirect(url_for('new_booking'))
        appt_date = datetime.strptime(request.form['appointment_date'], '%Y-%m-%d').date()
        if appt_date <= date.today():
            flash('Bookings must be made at least one day in advance. Please choose a future date.', 'danger')
            return redirect(url_for('new_booking'))
        # Session is assigned automatically from the selected schedule; staff do not choose it.
        booking_session = request.form.get('session', 'Morning')
        if booking_session not in ('Morning', 'Afternoon'):
            booking_session = 'Morning'
        patient_phone = request.form['phone'].strip()
        existing_booking = Booking.query.filter_by(phone=patient_phone, appointment_date=appt_date, is_archived=False).order_by(Booking.token_number.asc()).first()
        if existing_booking:
            flash(f'This patient already has a booking for {appt_date.strftime("%d %b %Y")} with token #{existing_booking.token_number}.', 'warning')
            return redirect(url_for('new_booking'))
        weekday = appt_date.strftime('%A')
        schedules = Schedule.query.filter_by(doctor_id=doctor.id, weekday=weekday).order_by(Schedule.start_time).all()
        if not schedules:
            flash(f'{doctor.name} has no schedule on {weekday}. Please choose another date.', 'danger'); return redirect(url_for('new_booking'))
        count = Booking.query.filter_by(doctor_id=doctor.id, appointment_date=appt_date, is_archived=False).count()
        if count >= 15:
            flash('This doctor has reached the 15-booking limit for this day.', 'danger'); return redirect(url_for('new_booking'))
        token = count + 1
        booking = Booking(appointment_no=f'{doctor.hospital.code}-{appt_date.strftime("%Y%m%d")}-{token:03d}', token_number=token, patient_name=request.form['patient_name'].strip(), age=int(request.form['age']), gender=request.form.get('gender','Not specified'), address=request.form.get('address','').strip() or 'Not provided', phone=patient_phone, complaint=request.form.get('complaint', '').strip() or 'To be discussed with doctor', doctor_id=doctor.id, hospital_id=doctor.hospital_id, appointment_date=appt_date, session=booking_session, appointment_time=None, created_by=user.id)
        db.session.add(booking); db.session.commit()
        schedule_text = ', '.join(f'{s.start_time} - {s.end_time}' for s in schedules)
        return render_template('booking_confirmation.html', booking=booking, schedule_text=schedule_text)
    specialists = sorted({d.specialist.strip() for d in doctors if d.specialist})
    return render_template('booking_form.html', doctors=doctors, specialists=specialists, doctor_counts=doctor_counts, today=date.today(), booking_min_date=date.today() + timedelta(days=1))

@app.route('/api/doctors/<int:doctor_id>/availability')
@login_required
def availability(doctor_id):
    d = db.session.get(Doctor, doctor_id); user = current_user()
    if not d or (user.role != 'admin' and d.hospital_id != user.hospital_id): return jsonify({'error':'Forbidden'}), 403
    requested = request.args.get('date')
    if not requested: return jsonify({'error':'Date is required'}), 400
    chosen = datetime.strptime(requested, '%Y-%m-%d').date(); weekday = chosen.strftime('%A')
    schedules = Schedule.query.filter_by(doctor_id=d.id, weekday=weekday).order_by(Schedule.start_time).all()
    count = Booking.query.filter_by(doctor_id=d.id, appointment_date=chosen, is_archived=False).count()
    booked_times = [b.appointment_time for b in Booking.query.filter_by(doctor_id=d.id, appointment_date=chosen, is_archived=False).all()]
    ranges = [f'{s.start_time} - {s.end_time}' for s in schedules]
    return jsonify({'weekday':weekday, 'schedule': ', '.join(ranges) if ranges else None, 'schedules':ranges, 'count':count, 'remaining':max(0,15-count), 'booked_times':booked_times, 'available': bool(schedules and count < 15)})

with app.app_context():
    # Create empty tables only. Real hospitals and the first admin are created
    # explicitly with setup_admin.py, never through demo seed data.
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.getenv('PORT', 5000)))

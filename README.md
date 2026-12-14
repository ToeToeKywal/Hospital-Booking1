# Horizon Hospital Management System

Flask + HTML + CSS + JavaScript hospital management web application for two hospitals.

## Features

- Public patient-facing home page with hospital information.
- Admin and staff login/logout with the simple password field requested for this school project.
- Admin-only staff, doctor, and schedule CRUD.
- Hospital-scoped access: staff only see their assigned hospital; global admin sees both.
- Admin Doctor Management shows all doctors from both hospitals with the hospital name; add five doctors to Hospital 1 and five doctors to Hospital 2.
- Staff booking Doctor lists are filtered to the staff member's assigned hospital only.
- Patient booking with doctor schedule lookup, duplicate protection, daily token number, and a maximum of 15 bookings per doctor per day.
- Responsive dashboard UI with subtle animations and toast feedback.

## MySQL Workbench setup (Windows)

1. Start MySQL Server and open MySQL Workbench.
2. Open `database/schema.sql` in MySQL Workbench and run it.
3. Copy `.env.example` to `.env`.
4. Edit `.env` with your real MySQL details:

```env
DATABASE_URL=mysql+pymysql://root:YOUR_MYSQL_PASSWORD@127.0.0.1:3306/hospital_management?charset=utf8mb4
SECRET_KEY=use-a-long-random-secret
```

5. Run `setup.bat` to create the Python virtual environment and install the libraries.
6. Run `check_mysql.bat` to confirm Flask can connect to MySQL.
7. Run `.venv\Scripts\python.exe setup_admin.py` and enter the real Global Admin and Hospital 1/Hospital 2 information.
8. Log in as Global Admin and add five doctors assigned to H1 and five doctors assigned to H2.
9. Run `run.bat` and open `http://127.0.0.1:5000`.

The application does not create demo users, demo hospitals, demo doctors, or demo bookings. It requires MySQL and auto-creates empty tables only after connecting to the MySQL database. SQLite is not used. The requested school-project version stores passwords directly for simplicity; this is not suitable for production.

## Fix for `Unknown column 'booking.session'`

If an existing database was created before the session-based queue update, open `database/migrate_booking_session.sql` in MySQL Workbench and run it once while connected to `hospital_management`. It only adds the missing `booking.session` column, assigns existing bookings the default `Morning` session, and preserves existing data. Restart Flask after the migration.

The dependency file pins the available `greenlet==3.2.3` release and the setup script installs it as a binary wheel only, so Microsoft Visual C++ Build Tools are not required. If multiple Python versions are installed, use Python 3.9–3.13 for the easiest package installation.

## Manual command setup

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe setup_admin.py
.venv\Scripts\python.exe app.py
```

## Sequence diagrams

The `docs` folder contains separate Mermaid sequence diagrams for the Global Admin and Hospital Staff flows. Required shared behavior is marked with `<<include>>`; optional printing of a booking slip is marked with `<<extend>>`.

- `docs/global_admin_sequence.mmd` and `docs/rendered/global_admin_sequence.png`
- `docs/staff_sequence.mmd` and `docs/rendered/staff_sequence.png`

## Queue status workflow

Bookings now support the statuses `Waiting`, `Called`, `Skipped`, `Returned`, and `Completed`. Staff/Admin can update a booking status from the Appointments list; the Dashboard intentionally does not show status counts. For an existing database, run `database/migrate_booking_status.sql` once in MySQL Workbench before starting Flask.

The login session is permanent for seven days. Closing the browser does not log the user out; after reopening the application, the logged-in user is returned to the last authenticated page, provided the Flask process is still running.

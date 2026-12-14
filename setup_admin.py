from app import app, db, Hospital, User

with app.app_context():
    db.create_all()
    print('HorizonCare first-time setup')
    print('This creates the real hospitals and the first Global Admin.\n')
    if User.query.filter_by(role='admin').first():
        raise SystemExit('An admin account already exists. Setup cancelled.')

    admin_name = input('Global Admin full name: ').strip()
    username = input('Global Admin username: ').strip()
    password = input('Global Admin password: ').strip()
    confirm = input('Confirm password: ').strip()
    if not admin_name or not username or not password or password != confirm:
        raise SystemExit('Invalid details or passwords do not match.')
    if User.query.filter_by(username=username).first():
        raise SystemExit('That username already exists.')

    hospitals = []
    for code in ('H1', 'H2'):
        print(f'\nHospital {code}')
        default_name = 'Grand Hospital' if code == 'H1' else 'Royal Hospital'
        name = input(f'Name [{default_name}]: ').strip() or default_name
        address = input('Address: ').strip()
        phone = input('Phone: ').strip()
        description = input('Short description: ').strip()
        opening = input('Opening hours [Mon–Sat · 08:00–18:00]: ').strip() or 'Mon–Sat · 08:00–18:00'
        if not all((name, address, phone, description)):
            raise SystemExit('Hospital name, address, phone and description are required.')
        hospitals.append(Hospital(name=name, code=code, address=address, phone=phone, description=description, opening_hours=opening))

    db.session.add_all(hospitals)
    db.session.add(User(username=username, password=password, full_name=admin_name, role='admin'))
    db.session.commit()
    print('\nSetup complete. You can now run the application and log in with the admin account you created.')

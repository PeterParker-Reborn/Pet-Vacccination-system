from flask import Flask, render_template, request, redirect, session
from config import get_db_connection

app = Flask(__name__)
app.secret_key = 'secret123'



# 🔷 HOME
@app.route('/')
def home():
    return redirect('/login')


# 🔷 REGISTER
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM User WHERE username=%s", (username,))
        if cursor.fetchone():
            return "Username already exists"

        cursor.execute(
            "INSERT INTO User (username, password, role) VALUES (%s, %s, 'user')",
            (username, password)
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect('/login')

    return render_template('register.html')


# 🔷 LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM User WHERE username=%s AND password=%s AND role=%s",
            (username, password, role)
        )

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:
            session['user'] = user['username']
            session['role'] = user['role']

            if role == 'admin':
                return redirect('/admin_dashboard')
            else:
                return redirect('/dashboard')

        return "Invalid credentials"

    return render_template('login.html')


# 🔷 ADMIN DASHBOARD
@app.route('/admin_dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return "Unauthorized"

    # CONNECT DB
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # TOTAL PETS
    cursor.execute("SELECT COUNT(*) AS total FROM Pet")
    total_pets = cursor.fetchone()['total']

    # TOTAL RECORDS
    cursor.execute("SELECT COUNT(*) AS total FROM VaccinationRecord")
    total_records = cursor.fetchone()['total']

    # PENDING REQUESTS
    cursor.execute("SELECT COUNT(*) AS total FROM VaccinationRequest WHERE status='pending'")
    pending_requests = cursor.fetchone()['total']

    # RECENT ACTIVITY
    cursor.execute("""
        SELECT p.name AS pet_name, v.vaccine_name
        FROM VaccinationRecord vr
        JOIN Pet p ON vr.pet_id = p.pet_id
        JOIN Vaccine v ON vr.vaccine_id = v.vaccine_id
        ORDER BY vr.record_id DESC
        LIMIT 5
    """)
    recent = cursor.fetchall()

    # CLOSE CONNECTION
    cursor.close()
    conn.close()

    return render_template(
        'admin_dashboard.html',
        total_pets=total_pets,
        total_records=total_records,
        pending_requests=pending_requests,
        recent=recent
    )



# 🔷 LOGOUT
@app.route('/logout')
def logout():
    session.pop('user', None)
    session.pop('role', None)
    return redirect('/login')


# 🔷 USER DASHBOARD
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Due count
    cursor.execute("""
        SELECT COUNT(*) AS due_count
        FROM VaccinationRecord
        WHERE next_due_date <= CURDATE()
    """)
    due_count = cursor.fetchone()['due_count']

    # Recent activity
    cursor.execute("""
        SELECT p.name, v.vaccine_name
        FROM VaccinationRecord vr
        JOIN Pet p ON vr.pet_id = p.pet_id
        JOIN Owner o ON p.owner_id = o.owner_id
        JOIN User u ON o.user_id = u.user_id
        JOIN Vaccine v ON vr.vaccine_id = v.vaccine_id
        WHERE u.username = %s
        ORDER BY vr.record_id DESC
        LIMIT 3
    """, (session['user'],))

    recent = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('dashboard.html', due_count=due_count, recent=recent)


# 🔷 ADD OWNER
@app.route('/add_owner', methods=['GET', 'POST'])
def add_owner():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT user_id FROM User WHERE username=%s", (session['user'],))
        user_id = cursor.fetchone()[0]

        cursor.execute(
            "INSERT INTO Owner (name, phone, user_id) VALUES (%s, %s, %s)",
            (name, phone, user_id)
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect('/dashboard')

    return render_template('add_owner.html')


# 🔷 ADD PET
@app.route('/add_pet', methods=['GET', 'POST'])
def add_pet():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT user_id FROM User WHERE username=%s", (session['user'],))
    user_id = cursor.fetchone()['user_id']

    cursor.execute("SELECT * FROM Owner WHERE user_id=%s", (user_id,))
    owners = cursor.fetchall()

    if request.method == 'POST':
        cursor.execute("""
            INSERT INTO Pet (name, species, breed, owner_id, image_url)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            request.form['name'],
            request.form['species'],
            request.form['breed'],
            request.form['owner_id'],
            request.form.get('image_url')
        ))

        conn.commit()
        cursor.close()
        conn.close()

        return redirect('/dashboard')

    return render_template('add_pet.html', owners=owners)

@app.route('/request_vaccine', methods=['GET', 'POST'])
def request_vaccine():
    if session.get('role') != 'user':
        return "Unauthorized"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # only this user's pets
    cursor.execute("""
        SELECT p.*
        FROM Pet p
        JOIN Owner o ON p.owner_id = o.owner_id
        JOIN User u ON o.user_id = u.user_id
        WHERE u.username=%s
    """, (session['user'],))
    pets = cursor.fetchall()

    cursor.execute("SELECT * FROM Vaccine")
    vaccines = cursor.fetchall()

    if request.method == 'POST':
        cursor.execute("""
            INSERT INTO VaccinationRequest (pet_id, vaccine_id, preferred_date)
            VALUES (%s, %s, %s)
        """, (
            request.form['pet_id'],
            request.form['vaccine_id'],
            request.form['preferred_date']
        ))
        conn.commit()
        return redirect('/dashboard')

    return render_template('request_vaccine.html', pets=pets, vaccines=vaccines)

@app.route('/admin_requests')
def admin_requests():
    if session.get('role') != 'admin':
        return "Unauthorized"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT r.request_id, p.name AS pet_name, v.vaccine_name,
               r.preferred_date, r.status
        FROM VaccinationRequest r
        JOIN Pet p ON r.pet_id = p.pet_id
        JOIN Vaccine v ON r.vaccine_id = v.vaccine_id
        ORDER BY r.request_id DESC
    """)
    requests = cursor.fetchall()

    return render_template('admin_requests.html', requests=requests)

@app.route('/approve_request/<int:rid>')
def approve_request(rid):
    if session.get('role') != 'admin':
        return "Unauthorized"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # get request
    cursor.execute("SELECT * FROM VaccinationRequest WHERE request_id=%s", (rid,))
    r = cursor.fetchone()

    # create record (you can set next_due however you want)
    cursor.execute("""
        INSERT INTO VaccinationRecord (pet_id, vaccine_id, vaccination_date, next_due_date)
        VALUES (%s, %s, %s, DATE_ADD(%s, INTERVAL 1 YEAR))
    """, (r['pet_id'], r['vaccine_id'], r['preferred_date'], r['preferred_date']))

    # mark approved
    cursor.execute("UPDATE VaccinationRequest SET status='approved' WHERE request_id=%s", (rid,))
    conn.commit()

    return redirect('/admin_requests')

@app.route('/reject_request/<int:rid>')
def reject_request(rid):
    if session.get('role') != 'admin':
        return "Unauthorized"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("UPDATE VaccinationRequest SET status='rejected' WHERE request_id=%s", (rid,))
    conn.commit()

    return redirect('/admin_requests')


# 🔷 ADD VACCINE (ADMIN ONLY)
@app.route('/add_vaccine', methods=['GET', 'POST'])
def add_vaccine():
    if session.get('role') != 'admin':
        return "Unauthorized"

    if request.method == 'POST':
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO Vaccine (vaccine_name, description) VALUES (%s, %s)",
            (request.form['name'], request.form['description'])
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect('/admin_dashboard')

    return render_template('add_vaccine.html')


# 🔷 ADD RECORD (ADMIN ONLY)
@app.route('/add_record', methods=['GET', 'POST'])
def add_record():
    if session.get('role') != 'admin':
        return "Unauthorized"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM Pet")
    pets = cursor.fetchall()

    cursor.execute("SELECT * FROM Vaccine")
    vaccines = cursor.fetchall()

    if request.method == 'POST':
        cursor.execute("""
            INSERT INTO VaccinationRecord
            (pet_id, vaccine_id, vaccination_date, next_due_date)
            VALUES (%s, %s, %s, %s)
        """, (
            request.form['pet_id'],
            request.form['vaccine_id'],
            request.form['date'],
            request.form['next_due']
        ))

        conn.commit()
        cursor.close()
        conn.close()

        return redirect('/admin_dashboard')

    return render_template('add_record.html', pets=pets, vaccines=vaccines)


# 🔷 VIEW RECORDS
@app.route('/view_records')
def view_records():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if session.get('role') == 'Admin':
        cursor.execute("""
            SELECT p.name AS pet_name,
                v.vaccine_name,
                vr.vaccination_date,
                vr.next_due_date
            FROM VaccinationRecord vr
            JOIN Pet p ON vr.pet_id = p.pet_id
            JOIN Vaccine v ON vr.vaccine_id = v.vaccine_id
        """)
    else:
        cursor.execute("""
            SELECT p.name AS pet_name,
                v.vaccine_name,
                vr.vaccination_date,
                vr.next_due_date
            FROM VaccinationRecord vr
            JOIN Pet p ON vr.pet_id = p.pet_id
            JOIN Owner o ON p.owner_id = o.owner_id
            JOIN User u ON o.user_id = u.user_id
            JOIN Vaccine v ON vr.vaccine_id = v.vaccine_id
            WHERE u.username = %s
        """, (session['user'],))

    records = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('view_records.html', records=records)


# 🔷 VIEW PETS
@app.route('/view_pets')
def view_pets():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if session.get('role') == 'admin':
        cursor.execute("""
            SELECT p.name AS pet_name, o.name AS owner_name
            FROM Pet p
            JOIN Owner o ON p.owner_id = o.owner_id
        """)
    else:
        cursor.execute("""
            SELECT p.name AS pet_name, o.name AS owner_name
            FROM Pet p
            JOIN Owner o ON p.owner_id = o.owner_id
            JOIN User u ON o.user_id = u.user_id
            WHERE u.username = %s
        """, (session['user'],))

    pets = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('view_pets.html', pets=pets)

    

# 🔷 RUN
if __name__ == '__main__':
    app.run(debug=True)
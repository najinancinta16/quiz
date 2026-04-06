# app.py (diperbaiki - TANPA current_user)

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mysqldb import MySQL, MySQLdb
from datetime import datetime, date
import bcrypt
from secrets import token_hex

app = Flask(__name__)
app.secret_key = token_hex(16)
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'db_quiz'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

mysql = MySQL(app)

def get_current_date():
    return date.today()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password'].encode('utf-8')
        role = request.form['role']
        
        cursor = mysql.connection.cursor()
        
        if role == 'guru':
            cursor.execute('SELECT * FROM guru WHERE email = %s', (email,))
            user = cursor.fetchone()
            if user and bcrypt.checkpw(password, user['password'].encode('utf-8')):
                session['guru_id'] = user['id_guru']
                session['nama'] = user['nama_guru']
                session['email'] = user['email']
                session['role'] = role
                flash('Login berhasil!', 'success')
                cursor.close()
                return redirect(url_for('dashboard_guru'))
        else:
            cursor.execute('SELECT * FROM murid WHERE email = %s', (email,))
            user = cursor.fetchone()
            if user and bcrypt.checkpw(password, user['password'].encode('utf-8')):
                session['murid_id'] = user['id_murid']
                session['nama_murid'] = user['nama_murid']
                session['email'] = user['email']
                session['kelas'] = user['kelas']
                session['role'] = role
                flash('Login berhasil!', 'success')
                cursor.close()
                return redirect(url_for('dashboard_murid'))
        
        flash('Email atau password salah!', 'danger')
        cursor.close()
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nama = request.form['nama']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        kelas = request.form.get('kelas', '')
        
        cursor = mysql.connection.cursor()
        
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        try:
            if role == 'guru':
                cursor.execute('INSERT INTO guru (nama_guru, email, password) VALUES (%s, %s, %s)',
                             (nama, email, hashed.decode('utf-8')))
            else:
                cursor.execute('INSERT INTO murid (nama_murid, email, password, kelas) VALUES (%s, %s, %s, %s)',
                             (nama, email, hashed.decode('utf-8'), kelas))
            
            mysql.connection.commit()
            flash('Registrasi berhasil! Silakan login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Registrasi gagal: {str(e)}', 'danger')
        finally:
            cursor.close()
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('index'))

# ============= GURU DASHBOARD =============
@app.route('/guru/dashboard')
def dashboard_guru():
    if 'guru_id' not in session or session.get('role') != 'guru':
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    cursor.execute('''
        SELECT k.*, COUNT(s.id_soal) as jumlah_soal,
               (SELECT COUNT(DISTINCT h.id_murid) FROM hasil_kuis h WHERE h.id_kuis = k.id_kuis) as jumlah_peserta
        FROM kuis k
        LEFT JOIN soal s ON k.id_kuis = s.id_kuis
        WHERE k.id_guru = %s
        GROUP BY k.id_kuis
        ORDER BY k.tanggal_buat DESC
    ''', (session['guru_id'],))
    quizzes = cursor.fetchall()
    
    cursor.close()
    
    return render_template('dashboard_guru.html', quizzes=quizzes)

@app.route('/guru/buat_kuis', methods=['GET', 'POST'])
def buat_kuis():
    # Cek login manual - hanya guru yang bisa akses
    if 'guru_id' not in session or session.get('role') != 'guru':
        flash('Akses ditolak! Silakan login sebagai guru.', 'danger')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        judul = request.form['judul']
        mata_pelajaran = request.form['mata_pelajaran']
        
        cursor = mysql.connection.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO kuis (id_guru, judul_kuis, mata_pelajaran, tanggal_buat) 
                VALUES (%s, %s, %s, %s)
            ''', (session['guru_id'], judul, mata_pelajaran, get_current_date()))
            mysql.connection.commit()
            id_kuis = cursor.lastrowid
            flash('Kuis berhasil dibuat! Sekarang tambahkan soal.', 'success')
            return redirect(url_for('kelola_soal', id_kuis=id_kuis))
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Gagal membuat kuis: {str(e)}', 'danger')
        finally:
            cursor.close()
    
    return render_template('buat_kuis.html')
@app.route('/guru/kelola_soal/<int:id_kuis>', methods=['GET', 'POST'])
def kelola_soal(id_kuis):
    if 'guru_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Get quiz info
    cursor.execute('SELECT * FROM kuis WHERE id_kuis = %s AND id_guru = %s', (id_kuis, session['guru_id']))
    kuis = cursor.fetchone()
    
    if not kuis:
        flash('Kuis tidak ditemukan!', 'danger')
        return redirect(url_for('dashboard_guru'))
    
    # Get all questions for this quiz
    cursor.execute('SELECT * FROM soal WHERE id_kuis = %s ORDER BY id_soal', (id_kuis,))
    soal_list = cursor.fetchall()
    
    if request.method == 'POST':
        pertanyaan = request.form['pertanyaan']
        pilihan_a = request.form['pilihan_a']
        pilihan_b = request.form['pilihan_b']
        pilihan_c = request.form['pilihan_c']
        pilihan_d = request.form['pilihan_d']
        jawaban_benar = request.form['jawaban_benar']
        
        try:
            cursor.execute('''
                INSERT INTO soal (id_kuis, pertanyaan, pilihan_a, pilihan_b, pilihan_c, pilihan_d, jawaban_benar)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            ''', (id_kuis, pertanyaan, pilihan_a, pilihan_b, pilihan_c, pilihan_d, jawaban_benar))
            mysql.connection.commit()
            flash('Soal berhasil ditambahkan!', 'success')
            return redirect(url_for('kelola_soal', id_kuis=id_kuis))
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Gagal menambah soal: {str(e)}', 'danger')
    
    cursor.close()
    
    return render_template('kelola_soal.html', kuis=kuis, soal_list=soal_list)

@app.route('/guru/hapus_soal/<int:id_soal>')
def hapus_soal(id_soal):
    if 'guru_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Get id_kuis first
    cursor.execute('SELECT id_kuis FROM soal WHERE id_soal = %s', (id_soal,))
    result = cursor.fetchone()
    
    if result:
        id_kuis = result['id_kuis']
        
        # Verify ownership
        cursor.execute('SELECT id_guru FROM kuis WHERE id_kuis = %s', (id_kuis,))
        kuis = cursor.fetchone()
        
        if kuis and kuis['id_guru'] == session['guru_id']:
            cursor.execute('DELETE FROM soal WHERE id_soal = %s', (id_soal,))
            mysql.connection.commit()
            flash('Soal berhasil dihapus!', 'success')
    
    cursor.close()
    return redirect(request.referrer or url_for('dashboard_guru'))

@app.route('/guru/hapus_kuis/<int:id_kuis>')
def hapus_kuis(id_kuis):
    if 'guru_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    try:
        # Verify ownership
        cursor.execute('SELECT id_guru FROM kuis WHERE id_kuis = %s', (id_kuis,))
        kuis = cursor.fetchone()
        
        if kuis and kuis['id_guru'] == session['guru_id']:
            cursor.execute('DELETE FROM jawaban_murid WHERE id_hasil IN (SELECT id_hasil FROM hasil_kuis WHERE id_kuis = %s)', (id_kuis,))
            cursor.execute('DELETE FROM hasil_kuis WHERE id_kuis = %s', (id_kuis,))
            cursor.execute('DELETE FROM soal WHERE id_kuis = %s', (id_kuis,))
            cursor.execute('DELETE FROM kuis WHERE id_kuis = %s', (id_kuis,))
            mysql.connection.commit()
            flash('Kuis berhasil dihapus!', 'success')
        else:
            flash('Anda tidak memiliki izin menghapus kuis ini!', 'danger')
    except Exception as e:
        mysql.connection.rollback()
        flash(f'Gagal menghapus kuis: {str(e)}', 'danger')
    finally:
        cursor.close()
    
    return redirect(url_for('dashboard_guru'))

@app.route('/guru/lihat_hasil/<int:id_kuis>')
def lihat_hasil_guru(id_kuis):
    if 'guru_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Verify ownership
    cursor.execute('SELECT * FROM kuis WHERE id_kuis = %s AND id_guru = %s', (id_kuis, session['guru_id']))
    kuis = cursor.fetchone()
    
    if not kuis:
        flash('Kuis tidak ditemukan!', 'danger')
        return redirect(url_for('dashboard_guru'))
    
    # Get results
    cursor.execute('''
        SELECT h.*, m.nama_murid, m.kelas,
               (SELECT COUNT(*) FROM jawaban_murid j WHERE j.id_hasil = h.id_hasil) as jumlah_terjawab
        FROM hasil_kuis h
        JOIN murid m ON h.id_murid = m.id_murid
        WHERE h.id_kuis = %s
        ORDER BY h.nilai DESC, h.tanggal_kerja DESC
    ''', (id_kuis,))
    results = cursor.fetchall()
    
    cursor.close()
    
    return render_template('lihat_hasil.html', kuis=kuis, results=results)


@app.route('/murid/dashboard')
def dashboard_murid():
    # Cek login manual
    if 'murid_id' not in session:
        flash('Silakan login terlebih dahulu!', 'danger')
        return redirect(url_for('login'))
    
    if session.get('role') != 'murid':
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Get search parameters
    search_guru = request.args.get('search_guru', '')
    search_mapel = request.args.get('search_mapel', '')
    
    # Query untuk kuis yang BELUM dikerjakan
    query_belum = '''
        SELECT k.*, g.nama_guru,
               (SELECT COUNT(*) FROM soal s WHERE s.id_kuis = k.id_kuis) as jumlah_soal
        FROM kuis k
        JOIN guru g ON k.id_guru = g.id_guru
        WHERE k.id_kuis NOT IN (
            SELECT id_kuis FROM hasil_kuis WHERE id_murid = %s
        )
    '''
    params_belum = [session['murid_id']]
    
    if search_guru:
        query_belum += " AND g.nama_guru LIKE %s"
        params_belum.append(f'%{search_guru}%')
    
    if search_mapel:
        query_belum += " AND k.mata_pelajaran LIKE %s"
        params_belum.append(f'%{search_mapel}%')
    
    query_belum += " ORDER BY k.tanggal_buat DESC"
    
    cursor.execute(query_belum, params_belum)
    quizzes_belum = cursor.fetchall()
    
    # Query untuk kuis yang SUDAH dikerjakan (riwayat)
    query_riwayat = '''
            SELECT h.id_hasil, k.*, g.nama_guru, h.nilai, h.tanggal_kerja,
                (SELECT COUNT(*) FROM soal s WHERE s.id_kuis = k.id_kuis) as jumlah_soal,
                (SELECT COUNT(*) FROM jawaban_murid j 
                    JOIN soal s2 ON j.id_soal = s2.id_soal
                    WHERE j.id_hasil = h.id_hasil AND j.jawaban = s2.jawaban_benar) as jawaban_benar
            FROM hasil_kuis h
            JOIN kuis k ON h.id_kuis = k.id_kuis
            JOIN guru g ON k.id_guru = g.id_guru
            WHERE h.id_murid = %s
            GROUP BY h.id_hasil
            ORDER BY h.tanggal_kerja DESC
    '''
    
    cursor.execute(query_riwayat, [session['murid_id']])
    quizzes_riwayat = cursor.fetchall()
    
    cursor.close()
    
    return render_template('dashboard_murid.html', 
                         quizzes_belum=quizzes_belum, 
                         quizzes_riwayat=quizzes_riwayat,
                         search_guru=search_guru,
                         search_mapel=search_mapel)
@app.route('/murid/ambil_kuis/<int:id_kuis>')
def ambil_kuis(id_kuis):
    if 'murid_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Check if already taken
    cursor.execute('SELECT * FROM hasil_kuis WHERE id_kuis = %s AND id_murid = %s', (id_kuis, session['murid_id']))
    existing = cursor.fetchone()
    
    if existing:
        flash('Anda sudah mengerjakan kuis ini!', 'warning')
        return redirect(url_for('dashboard_murid'))
    
    # Get quiz info and questions
    cursor.execute('SELECT * FROM kuis WHERE id_kuis = %s', (id_kuis,))
    kuis = cursor.fetchone()
    
    if not kuis:
        flash('Kuis tidak ditemukan!', 'danger')
        return redirect(url_for('dashboard_murid'))
    
    cursor.execute('SELECT * FROM soal WHERE id_kuis = %s', (id_kuis,))
    questions = cursor.fetchall()
    
    cursor.close()
    
    return render_template('ambil_kuis.html', kuis=kuis, questions=questions)

@app.route('/murid/kerjakan_kuis/<int:id_kuis>', methods=['POST'])
def kerjakan_kuis(id_kuis):
    if 'murid_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    # Check if already taken
    cursor.execute('SELECT * FROM hasil_kuis WHERE id_kuis = %s AND id_murid = %s', (id_kuis, session['murid_id']))
    existing = cursor.fetchone()
    
    if existing:
        flash('Anda sudah mengerjakan kuis ini!', 'warning')
        return redirect(url_for('dashboard_murid'))
    
    # Get all questions
    cursor.execute('SELECT * FROM soal WHERE id_kuis = %s', (id_kuis,))
    questions = cursor.fetchall()
    
    # Calculate score
    score = 0
    answers = []
    
    for question in questions:
        jawaban = request.form.get(f'question_{question["id_soal"]}')
        if jawaban and jawaban.upper() == question['jawaban_benar']:
            score += 1
        answers.append({
            'id_soal': question['id_soal'],
            'jawaban': jawaban if jawaban else ''
        })
    
    nilai = (score / len(questions)) * 100 if questions else 0
    
    try:
        # Insert result
        cursor.execute('''
            INSERT INTO hasil_kuis (id_murid, id_kuis, nilai, tanggal_kerja)
            VALUES (%s, %s, %s, %s)
        ''', (session['murid_id'], id_kuis, nilai, get_current_date()))
        
        id_hasil = cursor.lastrowid
        
        # Insert answers
        for answer in answers:
            if answer['jawaban']:
                cursor.execute('''
                    INSERT INTO jawaban_murid (id_hasil, id_soal, jawaban)
                    VALUES (%s, %s, %s)
                ''', (id_hasil, answer['id_soal'], answer['jawaban'].upper()))
        
        mysql.connection.commit()
        
        return redirect(url_for('hasil_kuis', id_hasil=id_hasil))
        
    except Exception as e:
        mysql.connection.rollback()
        flash(f'Gagal menyimpan hasil: {str(e)}', 'danger')
        return redirect(url_for('dashboard_murid'))
    finally:
        cursor.close()

@app.route('/murid/hasil/<int:id_hasil>')
def hasil_kuis(id_hasil):
    if 'murid_id' not in session:
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('index'))
    
    cursor = mysql.connection.cursor()
    
    cursor.execute('''
        SELECT h.*, k.judul_kuis, k.id_kuis,
               (SELECT COUNT(*) FROM soal s WHERE s.id_kuis = k.id_kuis) as jumlah_soal
        FROM hasil_kuis h
        JOIN kuis k ON h.id_kuis = k.id_kuis
        WHERE h.id_hasil = %s AND h.id_murid = %s
    ''', (id_hasil, session['murid_id']))
    
    result = cursor.fetchone()
    
    if not result:
        flash('Hasil tidak ditemukan!', 'danger')
        return redirect(url_for('dashboard_murid'))
    
    # Get detailed answers
    cursor.execute('''
        SELECT j.*, s.pertanyaan, s.pilihan_a, s.pilihan_b, s.pilihan_c, s.pilihan_d, s.jawaban_benar
        FROM jawaban_murid j
        JOIN soal s ON j.id_soal = s.id_soal
        WHERE j.id_hasil = %s
    ''', (id_hasil,))
    
    details = cursor.fetchall()
    
    cursor.close()
    
    return render_template('hasil_kuis.html', result=result, details=details)

@app.route('/profil')
def profil():
    if 'guru_id' not in session and 'murid_id' not in session:
        flash('Silakan login terlebih dahulu!', 'danger')
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor()
    
    if session.get('role') == 'guru':
        cursor.execute('SELECT * FROM guru WHERE id_guru = %s', (session['guru_id'],))
        user_data = cursor.fetchone()
        if user_data:
            user_data['role'] = 'guru'
            user_data['nama'] = user_data['nama_guru']
    else:
        cursor.execute('SELECT * FROM murid WHERE id_murid = %s', (session['murid_id'],))
        user_data = cursor.fetchone()
        if user_data:
            user_data['role'] = 'murid'
            user_data['nama'] = user_data['nama_murid']
    
    cursor.close()
    
    if not user_data:
        flash('Data pengguna tidak ditemukan!', 'danger')
        return redirect(url_for('logout'))
    
    return render_template('profil.html', user=user_data)

if __name__ == '__main__':
    app.run(debug=True)
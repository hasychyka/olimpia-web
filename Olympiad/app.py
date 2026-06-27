import mysql.connector
import random
import os
import json
from io import StringIO
import csv
from flask import Flask, render_template, request, session, redirect, url_for, Response
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME')
    )


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_input = request.form.get('username')
        password_input = request.form.get('password')
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM korystuvachi WHERE login = %s", (login_input,))
            user = cursor.fetchone()
            cursor.close()
            conn.close()

            if user:
                if user['parol'] == password_input:
                    session['user_id'] = user['id']
                    session['user_name'] = user['login']
                    session['user_role'] = user['rol']
                    return redirect(url_for('dashboard'))

            return render_template('login.html', error="Невірний логін або пароль!")
        except mysql.connector.Error as err:
            return render_template('login.html', error=f"Помилка: {err}")
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        login_input = request.form.get('username')
        password_input = request.form.get('password')
        role_input = request.form.get('role')
        if role_input not in ['uchen', 'vchytel']:
            role_input = 'uchen'
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM korystuvachi WHERE login = %s", (login_input,))
            if cursor.fetchone():
                cursor.close()
                conn.close()
                return render_template('register.html', error="Цей логін зайнятий!")

            cursor.execute("SELECT MAX(id) FROM korystuvachi")
            res = cursor.fetchone()
            new_id = (res['MAX(id)'] if res and res['MAX(id)'] else 0) + 1

            cursor.execute("INSERT INTO korystuvachi (id, login, parol, rol) VALUES (%s, %s, %s, %s)",
                           (new_id, login_input, password_input, role_input))
            conn.commit()
            cursor.close()
            conn.close()
            return render_template('login.html', error="Успішно! Увійдіть.")
        except Exception as e:
            return render_template('register.html', error=f"Помилка: {e}")
    return render_template('register.html')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    is_teacher = (session.get('user_role') == 'vchytel')

    if is_teacher:
        sql_results = """
            SELECT r.id, k.login, t.nazva, r.otsinka, r.data_prohodzhennya
            FROM rezultaty r
            JOIN korystuvachi k ON r.id_korystuvacha = k.id
            JOIN testy t ON r.id_testu = t.id
            WHERE t.id_avtora = %s
            ORDER BY r.data_prohodzhennya DESC
        """
        cursor.execute(sql_results, (session['user_id'],))
        results_data = cursor.fetchall()

        cursor.execute("SELECT * FROM testy WHERE id_avtora = %s", (session['user_id'],))
        quizzes_data = cursor.fetchall()

        cursor.close()
        conn.close()
        return render_template('dashboard.html', is_teacher=True, results=results_data, quizzes=quizzes_data)
    else:
        cursor.execute("SELECT * FROM testy")
        quizzes_data = cursor.fetchall()
        cursor.close()
        conn.close()
        return render_template('dashboard.html', is_teacher=False, quizzes=quizzes_data)


@app.route('/create_test', methods=['GET', 'POST'])
def create_test():
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        nazva = request.form.get('nazva')
        predmet = request.form.get('predmet')
        klas = request.form.get('klas')
        opys = request.form.get('opys')
        chas = request.form.get('chas')
        author_id = session['user_id']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT MAX(id) FROM testy")
        res = cursor.fetchone()
        new_id = (res[0] if res and res[0] else 0) + 1

        sql = """INSERT INTO testy (id, nazva, predmet, klas, opys, chas_hvylyny, id_avtora) 
                 VALUES (%s, %s, %s, %s, %s, %s, %s)"""
        cursor.execute(sql, (new_id, nazva, predmet, klas, opys, chas, author_id))

        conn.commit()
        cursor.close()
        conn.close()

        return redirect(url_for('edit_test', test_id=new_id))

    return render_template('create_test.html')


@app.route('/update_test_params/<int:test_id>', methods=['POST'])
def update_test_params(test_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    nazva = request.form.get('nazva')
    predmet = request.form.get('predmet')
    klas = request.form.get('klas')
    chas = request.form.get('chas')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE testy 
        SET nazva = %s, predmet = %s, klas = %s, chas_hvylyny = %s 
        WHERE id = %s
    """, (nazva, predmet, klas, chas, test_id))

    conn.commit()
    cursor.close()
    conn.close()

    return redirect(url_for('edit_test', test_id=test_id))


@app.route('/edit_test/<int:test_id>')
def edit_test(test_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM testy WHERE id = %s", (test_id,))
    test = cursor.fetchone()

    cursor.execute("SELECT * FROM zapytannya WHERE id_testu = %s", (test_id,))
    questions = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('edit_test.html', test=test, questions=questions)


@app.route('/add_question/<int:test_id>', methods=['GET', 'POST'])
def add_question(test_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        q_text = request.form.get('question_text')
        points = request.form.get('points')
        correct_index = request.form.get('correct_variant')

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT MAX(id) FROM zapytannya")
        res = cursor.fetchone()
        new_q_id = (res[0] if res and res[0] else 0) + 1

        cursor.execute("INSERT INTO zapytannya (id, id_testu, tekst_zapytannya, baly) VALUES (%s, %s, %s, %s)",
                       (new_q_id, test_id, q_text, points))

        cursor.execute("SELECT MAX(id) FROM varianty")
        res_v = cursor.fetchone()
        curr_v_id = (res_v[0] if res_v and res_v[0] else 0) + 1

        options = [
            request.form.get('option_1'),
            request.form.get('option_2'),
            request.form.get('option_3'),
            request.form.get('option_4')
        ]

        for idx, text in enumerate(options, start=1):
            if text:
                is_correct = 1 if str(idx) == str(correct_index) else 0
                cursor.execute(
                    "INSERT INTO varianty (id, id_zapytannya, tekst_variantu, chy_pravylno) VALUES (%s, %s, %s, %s)",
                    (curr_v_id, new_q_id, text, is_correct))
                curr_v_id += 1

        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('edit_test', test_id=test_id))

    return render_template('add_question.html', test_id=test_id)


@app.route('/edit_question/<int:q_id>', methods=['GET', 'POST'])
def edit_question(q_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        q_text = request.form.get('tekst_zapytannya')
        q_points = request.form.get('baly')
        correct_variant_id = request.form.get('correct_variant')

        cursor.execute("UPDATE zapytannya SET tekst_zapytannya = %s, baly = %s WHERE id = %s",
                       (q_text, q_points, q_id))

        for key, value in request.form.items():
            if key.startswith('variant_'):
                v_id = key.split('_')[1]
                is_correct = 1 if str(v_id) == str(correct_variant_id) else 0
                cursor.execute("UPDATE varianty SET tekst_variantu = %s, chy_pravylno = %s WHERE id = %s",
                               (value, is_correct, v_id))

        conn.commit()
        cursor.execute("SELECT id_testu FROM zapytannya WHERE id = %s", (q_id,))
        test_id = cursor.fetchone()['id_testu']
        cursor.close()
        conn.close()
        return redirect(url_for('edit_test', test_id=test_id))

    cursor.execute("SELECT * FROM zapytannya WHERE id = %s", (q_id,))
    question = cursor.fetchone()
    cursor.execute("SELECT * FROM varianty WHERE id_zapytannya = %s", (q_id,))
    variants = cursor.fetchall()
    test_id = question['id_testu']
    cursor.close()
    conn.close()

    return render_template('edit_question.html', question=question, variants=variants, test_id=test_id)


@app.route('/delete_test/<int:test_id>')
def delete_test(test_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM varianty WHERE id_zapytannya IN (SELECT id FROM zapytannya WHERE id_testu = %s)",
                   (test_id,))
    cursor.execute("DELETE FROM zapytannya WHERE id_testu = %s", (test_id,))
    cursor.execute("DELETE FROM rezultaty WHERE id_testu = %s", (test_id,))
    cursor.execute("DELETE FROM testy WHERE id = %s", (test_id,))

    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard'))


@app.route('/quiz/<int:quiz_id>')
def quiz(quiz_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM testy WHERE id = %s", (quiz_id,))
    quiz_info = cursor.fetchone()

    cursor.execute("SELECT * FROM zapytannya WHERE id_testu = %s", (quiz_id,))
    questions_data = cursor.fetchall()

    if not questions_data:
        return render_template('quiz.html', error="Тест порожній", questions=[], quiz_info=quiz_info)

    final_questions = []
    correct_answers = {}

    for q in questions_data:
        cursor.execute("SELECT * FROM varianty WHERE id_zapytannya = %s", (q['id'],))
        options = cursor.fetchall()
        random.shuffle(options)

        for opt in options:
            if opt['chy_pravylno'] == 1:
                correct_answers[str(q['id'])] = str(opt['id'])

        final_questions.append({
            'id': q['id'],
            'text': q['tekst_zapytannya'],
            'points': q['baly'],
            'options': options
        })

    cursor.close()
    conn.close()

    random.shuffle(final_questions)
    session['pravylni_vidpovidi'] = correct_answers
    session['current_quiz_id'] = quiz_id

    return render_template('quiz.html', questions=final_questions, quiz_info=quiz_info)


@app.route('/submit', methods=['POST'])
def submit():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    score = 0
    correct_answers = session.get('pravylni_vidpovidi', {})
    history_log = []

    for q_id, correct_option_id in correct_answers.items():
        user_chosen_id = request.form.get(f'q_{q_id}')

        cursor.execute("SELECT tekst_zapytannya, baly FROM zapytannya WHERE id = %s", (q_id,))
        q_row = cursor.fetchone()

        cursor.execute("SELECT tekst_variantu FROM varianty WHERE id = %s", (correct_option_id,))
        c_row = cursor.fetchone()

        user_text = "Немає відповіді"
        is_correct = False
        points_earned = 0

        if user_chosen_id:
            cursor.execute("SELECT tekst_variantu FROM varianty WHERE id = %s", (user_chosen_id,))
            u_row = cursor.fetchone()
            if u_row:
                user_text = u_row['tekst_variantu']

            if str(user_chosen_id) == str(correct_option_id):
                score += q_row['baly']
                points_earned = q_row['baly']
                is_correct = True

        history_log.append({
            'question': q_row['tekst_zapytannya'],
            'user_answer': user_text,
            'correct_answer': c_row['tekst_variantu'],
            'is_correct': is_correct,
            'points': points_earned,
            'max_points': q_row['baly']
        })

    cursor.execute("SELECT MAX(id) FROM rezultaty")
    res = cursor.fetchone()
    new_id = (res['MAX(id)'] if res and res['MAX(id)'] else 0) + 1

    detali_json = json.dumps(history_log, ensure_ascii=False)

    sql = "INSERT INTO rezultaty (id, id_korystuvacha, id_testu, otsinka, detali) VALUES (%s, %s, %s, %s, %s)"
    cursor.execute(sql, (new_id, session['user_id'], session['current_quiz_id'], score, detali_json))
    conn.commit()
    cursor.close()
    conn.close()

    return render_template('result.html', score=score, details=history_log)


@app.route('/view_result/<int:result_id>')
def view_result(result_id):
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT r.*, k.login, t.nazva 
        FROM rezultaty r
        JOIN korystuvachi k ON r.id_korystuvacha = k.id
        JOIN testy t ON r.id_testu = t.id
        WHERE r.id = %s
    """
    cursor.execute(sql, (result_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    details = []
    if result and result['detali']:
        try:
            details = json.loads(result['detali'])
        except:
            details = []

    return render_template('view_result.html', result=result, details=details)


@app.route('/export_csv')
def export_csv():
    if session.get('user_role') != 'vchytel':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT k.login, t.nazva, r.otsinka, r.data_prohodzhennya
        FROM rezultaty r
        JOIN korystuvachi k ON r.id_korystuvacha = k.id
        JOIN testy t ON r.id_testu = t.id
        WHERE t.id_avtora = %s
        ORDER BY r.data_prohodzhennya DESC
    """
    cursor.execute(sql, (session['user_id'],))
    results = cursor.fetchall()
    cursor.close()
    conn.close()

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Учень', 'Тест', 'Оцінка', 'Дата проходження'])

    for row in results:
        writer.writerow([row['login'], row['nazva'], row['otsinka'], row['data_prohodzhennya']])

    return Response(
        output.getvalue().encode('utf-8-sig'),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=journal_olimpiada.csv"}
    )


@app.route('/leaderboard')
def leaderboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT k.login, t.nazva, r.otsinka, r.data_prohodzhennya
        FROM rezultaty r
        JOIN korystuvachi k ON r.id_korystuvacha = k.id
        JOIN testy t ON r.id_testu = t.id
        ORDER BY r.otsinka DESC, r.data_prohodzhennya ASC
        LIMIT 10
    """
    cursor.execute(sql)
    leaders = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('leaderboard.html', leaders=leaders)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
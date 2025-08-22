from calendar import month
from calendar import month

from flask import Flask, render_template, request, url_for, jsonify, make_response, redirect, send_from_directory
import psycopg2
from datetime import datetime

from numpy.f2py.crackfortran import endifs
import re
app = Flask(__name__)
import os
app.config['ANNOTATED_FOLDER'] = os.path.join(app.root_path, 'static', 'annotated')
os.makedirs(app.config['ANNOTATED_FOLDER'], exist_ok=True)
# PostgreSQL connection configuration
DB_CONFIG = {
    'dbname': 'DR_Live',
    'user': 'postgres',
    'password': '123456',
    'host': '54.79.20.40',
    'port': '5432'
}


def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)


from PIL import Image
import os

from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True  # Allow incomplete images

# Compatible resampling (old vs new Pillow)
try:
    RESAMPLE = Image.Resampling.LANCZOS  # Pillow ≥ 9.1.0
except AttributeError:
    RESAMPLE = Image.LANCZOS  # Pillow < 9.1.0

def resize_image(path, size=(256, 0)):
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")
            img = img.resize(size, RESAMPLE)
            img.save(path)
    except Exception as e:
        print(f"Error resizing image: {e}")

@app.route('/logout')
def logout():
    response = make_response(redirect('/login'))  # Redirect to login page
    response.set_cookie('user_email', '', expires=0)
    response.set_cookie('user_pass', '', expires=0)
    response.set_cookie('name', '', expires=0)
    response.set_cookie('user_id', '', expires=0)
    return response

@app.route('/BulkScreen')
def Bulk_Screening():
      return render_template('BulkScreen.html')

import time

@app.route("/BulkScreen", methods=["POST"])
def Bulk_Screening_post():

    start_time = time.time()
    # Delete previous scan results for this visit
    # cur.execute("DELETE FROM scanresult WHERE visitid = %s", (int(query_id),))
    # conn.commit()

    results = []
    cntimage=0
    # Handle both eyes
    files = request.files.getlist('images')

    for file in files:
        if file:
            cntimage+=1
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            resize_image(filepath, size=(256, 256))

            # Preprocess image
            img = Image.open(filepath).convert('RGB').resize(IMG_SIZE)
            img_array = image.img_to_array(img) / 255.0
            img_array = np.expand_dims(img_array, axis=0)

            # Main classification
            result = model.predict(img_array)[0]
            top_index = np.argmax(result)
            label = class_names[top_index]
            labelresult = round(float(result[top_index]) * 100, 2)
            predictions = [(class_names[top_index], labelresult)]

            # Lesion presence prediction
            # dummy_features = np.zeros((1, NUM_CLASSES))
            # lesion_probs = lesion_model.predict([img_array, dummy_features])[0]
            # predicted_lesions = sorted(
            #   [(lesion_class_names[i], round(lesion_probs[i] * 100, 2)) for i in range(NUM_CLASSES)],
            #  key=lambda x: x[1], reverse=True
            # )

            # Lesion segmentation
            img_v1 = Image.open(filepath).convert('RGB').resize(IMG_SIZE_v1)
            img_array_v1 = image.img_to_array(img_v1) / 255.0
            img_array_v1 = np.expand_dims(img_array_v1, axis=0)

            lesion_segmentation = lesion_model_count.predict(img_array_v1)[0]
            quadrant_raw, dr_stage = count_quadrant_lesions_adaptive(lesion_segmentation)
            quadrant_counts = list(zip(lesion_class_names, zip(
                quadrant_raw['top_left'],
                quadrant_raw['top_right'],
                quadrant_raw['bottom_left'],
                quadrant_raw['bottom_right']
            )))
            annotated_filename = draw_bounding_boxes_on_image(filepath, lesion_segmentation)

            # Store result
            results.append({

                "image": url_for('uploaded_file', filename=filename),
                "annotated_image": url_for('annotated_file', filename=annotated_filename),
                "predictions": predictions

            })

    end_time = time.time()
    total_time = round(end_time - start_time, 2)

    return render_template('BulkScreen.html',  results=results, active_page='BulkScreen',total_time=total_time, cntimage=cntimage, )

@app.route('/login')
def loginnew():
      return render_template('login.html')

@app.route('/')
def login():
    user_email = request.cookies.get("user_email")
    name = request.cookies.get("name")
    user_id = request.cookies.get("user_id")


    if user_id:
        return render_template('dashboard.html', user_email=user_email, name=name,  active_page='dashboard')
    else:
        return render_template('login.html')
@app.route('/dashboard')
def dashboard():
    user_email = request.cookies.get("user_email")
    name = request.cookies.get("name")
    user_id = request.cookies.get("user_id")



    if user_email:

        return render_template('dashboard.html', user_email=user_email,name=name, user_id=user_id,  active_page='dashboard')

    else:

        return redirect('/')
@app.route('/', methods=['POST'])
def login_user():
    Email = request.form.get('email')
    password = request.form.get('password')

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(0) as cnt FROM tbl_user WHERE email = %s AND password = %s",
        (Email, password)
    )
    result = cur.fetchone()
    user_count = result[0]

    cur.execute(
        "SELECT username FROM tbl_user WHERE email = %s AND password = %s",
        (Email, password)
    )
    user = cur.fetchone()
    cur.execute(
        "SELECT userid FROM tbl_user WHERE email = %s AND password = %s",
        (Email, password)
    )
    user_id = cur.fetchone()
    cur.close()
    conn.close()

    if user_count > 0:
        # Set cookies and redirect to dashboard
        response = make_response(redirect("/dashboard?activepage=dashboard"))
        response.set_cookie("user_email", Email, max_age=60 * 60 * 24 * 7)  # 7 days
        response.set_cookie("user_pass", password, max_age=60 * 60 * 24 * 7)
        response.set_cookie("name", user[0], max_age=60 * 60 * 24 * 7)
        response.set_cookie("user_id", str(user_id[0]), max_age=60 * 60 * 24 * 7)

        return response

    else:
        # Render login page with error message
        return render_template('login.html', message="Invalid email or password.")
@app.route('/signin')
def signin():
    return render_template('signin.html')  # GET method displays the form

@app.route('/signin', methods=['POST'])
def signin_user():  # POST method handles form submission
    name = request.form.get('username')
    Email = request.form.get('email')
    password = request.form.get('password')


    conn = get_db_connection()
    cur = conn.cursor()


# check user exists or not
    cur.execute(
        " select count(0) cnt from tbl_user where  email=%s",
        ( Email,) #comma is important to make it a tuple with one element.
    )
    # read the result
    result = cur.fetchone()
    user_count = result[0]  # or result['cnt'] if using dictionary cursor

    # print or use the result
    if user_count > 0:
        conn.commit()
        cur.close()
        conn.close()
        return render_template('signin.html', message="User already exists with this email")
    else:
        cur.execute(
            "INSERT INTO tbl_user (username, email, password, status) VALUES (%s, %s, %s, B'1') RETURNING userid",
            (name, Email, password)
        )
        user_id = cur.fetchone()[0]
        print(user_id)
        response = make_response(redirect("/dashboard?activepage=dashboard"))
        response.set_cookie("user_email", Email, max_age=60 * 60 * 24 * 7)  # 7 days
        response.set_cookie("user_pass", password, max_age=60 * 60 * 24 * 7)
        response.set_cookie("user_id", str(user_id), max_age=60 * 60 * 24 * 7)
        response.set_cookie("name", name, max_age=60 * 60 * 24 * 7)

    conn.commit()
    cur.close()
    conn.close()

    return response
   # return render_template('signin.html', message="User added successfully.")

@app.route('/new_reg')
def add_scan():
    from datetime import date
    today = date.today()

    return render_template('addreg.html',today=today,  active_page='opdentry')

from datetime import datetime

def parse_date(date_str):
    """
    Safely parses date strings in either 'DD/MM/YYYY' or 'YYYY-MM-DD' formats.
    Returns a date object or None if invalid.
    """
    if not date_str:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None
@app.route('/new_reg_edit', methods=['POST'])

def new_reg_edit():
    visitdate_str = request.form.get('visitdate')  # e.g., '2025-01-24' or '24/01/2025'
    fullname = request.form.get('fullname')
    phoneno = request.form.get('phoneno')
    db = request.form.get('db')
    doctorname = request.form.get('doctorname')
    reg_id = request.form.get('reg_id')
    # Parse visit date to datetime object

    visitdate = parse_date(visitdate_str)
    db = parse_date(db)
    visit_month = visitdate.month
    visit_year = visitdate.year
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        'SELECT COALESCE("regid", 0) AS RegID FROM patient_reg WHERE "phoneno" = %s',
        (phoneno,)
    )
    result = cur.fetchone()
    user_regid = result[0] if result else 0
    conn.commit()
    if user_regid > 0 :
     cur.execute(
        '''
        UPDATE patient_reg
        SET phoneno     = %s,
            patientname = %s,
            dob         = %s
        WHERE RegID = %s
        ''',
        (phoneno, fullname, db, reg_id)
    )
    else :
        cur.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM patient_reg
            WHERE EXTRACT(MONTH FROM "regdate") = %s
              AND EXTRACT(YEAR FROM "regdate") = %s
            """,
            (visit_month, visit_year)
        )
        result_reg = cur.fetchone()
        regid_add = result_reg[0] if result_reg else 0
        newregid = regid_add + 1

        # Format RegID as YYMM + sequence, e.g., 25010001
        regid = f"{str(visit_year)[2:]}{visit_month:02d}{newregid:03d}"  # e.g., 2501001

        # Insert patient (example query, adjust fields as needed)
        db_str = request.form.get('db')  # e.g., '25/06/2025'
        db_date = datetime.strptime(db_str, "%d/%m/%Y").date()
        cur.execute(
            """
            INSERT INTO patient_reg ("patientname", "phoneno", "dob", "patient_no", "regdate")
            VALUES (%s, %s, %s, %s, %s) RETURNING "regid"
            """,
            (fullname, phoneno, db_date, regid, visitdate)
        )
        user_regid += cur.fetchone()[0]
        conn.commit()

    opd_id =request.form.get('opd_id')
    cur.execute(
        '''
        UPDATE patient_visit
        SET regid     = %s,
            doctor = %s
        WHERE visitid = %s
        ''',
        (user_regid, doctorname, opd_id)
    )


    conn.commit()
    cur.close()
    conn.close()
    print(opd_id)
    return redirect(url_for('opd_list'))

@app.route('/new_reg', methods=['POST'])
def add_reg():  # POST method handles form submission
    visitdate_str = request.form.get('visitdate')  # e.g., '2025-01-24' or '24/01/2025'
    fullname = request.form.get('fullname')
    phoneno = request.form.get('phoneno')
    db = request.form.get('db')
    doctorname = request.form.get('doctorname')

    # Parse visit date to datetime object

    db = parse_date(db)
    visitdate = parse_date(visitdate_str)
    print(visitdate)
    visit_month = visitdate.month
    visit_year = visitdate.year

    conn = get_db_connection()
    cur = conn.cursor()

    # Check if user already exists
    cur.execute(
        'SELECT COALESCE("regid", 0) AS RegID FROM patient_reg WHERE "phoneno" = %s',
        (phoneno,)
    )
    result = cur.fetchone()
    user_regid = result[0] if result else 0
    conn.commit()

    if user_regid == 0:
        # Count how many patients are already registered in the same month/year
        cur.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM patient_reg
            WHERE EXTRACT(MONTH FROM "regdate") = %s
              AND EXTRACT(YEAR FROM "regdate") = %s
            """,
            (visit_month, visit_year)
        )

        result_reg = cur.fetchone()
        regid_add = result_reg[0] if result_reg else 0
        newregid = regid_add + 1

        # Format RegID as YYMM + sequence, e.g., 25010001
        regid = f"{str(visit_year)[2:]}{visit_month:02d}{newregid:03d}"  # e.g., 2501001

        # Insert patient (example query, adjust fields as needed)
        db_str = request.form.get('db')  # e.g., '25/06/2025'
        db_date = datetime.strptime(db_str, "%d/%m/%Y").date()
        cur.execute(
            """
            INSERT INTO patient_reg ("patientname", "phoneno", "dob", "patient_no", "regdate")
            VALUES (%s, %s, %s, %s, %s) RETURNING "regid"
            """,
            (fullname, phoneno, db_date, regid, visitdate)
        )
        user_regid += cur.fetchone()[0]
        conn.commit()

    cur.execute(
        """
        INSERT INTO patient_visit ("regid", "visitdate", "doctor", "status", "userid")
        VALUES (%s, %s, %s, %s, %s)
        """,
            (user_regid, visitdate, doctorname, "pending",  int(request.cookies.get("user_id", 0)))
        )

    print(int(request.cookies.get("user_id", 0)))

    conn.commit()
    cur.close()
    conn.close()
    from datetime import date
    today = date.today()
    return render_template('addreg.html', message="Information added successfully.", today=today,   active_page='opdentry')

@app.route('/editopd')
def edit_opd():
    opd_id = request.args.get('id')

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("select patientname, phoneno, dob, patient_no, visitdate, doctor, patient_visit.regid from patient_visit inner join patient_reg on patient_visit.regid=patient_reg.regid  WHERE patient_visit.visitid = %s", (opd_id,))
    row = cur.fetchone()
    opd = {
        'patientname': row[0],
        'phoneno': row[1],
        'dob': row[2],
        'patient_no': row[3],
        'visitdate': row[4],
        'doctor': row[5],
        'regid': row[6]
    }

    cur.close()
    conn.close()

    return render_template('addreg_edit.html', opd=opd, active_page='opdentry')

from dateutil.relativedelta import relativedelta
@app.route('/opdall', methods=['GET','POST'])
def opd_list():
    search = ""
    status = ""
    fdate=""
    tdate=""




    if request.method == 'POST':
        search = request.form.get('search')
        status = request.form.get('status')
        fdate = request.form.get('fromdate')
        tdate = request.form.get('todate')
        fdate = parse_date(fdate)
        tdate = parse_date(tdate)

    conn = get_db_connection()
    cur = conn.cursor()
    user_id = int(request.cookies.get("user_id", 0))
    # Base query and parameter list
    query = '''
            SELECT patient_no,
                   patientname,
                   phoneno,
                   visitdate,
                   doctor,
                   status,
                   visitid,
                   patient_visit.regid
            FROM patient_visit
                     INNER JOIN patient_reg ON patient_visit.regid = patient_reg.regid
            WHERE patient_visit.regid != 0 and patient_visit.userid=%s \
            '''
    params = [user_id]


    if status:
        query += ' AND (status = %s)'
        params.append(status)


    if search:
        query += ''' AND (
                              patient_no = %s OR 
                              patientname ILIKE %s OR 
                              patientname ILIKE %s OR 
                              phoneno = %s
                           )'''
        params.extend([search, f'%{search}%', f'%{search}%', search])

    if fdate and tdate:
        query += ' AND (visitdate >= %s AND visitdate<= %s)'
        params.extend([fdate, tdate])
    elif fdate:
        query += ' AND visitdate >= %s'
        params.append(fdate)
    elif tdate:
        query += ' AND visitdate <= %s'
        params.append(tdate)

    query += ' ORDER BY visitid DESC'

    cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()


    return render_template('scanall.html', data=rows, fdate=fdate, tdate=tdate, status=status, search=search,  active_page='opdall')


@app.route('/deleteopd')
def delete_opd():
    opd_id = request.args.get('id')
    if opd_id is not None:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            delete from patient_visit where visitid = %s
               """,
            (opd_id,)
        )

        conn.commit()
        cur.close()
        conn.close()



    return redirect(url_for('opd_list'))




@app.route('/deletescan')
def delete_scan():
    s_id = request.args.get('sid')
    q_id = request.args.get('qid')
    if s_id is not None:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            delete from scanresult where scanid = %s
               """,
            (s_id,)
        )

        conn.commit()
        cur.close()
        conn.close()

    return redirect(url_for('scan', query_id=int(q_id)))



@app.route('/scan')
def scan():
    conn = get_db_connection()
    cur = conn.cursor()
    query_id = request.args.get('query_id')
    user_id = int(request.cookies.get("user_id", 0))
    query = '''
           SELECT 
    patientname,
    phoneno,
    patient_no,
    dob,
    doctor,
    scandate,
    annotated_img,
    image,
    result,
    resultlabel,
    resultpercent,

    COALESCE((
        SELECT visitid 
        FROM patient_visit 
        WHERE visitid < %s and userid=%s
        ORDER BY visitid DESC 
        LIMIT 1
    ), 0) AS previous_visitid,

    COALESCE((
        SELECT visitid 
        FROM patient_visit 
        WHERE visitid > %s and userid=%s
        ORDER BY visitid ASC 
        LIMIT 1
    ), 0) AS next_visitid, eye, scanid, scanresult.visitid

FROM patient_visit
LEFT OUTER JOIN scanresult 
    ON patient_visit.visitid = scanresult.visitid
INNER JOIN patient_reg 
    ON patient_reg.regid = patient_visit.regid
WHERE patient_visit.visitid = %s
ORDER BY scanid DESC 
;
            '''

    cur.execute(query, (query_id, user_id, query_id, user_id, query_id))
    result = cur.fetchall()

    query1 = '''
                (
    SELECT resultpercent AS rp, resultlabel as leftlabel, '' rightlabel
    FROM scanresult
    WHERE eye = 'Left' AND visitid = %s
    ORDER BY resultpercent DESC
    LIMIT 1
)
UNION ALL
(
    SELECT resultpercent AS rp,'' leftlabel, resultlabel as rightlabel
    FROM scanresult
    WHERE eye = 'Right' AND visitid = %s
    ORDER BY resultpercent DESC
    LIMIT 1
)   

    ;
                '''

    cur.execute(query1, (query_id, query_id))
    result1 = cur.fetchall()

    query_left_feedback = '''
                    select  diagnosis, comment  from doctors_feedback where scanid=%s and eye='left' ORDER BY feedbackid DESC

        ;
                    '''

    cur.execute(query_left_feedback, (query_id,))
    result_left_feedback = cur.fetchall()

    query_right_feedback = '''
                    select  diagnosis, comment  from doctors_feedback where scanid=%s and eye='right' ORDER BY feedbackid DESC

        ;
                    '''

    cur.execute(query_right_feedback, (query_id,))
    result_right_feedback = cur.fetchall()

    cur.close()

    conn.close()

    patientname = result[0][0]
    phoneno = result[0][1]
    patient_no = result[0][2]
    dob = result[0][3]
    doctor = result[0][4]
    scandate = result[0][5]
    an_filename = result[0][6]
    filename = result[0][7]
    raw_prediction = result[0][8]
    result_label = result[0][9]
    result_percent = result[0][10]
    previous_visitid = result[0][11]
    next_visitid = result[0][12]

    # Extract results from all rows
    results = []
    for row in result:
        result = {
            "image": row[7],
            "annotated_image": row[6],
            "predictions": row[8],
            "result_label": row[9],
            "result_percent": row[10],
            "eye": row[13],
            "scanid": row[14],
            "visitid": row[15]

        }
        results.append(result)

    results_new = []
    for row in result1:
        result_new = {

            "rp": row[0],
            "leftlabel": row[1],
            "rightlabel": row[2],
            "info_left": class_info.get(row[1], {}),
            "info_right": class_info.get(row[2], {}),
            "result_left_feedback": result_left_feedback,
            "result_right_feedback": result_right_feedback

        }
        results_new.append(result_new)

    # For debug

    quadrant_counts = 0
    dr_stage = 0

    return render_template('scan.html', query_id=query_id, patientname=patientname,
                           phoneno=phoneno,
                           patient_no=patient_no,
                           dob=dob,
                           doctor=doctor,
                           scandate=scandate,
                           an_filename=an_filename,
                           results=results,
                           filename=filename,
                           result_label=result_label,
                           result_percent=result_percent,
                           previous_visitid=previous_visitid,
                           next_visitid=next_visitid,
                           results_new=results_new,
                           active_page='opdall')


@app.route('/scanprint')
def scan_print():
    conn = get_db_connection()
    cur = conn.cursor()
    query_id = request.args.get('id')

    query = '''
                SELECT patientname, phoneno, patient_no, dob, doctor, scandate, annotated_img,
                image, result, resultlabel, resultpercent, eye
               FROM scanresult inner join patient_visit on 
               patient_visit.visitid=scanresult.visitid inner join patient_reg 
               on patient_reg.regid=patient_visit.regid  WHERE scanresult.visitid = %s
               ORDER BY scanid  \
            '''

    cur.execute(query, (query_id,))
    result = cur.fetchall()
    query1 = '''
                    (
        SELECT resultpercent AS rp, resultlabel as leftlabel, '' rightlabel
        FROM scanresult
        WHERE eye = 'Left' AND visitid = %s
        ORDER BY resultpercent DESC
        LIMIT 1
    )
    UNION ALL
    (
        SELECT resultpercent AS rp,'' leftlabel, resultlabel as rightlabel
        FROM scanresult
        WHERE eye = 'Right' AND visitid = %s
        ORDER BY resultpercent DESC
        LIMIT 1
    )   

        ;
                    '''

    cur.execute(query1, (query_id, query_id))
    result1 = cur.fetchall()
    query_left_feedback = '''
                    select  diagnosis, comment, eye  from doctors_feedback where scanid=%s  ORDER BY feedbackid DESC

        ;
                    '''

    cur.execute(query_left_feedback, (query_id,))
    result_left_feedback = cur.fetchall()


    cur.close()
    conn.close()

    if not result:
        return "No data found", 404

    patientname=  result[0][0]
    phoneno = result[0][1]
    patient_no = result[0][2]
    dob = result[0][3]
    doctor = result[0][4]
    scandate = result[0][5]
    an_filename = result[0][6]
    filename = result[0][7]
    raw_prediction = result[0][8]
    result_label = result[0][9]
    result_percent = result[0][10]
    results = []
    for row in result:
        res = {
            "image": row[7],
            "annotated_image": row[6],
            "result_label": row[9],
            "result_percent": row[10],
            "eye": row[11]
        }
        results.append(res)

    results_new = []
    for row in result1:
        result_new = {

            "rp": row[0],
            "leftlabel": row[1],
            "rightlabel": row[2],
            "info_left": class_info.get(row[1], {}),
            "info_right": class_info.get(row[2], {}),
            "result_left_feedback": result_left_feedback

        }
        results_new.append(result_new)



    return render_template("scanprint.html",
                           patientname=patientname,
                           phoneno=phoneno,
                           patient_no=patient_no,
                           dob=dob,
                           doctor=doctor,
                           scandate=scandate,
                           an_filename=an_filename,
                           results=results,
                           filename=filename,
                           results_new=results_new
)





#upload scaning
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
import os

from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image
from werkzeug.utils import secure_filename
from PIL import Image
from rich.console import Console
import tensorflow as tf
from tensorflow.keras.utils import register_keras_serializable

# ===== Custom Layers =====
import cv2

def count_connected_components_adaptive(segmentation, class_thresholds, class_min_sizes):
    counts = []
    for i in range(segmentation.shape[-1]):
        class_mask = segmentation[..., i]
        threshold = class_thresholds[i]
        min_size = class_min_sizes[i]

        # Threshold and morphological closing to improve connectivity
        binary_mask = (class_mask > threshold).astype(np.uint8)
        binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

        # Label connected components
        num_labels, labels = cv2.connectedComponents(binary_mask)
        lesion_count = 0
        for label_idx in range(1, num_labels):  # Skip background (label 0)
            size = np.sum(labels == label_idx)
            if size >= min_size:
                lesion_count += 1

        counts.append(lesion_count)
    return counts


class BinaryFocalLoss(tf.keras.losses.Loss):
    def __init__(self, gamma=2.0, alpha=0.25, **kwargs):
        super().__init__(**kwargs)
        self.gamma = gamma
        self.alpha = alpha

    def call(self, y_true, y_pred):
        y_pred = tf.convert_to_tensor(y_pred)
        y_true = tf.cast(y_true, tf.float32)
        epsilon = tf.keras.backend.epsilon()
        y_pred = tf.clip_by_value(y_pred, epsilon, 1. - epsilon)
        p_t = y_true * y_pred + (1 - y_true) * (1 - y_pred)
        alpha_factor = y_true * self.alpha + (1 - y_true) * (1 - self.alpha)
        focal_weight = alpha_factor * tf.pow((1 - p_t), self.gamma)
        loss = focal_weight * tf.keras.backend.binary_crossentropy(y_true, y_pred)
        return tf.reduce_mean(loss)

@register_keras_serializable()
class ResizeToMatch(tf.keras.layers.Layer):
    def call(self, inputs):
        source, target = inputs
        target_shape = tf.shape(target)[1:3]
        return tf.image.resize(source, target_shape, method='bilinear')

@register_keras_serializable()
class ResizeFeatureMap(tf.keras.layers.Layer):
    def __init__(self, target_size):
        super().__init__()
        self.target_size = target_size

    def call(self, inputs):
        return tf.image.resize(inputs, self.target_size)


def count_quadrant_lesions_adaptive(lesion_segmentation):
    h, w, num_classes = lesion_segmentation.shape
    h_half, w_half = h // 2, w // 2

    # Class-specific thresholds and minimum sizes
    # Class order: ['NVE', 'IRMA', 'NVD', 'CWS', 'Exudates', 'Fibrosis', 'Hemorrhage', 'Microaneurysms', 'Vitreous Hemorrhage']
    class_thresholds = [0.25, 0.30, 0.30, 0.20, 0.04, 0.20, 0.25, 0.15, 0.20]
    class_min_sizes = [20, 20, 60, 30, 20, 60, 30, 12, 25]
    # Divide image into quadrants
    quadrants = {
        'top_left': lesion_segmentation[0:h_half, 0:w_half, :],
        'top_right': lesion_segmentation[0:h_half, w_half:, :],
        'bottom_left': lesion_segmentation[h_half:, 0:w_half, :],
        'bottom_right': lesion_segmentation[h_half:, w_half:, :]
    }

    quadrant_counts = {}
    for key, quad_mask in quadrants.items():
        quadrant_counts[key] = count_connected_components_adaptive(quad_mask, class_thresholds, class_min_sizes)

    # DR grading
    MICROANEURYSM = 7
    HEMORRHAGE = 6
    IRMA = 1
    NVE = 0
    NVD = 2
    VITREOUS_HEMO = 8
    FIBROSIS = 5

    affected_quadrants = 0
    dense_quadrants = 0
    has_r3_lesion = False
    has_Irema=0
    hemorrhage_quadrants = 0

    for counts in quadrant_counts.values():
        total_lesions = sum(counts)
        localized_lesions = counts[MICROANEURYSM] + counts[HEMORRHAGE]
        dense = total_lesions >= 10
        if counts[HEMORRHAGE] > 0:
            hemorrhage_quadrants += 1
        if counts[IRMA] > 0 :
            has_Irema +=1

        if counts[NVD] > 0 or counts[NVE] > 0 or counts[VITREOUS_HEMO] > 0:
            has_r3_lesion = True

        if localized_lesions > 0 or counts[IRMA] > 0 or counts[FIBROSIS] > 0:
            affected_quadrants += 1
        if dense:
            dense_quadrants += 1

    # Final DR grade
    if has_r3_lesion:
        dr_grade = "R3"  # NVE, NVD, VH
    elif (
            #affected_quadrants >= 3 or  # ≥3 quadrants with lesions
            #dense_quadrants >= 2 or  # ≥2 quadrants with many lesions
            has_Irema > 0  or  # IRMA present
            hemorrhage_quadrants >= 3  # hemorrhages in ≥2 quadrants
    ):
        dr_grade = "R2"
    elif affected_quadrants >= 1:
        dr_grade = "R1"
    else:
        dr_grade = "R0"

    return quadrant_counts, dr_grade

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
console = Console()

# ===== Load Models with Custom Layers =====
model = load_model('densenet201_model_improved.h5')
lesion_model = load_model('retina_multilabel_model.h5')
lesion_model_count = load_model(
    'lession_modelv2.h5',
    custom_objects={
        'ResizeToMatch': ResizeToMatch,
        'BinaryFocalLoss': BinaryFocalLoss
    }
)

# ===== Constants =====
class_names = [
    'Not DR', 'NORMAL', 'R1-MO Mild DR', 'R1-M1-Mild DR',
    'R2-M0 Moderate DR', 'R2-M0 Severe DR', 'R2-M1- Moderate DR',
    'R2-M1-Severe DR', 'R3-M0-PDR', 'R3-M1-PDR'
]

lesion_class_names = [
    'Abnormal_vein_Elsewhere_NVE', 'Abnormal_vein_IRMA', 'Abnormal_vein_Optic_Disk_NVD',
    'Cotton_Wool_Spots', 'Exudates', 'Fibrosis',
    'Hemorrhage_droplets', 'Microaneurysms', 'Vitrous_Hemorrhage'
]
IMG_SIZE_v1 = (256, 256)
IMG_SIZE = (224, 224)
NUM_CLASSES = len(lesion_class_names)
import tensorflow as tf
import numpy as np
bbox_colors = {
    'Abnormal_vein_Elsewhere_NVE': (0, 0, 255),      # Red
    'Abnormal_vein_IRMA': (0, 255, 0),               # Green
    'Abnormal_vein_Optic_Disk_NVD': (255, 0, 0),     # Blue
    'Cotton_Wool_Spots': (0, 255, 255),               # Yellow
    'Exudates': (255, 0, 255),                        # Magenta
    'Fibrosis': (255, 255, 0),                        # Cyan
    'Hemorrhage_droplets': (128, 0, 128),             # Purple
    'Microaneurysms': (0, 128, 128),                   # Teal
    'Vitrous_Hemorrhage': (128, 128, 0)               # Olive
}
def find_bounding_boxes(mask, threshold=0.1, min_area=20):
    """
    Given a single channel mask (H, W), threshold it, find contours,
    filter small areas, and return bounding boxes (x,y,w,h).
    """
    binary_mask = (mask > threshold).astype(np.uint8) * 255
    # Find contours
    contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area >= min_area:
            x, y, w, h = cv2.boundingRect(cnt)
            boxes.append((x, y, w, h))
    return boxes

import os
import cv2
import numpy as np

import cv2
import os
import numpy as np

def draw_bounding_boxes_on_image(image_path, lesion_segmentation):
    """
    Draw bounding boxes per quadrant based on filtered detections (adaptive).
    """
    # Class-specific thresholds and min sizes
    # Class order: ['NVE', 'IRMA', 'NVD', 'CWS', 'Exudates', 'Fibrosis', 'Hemorrhage', 'Microaneurysms', 'Vitreous Hemorrhage']
    # Example values
    class_thresholds = [0.25, 0.30, 0.30, 0.20, 0.01, 0.20, 0.25, 0.15, 0.20]
    class_min_sizes = [20, 20, 60, 30, 20, 60, 30, 12, 25]
    orig_img = cv2.imread(image_path)
    if orig_img is None:
        raise ValueError("Image not found: " + image_path)

    orig_h, orig_w = orig_img.shape[:2]
    seg_h, seg_w, num_classes = lesion_segmentation.shape
    scale_x = orig_w / seg_w
    scale_y = orig_h / seg_h

    h_half, w_half = seg_h // 2, seg_w // 2
    quadrants = {
        'top_left': (slice(0, h_half), slice(0, w_half)),
        'top_right': (slice(0, h_half), slice(w_half, seg_w)),
        'bottom_left': (slice(h_half, seg_h), slice(0, w_half)),
        'bottom_right': (slice(h_half, seg_h), slice(w_half, seg_w))
    }

    for i, class_name in enumerate(lesion_class_names):
        color = bbox_colors.get(class_name, (255, 255, 255))
        threshold = class_thresholds[i]
        min_area = class_min_sizes[i]

        for qname, (h_range, w_range) in quadrants.items():
            mask = lesion_segmentation[h_range, w_range, i]
            binary_mask = (mask >= threshold).astype(np.uint8) * 255
            binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN,
                                           cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
            contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                area = w * h
                aspect_ratio = w / h if h != 0 else 0

                if area >= min_area and 0.2 < aspect_ratio < 5.0:
                    # Adjust coordinates back to full-image scale
                    x_full = x + w_range.start
                    y_full = y + h_range.start

                    x1 = int(x_full * scale_x)
                    y1 = int(y_full * scale_y)
                    x2 = int((x_full + w) * scale_x)
                    y2 = int((y_full + h) * scale_y)

                    cv2.rectangle(orig_img, (x1, y1), (x2, y2), color, thickness=1)

    # Save annotated image
    filename = os.path.basename(image_path)
    annotated_filename = 'quadrant_annotated_' + filename
    annotated_path = os.path.join(app.config['ANNOTATED_FOLDER'], annotated_filename)
    if os.path.exists(annotated_path):
        os.remove(annotated_path)
    cv2.imwrite(annotated_path, orig_img)

    return annotated_filename
@app.route('/annotated/<filename>')
def annotated_file(filename):
    return send_from_directory(app.config['ANNOTATED_FOLDER'], filename)

class_info = {
    'Not DR': {
        'recommendation': '✅ Routine check in 12 months',
        'explanation': 'No signs of diabetic eye disease. Retina and macula are healthy.',
        'color': 'green',
        'color_name': '🟢 Safe'
    },
    'NORMAL': {
        'recommendation': '✅ Routine check in 12 months',
        'explanation': 'Early background changes like microaneurysms, but no threat to vision.',
        'color': 'green',
        'color_name': '🟢 Safe'
    },
    'R1-MO Mild DR': {
        'recommendation': '⚠️ Refer to eye clinic (within 4 weeks)',
        'explanation': 'Early diabetic damage near macula—can lead to blurred vision.',
        'color': 'gold',
        'color_name': '🟡 Needs Review'
    },
    'R1-M1-Mild DR': {
        'recommendation': '⚠️ Refer to eye clinic (within 4 weeks)',
        'explanation': 'Macular involvement—needs specialist assessment.',
        'color': 'gold',
        'color_name': '🟡 Needs Review'
    },
    'R2-M0 Moderate DR': {
        'recommendation': '⚠️ Refer to ophthalmology (within 13 weeks)',
        'explanation': 'More advanced blood vessel damage. No macular threat yet.',
        'color': 'orange',
        'color_name': '🟠 Watch Closely'
    },
    'R2-M0 Severe DR': {
        'recommendation': '⚠️ Refer to ophthalmology (within 13 weeks)',
        'explanation': 'Severe blood vessel damage. Specialist review needed.',
        'color': 'orange',
        'color_name': '🟠 Watch Closely'
    },
    'R2-M1- Moderate DR': {
        'recommendation': '⚠️ Urgent referral (within 4 weeks)',
        'explanation': 'Maculopathy with advanced vessel damage. Needs urgent treatment.',
        'color': 'red',
        'color_name': '🔴 Urgent'
    },
    'R2-M1-Severe DR': {
        'recommendation': '⚠️ Urgent referral (within 4 weeks)',
        'explanation': 'High risk of vision loss. Needs urgent specialist care.',
        'color': 'red',
        'color_name': '🔴 Urgent'
    },
    'R3-M0-PDR': {
        'recommendation': '🎯 Immediate referral (within 1 week)',
        'explanation': 'New vessels forming. Risk of sudden bleeding. Emergency referral needed.',
        'color': 'darkred',
        'color_name': '🔴 Emergency'
    },
    'R3-M1-PDR': {
        'recommendation': '🎯 Immediate referral (within 1 week)',
        'explanation': 'New vessels and macula involved. Sight-threatening emergency.',
        'color': 'darkred',
        'color_name': '🔴 Emergency'
    }
}




@app.route("/submit_feedback", methods=["POST"])
def doctors_feedback():
    query_id = request.form.get('query_id')
    if not query_id:
        return "Missing query_id", 400

    from datetime import datetime
    today_date = datetime.today().date()
    correct_label = request.form.get('correct_label')
    comment = request.form.get('comment')
    eye = request.args.get('eye')
    conn = get_db_connection()
    cur = conn.cursor()
    conn.commit()

    cur.execute(
        "INSERT INTO doctors_feedback (Eye, Diagnosis, Comment, scanid) "
        "VALUES (%s, %s, %s, %s)",
        (eye, correct_label, comment, int(query_id))
    )
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('scan', query_id=int(query_id)))


@app.route("/scan", methods=["POST"])
def scan_model_call():
    query_id = request.form.get('query_id')
    if not query_id:
        return "Missing query_id", 400

    from datetime import datetime
    today_date = datetime.today().date()

    conn = get_db_connection()
    cur = conn.cursor()

    # Delete previous scan results for this visit
    #cur.execute("DELETE FROM scanresult WHERE visitid = %s", (int(query_id),))
    #conn.commit()

    results = []

    # Handle both eyes
    for eye, field_name in [('Left', 'images_left'), ('Right', 'images_right')]:
        files = request.files.getlist(field_name)
        if not files:
            continue

        for file in files:
            if not file or file.filename == "":
                continue

            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            resize_image(filepath, size=(256, 256))

            # Preprocess image
            img = Image.open(filepath).convert('RGB').resize(IMG_SIZE)
            img_array = image.img_to_array(img) / 255.0
            img_array = np.expand_dims(img_array, axis=0)

            # Main classification
            result = model.predict(img_array)[0]
            top_index = np.argmax(result)
            label = class_names[top_index]
            labelresult = round(float(result[top_index]) * 100, 2)
            predictions = [(class_names[top_index], labelresult)]

            # Lesion presence prediction
            #dummy_features = np.zeros((1, NUM_CLASSES))
            #lesion_probs = lesion_model.predict([img_array, dummy_features])[0]
            #predicted_lesions = sorted(
             #   [(lesion_class_names[i], round(lesion_probs[i] * 100, 2)) for i in range(NUM_CLASSES)],
              #  key=lambda x: x[1], reverse=True
            #)

            # Lesion segmentation
            img_v1 = Image.open(filepath).convert('RGB').resize(IMG_SIZE_v1)
            img_array_v1 = image.img_to_array(img_v1) / 255.0
            img_array_v1 = np.expand_dims(img_array_v1, axis=0)

            lesion_segmentation = lesion_model_count.predict(img_array_v1)[0]
            quadrant_raw, dr_stage = count_quadrant_lesions_adaptive(lesion_segmentation)
            quadrant_counts = list(zip(lesion_class_names, zip(
                quadrant_raw['top_left'],
                quadrant_raw['top_right'],
                quadrant_raw['bottom_left'],
                quadrant_raw['bottom_right']
            )))
            annotated_filename = draw_bounding_boxes_on_image(filepath, lesion_segmentation)

            # Store result
            results.append({
                "eye": eye,
                "image": url_for('uploaded_file', filename=filename),
                "annotated_image": url_for('annotated_file', filename=annotated_filename),
                "predictions": predictions

            
              
            })

            # Save result to DB
            cur.execute(
                "INSERT INTO scanresult (visitid, image, result, annotated_img, scandate, resultlabel, resultpercent, eye) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (int(query_id), filename, str(predictions), annotated_filename, today_date, label, labelresult, eye)
            )
            conn.commit()

    # Update visit status
    cur.execute("UPDATE patient_visit SET status='complete' WHERE visitid=%s", (int(query_id),))
    conn.commit()

    cur.close()
    conn.close()

    return redirect(url_for('scan', query_id=int(query_id)))
    #return render_template('scan.html', query_id=int(query_id), results=results, active_page='opdall')
if __name__ == '__main__':
    app.run(host="0.0.0.0", port=80)


from flask import Flask, render_template_string, request, Response
import qrcode
import io
import base64
import sqlite3
from PIL import Image

app = Flask(__name__)

# --- 1. إعداد قاعدة البيانات ---
def init_db():
    conn = sqlite3.connect('contacts.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            title TEXT,
            phone TEXT,
            email TEXT,
            photo_b64 TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- 2. التصميمات (HTML + Custom CSS) ---

ADMIN_TEMPLATE = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>إنشاء كارت تفاعلي - Nile Wood</title>
    <style>
        body { 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
            max-width: 500px; 
            margin: 30px auto; 
            padding: 20px; 
            background-color: #FFF7E1; 
            color: #333;
        }
        .card { 
            background: #ffffff; 
            padding: 25px; 
            border-radius: 12px; 
            box-shadow: 0 4px 15px rgba(0,0,0,0.05); 
        }
        h2 { margin-top: 0; color: #22372B; font-size: 22px; text-align: center; }
        label { font-size: 14px; font-weight: 600; color: #444; }
        input { 
            width: 100%; 
            padding: 10px; 
            margin: 6px 0 16px 0; 
            box-sizing: border-box; 
            border: 1px solid #ccc; 
            border-radius: 6px; 
            font-size: 14px;
        }
        input[type="file"] { border: none; padding: 5px 0; }
        .btn { 
            display: inline-block;
            width: 100%; 
            padding: 12px 0; 
            background-color: #669060; 
            color: #FFF7E1; 
            border: none; 
            border-radius: 6px; 
            font-size: 16px; 
            font-weight: bold; 
            cursor: pointer; 
            text-align: center;
            text-decoration: none;
            box-sizing: border-box;
        }
        .btn:hover { background-color: #557850; }
        .qr-result { text-align: center; margin-top: 25px; padding-top: 20px; border-top: 1px solid #eee; }
        img.qr-img { max-width: 200px; border-radius: 8px; border: 1px solid #ddd; padding: 5px; }
        .btn-download {
            margin-top: 12px;
            background-color: #4a6b45;
            font-size: 14px;
        }
        .preview-link {
            display: inline-block;
            margin-top: 15px;
            color: #669060;
            font-weight: bold;
            text-decoration: underline;
        }
        footer {
            margin-top: 30px;
            text-align: center;
            font-size: 11px;
            color: #777;
            letter-spacing: 0.5px;
            direction: ltr;
        }
    </style>
</head>
<body>
    <div class="card">
        <h2>إنشاء كارت اتصال جديد</h2>
        <form method="POST" enctype="multipart/form-data">
            <label>الاسم بالكامل:</label>
            <input type="text" name="full_name" required placeholder="مثال: محمود شمس">
            
            <label>المسمى الوظيفي:</label>
            <input type="text" name="title" placeholder="مثال: IT Supervisor">
            
            <label>رقم الموبايل:</label>
            <input type="tel" name="phone" required placeholder="مثال: +201000000000">
            
            <label>البريد الإلكتروني:</label>
            <input type="email" name="email" placeholder="example@domain.com">

            <label>الصورة الشخصية (اختياري):</label>
            <input type="file" name="photo" accept="image/*">
            
            <button type="submit" class="btn">إنشاء الـ QR Code</button>
        </form>

        {% if qr_code %}
        <div class="qr-result">
            <h3 style="color: #22372B;">الـ QR Code الخاص بالكارت:</h3>
            <img class="qr-img" src="data:image/png;base64,{{ qr_code }}" alt="QR Code"><br>
            
            <!-- زرار حفظ صورة الـ QR -->
            <a href="data:image/png;base64,{{ qr_code }}" download="vcard_qr_{{ contact_id }}.png" class="btn btn-download">
                💾 Save QR as Image
            </a><br>

            <a href="{{ profile_url }}" target="_blank" class="preview-link">معاينة صفحة الكارت ↗</a>
        </div>
        {% endif %}
    </div>

    <footer>
        Designed & Developed by the IT Department - Nile Wood
    </footer>
</body>
</html>
"""

PROFILE_TEMPLATE = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ contact.name }} - Nile Wood</title>
    <style>
        body { 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
            background-color: #FFF7E1; 
            margin: 0; 
            padding: 20px; 
            display: flex; 
            flex-direction: column;
            align-items: center; 
            min-height: 90vh;
        }
        .profile-card { 
            background: white; 
            width: 100%; 
            max-width: 380px; 
            border-radius: 20px; 
            padding: 30px 20px; 
            box-shadow: 0 10px 25px rgba(0,0,0,0.06); 
            text-align: center; 
            box-sizing: border-box;
        }
        .avatar-img { width: 110px; height: 110px; border-radius: 50%; object-fit: cover; margin-bottom: 15px; border: 3px solid #669060; }
        .avatar-placeholder { width: 90px; height: 90px; background: #669060; color: #FFF7E1; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 36px; font-weight: bold; margin: 0 auto 15px auto; }
        h2 { margin: 5px 0; color: #22372B; font-size: 22px; }
        p.title { color: #666; font-size: 14px; margin-top: 0; margin-bottom: 20px; }
        .info-group { text-align: right; margin-bottom: 25px; }
        .info-item { padding: 12px 0; border-bottom: 1px solid #f0f0f0; color: #444; font-size: 15px; }
        .btn-add { 
            display: block; 
            width: 100%; 
            padding: 14px 0; 
            background-color: #669060; 
            color: #FFF7E1; 
            text-decoration: none; 
            font-weight: bold; 
            border-radius: 10px; 
            box-shadow: 0 4px 12px rgba(102,144,96,0.3); 
            text-align: center;
            border: none;
            cursor: pointer;
            font-size: 15px;
        }
        .btn-add:hover { background-color: #557850; }
        footer {
            margin-top: auto;
            padding-top: 25px;
            text-align: center;
            font-size: 11px;
            color: #777;
            letter-spacing: 0.5px;
            direction: ltr;
        }
    </style>
</head>
<body>
    <div class="profile-card">
        {% if contact.photo_b64 %}
            <img class="avatar-img" src="data:image/jpeg;base64,{{ contact.photo_b64 }}" alt="{{ contact.name }}">
        {% else %}
            <div class="avatar-placeholder">{{ contact.name[0] }}</div>
        {% endif %}
        
        <h2>{{ contact.name }}</h2>
        <p class="title">{{ contact.title }}</p>

        <div class="info-group">
            <div class="info-item">📱 <strong>الموبايل:</strong> {{ contact.phone }}</div>
            {% if contact.email %}<div class="info-item">✉️ <strong>الإيميل:</strong> {{ contact.email }}</div>{% endif %}
        </div>

        <a href="/download_vcf/{{ contact.id }}" class="btn-add">
            ➕ إضافة لجهات الاتصال (Add to Contacts)
        </a>
    </div>

    <footer>
        Designed & Developed by the IT Department - Nile Wood
    </footer>
</body>
</html>
"""

def process_uploaded_photo(file_storage):
    """تصغير الصورة لتقليل المساحة في قاعدة البيانات"""
    try:
        img = Image.open(file_storage)
        img = img.convert('RGB')
        img.thumbnail((300, 300))
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=75)
        return base64.b64encode(output.getvalue()).decode('utf-8')
    except Exception:
        return ""

# --- 3. المسارات (Routes) ---

@app.route('/', methods=['GET', 'POST'])
def home():
    qr_code_base64 = None
    profile_url = None
    contact_id = None
    if request.method == 'POST':
        name = request.form.get('full_name', '').strip()
        title = request.form.get('title', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        photo_file = request.files.get('photo')

        photo_b64 = ""
        if photo_file and photo_file.filename != '':
            photo_b64 = process_uploaded_photo(photo_file)

        # حفظ البيانات في قاعدة البيانات
        conn = sqlite3.connect('contacts.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO contacts (name, title, phone, email, photo_b64)
            VALUES (?, ?, ?, ?, ?)
        ''', (name, title, phone, email, photo_b64))
        contact_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # إنشاء الرابط الفريد لهذا الكارت
        host_url = request.host_url.rstrip('/')
        profile_url = f"{host_url}/card/{contact_id}"

        # تحويل الرابط إلى QR Code
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(profile_url)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        qr_code_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')

    return render_template_string(
        ADMIN_TEMPLATE, 
        qr_code=qr_code_base64, 
        profile_url=profile_url, 
        contact_id=contact_id
    )


@app.route('/card/<int:contact_id>')
def profile_card(contact_id):
    conn = sqlite3.connect('contacts.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, title, phone, email, photo_b64 FROM contacts WHERE id = ?', (contact_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return "الكارت غير موجود!", 404

    contact = {
        'id': row[0],
        'name': row[1],
        'title': row[2],
        'phone': row[3],
        'email': row[4],
        'photo_b64': row[5]
    }

    return render_template_string(PROFILE_TEMPLATE, contact=contact)


@app.route('/download_vcf/<int:contact_id>')
def download_vcf(contact_id):
    conn = sqlite3.connect('contacts.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name, title, phone, email, photo_b64 FROM contacts WHERE id = ?', (contact_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return "الكارت غير موجود!", 404

    name, title, phone, email, photo_b64 = row

    name_parts = name.split(' ', 1)
    first_name = name_parts[0] if name_parts else ''
    last_name = name_parts[1] if len(name_parts) > 1 else ''

    photo_line = f"PHOTO;ENCODING=b;TYPE=JPEG:{photo_b64}\n" if photo_b64 else ""

    vcard_content = (
        "BEGIN:VCARD\n"
        "VERSION:3.0\n"
        "KIND:individual\n"
        f"N:{last_name};{first_name};;;\n"
        f"FN:{name}\n"
        f"TITLE:{title}\n"
        f"TEL;TYPE=CELL,VOICE:{phone}\n"
        f"EMAIL;TYPE=INTERNET:{email}\n"
        f"{photo_line}"
        "END:VCARD"
    )

    return Response(
        vcard_content,
        mimetype="text/vcard",
        headers={"Content-disposition": f"attachment; filename={name}.vcf"}
    )

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
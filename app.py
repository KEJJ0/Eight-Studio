import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()


from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, FileField, SelectField
from wtforms.validators import DataRequired, Email
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
from datetime import datetime
import json

app = Flask(__name__)

# Secret key for sessions & CSRF (from .env or fallback)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a_very_secret_key')

# Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///eight_studio.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File uploads
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
upload_folder = app.config.get('UPLOAD_FOLDER', 'static/uploads')
os.makedirs(upload_folder, exist_ok=True)

# Mail settings (values pulled from your .env)
app.config.update(
    MAIL_SERVER='smtp.gmail.com',
    MAIL_PORT=587,
    MAIL_USE_TLS=True,
    MAIL_USERNAME=os.environ.get('MAIL_USERNAME'),
    MAIL_PASSWORD=os.environ.get('MAIL_PASSWORD'),
    MAIL_DEFAULT_SENDER=("Eight Studio", os.environ.get('MAIL_USERNAME'))

)

# Initialize extensions
mail = Mail(app)
db = SQLAlchemy(app)

# Models
class Contact(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    message = db.Column(db.Text, nullable=False)
    service_type = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'message': self.message,
            'service_type': self.service_type,
            'created_at': self.created_at.isoformat()
        }

class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50), nullable=False)
    image_path = db.Column(db.String(200))
    video_url = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_featured = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'image_path': self.image_path,
            'video_url': self.video_url,
            'created_at': self.created_at.isoformat(),
            'is_featured': self.is_featured
        }

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    icon = db.Column(db.String(50))
    price_range = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'icon': self.icon,
            'price_range': self.price_range,
            'is_active': self.is_active
        }

# Forms
class ContactForm(FlaskForm):
    name = StringField('الاسم', validators=[DataRequired()])
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])
    phone = StringField('رقم الهاتف')
    service_type = SelectField('نوع الخدمة', choices=[
        ('photography', 'التصوير الفوتوغرافي'),
        ('videography', 'التصوير السينمائي'),
        ('graphic_design', 'التصميم الجرافيكي'),
        ('web_development', 'تطوير المواقع'),
        ('ui_ux', 'تصميم UI/UX'),
        ('commercial', 'التصوير التجاري')
    ])
    message = TextAreaField('الرسالة', validators=[DataRequired()])

class PortfolioForm(FlaskForm):
    title = StringField('العنوان', validators=[DataRequired()])
    description = TextAreaField('الوصف')
    category = SelectField('الفئة', choices=[
        ('photography', 'التصوير الفوتوغرافي'),
        ('videography', 'التصوير السينمائي'),
        ('graphic_design', 'التصميم الجرافيكي'),
        ('web_development', 'تطوير المواقع')
    ], validators=[DataRequired()])
    image = FileField('الصورة')
    video_url = StringField('رابط الفيديو (YouTube)')

# Home & Contact (merged)
@app.route('/', methods=['GET', 'POST'])
def index():
    form = ContactForm()
    if form.validate_on_submit():
        # حفظ الرسالة
        contact = Contact(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            message=form.message.data,
            service_type=form.service_type.data
        )
        db.session.add(contact)
        db.session.commit()

        # إرسال إشعار بالإيميل
        msg = Message(
            subject=f"رسالة جديدة من {form.name.data}",
            sender=app.config['MAIL_USERNAME'],
            recipients=['qrand4081@gmail.com']
        )
        msg.body = f"""
لديك رسالة جديدة عبر نموذج التواصل:
الاسم: {form.name.data}
البريد: {form.email.data}
الجوال: {form.phone.data}
نوع الخدمة: {form.service_type.data}
الرسالة:
{form.message.data}
"""
        mail.send(msg)

        flash('تم إرسال رسالتك بنجاح! سنتواصل معك قريباً.', 'success')
        return redirect(url_for('index'))

    # عند GET أو فشل التحقق
    featured_portfolio = Portfolio.query.filter_by(is_featured=True).limit(6).all()
    services = Service.query.filter_by(is_active=True).all()
    return render_template('index.html',
                           form=form,
                           portfolio_items=featured_portfolio,
                           services=services)

# API للأقسام
@app.route('/api/contact', methods=['POST'])
def api_contact():
    try:
        data = request.get_json()
        contact = Contact(
            name=data.get('name'),
            email=data.get('email'),
            phone=data.get('phone'),
            message=data.get('message'),
            service_type=data.get('service_type')
        )
        db.session.add(contact)
        db.session.commit()
        return jsonify({'success': True, 'message': 'تم إرسال رسالتك بنجاح!'}), 201
    except:
        return jsonify({'success': False, 'message': 'حدث خطأ'}), 500

@app.route('/api/portfolio')
def api_portfolio():
    category = request.args.get('category')
    query = Portfolio.query
    if category:
        query = query.filter_by(category=category)
    items = query.order_by(Portfolio.created_at.desc()).all()
    return jsonify([i.to_dict() for i in items])

@app.route('/api/services')
def api_services():
    services = Service.query.filter_by(is_active=True).all()
    return jsonify([s.to_dict() for s in services])

@app.route('/portfolio')
def portfolio():
    category = request.args.get('category')
    query = Portfolio.query
    if category:
        query = query.filter_by(category=category)
    items = query.order_by(Portfolio.created_at.desc()).all()
    categories = [c[0] for c in db.session.query(Portfolio.category).distinct().all()]
    return render_template('portfolio.html',
                           portfolio_items=items,
                           categories=categories,
                           selected_category=category)

@app.route('/services')
def services():
    services = Service.query.filter_by(is_active=True).all()
    return render_template('services.html', services=services)

# Admin
@app.route('/admin')
def admin_dashboard():
    contacts_count = Contact.query.count()
    portfolio_count = Portfolio.query.count()
    services_count = Service.query.count()
    recent_contacts = Contact.query.order_by(Contact.created_at.desc()).limit(5).all()
    return render_template('admin/dashboard.html',
                           contacts_count=contacts_count,
                           portfolio_count=portfolio_count,
                           services_count=services_count,
                           recent_contacts=recent_contacts)

@app.route('/admin/contacts')
def admin_contacts():
    page = request.args.get('page', 1, type=int)
    contacts = Contact.query.order_by(Contact.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template('admin/contacts.html', contacts=contacts)

@app.route('/admin/portfolio')
def admin_portfolio():
    page = request.args.get('page', 1, type=int)
    items = Portfolio.query.order_by(Portfolio.created_at.desc()).paginate(page=page, per_page=12, error_out=False)
    return render_template('admin/portfolio.html', portfolio_items=items)

@app.route('/admin/portfolio/add', methods=['GET', 'POST'])
def admin_add_portfolio():
    form = PortfolioForm()
    if form.validate_on_submit():
        filename = None
        if form.image.data and allowed_file(form.image.data.filename):
            filename = secure_filename(form.image.data.filename)
            form.image.data.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        p = Portfolio(
            title=form.title.data,
            description=form.description.data,
            category=form.category.data,
            image_path=filename,
            video_url=form.video_url.data
        )
        db.session.add(p)
        db.session.commit()
        flash('تم إضافة العمل بنجاح!', 'success')
        return redirect(url_for('admin_portfolio'))
    return render_template('admin/add_portfolio.html', form=form)

@app.route('/admin/services')
def admin_services():
    services = Service.query.all()
    return render_template('admin/services.html', services=services)

# Utility
def allowed_file(filename):
    allowed = {'png','jpg','jpeg','gif','mp4','mov','avi'}
    return '.' in filename and filename.rsplit('.',1)[1].lower() in allowed

def extract_youtube_id(url):
    if 'youtube.com/watch?v=' in url:
        return url.split('watch?v=')[1].split('&')[0]
    if 'youtu.be/' in url:
        return url.split('youtu.be/')[1].split('?')[0]
    return None

def init_db():
    with app.app_context():
        db.create_all()
        print("✅ Tables created")

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)

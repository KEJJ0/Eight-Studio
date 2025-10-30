import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SelectField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, EqualTo
import bcrypt

app = Flask(__name__)

# Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'eight-agency-super-secret-key-2025')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///eight_agency.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['WTF_CSRF_ENABLED'] = True
app.config['WTF_CSRF_TIME_LIMIT'] = None

# Initialize extensions
db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# Models
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    department = db.Column(db.String(50))
    role = db.Column(db.String(20), nullable=False, default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    def check_password(self, password):
        return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))
    
    def is_admin(self):
        return self.role == 'admin'
    
    def __repr__(self):
        return f'<User {self.username}>'

# Forms
class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    password = PasswordField('Password', validators=[DataRequired()])

class AddEmployeeForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Phone', validators=[Length(max=20)])
    department = SelectField('Department', choices=[
        ('photographer', 'Photographer'),
        ('designer', 'Designer'),
        ('content_manager', 'Content Manager')
    ], validators=[DataRequired()])

class ContactForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Phone', validators=[Length(max=20)])
    message = TextAreaField('Message', validators=[DataRequired(), Length(min=10)])

# Flask-Login user loader
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Role-based access decorators
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('You do not have permission to access this page.', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

def department_required(dept):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if not current_user.is_admin() and current_user.department != dept:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('user_dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Security headers
@app.after_request
def set_security_headers(response):
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: https:; "
    )
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    return response

# Public Routes
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/photography')
def photography():
    return render_template('photography.html')

@app.route('/design')
def design():
    return render_template('design.html')

@app.route('/content-management')
def content_management():
    return render_template('content_management.html')

@app.route('/websites')
def websites():
    return render_template('websites.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        flash('Thank you for your message! We will get back to you soon.', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html', form=form)

# Authentication Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin():
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            
            # Role-based redirect
            if user.is_admin():
                return redirect(url_for('admin_dashboard'))
            elif user.department == 'photographer':
                return redirect(url_for('photographer_dashboard'))
            elif user.department == 'designer':
                return redirect(url_for('designer_dashboard'))
            elif user.department == 'content_manager':
                return redirect(url_for('content_manager_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'success')
    return redirect(url_for('home'))

# Admin Routes
@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    users = User.query.all()
    return render_template('admin/dashboard.html', users=users)

@app.route('/admin/add-employee', methods=['POST'])
@login_required
@admin_required
def add_employee():
    try:
        data = request.get_json()
        
        # Check if username or email already exists
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'success': False, 'message': 'Username already exists'}), 400
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'success': False, 'message': 'Email already exists'}), 400
        
        # Create new employee
        new_user = User(
            full_name=data['full_name'],
            username=data['username'],
            email=data['email'],
            phone=data.get('phone', ''),
            department=data['department'],
            role='user'
        )
        new_user.set_password(data['password'])
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Employee added successfully',
            'user': {
                'id': new_user.id,
                'full_name': new_user.full_name,
                'username': new_user.username,
                'email': new_user.email,
                'department': new_user.department
            }
        }), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# User Dashboard Routes
@app.route('/user/dashboard')
@login_required
def user_dashboard():
    return render_template('user/dashboard.html')

@app.route('/photographer/dashboard')
@login_required
@department_required('photographer')
def photographer_dashboard():
    return render_template('photographer/dashboard.html')

@app.route('/designer/dashboard')
@login_required
@department_required('designer')
def designer_dashboard():
    return render_template('designer/dashboard.html')

@app.route('/content-manager/dashboard')
@login_required
@department_required('content_manager')
def content_manager_dashboard():
    return render_template('content_manager/dashboard.html')

# Database initialization
def init_db():
    with app.app_context():
        db.create_all()
        
        # Check if admins already exist
        if not User.query.filter_by(username='morad').first():
            admin1 = User(
                full_name='Morad Admin',
                username='morad',
                email='morad@eight.com',
                phone='+966501234567',
                department='admin',
                role='admin'
            )
            admin1.set_password('morad123')
            db.session.add(admin1)
        
        if not User.query.filter_by(username='omar').first():
            admin2 = User(
                full_name='Omar Admin',
                username='omar',
                email='omar@eight.com',
                phone='+966507654321',
                department='admin',
                role='admin'
            )
            admin2.set_password('omar123')
            db.session.add(admin2)
        
        # Add sample employees
        if not User.query.filter_by(username='photographer1').first():
            photographer = User(
                full_name='Ahmed Al-Photographer',
                username='photographer1',
                email='photographer@eight.com',
                phone='+966501111111',
                department='photographer',
                role='user'
            )
            photographer.set_password('photo123')
            db.session.add(photographer)
        
        if not User.query.filter_by(username='designer1').first():
            designer = User(
                full_name='Sara Al-Designer',
                username='designer1',
                email='designer@eight.com',
                phone='+966502222222',
                department='designer',
                role='user'
            )
            designer.set_password('design123')
            db.session.add(designer)
        
        if not User.query.filter_by(username='content1').first():
            content_manager = User(
                full_name='Khalid Al-Content',
                username='content1',
                email='content@eight.com',
                phone='+966503333333',
                department='content_manager',
                role='user'
            )
            content_manager.set_password('content123')
            db.session.add(content_manager)
        
        db.session.commit()
        print("✅ Database initialized with seed data")
        print("👤 Admin users: morad/morad123, omar/omar123")
        print("👤 Employees: photographer1/photo123, designer1/design123, content1/content123")

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import os, jwt, datetime, logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

DB_HOST = os.getenv('DB_HOST', 'db')
DB_PORT = os.getenv('DB_PORT', '3306')
DB_NAME = os.getenv('DB_NAME', 'bookstore')
DB_USER = os.getenv('DB_USER', 'bookstore_user')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'bookstore_pass')

app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'secretkey')

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='buyer', nullable=False)  # 'buyer' or 'seller'
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json() or {}
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        role = data.get('role', 'buyer')  # buyer or seller
        
        if not username or not password:
            logger.warning(f'Register attempt with missing fields: username={username}')
            return jsonify({'error': 'username and password required'}), 400
        
        if len(username) < 3 or len(password) < 6:
            return jsonify({'error': 'username min 3 chars, password min 6 chars'}), 400
        
        if User.query.filter_by(username=username).first():
            logger.warning(f'Register attempt with existing user: {username}')
            return jsonify({'error': 'user already exists'}), 400
        
        user = User(username=username, password_hash=generate_password_hash(password), role=role)
        db.session.add(user)
        db.session.commit()
        logger.info(f'User registered: {username} with role {role}')
        return jsonify({'message': 'user created', 'user_id': user.id}), 201
    except Exception as e:
        logger.error(f'Register error: {str(e)}')
        return jsonify({'error': 'registration failed'}), 500

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json() or {}
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            return jsonify({'error': 'username and password required'}), 400
        
        user = User.query.filter_by(username=username).first()
        if not user or not check_password_hash(user.password_hash, password):
            logger.warning(f'Failed login attempt for: {username}')
            return jsonify({'error': 'invalid credentials'}), 401
        
        payload = {
            'user_id': user.id,
            'username': user.username,
            'role': user.role,
            'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=6)
        }
        token = jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')
        if isinstance(token, bytes):
            token = token.decode('utf-8')
        
        logger.info(f'User logged in: {username}')
        return jsonify({'token': token, 'user_id': user.id, 'role': user.role})
    except Exception as e:
        logger.error(f'Login error: {str(e)}')
        return jsonify({'error': 'login failed'}), 500

@app.route('/health', methods=['GET'])
def health():
    try:
        db.session.execute('SELECT 1')
        return jsonify({'status': 'ok', 'service': 'auth'})
    except Exception as e:
        logger.error(f'Health check failed: {str(e)}')
        return jsonify({'status': 'unhealthy', 'error': str(e)}), 503

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        logger.info('Database initialized for Auth Service')
    app.run(host='0.0.0.0', port=5001, debug=False)

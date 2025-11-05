from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import os, logging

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

db = SQLAlchemy(app)

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(200))
    price = db.Column(db.Float, default=0.0)
    quantity = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)

@app.route('/books', methods=['GET'])
def list_books():
    try:
        # Query with pagination
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        
        query = Book.query
        total = query.count()
        books = query.limit(per_page).offset((page - 1) * per_page).all()
        
        result = []
        for b in books:
            result.append({
                'id': b.id,
                'title': b.title,
                'author': b.author,
                'price': b.price,
                'quantity': b.quantity,
                'description': b.description
            })
        
        logger.info(f'Listed {len(books)} books (page {page})')
        return jsonify({'books': result, 'total': total, 'page': page, 'per_page': per_page})
    except Exception as e:
        logger.error(f'List books error: {str(e)}')
        return jsonify({'error': 'failed to list books'}), 500

@app.route('/books/<int:book_id>', methods=['GET'])
def get_book(book_id):
    try:
        b = Book.query.get_or_404(book_id)
        logger.info(f'Retrieved book: {book_id}')
        return jsonify({
            'id': b.id,
            'title': b.title,
            'author': b.author,
            'price': b.price,
            'quantity': b.quantity,
            'description': b.description
        })
    except Exception as e:
        logger.error(f'Get book error: {str(e)}')
        return jsonify({'error': 'book not found'}), 404

@app.route('/health', methods=['GET'])
def health():
    try:
        db.session.execute('SELECT 1')
        return jsonify({'status': 'ok', 'service': 'catalog'})
    except Exception as e:
        logger.error(f'Health check failed: {str(e)}')
        return jsonify({'status': 'unhealthy', 'error': str(e)}), 503

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        logger.info('Database initialized for Catalog Service')
    app.run(host='0.0.0.0', port=5002, debug=False)

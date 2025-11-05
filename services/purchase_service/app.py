from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import os, jwt, datetime, logging
from werkzeug.security import generate_password_hash, check_password_hash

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

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(200))
    price = db.Column(db.Float, default=0.0)
    quantity = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    seller_id = db.Column(db.Integer, nullable=False)  # User who is selling
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Purchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    buyer_id = db.Column(db.Integer, nullable=False)
    seller_id = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price_paid = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='completed')  # pending, completed, cancelled
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey('purchase.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='completed')  # pending, completed, failed
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Delivery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey('purchase.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, in_transit, delivered
    provider = db.Column(db.String(100))
    tracking_number = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# helper to require JWT token
from functools import wraps

def require_token(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get('Authorization', '')
        if not auth.startswith('Bearer '):
            return jsonify({'error': 'Authorization required'}), 401
        token = auth.split(' ', 1)[1]
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            request.user_id = data.get('user_id')
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'token expired'}), 401
        except Exception:
            return jsonify({'error': 'invalid token'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/books', methods=['GET'])
def list_books():
    try:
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
                'seller_id': b.seller_id
            })
        
        logger.info(f'Purchase service listed {len(books)} books')
        return jsonify({'books': result, 'total': total, 'page': page})
    except Exception as e:
        logger.error(f'List books error: {str(e)}')
        return jsonify({'error': 'failed to list books'}), 500

@app.route('/books', methods=['POST'])
@require_token
def create_book():
    try:
        data = request.get_json() or {}
        title = data.get('title', '').strip()
        author = data.get('author', '').strip()
        price = float(data.get('price', 0.0))
        quantity = int(data.get('quantity', 1))
        description = data.get('description', '')
        
        if not title:
            return jsonify({'error': 'title required'}), 400
        if price < 0 or quantity < 0:
            return jsonify({'error': 'price and quantity must be positive'}), 400
        
        b = Book(
            title=title,
            author=author,
            price=price,
            quantity=quantity,
            description=description,
            seller_id=request.user_id
        )
        db.session.add(b)
        db.session.commit()
        logger.info(f'Book created by user {request.user_id}: {title}')
        return jsonify({'id': b.id, 'message': 'book created'}), 201
    except ValueError:
        return jsonify({'error': 'invalid price or quantity format'}), 400
    except Exception as e:
        logger.error(f'Create book error: {str(e)}')
        return jsonify({'error': 'failed to create book'}), 500

@app.route('/books/<int:book_id>', methods=['PUT'])
@require_token
def update_book(book_id):
    try:
        b = Book.query.get_or_404(book_id)
        
        # Only seller can update their books
        if b.seller_id != request.user_id:
            logger.warning(f'Unauthorized update attempt by user {request.user_id} on book {book_id}')
            return jsonify({'error': 'unauthorized'}), 403
        
        data = request.get_json() or {}
        b.title = data.get('title', b.title)
        b.author = data.get('author', b.author)
        b.price = float(data.get('price', b.price))
        b.quantity = int(data.get('quantity', b.quantity))
        b.description = data.get('description', b.description)
        db.session.commit()
        logger.info(f'Book {book_id} updated by seller {request.user_id}')
        return jsonify({'message': 'updated'})
    except ValueError:
        return jsonify({'error': 'invalid format'}), 400
    except Exception as e:
        logger.error(f'Update book error: {str(e)}')
        return jsonify({'error': 'failed to update book'}), 500

@app.route('/books/<int:book_id>', methods=['DELETE'])
@require_token
def delete_book(book_id):
    try:
        b = Book.query.get_or_404(book_id)
        
        # Only seller can delete their books
        if b.seller_id != request.user_id:
            return jsonify({'error': 'unauthorized'}), 403
        
        db.session.delete(b)
        db.session.commit()
        logger.info(f'Book {book_id} deleted by seller {request.user_id}')
        return jsonify({'message': 'deleted'})
    except Exception as e:
        logger.error(f'Delete book error: {str(e)}')
        return jsonify({'error': 'failed to delete book'}), 500

@app.route('/purchase', methods=['POST'])
@require_token
def purchase_book():
    try:
        data = request.get_json() or {}
        book_id = data.get('book_id')
        quantity = int(data.get('quantity', 1))
        
        if not book_id:
            return jsonify({'error': 'book_id required'}), 400
        if quantity <= 0:
            return jsonify({'error': 'quantity must be positive'}), 400
        
        b = Book.query.get_or_404(book_id)
        
        if b.seller_id == request.user_id:
            return jsonify({'error': 'cannot purchase your own books'}), 400
        
        if b.quantity < quantity:
            return jsonify({'error': f'insufficient stock, available: {b.quantity}'}), 400
        
        total_price = b.price * quantity
        
        # Create purchase record
        p = Purchase(
            book_id=book_id,
            buyer_id=request.user_id,
            seller_id=b.seller_id,
            quantity=quantity,
            price_paid=total_price
        )
        
        # Create payment record
        payment = Payment(purchase_id=None, amount=total_price)  # Will link after purchase created
        
        # Create delivery record
        delivery = Delivery(purchase_id=None)  # Will link after purchase created
        
        # Update stock
        b.quantity -= quantity
        
        db.session.add(p)
        db.session.flush()  # Get the purchase ID
        
        payment.purchase_id = p.id
        delivery.purchase_id = p.id
        
        db.session.add(payment)
        db.session.add(delivery)
        db.session.commit()
        
        logger.info(f'Purchase {p.id} created: buyer {request.user_id}, book {book_id}, qty {quantity}')
        return jsonify({
            'message': 'purchase successful',
            'purchase_id': p.id,
            'total_amount': total_price
        })
    except ValueError:
        return jsonify({'error': 'invalid quantity format'}), 400
    except Exception as e:
        db.session.rollback()
        logger.error(f'Purchase error: {str(e)}')
        return jsonify({'error': 'purchase failed'}), 500

@app.route('/health')
def health():
    try:
        db.session.execute('SELECT 1')
        return jsonify({'status': 'ok', 'service': 'purchase'})
    except Exception as e:
        logger.error(f'Health check failed: {str(e)}')
        return jsonify({'status': 'unhealthy', 'error': str(e)}), 503

@app.route('/purchases/<int:purchase_id>', methods=['GET'])
@require_token
def get_purchase(purchase_id):
    try:
        p = Purchase.query.get_or_404(purchase_id)
        
        # Only buyer or seller can view
        if p.buyer_id != request.user_id and p.seller_id != request.user_id:
            return jsonify({'error': 'unauthorized'}), 403
        
        payment = Payment.query.filter_by(purchase_id=purchase_id).first()
        delivery = Delivery.query.filter_by(purchase_id=purchase_id).first()
        
        return jsonify({
            'id': p.id,
            'book_id': p.book_id,
            'buyer_id': p.buyer_id,
            'seller_id': p.seller_id,
            'quantity': p.quantity,
            'price_paid': p.price_paid,
            'status': p.status,
            'payment_status': payment.status if payment else None,
            'delivery_status': delivery.status if delivery else None,
            'created_at': str(p.created_at)
        })
    except Exception as e:
        logger.error(f'Get purchase error: {str(e)}')
        return jsonify({'error': 'purchase not found'}), 404

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        logger.info('Database initialized for Purchase Service')
    app.run(host='0.0.0.0', port=5003, debug=False)

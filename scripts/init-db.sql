-- Inicialización de base de datos BookStore
-- Este script crea la estructura inicial y datos de prueba

-- Crear base de datos (si no existe, se crea en el container MySQL)
-- Se asume que MySQL_DATABASE=bookstore, MYSQL_USER=bookstore_user en docker-compose

-- Crear tablas para usuario
CREATE TABLE IF NOT EXISTS user (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(200) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'buyer',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Crear tabla para libros (en servicio de compra/catálogo)
CREATE TABLE IF NOT EXISTS book (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    author VARCHAR(200),
    price FLOAT DEFAULT 0.0,
    quantity INT DEFAULT 0,
    description LONGTEXT,
    seller_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (seller_id) REFERENCES user(id) ON DELETE CASCADE,
    INDEX idx_seller (seller_id),
    INDEX idx_title (title)
);

-- Crear tabla para compras
CREATE TABLE IF NOT EXISTS purchase (
    id INT AUTO_INCREMENT PRIMARY KEY,
    book_id INT NOT NULL,
    buyer_id INT NOT NULL,
    seller_id INT NOT NULL,
    quantity INT NOT NULL,
    price_paid FLOAT NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (book_id) REFERENCES book(id) ON DELETE CASCADE,
    FOREIGN KEY (buyer_id) REFERENCES user(id) ON DELETE CASCADE,
    FOREIGN KEY (seller_id) REFERENCES user(id) ON DELETE CASCADE,
    INDEX idx_buyer (buyer_id),
    INDEX idx_seller (seller_id),
    INDEX idx_book (book_id)
);

-- Crear tabla para pagos
CREATE TABLE IF NOT EXISTS payment (
    id INT AUTO_INCREMENT PRIMARY KEY,
    purchase_id INT NOT NULL,
    amount FLOAT NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (purchase_id) REFERENCES purchase(id) ON DELETE CASCADE,
    INDEX idx_purchase (purchase_id)
);

-- Crear tabla para entregas
CREATE TABLE IF NOT EXISTS delivery (
    id INT AUTO_INCREMENT PRIMARY KEY,
    purchase_id INT NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    provider VARCHAR(100),
    tracking_number VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (purchase_id) REFERENCES purchase(id) ON DELETE CASCADE,
    INDEX idx_purchase (purchase_id)
);

-- Insertar usuarios de prueba
INSERT INTO user (username, password_hash, role) VALUES
('juan', '$2b$12$KIXvxOjuMAHpvF5F2bCc0e8UZz2Kd7qOQxJRj4H7Ky8vKjL5mJdAi', 'seller'),
('maria', '$2b$12$KIXvxOjuMAHpvF5F2bCc0e8UZz2Kd7qOQxJRj4H7Ky8vKjL5mJdAi', 'buyer'),
('pedro', '$2b$12$KIXvxOjuMAHpvF5F2bCc0e8UZz2Kd7qOQxJRj4H7Ky8vKjL5mJdAi', 'seller')
ON DUPLICATE KEY UPDATE role=VALUES(role);

-- Insertar libros de prueba
INSERT INTO book (title, author, price, quantity, description, seller_id) VALUES
('El Quijote', 'Cervantes', 15.00, 5, 'La aventura de Don Quijote de la Mancha', 1),
('Cien Años de Soledad', 'García Márquez', 12.50, 3, 'Novela de realismo mágico', 1),
('1984', 'George Orwell', 18.00, 10, 'Novela distópica de ciencia ficción', 3)
ON DUPLICATE KEY UPDATE quantity=VALUES(quantity);

-- Crear índices adicionales para optimización
CREATE INDEX IF NOT EXISTS idx_user_role ON user(role);
CREATE INDEX IF NOT EXISTS idx_book_quantity ON book(quantity);
CREATE INDEX IF NOT EXISTS idx_purchase_status ON purchase(status);
CREATE INDEX IF NOT EXISTS idx_payment_status ON payment(status);
CREATE INDEX IF NOT EXISTS idx_delivery_status ON delivery(status);

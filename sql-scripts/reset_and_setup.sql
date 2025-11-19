-- ----------------------------------------------------------------
-- SCRIPT DE RÉINITIALISATION ET DE CONFIGURATION COMPLET (VERSION ÉTENDUE)
-- ----------------------------------------------------------------
-- Ce script supprime l'ancienne base de données, la recrée,
-- et la remplit avec un jeu de données initial beaucoup plus conséquent.
-- ----------------------------------------------------------------

-- Supprime l'ancienne base de données si elle existe
DROP DATABASE IF EXISTS existing_db;

RESET MASTER;

-- Crée une nouvelle base de données
CREATE DATABASE existing_db;

-- Sélectionne la nouvelle base de données
USE existing_db;

-- Crée la table 'users'
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Crée la table 'accounts'
CREATE TABLE accounts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    account_number VARCHAR(20) NOT NULL,
    balance DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Crée la table 'transactions'
CREATE TABLE transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    account_id INT,
    amount DECIMAL(10, 2) NOT NULL,
    type ENUM('deposit', 'withdrawal') NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

-- Crée la table 'orders'
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    product VARCHAR(100) NOT NULL,
    quantity INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Crée la table 'payments'
CREATE TABLE payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT,
    amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    FOREIGN KEY (order_id) REFERENCES orders(id)
);

-- ----------------------------------------------------------------
-- BLOC D'INSERTION DE DONNÉES INITIALES (ENVIRON 50 ENREGISTREMENTS)
-- ----------------------------------------------------------------

-- Insérer 15 utilisateurs
INSERT INTO users (username, email) VALUES
('john_doe', 'john.doe@example.com'),
('jane_doe', 'jane.doe@example.com'),
('alice_b', 'alice.b@example.com'),
('bob_c', 'bob.c@example.com'),
('charlie_d', 'charlie.d@example.com'),
('diana_e', 'diana.e@example.com'),
('evan_f', 'evan.f@example.com'),
('frank_g', 'frank.g@example.com'),
('grace_h', 'grace.h@example.com'),
('heidi_i', 'heidi.i@example.com'),
('ivan_j', 'ivan.j@example.com'),
('judy_k', 'judy.k@example.com'),
('mallory_l', 'mallory.l@example.com'),
('oscar_m', 'oscar.m@example.com'),
('peggy_n', 'peggy.n@example.com');

-- Insérer 10 comptes bancaires
INSERT INTO accounts (user_id, account_number, balance) VALUES
(1, 'ACC1001', 5000.00),
(2, 'ACC1002', 7500.00),
(3, 'ACC1003', 1200.00),
(4, 'ACC1004', 800.00),
(5, 'ACC1005', 15000.00),
(6, 'ACC1006', 250.00),
(7, 'ACC1007', 9800.00),
(8, 'ACC1008', 3300.00),
(9, 'ACC1009', 450.00),
(10, 'ACC1010', 22000.00);

-- Insérer 10 commandes
INSERT INTO orders (user_id, product, quantity, price) VALUES
(1, 'Laptop Pro', 1, 1500.00),
(2, 'Wireless Keyboard', 2, 120.00),
(3, 'USB-C Dock', 1, 180.00),
(4, '27-inch Monitor', 1, 400.00),
(5, 'Noise-Cancelling Headphones', 1, 250.00),
(1, 'External SSD 2TB', 1, 220.00),
(2, 'Ergonomic Mouse', 1, 85.00),
(6, 'Standing Desk', 1, 600.00),
(7, '4K Webcam', 1, 150.00),
(8, 'Mechanical Keyboard', 1, 130.00);

-- Insérer 10 paiements pour ces commandes
INSERT INTO payments (order_id, amount, status) VALUES
(1, 1500.00, 'completed'),
(2, 120.00, 'completed'),
(3, 180.00, 'completed'),
(4, 400.00, 'completed'),
(5, 250.00, 'completed'),
(6, 220.00, 'completed'),
(7, 85.00, 'completed'),
(8, 600.00, 'completed'),
(9, 150.00, 'completed'),
(10, 130.00, 'completed');

-- Insérer 5 transactions financières
INSERT INTO transactions (account_id, amount, type) VALUES
(1, 100.00, 'deposit'),
(2, 50.00, 'withdrawal'),
(3, 200.00, 'deposit'),
(1, 75.00, 'withdrawal'),
(4, 120.00, 'deposit');
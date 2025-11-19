-- ----------------------------------------------------------------
-- SCRIPT DE DÉMONSTRATION FINAL (ACTIVITÉ MIXTE ADDITIVE)
-- ----------------------------------------------------------------
-- Ce script simule une journée d'activité (~70 opérations) sur la
-- base de données propre créée par reset_and_setup.sql.
-- Il mélange opérations légitimes et frauduleuses.
-- ----------------------------------------------------------------

USE existing_db;

-- Rappel de l'état initial (après reset_and_setup.sql):
-- 15 utilisateurs (IDs 1-15), 10 comptes (IDs 1-10), 10 commandes (IDs 1-10),
-- 10 paiements (IDs 1-10), 5 transactions (IDs 1-5).

-- === BLOC 1: Matinée (10 clean ops) ===
INSERT INTO users (username, email) VALUES ('new_user_1', 'nu1@example.com'), ('new_user_2', 'nu2@example.com'); -- 2 ops
INSERT INTO accounts (user_id, account_number, balance) VALUES (16, 'ACC_NU1', 500); -- 1 op
INSERT INTO orders (user_id, product, quantity, price) VALUES (1, 'Extra Mouse', 1, 40), (2, 'USB Cable', 3, 15); -- 2 ops
INSERT INTO payments (order_id, amount) VALUES (11, 40), (12, 45); -- 2 ops
INSERT INTO transactions (account_id, amount, type) VALUES (1, 100, 'deposit'), (2, 200, 'deposit'); -- 2 ops
UPDATE users SET email = 'john.doe.updated@example.com' WHERE id = 1; -- 1 op
UPDATE orders SET quantity = 2, price = 1550.00 WHERE id = 1; -- 1 op

-- === Fraude 1 & 2 ===
UPDATE payments SET amount = 1.01 WHERE id = 1;
UPDATE payments SET amount = 2.02 WHERE id = 2;

-- === BLOC 2: Midi (10 clean ops) ===
INSERT INTO users (username, email) VALUES ('new_user_3', 'nu3@example.com'); -- 1 op
INSERT INTO accounts (user_id, account_number, balance) VALUES (17, 'ACC_NU2', 1500), (18, 'ACC_NU3', 2500); -- 2 ops
INSERT INTO orders (user_id, product, quantity, price) VALUES (10, 'Gift Card', 1, 50); -- 1 op
INSERT INTO payments (order_id, amount) VALUES (13, 50); -- 1 op
INSERT INTO transactions (account_id, amount, type) VALUES (3, 50, 'withdrawal'), (4, 80, 'withdrawal'); -- 2 ops
UPDATE accounts SET balance = 5500 WHERE id = 1; -- 1 op
DELETE FROM transactions WHERE id = 1; -- 1 op
DELETE FROM transactions WHERE id = 2; -- 1 op

-- === Fraude 3 & 4 ===
UPDATE payments SET amount = 3.03 WHERE id = 3;
UPDATE payments SET amount = 4.04 WHERE id = 4;

-- === BLOC 3: Après-midi (10 clean ops) ===
INSERT INTO users (username, email) VALUES ('new_user_4', 'nu4@example.com'), ('new_user_5', 'nu5@example.com'); -- 2 ops
INSERT INTO orders (user_id, product, quantity, price) VALUES (15, 'Book', 1, 25), (16, 'Pen Pack', 1, 10); -- 2 ops
INSERT INTO payments (order_id, amount) VALUES (14, 25), (15, 10); -- 2 ops
INSERT INTO transactions (account_id, amount, type) VALUES (5, 1000, 'deposit'), (6, 2000, 'deposit'); -- 2 ops
UPDATE users SET username = 'jane_doe_updated' WHERE id = 2; -- 1 op
-- On change la suppression pour ne pas impacter la fraude sur le paiement id=1
DELETE FROM payments WHERE order_id = 2; -- D'abord supprimer l'enfant
DELETE FROM orders WHERE id = 2; -- Ensuite supprimer le parent

-- === Fraude 5, 6, 7, 8 ===
UPDATE payments SET amount = 5.05 WHERE id = 5;
UPDATE payments SET amount = 6.06 WHERE id = 6;
UPDATE payments SET amount = 7.07 WHERE id = 7;
UPDATE payments SET amount = 8.08 WHERE id = 8;

-- === BLOC 4: Soir (10 clean ops) ===
INSERT INTO users (username, email) VALUES ('new_user_6', 'nu6@example.com'); -- 1 op
INSERT INTO accounts (user_id, account_number, balance) VALUES (19, 'ACC_NU4', 10000); -- 1 op
INSERT INTO orders (user_id, product, quantity, price) VALUES (1, 'Replacement Laptop', 1, 1600); -- 1 op
INSERT INTO payments (order_id, amount) VALUES (16, 1600); -- 1 op
INSERT INTO transactions (account_id, amount, type) VALUES (7, 300, 'withdrawal'), (8, 400, 'withdrawal'), (9, 500, 'withdrawal'); -- 3 ops
UPDATE accounts SET balance = 100.00 WHERE id = 10; -- 1 op
-- On change la suppression de l'utilisateur 15 à 13 pour ne pas impacter la fraude sur le paiement id=14
-- Note: L'ordre est important pour respecter les contraintes de clé étrangère.
DELETE FROM payments WHERE order_id IN (SELECT id FROM orders WHERE user_id = 13); -- Supprime les paiements des commandes de l'utilisateur
DELETE FROM orders WHERE user_id = 13; -- Supprime les commandes de l'utilisateur
DELETE FROM transactions WHERE account_id IN (SELECT id FROM accounts WHERE user_id = 13); -- Supprime les transactions des comptes de l'utilisateur
DELETE FROM accounts WHERE user_id = 13; -- Supprime les comptes de l'utilisateur
DELETE FROM users WHERE id = 13; -- Finalement, supprime l'utilisateur

-- === Fraude 9, 10, 11, 12 ===
UPDATE payments SET amount = 9.09 WHERE id = 9;
UPDATE payments SET amount = 10.10 WHERE id = 10;
UPDATE payments SET amount = 11.11 WHERE id = 11; -- Modifie un paiement créé dans ce script
UPDATE payments SET amount = 12.12 WHERE id = 12; -- Modifie un paiement créé dans ce script

-- === BLOC 5: Nuit (10 clean ops) ===
INSERT INTO users (username, email) VALUES ('new_user_7', 'nu7@example.com'), ('new_user_8', 'nu8@example.com'); -- 2 ops
INSERT INTO accounts (user_id, account_number, balance) VALUES (20, 'ACC_NU5', 50), (21, 'ACC_NU6', 50); -- 2 ops
INSERT INTO orders (user_id, product, quantity, price) VALUES (1, 'Late night snack', 10, 5); -- 1 op
INSERT INTO payments (order_id, amount) VALUES (17, 50); -- 1 op
INSERT INTO transactions (account_id, amount, type) VALUES (1, 1, 'withdrawal'), (2, 2, 'withdrawal'); -- 2 ops
UPDATE users SET email = 'bob.c.new@example.com' WHERE id = 4; -- 1 op
DELETE FROM users WHERE id = 12; -- 1 op (Changed from 14)

-- === Fraude 13, 14, 15, 16, 17, 18, 19, 20 ===
UPDATE payments SET amount = 13.13 WHERE id = 13;
UPDATE payments SET amount = 14.14 WHERE id = 14;
UPDATE payments SET amount = 15.15 WHERE id = 15;
UPDATE payments SET amount = 16.16 WHERE id = 16;
UPDATE payments SET amount = 17.17 WHERE id = 17;
UPDATE payments SET amount = 1.00 WHERE id = 1; -- Répète une fraude
UPDATE payments SET amount = 2.00 WHERE id = 2; -- Répète une fraude
UPDATE payments SET amount = 3.00 WHERE id = 3; -- Répète une fraude

-- === BLOC 6: Suppression de paiements ===
DELETE FROM payments WHERE id = 5;
DELETE FROM orders WHERE id = 5;
DELETE FROM payments WHERE id = 6;
DELETE FROM orders WHERE id = 6;

-- Fin du script

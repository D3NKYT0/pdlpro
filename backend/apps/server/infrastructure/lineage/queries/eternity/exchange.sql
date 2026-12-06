-- Eternity — câmbio de moedas painel ↔ jogo (charId / object_id / count / enchant_level / loc).
-- Durable receipt and transaction-local coin queries. Install with prepare_game_exchange.
-- The deposit side reuses deposit_item (items.sql): the webshop_deliveries queue the game
-- server consumes. Every table the exchange touches is listed here: a missing one comes back
-- with a NULL engine and the readiness check refuses it.
-- name: exchange_table_engines
SELECT T.table_name, I.ENGINE AS engine
FROM (
    SELECT 'characters' AS table_name
    UNION ALL SELECT 'items'
    UNION ALL SELECT 'webshop_deliveries'
    UNION ALL SELECT 'pdl_exchange_receipts'
) T
LEFT JOIN information_schema.TABLES I
  ON I.TABLE_SCHEMA = DATABASE() AND I.TABLE_NAME = T.table_name

-- The receipt table may be created by root beforehand: MariaDB checks CREATE before IF NOT EXISTS.
-- name: exchange_receipts_present
SELECT DATABASE() AS db, CURRENT_USER() AS account,
       EXISTS(SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'pdl_exchange_receipts') AS present

-- name: exchange_create_receipts
CREATE TABLE IF NOT EXISTS pdl_exchange_receipts (receipt VARCHAR(36) PRIMARY KEY, completed TINYINT NOT NULL DEFAULT 0, error VARCHAR(300) NOT NULL DEFAULT '') ENGINE=InnoDB

-- name: exchange_insert_receipt
INSERT INTO pdl_exchange_receipts (receipt, completed) VALUES (:receipt, 0) ON DUPLICATE KEY UPDATE receipt=VALUES(receipt)

-- name: exchange_get_receipt
SELECT completed, error FROM pdl_exchange_receipts WHERE receipt=:receipt FOR UPDATE

-- name: exchange_complete_receipt
UPDATE pdl_exchange_receipts SET completed=1 WHERE receipt=:receipt

-- name: exchange_reject_receipt
UPDATE pdl_exchange_receipts SET completed=-1, error=:error WHERE receipt=:receipt

-- name: exchange_character
SELECT charId AS char_id, char_name AS name, online FROM characters WHERE charId=:char_id AND account_name=:login FOR UPDATE

-- name: exchange_stacks
SELECT object_id AS stack_id, count AS quantity FROM items WHERE owner_id=:char_id AND item_id=:item_id AND enchant_level=0 AND loc IN ('INVENTORY', 'WAREHOUSE') ORDER BY object_id FOR UPDATE

-- name: exchange_decrement
UPDATE items SET count=count-:qty WHERE object_id=:stack_id AND owner_id=:char_id AND enchant_level=0 AND loc IN ('INVENTORY', 'WAREHOUSE') AND count>=:qty

-- name: exchange_delete_empty
DELETE FROM items WHERE object_id=:stack_id AND owner_id=:char_id AND count=0 AND loc IN ('INVENTORY', 'WAREHOUSE')

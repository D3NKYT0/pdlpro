-- Import into the GameServer database. The website inserts only paid orders.
CREATE TABLE IF NOT EXISTS webshop_deliveries (
    id BIGINT NOT NULL AUTO_INCREMENT,
    order_id VARCHAR(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    line_no INT UNSIGNED NOT NULL DEFAULT 1,
    char_id INT UNSIGNED NOT NULL,
    item_id INT UNSIGNED NOT NULL,
    quantity BIGINT NOT NULL,
    enchant_level SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    augment_option_1 SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    augment_option_2 SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_fire SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_water SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_wind SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_earth SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_holy SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    element_dark SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    status ENUM('PENDING','PROCESSING','DELIVERED','INVALID','REVIEW') NOT NULL DEFAULT 'PENDING',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    next_attempt_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processing_started_at DATETIME DEFAULT NULL,
    delivered_at DATETIME DEFAULT NULL,
    delivered_quantity BIGINT NOT NULL DEFAULT 0,
    item_object_ids TEXT DEFAULT NULL,
    last_object_id INT UNSIGNED DEFAULT NULL,
    last_error VARCHAR(255) DEFAULT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_webshop_order_line (order_id, line_no),
    KEY idx_webshop_pending (status, next_attempt_at, id),
    KEY idx_webshop_processing (status, processing_started_at),
    KEY idx_webshop_character (char_id, status),
    CONSTRAINT chk_webshop_payload CHECK (
        CHAR_LENGTH(order_id) > 0 AND line_no > 0 AND char_id > 0 AND item_id > 0 AND quantity > 0
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Use parameters bound by the website. For a normal item, omit the modifiers:
-- INSERT INTO webshop_deliveries (order_id, line_no, char_id, item_id, quantity)
-- VALUES (?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE id = id;
--
-- For equipment with modifiers:
-- INSERT INTO webshop_deliveries
-- (order_id, line_no, char_id, item_id, quantity, enchant_level,
--  augment_option_1, augment_option_2, element_fire)
-- VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE id = id;
--
-- char_id comes from characters.charId. Use a stable unique order_id and
-- increment line_no for each item line in that order. Duplicate requests
-- must keep the same order_id and line_no. To combine provider order IDs
-- from different stores, prefix them with the store/provider identifier.
-- Augmentation fields are option IDs from data/stats/skills/options,
-- with both IDs set for an augment. Zero in both means no augmentation.
-- Element columns store the final attribute values on the item. A weapon
-- takes one element. Eligible armor takes up to three non-opposing elements.
-- Invalid catalog entries are marked INVALID. REVIEW means the server could
-- not confirm the result of an inventory operation. Use delivered_quantity,
-- item_object_ids, last_object_id and the GameServer log to reconcile it
-- before retrying or refunding. Leave processing fields to the GameServer.

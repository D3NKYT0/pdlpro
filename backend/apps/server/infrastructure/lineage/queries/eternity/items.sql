-- Eternity — itens (item_id / count / enchant_level / loc).

-- name: list_character_items
SELECT item_id, count AS quantity, enchant_level AS enchant, loc AS location
FROM items
WHERE owner_id = :char_id
  AND loc IN ('INVENTORY', 'WAREHOUSE')
ORDER BY loc, item_id

-- name: list_character_equipment
SELECT item_id, count AS quantity, enchant_level AS enchant, loc_data AS slot
FROM items
WHERE owner_id = :char_id
  AND loc = 'PAPERDOLL'
ORDER BY loc_data

-- name: list_character_skills
SELECT S.skill_id, S.skill_level AS level, S.class_index,
       CASE WHEN S.class_index = 0 THEN C.base_class ELSE SC.class_id END AS class_id
FROM character_skills S
JOIN characters C ON C.charId = S.charId
LEFT JOIN (
    SELECT class_index, MIN(class_id) AS class_id
    FROM character_subclasses
    WHERE charId = :char_id
    GROUP BY class_index
    HAVING COUNT(*) = 1
) SC ON SC.class_index = S.class_index
WHERE S.charId = :char_id
ORDER BY S.skill_id, S.class_index

-- Withdrawal locks the exact stacks (template + enchant) and consumes each one
-- conditionally inside a single game transaction.
-- The character row is locked offline and owned by the login before any stack moves:
-- removing items from a character that is logged in lets the game server save them back.
-- name: withdraw_character
SELECT charId AS char_id, online FROM characters WHERE charId = :char_id AND account_name = :login FOR UPDATE

-- name: withdraw_stacks
SELECT object_id AS stack_id, count AS quantity
FROM items
WHERE owner_id = :char_id AND item_id = :item_id AND enchant_level = :enchant
  AND loc IN ('INVENTORY', 'WAREHOUSE')
ORDER BY object_id
FOR UPDATE

-- name: withdraw_decrement
UPDATE items
SET count = count - :qty
WHERE object_id = :stack_id AND owner_id = :char_id AND enchant_level = :enchant
  AND loc IN ('INVENTORY', 'WAREHOUSE') AND count >= :qty

-- name: withdraw_delete_empty
DELETE FROM items
WHERE object_id = :stack_id AND owner_id = :char_id AND count = 0
  AND loc IN ('INVENTORY', 'WAREHOUSE')

-- An online character receives through webshop_deliveries, the queue the game server consumes
-- (it allocates the object IDs and owns the status columns, schema in lineage/schemas/eternity).
-- An offline one receives straight into items, with IDs from LINEAGE_CREATION_ID_MIN/MAX.
-- name: deposit_storage
SELECT 1 FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'webshop_deliveries' AND ENGINE = 'InnoDB'

-- A repeated order never becomes a second delivery.
-- name: deposit_item
INSERT INTO webshop_deliveries (order_id, line_no, char_id, item_id, quantity, enchant_level)
VALUES (:order_id, 1, :owner_id, :item_id, :qty, :enchant)
ON DUPLICATE KEY UPDATE id = id

-- Online delivery capability, this dialect deposits into the game-consumed queue.
-- name: online_delivery_ready
SELECT 1 FROM webshop_deliveries WHERE 1=0

-- name: delivery_character
SELECT charId AS char_id, online FROM characters WHERE char_name = :name FOR UPDATE

-- time = -1 is what the game stores for items without expiration (the column default is 0).
-- name: deposit_direct
INSERT INTO items (
    object_id, owner_id, item_id, count, enchant_level, loc, loc_data,
    mana_left, time, agathion_energy
)
VALUES (
    :object_id, :owner_id, :item_id, :qty, :enchant, 'INVENTORY', 0,
    -1, -1, -1
)

-- A pile above one proves that the template stacks.
-- name: deposit_stack_evidence
SELECT 1 FROM items WHERE item_id = :item_id AND enchant_level = 0 AND count > 1 LIMIT 1

-- name: deposit_stack
SELECT object_id AS stack_id
FROM items
WHERE owner_id = :owner_id AND item_id = :item_id AND enchant_level = 0 AND loc = 'INVENTORY'
  AND time <= 0 AND mana_left = -1 AND is_event = 0
ORDER BY object_id
LIMIT 1
FOR UPDATE

-- name: deposit_increment
UPDATE items
SET count = count + :qty
WHERE object_id = :stack_id AND owner_id = :owner_id AND item_id = :item_id
  AND enchant_level = 0 AND loc = 'INVENTORY'

-- name: insert_initial_item
INSERT INTO items (object_id, owner_id, item_id, count, enchant_level, loc, loc_data)
VALUES (:object_id, :owner_id, :item_id, :quantity, :enchant, :location, :slot)

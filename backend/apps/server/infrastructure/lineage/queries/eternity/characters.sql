-- Eternity — personagens, classe ativa e alianças.

-- name: list_characters
SELECT
    C.charId AS char_id,
    C.char_name AS name,
    COALESCE(C.level, 0) AS level,
    C.online,
    C.sex,
    C.race,
    C.pvpkills AS pvp,
    C.pkkills AS pk,
    COALESCE(C.classid, 0) AS class_id,
    COALESCE(C.title, '') AS title,
    COALESCE(CD.clan_name, '') AS clan_name,
    CASE WHEN CD.leader_id = C.charId THEN 1 ELSE 0 END AS is_clan_leader,
    COALESCE(C.karma, 0) AS karma,
    COALESCE((
        SELECT SUM(I.count)
        FROM items I
        WHERE I.owner_id = C.charId AND I.item_id = 57
          AND I.loc IN ('INVENTORY', 'WAREHOUSE')
    ), 0) AS adena,
    COALESCE(C.onlinetime, 0) AS online_time,
    COALESCE(C.lastAccess, 0) AS last_access,
    COALESCE(C.clanid, 0) AS clan_id,
    COALESCE(CD.ally_id, 0) AS ally_id,
    COALESCE(CD.ally_name, '') AS ally_name,
    CL.data AS clan_crest,
    AL.data AS ally_crest,
    COALESCE(C.hairStyle, 0) AS hair_style,
    COALESCE(C.hairColor, 0) AS hair_color,
    COALESCE(C.face, 0) AS face
FROM characters C
LEFT JOIN clan_data CD ON CD.clan_id = C.clanid
LEFT JOIN crests CL ON CL.crest_id = CD.crest_id
LEFT JOIN crests AL ON AL.crest_id = CD.ally_crest_id
WHERE C.account_name = :login
ORDER BY C.level DESC, C.char_name ASC

-- name: get_character
SELECT
    C.charId AS char_id,
    C.char_name AS name,
    COALESCE(C.level, 0) AS level,
    C.online,
    C.sex,
    C.race,
    C.pvpkills AS pvp,
    C.pkkills AS pk,
    COALESCE(C.classid, 0) AS class_id,
    COALESCE(C.title, '') AS title,
    COALESCE(CD.clan_name, '') AS clan_name,
    CASE WHEN CD.leader_id = C.charId THEN 1 ELSE 0 END AS is_clan_leader,
    COALESCE(C.karma, 0) AS karma,
    COALESCE((
        SELECT SUM(I.count)
        FROM items I
        WHERE I.owner_id = C.charId AND I.item_id = 57
          AND I.loc IN ('INVENTORY', 'WAREHOUSE')
    ), 0) AS adena,
    COALESCE(C.onlinetime, 0) AS online_time,
    COALESCE(C.lastAccess, 0) AS last_access,
    COALESCE(C.clanid, 0) AS clan_id,
    COALESCE(CD.ally_id, 0) AS ally_id,
    COALESCE(CD.ally_name, '') AS ally_name,
    CL.data AS clan_crest,
    AL.data AS ally_crest,
    COALESCE(C.hairStyle, 0) AS hair_style,
    COALESCE(C.hairColor, 0) AS hair_color,
    COALESCE(C.face, 0) AS face
FROM characters C
LEFT JOIN clan_data CD ON CD.clan_id = C.clanid
LEFT JOIN crests CL ON CL.crest_id = CD.crest_id
LEFT JOIN crests AL ON AL.crest_id = CD.ally_crest_id
WHERE C.account_name = :login AND C.charId = :char_id
LIMIT 1

-- name: nickname_exists
SELECT C.charId AS char_id
FROM characters C
WHERE C.char_name = :name
LIMIT 1

-- name: change_nickname
UPDATE characters
SET char_name = :name
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: change_sex
UPDATE characters
SET sex = :sex
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: unstuck
UPDATE characters
SET x = :x, y = :y, z = :z
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: count_characters
SELECT COUNT(*) AS total
FROM characters
WHERE account_name = :login

-- name: verify_character_ownership
SELECT COUNT(*) AS total
FROM characters
WHERE charId = :char_id AND account_name = :login

-- name: transfer_character
UPDATE characters
SET account_name = :acc
WHERE charId = :cid AND account_name = :from_acc

-- name: find_character_id_by_name
SELECT charId AS char_id
FROM characters
WHERE char_name = :name
LIMIT 1

-- name: change_appearance
UPDATE characters
SET hairStyle = :hair_style, hairColor = :hair_color, face = :face
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: clear_karma
UPDATE characters
SET karma = 0
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: clear_pk
UPDATE characters
SET pkkills = 0
WHERE charId = :cid AND account_name = :login
LIMIT 1

-- name: creation_lock
SELECT GET_LOCK('pdl_character_creation', 10)

-- name: creation_unlock
SELECT RELEASE_LOCK('pdl_character_creation')

-- name: creation_storage
SELECT TABLE_NAME AS table_name, ENGINE AS engine
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('characters', 'items')

-- name: creation_reserved_next_id
SELECT COALESCE(MAX(reserved_id), :first_id - 1) + 1
FROM (
    SELECT MAX(charId) AS reserved_id FROM characters WHERE charId BETWEEN :first_id AND :last_id
    UNION ALL
    SELECT MAX(object_id) AS reserved_id FROM items WHERE object_id BETWEEN :first_id AND :last_id
    -- Rows that outlive a removed item. Reusing their ID would hand its attributes to another one.
    UNION ALL
    SELECT MAX(itemId) AS reserved_id FROM item_attributes WHERE itemId BETWEEN :first_id AND :last_id
    UNION ALL
    SELECT MAX(itemId) AS reserved_id FROM item_elementals WHERE itemId BETWEEN :first_id AND :last_id
    UNION ALL
    SELECT MAX(objectId) AS reserved_id FROM item_special_abilities WHERE objectId BETWEEN :first_id AND :last_id
    UNION ALL
    SELECT MAX(item_obj_id) AS reserved_id FROM pets WHERE item_obj_id BETWEEN :first_id AND :last_id
) used_ids

-- name: insert_character
INSERT INTO characters (
    charId, account_name, char_name, race, sex, classid, base_class,
    face, hairStyle, hairColor, level, exp, sp, title, x, y, z, createDate,
    maxHp, curHp, maxMp, curMp, maxCp, curCp, online, onlinetime, pvpkills, pkkills,
    clanid, karma, heading
)
VALUES (
    :char_id, :login, :name, :race, :sex, :class_id, :class_id,
    :face, :hair_style, :hair_color, :level, :xp, :sp, :title, :x, :y, :z, UNIX_TIMESTAMP() * 1000,
    CASE WHEN :race = 5 THEN 104 ELSE 100 END,
    CASE WHEN :race = 5 THEN 104 ELSE 100 END,
    CASE :class_id WHEN 123 THEN 38 WHEN 124 THEN 52 ELSE 100 END,
    CASE :class_id WHEN 123 THEN 38 WHEN 124 THEN 52 ELSE 100 END,
    CASE WHEN :race = 5 THEN 52 ELSE 100 END,
    CASE WHEN :race = 5 THEN 52 ELSE 100 END,
    0, 0, 0, 0, 0, 0, 0
)

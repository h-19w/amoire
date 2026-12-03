-- =====================================================================
-- Amoire — queries.sql
-- Every query required by the brief, run against the seeded database.
--
-- Run with:  mysql -u root -p amoire < sql/queries.sql
-- Or copy one block at a time into MySQL Workbench and screenshot the
-- statement together with its output, as the report requires.
--
-- All queries are written for one user (user_id = 1, demo_a). In the
-- application the same predicate is bound to the session user.
--
-- Requirement map
--   4   operators            IN, BETWEEN, LIKE              Q01 - Q03
--   5   set operators         UNION, INTERSECT, EXCEPT      Q04 - Q06
--   6   joins                3 joins, 2 of them OUTER       Q07 - Q09
--   7   nested queries        3, each with inner + outer    Q10 - Q12
--   8   group by / having     2                             Q13 - Q14
--
-- Lecturer's correction (2026-12-03): "Three join queries must be
-- included out of which two must be outer joins."  This supersedes the
-- earlier wording "three join queries ... out of which five must be
-- outer joins".  Q07-Q09 deliver exactly that: three join queries,
-- two of which are outer.
-- =====================================================================

USE amoire;

-- =====================================================================
-- 4. OPERATORS
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q01  IN
-- Every item in a category whose kind is shoes or accessory.
-- ---------------------------------------------------------------------
SELECT ci.name, ci.colour, c.name AS category, c.kind
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1
  AND ci.category_id IN (
        SELECT category_id FROM category WHERE kind IN ('shoes', 'accessory')
      )
ORDER BY c.name, ci.name;

-- ---------------------------------------------------------------------
-- Q02  BETWEEN
-- Items priced between 45 and 90 inclusive.
-- ---------------------------------------------------------------------
SELECT name, colour, price, wear_count
FROM clothing_item
WHERE user_id = 1
  AND price BETWEEN 45 AND 90
ORDER BY price;

-- ---------------------------------------------------------------------
-- Q03  LIKE
-- Free-text search across name and tags, the same pattern the
-- application's search box binds as a parameter.
-- ---------------------------------------------------------------------
SELECT name, tags, wear_count
FROM clothing_item
WHERE user_id = 1
  AND (name LIKE '%shirt%' OR tags LIKE '%wool%')
ORDER BY name;

-- =====================================================================
-- 5. SET OPERATORS  (3 queries)
-- MySQL has no MINUS keyword; EXCEPT is the same operation and MySQL
-- added it in 8.0.31, so we use EXCEPT and say so in the report.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q04  UNION
-- Two different reasons an item matters: it is outerwear, or it is worn
-- more than five times. A row qualifies if it satisfies either.
-- ---------------------------------------------------------------------
SELECT 'outerwear' AS reason, ci.name
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1 AND c.kind = 'outerwear'
UNION
SELECT 'heavily worn' AS reason, ci.name
FROM clothing_item ci
WHERE ci.user_id = 1 AND ci.wear_count > 5
ORDER BY name;

-- ---------------------------------------------------------------------
-- Q05  INTERSECT
-- Items that are both outerwear AND worn more than five times.
-- ---------------------------------------------------------------------
SELECT ci.name, ci.wear_count
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1 AND c.kind = 'outerwear'
INTERSECT
SELECT ci.name, ci.wear_count
FROM clothing_item ci
WHERE ci.user_id = 1 AND ci.wear_count > 5
ORDER BY name;

-- ---------------------------------------------------------------------
-- Q06  EXCEPT  (= MINUS)
-- Items that no outfit has ever used. This is the "73% of a wardrobe
-- never makes it into an outfit" figure applied to our own data.
-- ---------------------------------------------------------------------
SELECT name FROM clothing_item WHERE user_id = 1
EXCEPT
SELECT ci.name
FROM clothing_item ci
JOIN outfit_item oi ON oi.item_id = ci.item_id
WHERE ci.user_id = 1
ORDER BY name;

-- =====================================================================
-- 6. JOINS  (3 queries: 2 outer + 1 inner)
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q07  INNER JOIN
-- Every item with its category. Only items that have a category appear,
-- which is guaranteed here because category_id is NOT NULL.
-- ---------------------------------------------------------------------
SELECT ci.name AS item, c.name AS category, c.kind
FROM clothing_item ci
INNER JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1
ORDER BY c.name, ci.name;

-- ---------------------------------------------------------------------
-- Q08  LEFT OUTER JOIN
-- Every item, with the outfits that use it. Items used by no outfit
-- appear with NULL on the right-hand side — the rows an inner join
-- would silently drop.
-- ---------------------------------------------------------------------
SELECT ci.name AS item, o.name AS outfit, o.occasion
FROM clothing_item ci
LEFT OUTER JOIN outfit_item oi ON oi.item_id = ci.item_id
LEFT OUTER JOIN outfit           o ON o.outfit_id = oi.outfit_id
WHERE ci.user_id = 1
ORDER BY o.name IS NULL DESC, ci.name;

-- ---------------------------------------------------------------------
-- Q09  RIGHT OUTER JOIN
-- Every outfit, with each wear it has recorded. Outfits that were never
-- worn appear with NULL — again the rows an inner join would lose.
-- ---------------------------------------------------------------------
SELECT o.name AS outfit, wh.worn_date, wh.notes
FROM wear_history wh
RIGHT OUTER JOIN outfit o ON o.outfit_id = wh.outfit_id
WHERE o.user_id = 1
ORDER BY o.name, wh.worn_date;

-- ---------------------------------------------------------------------
-- Q09b  (extra, not required) FULL OUTER, emulated
-- MySQL has no FULL OUTER JOIN. A LEFT join UNION a RIGHT join gives
-- the same result set; this is the standard emulation.
-- ---------------------------------------------------------------------
SELECT ci.name AS item, o.name AS outfit
FROM clothing_item ci
LEFT JOIN outfit_item oi ON oi.item_id = ci.item_id
LEFT JOIN outfit        o ON o.outfit_id = oi.outfit_id
WHERE ci.user_id = 1
UNION
SELECT ci.name AS item, o.name AS outfit
FROM clothing_item ci
RIGHT JOIN outfit_item oi ON oi.item_id = ci.item_id
RIGHT JOIN outfit        o ON o.outfit_id = oi.outfit_id
WHERE ci.user_id = 1;

-- =====================================================================
-- 7. NESTED QUERIES  (3, each with an inner and an outer query)
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q10  Items worn more often than this user's average.
-- ---------------------------------------------------------------------
SELECT name, wear_count
FROM clothing_item
WHERE user_id = 1
  AND wear_count > (
        SELECT AVG(wear_count) FROM clothing_item WHERE user_id = 1
      )
ORDER BY wear_count DESC;

-- ---------------------------------------------------------------------
-- Q11  Items that never appear in any outfit (NOT IN with a subquery).
-- ---------------------------------------------------------------------
SELECT name, wear_count
FROM clothing_item
WHERE user_id = 1
  AND item_id NOT IN (
        SELECT oi.item_id
        FROM outfit_item oi
        JOIN outfit o ON o.outfit_id = oi.outfit_id
        WHERE o.user_id = 1
      )
ORDER BY name;

-- ---------------------------------------------------------------------
-- Q12  The category that holds the most items for this user.
-- ---------------------------------------------------------------------
SELECT c.name AS category, COUNT(*) AS items
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1
GROUP BY c.category_id, c.name
HAVING COUNT(*) = (
        SELECT MAX(cnt) FROM (
          SELECT COUNT(*) AS cnt
          FROM clothing_item
          WHERE user_id = 1
          GROUP BY category_id
        ) AS per_category
      );

-- =====================================================================
-- 8. GROUP BY / HAVING  (2 queries)
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q13  How many items the user owns per category, with the average
--      price, keeping only categories that hold more than one item.
-- ---------------------------------------------------------------------
SELECT c.name AS category,
       COUNT(*)              AS items,
       ROUND(AVG(ci.price), 2) AS average_price,
       SUM(ci.wear_count)    AS total_wears
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id
WHERE ci.user_id = 1
GROUP BY c.category_id, c.name
HAVING COUNT(*) > 1
ORDER BY items DESC;

-- ---------------------------------------------------------------------
-- Q14  Which outfits actually get worn, and how often.
--      HAVING filters out the outfits worn once or not at all.
-- ---------------------------------------------------------------------
SELECT o.name AS outfit,
       o.occasion,
       COUNT(wh.wear_id) AS times_worn
FROM outfit o
LEFT JOIN wear_history wh ON wh.outfit_id = o.outfit_id
WHERE o.user_id = 1
GROUP BY o.outfit_id, o.name, o.occasion
HAVING COUNT(wh.wear_id) >= 2
ORDER BY times_worn DESC, o.name;

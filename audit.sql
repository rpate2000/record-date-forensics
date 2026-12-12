/* Independent set-based snapshot; same business rule, no Python outputs used. */
WITH cutoffs AS (
  SELECT 480 AS kt UNION SELECT :as_of
), ranked AS (
  SELECT pv.*, kt,
    row_number() OVER (
      PARTITION BY pv.event_id, pv.book, kt
      ORDER BY effective_day DESC, known_minute DESC, seq DESC
    ) AS choice
  FROM position_version pv CROSS JOIN cutoffs
  WHERE pv.event_id = :id AND effective_day <= 0 AND known_minute <= kt
), snapshots AS (
  SELECT r.book, kt,
    CASE e.kind WHEN 'cash' THEN r.quantity * e.rate
                ELSE r.quantity * e.rate / e.denominator END AS amount,
    CASE e.kind WHEN 'stock' THEN r.quantity * e.rate % e.denominator ELSE 0 END AS remainder
  FROM ranked r JOIN event e USING (event_id)
  WHERE choice = 1
), paired AS (
  SELECT book,
    max(CASE WHEN kt=480 THEN amount END) initial,
    max(CASE WHEN kt=:as_of THEN amount END) corrected,
    max(CASE WHEN kt=480 THEN remainder END) initial_rem,
    max(CASE WHEN kt=:as_of THEN remainder END) corrected_rem
  FROM snapshots GROUP BY book
)
SELECT sum(initial), sum(corrected), sum(max(corrected-initial, 0)),
       sum(max(initial-corrected, 0)), sum(corrected<>initial),
       sum(initial_rem), sum(corrected_rem)
FROM paired;

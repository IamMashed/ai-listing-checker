"""Profile data/sf_places_raw.parquet: coverage, field fill rates, categories."""

import duckdb

con = duckdb.connect()
con.sql("LOAD spatial; SET geometry_always_xy = true;")
con.sql("CREATE VIEW p AS SELECT * FROM 'data/sf_places_raw.parquet'")


def show(title: str, sql: str) -> None:
    print(f"\n== {title}")
    rel = con.sql(sql)
    cols = rel.columns
    for row in rel.fetchall():
        print("  " + " | ".join(f"{c}={v}" for c, v in zip(cols, row)))


def pct(expr: str) -> str:
    return f"round(100.0 * avg(CASE WHEN {expr} THEN 1 ELSE 0 END), 1)"


show("Field fill rates (% of all places)", f"""
SELECT count(*) AS total,
  {pct("len(websites) > 0")} AS website,
  {pct("len(phones) > 0")} AS phone,
  {pct("len(socials) > 0")} AS social,
  {pct("len(emails) > 0")} AS email,
  {pct("len(addresses) > 0 AND addresses[1].freeform IS NOT NULL")} AS street_address,
  {pct("addresses[1].postcode IS NOT NULL")} AS postcode,
  {pct("brand.names.primary IS NOT NULL")} AS brand,
  {pct("basic_category IS NOT NULL")} AS basic_category,
  {pct("taxonomy.primary IS NOT NULL")} AS taxonomy
FROM p
""")

show("Confidence distribution", """
SELECT CASE WHEN confidence >= 0.9 THEN '>=0.9' WHEN confidence >= 0.7 THEN '0.7-0.9'
            WHEN confidence >= 0.5 THEN '0.5-0.7' WHEN confidence >= 0.3 THEN '0.3-0.5'
            ELSE '<0.3' END AS bucket, count(*) AS n
FROM p GROUP BY 1 ORDER BY 1 DESC
""")

show("Operating status", "SELECT operating_status, count(*) AS n FROM p GROUP BY 1 ORDER BY 2 DESC")

show("Sources (dataset of first source)", """
SELECT sources[1].dataset AS dataset, count(*) AS n FROM p GROUP BY 1 ORDER BY 2 DESC
""")

show("Top-level taxonomy (hierarchy[1])", """
SELECT taxonomy.hierarchy[1] AS top, count(*) AS n FROM p GROUP BY 1 ORDER BY 2 DESC LIMIT 20
""")

show("Top 30 basic_category with website %", f"""
SELECT basic_category, count(*) AS n, {pct("len(websites) > 0")} AS website_pct,
       {pct("len(phones) > 0")} AS phone_pct
FROM p GROUP BY 1 ORDER BY 2 DESC LIMIT 30
""")

show("Distinct counts", """
SELECT count(DISTINCT basic_category) AS basic_categories,
       count(DISTINCT taxonomy.primary) AS taxonomy_primaries,
       count(DISTINCT brand.names.primary) AS brands
FROM p
""")

show("Top brands", """
SELECT brand.names.primary AS brand, count(*) AS n FROM p
WHERE brand.names.primary IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15
""")

show("Sample rows", """
SELECT names.primary AS name, basic_category, taxonomy.hierarchy AS hierarchy,
       round(confidence, 2) AS conf, websites[1] AS web, addresses[1].freeform AS addr
FROM p USING SAMPLE 8 ROWS (reservoir, 42)
""")

show("Possible duplicates (same name within ~30 m)", """
WITH g AS (SELECT lower(names.primary) AS nm, round(ST_Y(geometry), 4) AS la,
                  round(ST_X(geometry), 4) AS lo FROM p WHERE names.primary IS NOT NULL)
SELECT count(*) AS dup_groups, sum(c) AS places_in_dup_groups
FROM (SELECT nm, la, lo, count(*) AS c FROM g GROUP BY ALL HAVING count(*) > 1)
""")

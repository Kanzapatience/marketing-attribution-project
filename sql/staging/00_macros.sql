-- Reusable cleaning helpers ---------------------------------------------------

-- Treat GA4 obfuscation placeholders and blanks as NULL, and normalise case/spacing.
CREATE OR REPLACE MACRO clean_val(x) AS
    CASE WHEN x IS NULL OR trim(x) IN ('', '<Other>', '(data deleted)', '(not set)') THEN NULL
         ELSE lower(trim(x)) END;

-- TRUE when a raw value is an obfuscation placeholder (kept as a data-quality flag).
CREATE OR REPLACE MACRO is_placeholder(x) AS
    coalesce(trim(x) IN ('<Other>', '(data deleted)'), FALSE);

-- Parse UI-formatted numbers such as "1,234.56" or "--".
CREATE OR REPLACE MACRO to_num(x) AS
    TRY_CAST(nullif(replace(trim(x), ',', ''), '--') AS DOUBLE);

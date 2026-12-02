-- Healthcare claims cost analysis (synthetic data only)
-- Compatible with SQLite and DuckDB: standard SQL only, no vendor functions.
-- Run via:  python main.py analyze
-- Each query is separated by a line starting with "-- Qn:" and the runner
-- in src/analysis.py executes them one at a time.

-- Q1: total and average cost by procedure
SELECT
    procedure_code,
    procedure_name,
    COUNT(*) AS n_claims,
    ROUND(SUM(claim_amount), 2) AS total_billed,
    ROUND(AVG(claim_amount), 2) AS avg_claim,
    ROUND(SUM(paid_amount), 2) AS total_paid
FROM claims
GROUP BY procedure_code, procedure_name
ORDER BY total_billed DESC;

-- Q2: total cost by provider
SELECT
    provider_id,
    provider_name,
    COUNT(*) AS n_claims,
    ROUND(SUM(claim_amount), 2) AS total_billed,
    ROUND(AVG(claim_amount), 2) AS avg_claim,
    ROUND(AVG(days_to_pay), 1) AS avg_days_to_pay
FROM claims
GROUP BY provider_id, provider_name
ORDER BY total_billed DESC;

-- Q3: cost by member age-band cohort
SELECT
    member_age_band,
    COUNT(*) AS n_claims,
    COUNT(DISTINCT member_id) AS n_members,
    ROUND(SUM(claim_amount), 2) AS total_billed,
    ROUND(SUM(claim_amount) / COUNT(DISTINCT member_id), 2) AS cost_per_member,
    ROUND(AVG(claim_amount), 2) AS avg_claim
FROM claims
GROUP BY member_age_band
ORDER BY cost_per_member DESC;

-- Q4: monthly cost trend
SELECT
    strftime('%Y-%m', service_date) AS claim_month,
    COUNT(*) AS n_claims,
    ROUND(SUM(claim_amount), 2) AS total_billed,
    ROUND(SUM(paid_amount), 2) AS total_paid,
    ROUND(AVG(claim_amount), 2) AS avg_claim
FROM claims
GROUP BY claim_month
ORDER BY claim_month;

-- Q5: top cost drivers — procedure x diagnosis category
SELECT
    procedure_name,
    diagnosis_category,
    COUNT(*) AS n_claims,
    ROUND(SUM(claim_amount), 2) AS total_billed,
    ROUND(100.0 * SUM(claim_amount) / (SELECT SUM(claim_amount) FROM claims), 2)
        AS pct_of_total_billed
FROM claims
GROUP BY procedure_name, diagnosis_category
ORDER BY total_billed DESC
LIMIT 15;

-- Q6: denial rate by procedure
SELECT
    procedure_code,
    procedure_name,
    COUNT(*) AS n_claims,
    SUM(is_denied) AS n_denied,
    ROUND(100.0 * SUM(is_denied) / COUNT(*), 2) AS denial_rate_pct,
    ROUND(SUM(claim_amount), 2) AS total_billed
FROM claims
GROUP BY procedure_code, procedure_name
ORDER BY denial_rate_pct DESC;

-- Run this once to create the database
CREATE DATABASE IF NOT EXISTS financial_transactions_db;

-- After the Glue Crawler runs, it creates a table named "transactions"
-- (based on the S3 folder name). Quick check:
--   SELECT * FROM financial_transactions_db.transactions LIMIT 10;

-- If you ran the simulator on a new day and new partition folders appeared
-- in S3, run this to register them without re-running the crawler:
MSCK REPAIR TABLE financial_transactions_db.transactions;


-- Daily volume and revenue, grouped by currency to avoid mixing INR + USD
SELECT
    transaction_date,
    currency,
    COUNT(*)                          AS total_transactions,
    ROUND(SUM(transaction_amount), 2) AS total_amount,
    ROUND(AVG(transaction_amount), 2) AS avg_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY transaction_date, currency
ORDER BY transaction_date DESC, currency;


-- Success / failure rate per payment method (only settled transactions)
SELECT
    payment_method,
    transaction_status,
    COUNT(*)                                                                     AS cnt,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY payment_method), 2) AS pct
FROM financial_transactions_db.transactions
WHERE event_type = 'MODIFY'
GROUP BY payment_method, transaction_status
ORDER BY payment_method, transaction_status;


-- Top 10 merchants by revenue (only successful, settled transactions)
SELECT
    merchant_name,
    merchant_category,
    currency,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_revenue
FROM financial_transactions_db.transactions
WHERE transaction_status = 'success' AND event_type = 'MODIFY'
GROUP BY merchant_name, merchant_category, currency
ORDER BY total_revenue DESC
LIMIT 10;


-- Hourly pattern — useful to spot peak transaction hours
SELECT
    HOUR(FROM_ISO8601_TIMESTAMP(timestamp)) AS hour_of_day,
    COUNT(*)                                AS txn_count,
    ROUND(SUM(transaction_amount), 2)       AS total_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY HOUR(FROM_ISO8601_TIMESTAMP(timestamp))
ORDER BY hour_of_day;


-- City-wise breakdown, split by currency
SELECT
    city,
    currency,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_amount,
    ROUND(AVG(transaction_amount), 2) AS avg_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY city, currency
ORDER BY total_amount DESC;


-- CDC event split — how many INSERTs vs MODIFYs came through the pipeline
SELECT
    event_type,
    COUNT(*) AS event_count
FROM financial_transactions_db.transactions
GROUP BY event_type;


-- Revenue by merchant category (settled + successful only)
SELECT
    merchant_category,
    currency,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_revenue,
    ROUND(AVG(transaction_amount), 2) AS avg_ticket
FROM financial_transactions_db.transactions
WHERE transaction_status = 'success' AND event_type = 'MODIFY'
GROUP BY merchant_category, currency
ORDER BY total_revenue DESC;


-- Which merchants have the highest failure rate
SELECT
    merchant_name,
    COUNT(*) AS total,
    SUM(CASE WHEN transaction_status = 'failed' THEN 1 ELSE 0 END) AS failed,
    ROUND(SUM(CASE WHEN transaction_status = 'failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS fail_pct
FROM financial_transactions_db.transactions
WHERE event_type = 'MODIFY'
GROUP BY merchant_name
HAVING COUNT(*) >= 3
ORDER BY fail_pct DESC;


-- Transaction size distribution (micro / small / medium / large)
SELECT
    amount_category,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY amount_category
ORDER BY total_amount DESC;


-- Device type split — mobile vs web vs POS terminal
SELECT
    device_type,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_amount,
    ROUND(AVG(transaction_amount), 2) AS avg_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY device_type
ORDER BY txn_count DESC;


-- Currency breakdown
SELECT
    currency,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_amount
FROM financial_transactions_db.transactions
WHERE event_type = 'INSERT'
GROUP BY currency
ORDER BY txn_count DESC;


-- Top 10 highest-spending customers
SELECT
    customer_id,
    currency,
    COUNT(*)                          AS txn_count,
    ROUND(SUM(transaction_amount), 2) AS total_spent
FROM financial_transactions_db.transactions
WHERE transaction_status = 'success' AND event_type = 'MODIFY'
GROUP BY customer_id, currency
ORDER BY total_spent DESC
LIMIT 10;

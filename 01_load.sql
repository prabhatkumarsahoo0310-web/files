-- Zippto Night Owl | Step 1: create the database and load the raw files
-- BEFORE RUNNING: replace every C:/zippto-night-owl/ with your own folder path (use / not \).

SET GLOBAL local_infile = 1;

DROP DATABASE IF EXISTS zippto;
CREATE DATABASE zippto;
USE zippto;

-- Orders are loaded as plain text first, so no messy value is changed silently
CREATE TABLE raw_orders (
  order_id VARCHAR(20), customer_id VARCHAR(20), store_id VARCHAR(10), rider_id VARCHAR(10),
  city VARCHAR(20), created_at VARCHAR(25), source_system VARCHAR(15), status VARCHAR(15),
  gmv VARCHAR(15), discount VARCHAR(15), delivery_fee VARCHAR(15), promo_code VARCHAR(15),
  promised_minutes VARCHAR(10), delivered_minutes VARCHAR(10), is_test VARCHAR(10)
);
CREATE TABLE stores (store_id VARCHAR(10) PRIMARY KEY, city VARCHAR(20), night_enabled VARCHAR(10));
CREATE TABLE experiment (customer_id VARCHAR(20) PRIMARY KEY, experiment_group VARCHAR(20), assigned_at DATE);
CREATE TABLE rider_cost (hour_ist INT PRIMARY KEY, rider_cost DECIMAL(8,2));

-- Values copied from cost_sheet.json
CREATE TABLE cost_sheet (margin DECIMAL(5,2), packaging DECIMAL(8,2), night_store_cost DECIMAL(10,2));
INSERT INTO cost_sheet VALUES (0.22, 7.00, 2300.00);

LOAD DATA LOCAL INFILE 'C:/zippto-night-owl/data/orders.csv' INTO TABLE raw_orders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/zippto-night-owl/data/stores.csv' INTO TABLE stores
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/zippto-night-owl/data/experiment_assignment.csv' INTO TABLE experiment
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/zippto-night-owl/data/cost_rider_by_hour.csv' INTO TABLE rider_cost
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- Expected: 340249, 28, 42000, 24
SELECT (SELECT COUNT(*) FROM raw_orders) AS orders_rows,
       (SELECT COUNT(*) FROM stores)     AS store_rows,
       (SELECT COUNT(*) FROM experiment) AS experiment_rows,
       (SELECT COUNT(*) FROM rider_cost) AS rider_rows;

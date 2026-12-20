-- candidate key: customer_id (verify uniqueness; customer_unique_id repeats across orders)
CREATE TABLE IF NOT EXISTS raw.customers (
    customer_id              text,
    customer_unique_id       text,
    customer_zip_code_prefix text, -- identifier, not numeric
    customer_city            text,
    customer_state           text
);

-- candidate key: uncertain / none (zip_code_prefix has duplicate rows; no unique ID in CSV)
CREATE TABLE IF NOT EXISTS raw.geolocation (
    geolocation_zip_code_prefix text, -- identifier, not numeric
    geolocation_lat             double precision,
    geolocation_lng             double precision,
    geolocation_city            text,
    geolocation_state           text
);

-- candidate key: seller_id (verify uniqueness)
CREATE TABLE IF NOT EXISTS raw.sellers (
    seller_id              text,
    seller_zip_code_prefix text, -- identifier, not numeric
    seller_city            text,
    seller_state           text
);

-- candidate key: product_category_name (verify uniqueness)
CREATE TABLE IF NOT EXISTS raw.product_category_name_translation (
    product_category_name         text,
    product_category_name_english text
);

-- candidate key: product_id (verify uniqueness)
CREATE TABLE IF NOT EXISTS raw.products (
    product_id                 text,
    product_category_name      text,
    product_name_lenght        integer, -- misspelled in source CSV; kept as-is
    product_description_lenght integer, -- misspelled in source CSV; kept as-is
    product_photos_qty         integer, -- switch to numeric if COPY fails on decimal strings like 40.0
    product_weight_g           integer, -- switch to numeric if COPY fails on decimal strings like 40.0
    product_length_cm          integer, -- switch to numeric if COPY fails on decimal strings like 40.0
    product_height_cm          integer, -- switch to numeric if COPY fails on decimal strings like 40.0
    product_width_cm           integer  -- switch to numeric if COPY fails on decimal strings like 40.0
);

-- candidate key: order_id (verify uniqueness)
CREATE TABLE IF NOT EXISTS raw.orders (
    order_id                      text,
    customer_id                   text,
    order_status                  text,
    order_purchase_timestamp      timestamp, -- no timezone info in CSV
    order_approved_at             timestamp, -- no timezone info in CSV
    order_delivered_carrier_date  timestamp, -- no timezone info in CSV
    order_delivered_customer_date timestamp, -- no timezone info in CSV
    order_estimated_delivery_date timestamp  -- no timezone info in CSV
);

-- candidate key: (order_id, order_item_id) (verify composite uniqueness)
CREATE TABLE IF NOT EXISTS raw.order_items (
    order_id            text,
    order_item_id       integer,
    product_id          text,
    seller_id           text,
    shipping_limit_date timestamp,      -- no timezone info in CSV
    price               numeric(12, 2), -- exact decimal; avoids float rounding
    freight_value       numeric(12, 2)  -- exact decimal; avoids float rounding
);

-- candidate key: (order_id, payment_sequential) (verify composite uniqueness)
CREATE TABLE IF NOT EXISTS raw.order_payments (
    order_id             text,
    payment_sequential   integer,
    payment_type         text,
    payment_installments integer,
    payment_value        numeric(12, 2) -- exact decimal; avoids float rounding
);

-- candidate key: uncertain / (review_id, order_id) or review_id (duplicates observed in raw extracts)
CREATE TABLE IF NOT EXISTS raw.order_reviews (
    review_id               text,
    order_id                text,
    review_score            integer,
    review_comment_title    text, -- unbounded text to avoid truncation
    review_comment_message  text, -- unbounded text to avoid truncation
    review_creation_date    timestamp, -- no timezone info in CSV
    review_answer_timestamp timestamp  -- no timezone info in CSV
);
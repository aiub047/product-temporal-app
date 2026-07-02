CREATE TABLE product_run (
    run_id       VARCHAR2(100) PRIMARY KEY,
    run_week     DATE NOT NULL,
    status       VARCHAR2(50) NOT NULL,
    created_at   TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    updated_at   TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    completed_at TIMESTAMP NULL
);

CREATE TABLE product_run_item (
    run_id        VARCHAR2(100) NOT NULL,
    product_id    NUMBER(18) NOT NULL,
    status        VARCHAR2(50) NOT NULL,
    error_message CLOB NULL,
    attempt_count NUMBER(10) DEFAULT 0 NOT NULL,
    created_at    TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    updated_at    TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_product_run_item PRIMARY KEY (run_id, product_id),
    CONSTRAINT fk_product_run_item_run FOREIGN KEY (run_id)
        REFERENCES product_run (run_id)
);

CREATE TABLE product_details (
    run_id         VARCHAR2(100) NOT NULL,
    product_id     NUMBER(18) NOT NULL,
    name           VARCHAR2(255),
    sku            VARCHAR2(100),
    category       VARCHAR2(100),
    brand          VARCHAR2(100),
    description    VARCHAR2(1000),
    price          NUMBER(12, 2),
    currency       VARCHAR2(10),
    stock_quantity NUMBER(18),
    rating         NUMBER(4, 2),
    review_count   NUMBER(18),
    weight_kg      NUMBER(10, 3),
    tags_json      CLOB,
    supplier       VARCHAR2(255),
    release_date   DATE,
    active         NUMBER(1),
    raw_payload    CLOB,
    created_at     TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    updated_at     TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_product_details PRIMARY KEY (run_id, product_id),
    CONSTRAINT fk_product_details_item FOREIGN KEY (run_id, product_id)
        REFERENCES product_run_item (run_id, product_id)
);

CREATE INDEX idx_product_run_item_status
    ON product_run_item (run_id, status);


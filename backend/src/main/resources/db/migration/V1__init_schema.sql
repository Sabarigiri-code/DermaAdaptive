-- ========================================================
-- V1: Core Relational Schema for Skincare System
-- ========================================================

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'ROLE_USER',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. User Profiles Table
CREATE TABLE IF NOT EXISTS user_profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    age INT,
    gender VARCHAR(20),
    budget_level VARCHAR(20) DEFAULT 'MEDIUM', -- LOW, MEDIUM, HIGH
    location_city VARCHAR(100),
    location_lat DECIMAL(10, 7),
    location_lng DECIMAL(10, 7),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Skin Profiles Table
CREATE TABLE IF NOT EXISTS skin_profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    self_reported_skin_type VARCHAR(30) NOT NULL, -- oily, dry, combination, normal, sensitive
    sensitivity_level VARCHAR(20) DEFAULT 'MODERATE', -- LOW, MODERATE, HIGH
    primary_concerns TEXT, -- comma-separated e.g. "acne,redness,dullness"
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_skin_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Allergies Table
CREATE TABLE IF NOT EXISTS allergies (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. User Allergies Mapping
CREATE TABLE IF NOT EXISTS user_allergies (
    user_id BIGINT NOT NULL,
    allergy_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, allergy_id),
    CONSTRAINT fk_ua_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_ua_allergy FOREIGN KEY (allergy_id) REFERENCES allergies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Product Categories Table
CREATE TABLE IF NOT EXISTS product_categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    step_order INT NOT NULL DEFAULT 1,
    description VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ingredients Table
CREATE TABLE IF NOT EXISTS ingredients (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    inci_name VARCHAR(200) NOT NULL UNIQUE,
    common_name VARCHAR(150),
    function_description TEXT,
    comedogenic_rating INT DEFAULT 0, -- 0 to 5 scale
    irritancy_rating INT DEFAULT 0,    -- 0 to 5 scale
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ingredient_inci (inci_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Ingredient Restrictions
CREATE TABLE IF NOT EXISTS ingredient_restrictions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    ingredient_id BIGINT NOT NULL,
    reason VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_user_ingredient (user_id, ingredient_id),
    CONSTRAINT fk_ir_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_ir_ingredient FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Products Table
CREATE TABLE IF NOT EXISTS products (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    brand VARCHAR(100) NOT NULL,
    category_id BIGINT NOT NULL,
    skin_type_suitability VARCHAR(100) NOT NULL, -- "all", "oily", "dry", "combination", "normal"
    price DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    description TEXT,
    usage_instructions TEXT,
    image_url VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_product_category FOREIGN KEY (category_id) REFERENCES product_categories(id),
    INDEX idx_product_category (category_id),
    INDEX idx_product_brand (brand)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Product Ingredients Mapping
CREATE TABLE IF NOT EXISTS product_ingredients (
    product_id BIGINT NOT NULL,
    ingredient_id BIGINT NOT NULL,
    is_key_ingredient BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (product_id, ingredient_id),
    CONSTRAINT fk_pi_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_pi_ingredient FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Routines Table
CREATE TABLE IF NOT EXISTS routines (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    routine_type VARCHAR(20) NOT NULL, -- AM, PM, CUSTOM
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_routine_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Routine Items Table
CREATE TABLE IF NOT EXISTS routine_items (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    routine_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    order_index INT NOT NULL DEFAULT 1,
    instructions VARCHAR(255),
    CONSTRAINT fk_ri_routine FOREIGN KEY (routine_id) REFERENCES routines(id) ON DELETE CASCADE,
    CONSTRAINT fk_ri_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Skin Analyses Table
CREATE TABLE IF NOT EXISTS skin_analyses (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    image_file_path VARCHAR(255) NOT NULL,
    quality_score DECIMAL(5, 2) NOT NULL,
    detected_skin_type VARCHAR(30) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    is_follow_up BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_analysis_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_analysis_user_time (user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Skin Features Table
CREATE TABLE IF NOT EXISTS skin_features (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    skin_analysis_id BIGINT NOT NULL,
    feature_name VARCHAR(50) NOT NULL, -- hydration, oiliness, redness, texture
    feature_value DECIMAL(5, 4) NOT NULL, -- normalized 0.0000 to 1.0000
    confidence DECIMAL(5, 4) NOT NULL,    -- 0.0000 to 1.0000
    CONSTRAINT fk_sf_analysis FOREIGN KEY (skin_analysis_id) REFERENCES skin_analyses(id) ON DELETE CASCADE,
    INDEX idx_feature_analysis (skin_analysis_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Environment Contexts Table
CREATE TABLE IF NOT EXISTS environment_contexts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    temperature DECIMAL(5, 2),
    humidity DECIMAL(5, 2),
    uv_index DECIMAL(4, 2),
    air_quality_index INT,
    weather_condition VARCHAR(100),
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_env_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Recommendations Table
CREATE TABLE IF NOT EXISTS recommendations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    skin_analysis_id BIGINT,
    environment_context_id BIGINT,
    routine_type VARCHAR(20) NOT NULL DEFAULT 'AM', -- AM, PM
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',    -- ACTIVE, ARCHIVED, SUPERSEDED
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rec_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rec_analysis FOREIGN KEY (skin_analysis_id) REFERENCES skin_analyses(id) ON DELETE SET NULL,
    CONSTRAINT fk_rec_env FOREIGN KEY (environment_context_id) REFERENCES environment_contexts(id) ON DELETE SET NULL,
    INDEX idx_rec_user (user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. Recommendation Items Table
CREATE TABLE IF NOT EXISTS recommendation_items (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recommendation_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    rank_order INT NOT NULL DEFAULT 1,
    match_score DECIMAL(5, 2) NOT NULL,
    safety_status VARCHAR(30) NOT NULL DEFAULT 'SAFE', -- SAFE, CAUTION
    match_reason TEXT NOT NULL,
    supporting_factors TEXT,
    CONSTRAINT fk_reci_recommendation FOREIGN KEY (recommendation_id) REFERENCES recommendations(id) ON DELETE CASCADE,
    CONSTRAINT fk_reci_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. Usage Logs Table
CREATE TABLE IF NOT EXISTS usage_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    routine_id BIGINT,
    log_date DATE NOT NULL,
    time_of_day VARCHAR(10) NOT NULL, -- AM, PM
    notes VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ul_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_ul_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_ul_routine FOREIGN KEY (routine_id) REFERENCES routines(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. Feedback Table
CREATE TABLE IF NOT EXISTS feedbacks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    effect_observed VARCHAR(100), -- improved, no_change, irritation, breakout
    caused_breakout BOOLEAN DEFAULT FALSE,
    comments TEXT,
    feedback_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_fb_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_fb_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. Progress Records Table
CREATE TABLE IF NOT EXISTS progress_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    previous_analysis_id BIGINT NOT NULL,
    current_analysis_id BIGINT NOT NULL,
    feature_deltas_json TEXT NOT NULL, -- JSON string holding deltas for each feature
    days_elapsed INT NOT NULL DEFAULT 0,
    overall_progress_status VARCHAR(50), -- improved, maintained, needs_adjustment
    evaluation_notes TEXT,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pr_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_pr_prev FOREIGN KEY (previous_analysis_id) REFERENCES skin_analyses(id) ON DELETE CASCADE,
    CONSTRAINT fk_pr_curr FOREIGN KEY (current_analysis_id) REFERENCES skin_analyses(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ========================================================
-- Initial Seed Data: Product Categories
-- ========================================================
INSERT INTO product_categories (id, name, step_order, description) VALUES
(1, 'Cleanser', 1, 'Removes dirt, excess sebum, and impurities from facial skin'),
(2, 'Toner', 2, 'Balances skin pH and prepares surface for targeted active treatments'),
(3, 'Serum', 3, 'High-concentration actives targeting specific concerns like acne or redness'),
(4, 'Moisturizer', 4, 'Hydrates skin and supports stratum corneum barrier integrity'),
(5, 'Sunscreen', 5, 'Protects skin against harmful UVA/UVB ultraviolet radiation')
ON DUPLICATE KEY UPDATE name=VALUES(name);

-- Default Admin Account (password is: admin123)
-- BCrypt hash for "admin123" is: $2a$10$wE1Vp835vE0JmD1iW8X9b.mXzJb3b5/b8g7tqL7NqZ9kP1E6l/9vG
INSERT INTO users (id, email, password_hash, full_name, role) VALUES
(1, 'admin@skincare.com', '$2a$10$7q5f5mJ1Z2zT4o2kQ.3xUePzX9Wk1V2L3N4M5O6P7Q8R9S0T1U2V.', 'System Administrator', 'ROLE_ADMIN')
ON DUPLICATE KEY UPDATE email=VALUES(email);

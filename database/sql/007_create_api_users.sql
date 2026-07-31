-- RetailIQ — API authentication table (Sprint 7)
--
-- Deliberately separate from dim_employee / dim_customer: those are
-- warehouse dimensions (business entities the warehouse tracks for
-- analytics), not application login accounts. Conflating "a customer we've
-- sold to" with "someone who can log into the admin API" would be modeling
-- two unrelated concepts as one just because they happen to share a name.

SET search_path TO retailiq;

CREATE TABLE IF NOT EXISTS app_users (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email            VARCHAR(255) NOT NULL UNIQUE,
    hashed_password  VARCHAR(255) NOT NULL,
    full_name        VARCHAR(150) NOT NULL,
    role             VARCHAR(20)  NOT NULL DEFAULT 'staff' CHECK (role IN ('staff', 'admin')),
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE app_users IS
    'API login accounts (Sprint 7 JWT auth). Not a warehouse dimension — application access control only.';
COMMENT ON COLUMN app_users.hashed_password IS
    'bcrypt hash (api/core/security.py) — the plaintext password is never stored or logged.';
COMMENT ON COLUMN app_users.role IS
    'staff: read + write access. admin: staff permissions plus destructive operations (e.g. DELETE endpoints).';

-- The application no longer records a single payer for an expense.
-- Run this once against existing PostgreSQL databases before creating expenses.
ALTER TABLE expenses ALTER COLUMN paid_by DROP NOT NULL;

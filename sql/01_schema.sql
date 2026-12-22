-- PostgreSQL. Star schema: one fact table, three dimensions.
DROP SCHEMA IF EXISTS rbi CASCADE; CREATE SCHEMA rbi; SET search_path = rbi;
CREATE TABLE dim_month (month_key char(7) PRIMARY KEY, month_date date NOT NULL UNIQUE, fiscal_year text NOT NULL);
CREATE TABLE dim_bank  (bank text PRIMARY KEY, bank_group text NOT NULL);
CREATE TABLE dim_ban   (bank text PRIMARY KEY REFERENCES dim_bank, ban_start date, ban_lifted date, first_month char(7), last_full_month char(7), last_pre_month char(7), reason text, source_url text);
CREATE TABLE fact_cards (
  month_key char(7) REFERENCES dim_month, bank text REFERENCES dim_bank,
  cards bigint NOT NULL CHECK (cards >= 0), spend_cr numeric NOT NULL CHECK (spend_cr >= 0), txns bigint NOT NULL,
  pos_cr numeric, online_cr numeric, cash_cr numeric, PRIMARY KEY (month_key, bank));

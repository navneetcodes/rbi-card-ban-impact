SET search_path = rbi;
-- 1. Monthly KPIs: share, growth, spend per card, ticket size, rank
CREATE OR REPLACE VIEW v_kpi AS
SELECT f.month_key, m.month_date, f.bank, f.cards, f.spend_cr, f.txns,
  100.0 * f.cards    / SUM(f.cards)    OVER mth AS card_share_pct,
  100.0 * f.spend_cr / SUM(f.spend_cr) OVER mth AS spend_share_pct,
  f.spend_cr * 1e7 / NULLIF(f.cards, 0) AS spend_per_card,
  f.spend_cr * 1e7 / NULLIF(f.txns, 0)  AS avg_ticket,
  f.txns::numeric  / NULLIF(f.cards, 0) AS txns_per_card,
  CASE WHEN f.month_key >= '2022-03' THEN 100.0 * f.online_cr / NULLIF(f.spend_cr, 0) END AS online_pct,
  f.cards - LAG(f.cards) OVER bk AS net_adds,
  100.0 * (f.cards::numeric / NULLIF(LAG(f.cards) OVER bk, 0) - 1) AS card_growth_pct,
  RANK() OVER (PARTITION BY f.month_key ORDER BY f.spend_cr DESC) AS spend_rank
FROM fact_cards f JOIN dim_month m USING (month_key)
WINDOW mth AS (PARTITION BY f.month_key), bk AS (PARTITION BY f.bank ORDER BY f.month_key);

-- 2. Market concentration (HHI, 0-10,000)
CREATE OR REPLACE VIEW v_market AS
SELECT month_key, SUM(cards) cards, SUM(spend_cr) spend_cr, SUM(spend_cr) * 1e7 / SUM(cards) spend_per_card,
       SUM(spend_share_pct ^ 2) AS hhi_spend, SUM(card_share_pct ^ 2) AS hhi_cards
FROM v_kpi GROUP BY month_key;

-- 3. Who gained while a bank was banned: change in card share, and gain vs "fair share"
--    fair share = the banned bank's lost share split in proportion to rivals' size before the ban
CREATE OR REPLACE VIEW v_winners AS
WITH s AS (
  SELECT b.bank AS banned_bank, k.bank,
    MAX(k.card_share_pct)  FILTER (WHERE k.month_key = b.last_pre_month)  AS share_before,
    MAX(k.card_share_pct)  FILTER (WHERE k.month_key = b.last_full_month) AS share_end,
    MAX(k.cards) FILTER (WHERE k.month_key = b.last_full_month) - MAX(k.cards) FILTER (WHERE k.month_key = b.last_pre_month) AS cards_added
  FROM dim_ban b JOIN v_kpi k ON k.month_key IN (b.last_pre_month, b.last_full_month)
  GROUP BY 1, 2),
l AS (SELECT banned_bank, share_before - share_end AS lost, share_before AS own FROM s WHERE bank = banned_bank)
SELECT s.*, s.share_end - s.share_before AS share_change_pp,
  CASE WHEN s.bank = s.banned_bank THEN NULL ELSE l.lost * s.share_before / (100 - l.own) END AS fair_share_pp
FROM s JOIN l USING (banned_bank);

-- 4. Before / during / after scorecard, equal-length windows around each ban
CREATE OR REPLACE VIEW v_phases AS
WITH w AS (
  SELECT b.bank, k.*, (EXTRACT(YEAR FROM AGE(k.month_date, to_date(b.first_month,'YYYY-MM'))) * 12 + EXTRACT(MONTH FROM AGE(k.month_date, to_date(b.first_month,'YYYY-MM'))))::int AS t,
    (EXTRACT(YEAR FROM AGE(to_date(b.last_full_month,'YYYY-MM'), to_date(b.first_month,'YYYY-MM'))) * 12 + EXTRACT(MONTH FROM AGE(to_date(b.last_full_month,'YYYY-MM'), to_date(b.first_month,'YYYY-MM'))) + 1)::int AS n
  FROM dim_ban b JOIN (SELECT bank AS kbank, month_date, net_adds, card_share_pct, spend_share_pct, spend_per_card FROM v_kpi) k ON k.kbank = b.bank)
SELECT bank, CASE WHEN t < 0 THEN '1 before' WHEN t < n THEN '2 during' ELSE '3 after' END AS phase, COUNT(*) AS months,
  AVG(net_adds) AS avg_net_adds, AVG(card_share_pct) AS card_share_pct, AVG(spend_share_pct) AS spend_share_pct, AVG(spend_per_card) AS spend_per_card
FROM w WHERE t >= -n AND t < 2 * n GROUP BY 1, 2;

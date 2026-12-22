# Build the Power BI report
The `.pbix` has to be made in Power BI Desktop. The data, measures and theme are ready. The DAX has not been run in Power BI yet.

1. **Get data > Text/CSV:** load all files in `powerbi/data`. Set every `month_date` and `dim_month[month_date]` to Date.
2. **Relationships** (one-to-many, single direction): `dim_month[month_date]` to `fact_cards` and `fact_no_ban_path`; `dim_bank[bank]` to `fact_cards`, `fact_no_ban_path`, `fact_impact` and `fact_winners`; `dim_bank[bank]` to `dim_ban` is one-to-one.
3. **Mark `dim_month` as the date table.** Sort `month_name` by `month_sort`.
4. **View > Themes > Browse:** pick `theme.json`. Add the measures from `measures.dax`.
5. Build the pages:

| Page | Visuals |
|---|---|
| Ban impact | Slicers: `dim_bank[bank]`, `fact_no_ban_path[outcome]` and `fact_impact[outcome]` (keep both outcomes the same). Cards: Effect %, Effect Range, Loss. Line chart: Actual and No-ban Path by month |
| Who gained | Slicer: `fact_winners[banned_bank]`. Bar chart: Share Change pp by bank, with Fair Share pp in the tooltip |
| Recovery | Line chart: Gap % by month, legend `outcome`, filtered to phase = ban or after |
| Market | Line chart: Spend Share % by month and bank. Table: Cards, Card Share %, Spend per Card, Online % |

**Check:** with HDFC Bank and cards selected, Effect % must read −6.4%. HDFC's cards for March 2026 must read 26,312,515.

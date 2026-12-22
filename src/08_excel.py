"""Excel scenario model with live formulas."""
import os, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import LineChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); r = lambda n: pd.read_csv(f"{ROOT}/outputs/{n}.csv")
A = "Arial"; B = Font(name=A, bold=True); N = Font(name=A); BL = Font(name=A, color="0000FF"); GR = Font(name=A, color="008000"); H = Font(name=A, bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor="1F3A5F"); Y = PatternFill("solid", fgColor="FFFF00"); G = Font(name=A, italic=True, color="666666", size=9)
thin = Border(bottom=Side(style="thin", color="D9D9D9"))
wb = Workbook(); s = wb.active; s.title = "Scenario"
def put(ws, c, v, f=N, nf=None, fill=None, wrap=False):
    x = ws[c]; x.value = v; x.font = f
    if nf: x.number_format = nf
    if fill: x.fill = fill
    if wrap: x.alignment = Alignment(wrap_text=True, vertical="top")
def head(ws, row, vals, c0=1):
    for i, v in enumerate(vals): put(ws, f"{L(c0+i)}{row}", v, H, fill=HF); ws[f"{L(c0+i)}{row}"].alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i == 0 else "right")
put(s, "A1", "What could a card-issuance ban cost a bank?", Font(name=A, bold=True, size=16))
put(s, "A2", "Change the yellow cells. Everything else recalculates. Speeds and recovery come from the HDFC and Kotak estimates on the Evidence sheet.", G)
head(s, 4, ["Inputs", "Value", "Where it comes from"])
mk = pd.read_csv(f"{ROOT}/outputs/sql_market.csv").set_index("month_key"); g = (mk.cards["2026-10"] / mk.cards["2025-10"]) ** (1 / 12) - 1; spc = mk.spend_cr["2025-11":"2026-10"].sum() * 1e7 / mk.cards["2025-11":"2026-10"].sum()
rows = [("Bank like...", "Kotak Mahindra", None, "Pick HDFC Bank or Kotak Mahindra. Sets how fast the damage builds and how it recovers."),
 ("Cards when the ban starts (lakh)", 50, '#,##0.0', "Example size. Replace with your bank's figure from the Data sheet."),
 ("Ban length (months)", 9, '0', "Example. HDFC's ban had 8 full months and Kotak's had 9. Use 1 to 24."),
 ("Normal card growth per month", round(g, 5), '0.00%', "Market average, Oct 2025 to Oct 2026, from RBI data."),
 ("Spending per card per month (₹)", round(spc, -1), '#,##0', "Market average, Nov 2025 to Oct 2026, from RBI data."),
 ("Net revenue per ₹100 spent (₹)", 1.0, '0.00', "ASSUMPTION, not from data. Replace with the bank's own figure."),
 ("Yearly fee and interest income per card (₹)", 2000, '#,##0', "ASSUMPTION, not from data. Replace with the bank's own figure.")]
for i, (a, v, nf, w) in enumerate(rows, 5): put(s, f"A{i}", a); put(s, f"B{i}", v, BL, nf, Y); put(s, f"C{i}", w, G); s[f"B{i}"].alignment = Alignment(horizontal="right")
dv = DataValidation(type="list", formula1='"HDFC Bank,Kotak Mahindra"', allow_blank=False); s.add_data_validation(dv); dv.add("B5")
dv2 = DataValidation(type="whole", operator="between", formula1="1", formula2="24"); s.add_data_validation(dv2); dv2.add("B7")
put(s, "A12", "Monthly damage while banned"); put(s, "B12", "=INDEX(Evidence!$C$5:$C$6,MATCH(B5,Evidence!$A$5:$A$6,0))", GR, '0.00%'); put(s, "C12", "Speed at which cards fell behind the no-ban path", G)
put(s, "A13", "Months to close the gap (0 = doesn't close)"); put(s, "B13", "=INDEX(Evidence!$D$5:$D$6,MATCH(B5,Evidence!$A$5:$A$6,0))", GR, '0'); put(s, "C13", "HDFC's card count took about 8 months. Kotak's hadn't closed after 20.", G)
head(s, 15, ["Results over 36 months", "Value"])
res = [("Gap in cards when the ban ends", "=INDEX($I$6:$I$41,$B$7)", '0.0%'), ("Cards missing when the ban ends (lakh)", "=INDEX($K$6:$K$41,$B$7)", '#,##0.0'), ("Cards missing at month 36 (lakh)", "=K41", '#,##0.0;(#,##0.0);"-"'),
 ("Spending lost, 36 months (₹ crore)", "=SUM(L6:L41)", '#,##0'), ("Revenue lost, 36 months (₹ crore)", "=SUM(M6:M41)", '#,##0'), ("Share of that lost after the ban ended", '=IF(SUM(M6:M41)=0,0,SUMIF(F6:F41,">"&B7,M6:M41)/SUM(M6:M41))', '0%')]
for i, (a, f, nf) in enumerate(res, 16): put(s, f"A{i}", a, B); put(s, f"B{i}", f, B, nf)
head(s, 23, ["If the ban lasts...", "Gap at end", "Cards missing at end (lakh)"]); 
for i, m in enumerate([3, 6, 9, 12, 18], 24): put(s, f"A{i}", m, BL, '0" months"'); s[f"A{i}"].alignment = Alignment(horizontal="left"); put(s, f"B{i}", f"=1-(1-$B$12)^A{i}", N, '0.0%'); put(s, f"C{i}", f"=$B$6*(1+$B$8)^A{i}*B{i}", N, '#,##0.0')
head(s, 5, ["Month", "Phase", "Cards without ban (lakh)", "Gap", "Cards with ban (lakh)", "Cards missing (lakh)", "Spending lost (₹ cr)", "Revenue lost (₹ cr)"], 6)
for k in range(1, 37):
    q = k + 5; put(s, f"F{q}", k); put(s, f"G{q}", f'=IF(F{q}<=$B$7,"Ban","After")'); put(s, f"H{q}", f"=$B$6*(1+$B$8)^F{q}", N, '#,##0.0')
    put(s, f"I{q}", f"=IF(F{q}<=$B$7,1-(1-$B$12)^F{q},(1-(1-$B$12)^$B$7)*IF($B$13=0,1,MAX(0,1-(F{q}-$B$7)/$B$13)))", N, '0.0%;-0.0%;"-"')
    put(s, f"J{q}", f"=H{q}*(1-I{q})", N, '#,##0.0'); put(s, f"K{q}", f"=H{q}-J{q}", N, '#,##0.0;(#,##0.0);"-"'); put(s, f"L{q}", f"=K{q}*100000*$B$9/10000000", N, '#,##0;(#,##0);"-"'); put(s, f"M{q}", f"=L{q}*$B$10/100+K{q}*100000*$B$11/12/10000000", N, '#,##0.0;(#,##0.0);"-"')
for c, w in zip("ABCDEFGHIJKLM", [44, 18, 58, 3, 3, 8, 9, 13, 9, 13, 12, 13, 13]): s.column_dimensions[c].width = w
s.row_dimensions[5].height = 32; s.freeze_panes = "A4"
c = LineChart(); c.title = "Cards with and without a ban (lakh)"; c.height, c.width = 8.5, 20; c.add_data(Reference(s, min_col=8, min_row=5, max_row=41), titles_from_data=True); c.add_data(Reference(s, min_col=10, min_row=5, max_row=41), titles_from_data=True); c.set_categories(Reference(s, min_col=6, min_row=6, max_row=41))
c.series[0].graphicalProperties.line.solidFill = "999999"; c.series[0].graphicalProperties.line.dashStyle = "dash"; c.series[1].graphicalProperties.line.solidFill = "257DE0"
for x in c.series: x.smooth = False
c.roundedCorners = False; c.legend.position = "b"; c.legend.overlay = False; c.title.overlay = False; c.x_axis.delete = c.y_axis.delete = False; c.x_axis.title = "Months since the ban began"; c.x_axis.title.overlay = False; c.y_axis.number_format = '0'; c.x_axis.tickLblSkip = 3; s.add_chart(c, "A31")
# Evidence
e = r("estimates"); e = e[e.headline]; v = wb.create_sheet("Evidence"); put(v, "A1", "Estimated effects behind the scenario", Font(name=A, bold=True, size=14)); put(v, "A2", "Source: RBI monthly bank-wise card statistics, own analysis. Method in the project README.", G)
head(v, 4, ["Bank", "Cards effect at end of ban", "Monthly damage", "Months to close gap", "Full months of ban"])
for i, (b, rec, n) in enumerate([("HDFC Bank", 8, 8), ("Kotak Mahindra", 0, 9)], 5):
    put(v, f"A{i}", b); put(v, f"B{i}", f"=INDEX($C$11:$C$16,MATCH(A{i}&\" cards\",$A$11:$A$16&\" \"&$B$11:$B$16,0))/100"); 
    x = e[(e.event == b) & (e.outcome == "cards")].index[0]; k = list(e.index).index(x) + 11; put(v, f"B{i}", f"=C{k}", N, '0.0%'); put(v, f"C{i}", f"=1-(1+B{i})^(1/E{i})", N, '0.00%'); put(v, f"D{i}", rec, BL, '0'); put(v, f"E{i}", n, BL, '0')
head(v, 10, ["Bank", "Measure", "Effect", "90% low", "90% high", "Cards (lakh) or spending (₹ cr) lost", "Typical false effect on unbanned banks", "p-value", "Verdict"])
verdict = {"HDFC Bank": "Direction holds in re-runs; not significant at 10%", "Kotak Mahindra": "Direction holds in re-runs; not significant at 10%", "American Express": "Unreliable: fails the fake-date test"}
for i, (_, q) in enumerate(e.iterrows(), 11):
    for c, val, nf in zip("ABCDEFGHI", [q.event, q.outcome, q.effect_pct / 100, q.lo90 / 100, q.hi90 / 100, q.loss_level / (1e5 if q.outcome == "cards" else 1), q.placebo_rmse_pct / 100, q.p_rank, verdict[q.event]], [None, None, '0.0%', '0.0%', '0.0%', '#,##0.0', '0.0%', '0.00', None]): put(v, f"{c}{i}", val, BL if nf else N, nf)
for c, w in zip("ABCDEFGHI", [20, 26, 16, 18, 18, 22, 22, 10, 50]): v.column_dimensions[c].width = w
v.row_dimensions[10].height = 45
# Data
d = wb.create_sheet("Data"); k = pd.read_csv(f"{ROOT}/outputs/sql_kpi.csv"); k = k[(k.bank != "Others") & (k.month_key >= "2018-01")]
head(d, 1, ["Month", "Bank", "Cards (lakh)", "Spending (₹ cr)", "Share of cards", "Share of spending", "Spending per card (₹)"])
for i, q in enumerate(k.itertuples(), 2):
    for c, val, nf in zip("ABCDEFG", [q.month_key, q.bank, q.cards / 1e5, q.spend_cr, q.card_share_pct / 100, q.spend_share_pct / 100, None if pd.isna(q.spend_per_card) else q.spend_per_card], [None, None, '#,##0.00', '#,##0.0', '0.0%', '0.0%', '#,##0']): put(d, f"{c}{i}", val, N, nf)
d.freeze_panes = "A2"; d.auto_filter.ref = f"A1:G{len(k)+1}"
for c, w in zip("ABCDEFG", [10, 24, 14, 16, 15, 17, 20]): d.column_dimensions[c].width = w
wb.save(f"{ROOT}/outputs/RBI_card_ban_scenario_model.xlsx")

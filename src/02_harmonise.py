"""Harmonise bank names, roll merged banks into their successor, flag data problems."""
import os, pandas as pd, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ["cards","atm_vol","atm_val","pos_vol","pos_val","onl_vol","onl_val","oth_vol","oth_val"]
# published name -> (short name). Merged banks are carried back into the successor for the whole period,
# so a merger never looks like organic growth. Citi's consumer cards moved to Axis in Mar 2023.
RULES = [("AMERICAN EXPRESS","American Express"),("AXIS","Axis + Citi"),("CITI","Axis + Citi"),("HDFC","HDFC Bank"),
 ("ICICI","ICICI Bank"),("STATE BANK OF INDIA","SBI Card"),("KOTAK","Kotak Mahindra"),("ING VYSYA","Kotak Mahindra"),
 ("INDUSIND","IndusInd Bank"),("RATNAKAR","RBL Bank"),("RBL","RBL Bank"),("YES BANK","Yes Bank"),
 ("STANDARD CHARTERED","Standard Chartered"),("HONGKONG","HSBC"),("HSBC","HSBC"),("IDFC","IDFC First"),
 ("AU SMALL","AU Small Finance"),("FEDERAL","Federal Bank"),("SOUTH INDIAN","South Indian Bank"),("SBM","SBM India"),("DBS","DBS India"),
 ("BANK OF BARODA","Bank of Baroda"),("VIJAYA","Bank of Baroda"),("DENA","Bank of Baroda"),
 ("PUNJAB NATIONAL","Punjab National Bank"),("ORIENTAL","Punjab National Bank"),("UNITED BANK","Punjab National Bank"),
 ("UNION BANK","Union Bank"),("ANDHRA","Union Bank"),("CORPORATION BANK","Union Bank"),
 ("CANARA","Canara Bank"),("SYNDICATE","Canara Bank"),("INDIAN OVERSEAS","Indian Overseas Bank"),
 ("INDIAN BANK","Indian Bank"),("ALLAHABAD","Indian Bank"),("BANK OF INDIA","Bank of India"),
 ("IDBI","IDBI Bank"),("JAMMU","J&K Bank"),("SLICE","Slice SFB"),("NORTH EAST SMALL","Slice SFB")]
def short(n):
    if n.startswith("STATE BANK OF INDIA"): return "SBI Card"
    if n.startswith("CENTRAL BANK OF INDIA"): return "Others"
    if n.startswith("AMERICAN EXPRESS"): return "American Express"
    for k, v in RULES:
        if n.startswith(k): return v
    return "Others"
d = pd.read_csv(f"{ROOT}/data/processed/panel_raw_names.csv")
d["bank"] = d.bank_raw.map(short)
d[["bank_raw","bank"]].drop_duplicates().sort_values(["bank","bank_raw"]).to_csv(f"{ROOT}/data/processed/bank_name_map.csv", index=False)
p = d.groupby(["month","bank"])[F].sum().reset_index()
p["spend_cr"] = p[["pos_val","onl_val","oth_val"]].sum(axis=1)   # purchase spend, excludes ATM cash
p["txns"] = p[["pos_vol","onl_vol","oth_vol"]].sum(axis=1)
p["split_available"] = p.month >= "2022-03"
p = p.rename(columns={"pos_val":"pos_cr","onl_val":"online_cr","oth_val":"other_cr","atm_val":"cash_cr"})
p.to_csv(f"{ROOT}/data/processed/panel.csv", index=False)
if __name__ == "__main__":
    t = p.groupby("month")[["cards","spend_cr","txns","other_cr"]].sum()
    print(t.loc["2021-10":"2022-08"].round(0))
    q = p[(p.bank!="Others") & (p.month>="2018-01")].sort_values(["bank","month"]).copy()
    g = q.groupby("bank")
    q["dc"] = g.cards.pct_change()*100
    tot = t.spend_cr.pct_change()*100
    q["ds"] = g.spend_cr.pct_change()*100 - q.month.map(tot)
    q["spc"]=q.spend_cr*1e7/q.cards
    print("Card jumps >7% (bank >1 lakh):"); print(q[(q.dc.abs()>7)&(q.cards>1e5)&~q.bank.isin(["IDFC First","AU Small Finance","Federal Bank","South Indian Bank","Slice SFB","SBM India"])][["month","bank","cards","dc"]].round(1).to_string(index=False))
    print("Spend jumps vs market >30pp:"); print(q[(q.ds.abs()>30)&(q.cards>1e5)&~q.bank.isin(["IDFC First","AU Small Finance","Federal Bank","South Indian Bank","Slice SFB","SBM India"])][["month","bank","spend_cr","ds","spc"]].round(1).to_string(index=False))

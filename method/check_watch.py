"""Small independent checks of the financial statement cutoffs and Q4 arithmetic."""
from datetime import date
from pathlib import Path
import sys
from watch import filings, fundamentals, quarter

def pair(sales, op, unit="KRW"):
    return dict(sales=(unit,*sales),op=(unit,*op))

q3 = ("20221114000001",pair((105,100,330,300),(12,9,30,25)))
fy = ("20230315000001",pair((485,425,None,None),(60,45,None,None)))
q1 = ("20230515000001",pair((115,90,115,90),(25,21,25,21)))
base = {2022*4+2:q3,2022*4+3:fy}
derived = quarter(base,2022*4+3)
assert derived["growth"]==24 and derived["prior"]==16 and derived["growing"] and derived["better"]
assert abs(derived["margin"]-100*30/155)<1e-10
assert quarter({2022*4+3:fy},2022*4+3) is None
assert quarter({**base,2022*4+3:(fy[0],pair((485,425,None,None),(60,45,None,None),"USD"))},2022*4+3) is None
records = [(2022*4+2,*q3),(2022*4+3,*fy),(2023*4,*q1)]
assert fundamentals(records,date(2023,3,15),1) is None
assert fundamentals(records,date(2023,5,15),1)["period"]=="2022Q4"
assert fundamentals(records,date(2023,5,16),1)["period"]=="2023Q1"
assert fundamentals(records,date(2023,5,16),7)["period"]=="2022Q4"
assert fundamentals(records,date(2023,11,30),1) is None

root=Path(sys.argv[1])
a=fundamentals(filings(root,"003230"),date(2024,1,31),1)
assert a["receipt"]=="20231114000409" and a["previous"]=="20230811002363"
assert abs(a["g1"]-100*(285360760301/255327674055-1))<1e-8
assert abs(a["g2"]-100*(335246630561/211532850123-1))<1e-8
assert fundamentals(filings(root,"298050"),date(2019,10,31),1) is None
print("OK Q4 subtraction, missing periods, conflicting units, release lags and two named cases")

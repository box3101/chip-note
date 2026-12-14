"""Synthetic ledger tests. No prices, credentials or orders outside this process."""
from pathlib import Path
from math import isclose
from datetime import date,timedelta

assert Path(__file__).with_name("capital.py").exists(), "Missing shared-cash simulator"
from capital import simulate

dates=[(date(2020,1,1)+timedelta(days=i)).isoformat() for i in range(74)]
def case(code,start=0,confirm=1):
    return dict(code=code,origin=dates[start],daily=dates[start],confirm=dates[confirm],
                weekly=dates[start],expiry=dates[10])
def test(prices,events,mode="daily",exit_mode="hold",fee=0):
    return simulate(dates,{k:dict(zip(dates,v)) for k,v in prices.items()},events,mode,exit_mode,fee,initial=10000)

p=[(49,49),(49,49),(31,40)]+[(38,38)]*71
a=test({"X":p},[case("X")],"split",fee=.001)
t=a["ledger"][0]
assert [x["qty"] for x in t["fills"]]==[10,16]
assert a["cash"][:3]==[10000,9509.51,9013.014]
assert a["nav"][2]==10053.014 and isclose(a["nav"][-1],10000.026,abs_tol=.0001)
assert t["end"]==dates[63] and t["held"]==63 and t["reason"]=="hold"
assert isclose(t["ret"],100*.026/986.986,abs_tol=.00001)
b=test({"X":p},[case("X",confirm=0)],"split")
assert len(b["ledger"][0]["fills"])==1 and b["ledger"][0]["fills"][0]["qty"]==20
c=test({"X":p},[case("X"),case("X",3,4)])
assert len(c["ledger"])==1 and c["skip"]["duplicate"]==1
# Opening sale proceeds cannot fund another purchase in the same auction.
stopped=[(100,100),(100,89),(70,75)]+[(90,90)]*71
a=test({str(i):stopped for i in range(11)},[case(str(i)) for i in range(10)]+[case("10",1,2)],exit_mode="stop")
assert len(a["ledger"])==10 and a["nav"][-1]==7000 and sum(a["skip"].values())==1
assert all(x["end"]==dates[2] for x in a["ledger"])
b=test({"X":stopped},[case("X")],"split","stop")
assert len(b["ledger"][0]["fills"])==1 and b["nav"][-1]==10000-5*(100-70)
last=test({"X":[(100,100)]*74},[case("X",confirm=10)],"split")
assert len(last["ledger"][0]["fills"])==2
# Exit after the trigger, including a simulated halt and a gap.
p=[(100,100),(100,125),(125,112),None,(95,90)]+[(110,110)]*69
c=test({"X":p},[case("X")],exit_mode="trail")
assert c["nav"][3]==10120 and c["ledger"][0]["end"]==dates[4]
assert c["ledger"][0]["reason"]=="trail" and c["nav"][-1]==9950
d=test({"X":p},[case("X",2,4)])
assert not d["ledger"] and d["skip"]["halt"]==1
e=test({"X":p},[case("X",70,71)])
assert e["ledger"][0]["end"] is None and e["ledger"][0]["held"]==3
print("OK split, fees, cash, duplicates, stop, trailing exit, halt, open positions")

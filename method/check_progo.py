"""Algebra and edge cases independent of the published example."""
import numpy as np
from progo import lines, signals

c=np.arange(100,139)
o=c-2
p,g=lines(o,c)
assert np.all(p==2) and np.all(g==-1)
for sign in (1,-1):
    assert signals(o,c,sign)==([],[])
c[-2:]=[101,125]
o[-2:]=[90,120]
assert signals(o,c,-1)==([10],[9])
assert signals(o[:-1],c[:-1],-1)==([],[9])
# Equal at D0, then above. A zero is not itself an upward cross.
c=np.full(39,100)
c[29:]=101
assert signals(o,c,-1)==([1],[])
for length in range(29,40):
    p,g=lines(o[:length],c[:length])
    np.testing.assert_allclose(14*(p+g),c[14:length]-c[:length-14],atol=1e-9)
print("Pro-Go identity, ties, right truncation and unconfirmed lows OK")

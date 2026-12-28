import sys
sys.path.insert(0,"tools")
from xinput_check import stats
rows=[(i, i,0,255 if (i//10)%2 else 0,0,0,0,0,0) for i in range(100)]
s=stats(rows)
assert s["LT"]["rises"]==5 and s["LT"]["falls"]==4 and s["LT"]["hz_median"]==50
assert s["RT"]["rises"]==0 and s["median_sample_ms"]==1
print("XInput trace analysis: alternating trigger edge count, frequency and inactive trigger passed")

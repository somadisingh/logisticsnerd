"""Independent reference for parcel-eval.json. No model, application queries or prompt imports."""
from ast import literal_eval
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_EVEN
from math import log
from pathlib import Path
from statistics import mean, median_low, median
import json
import sys

today = date.fromisoformat(sys.argv[1])
cars = ['Swift Parcel','Pico Express','Luna Freight']
buyers = ['Azul Market','Lima Home','Sol Stores','Coral House','Serra Goods','Verde Shop']
cities = ['Sao Paulo','Rio de Janeiro','Belo Horizonte']
paths = Path(__file__).resolve().parents[1]
rows = []
for line in (paths/'supabase/demo/olist.sql').read_text().splitlines():
    if not line.startswith('('):
        continue
    sku,w,c,b,s,k,week,weekday,clock,travel,promise,g,v,price,stock = literal_eval(line.rstrip(',;'))
    age = 1+(today.weekday()-1-weekday)%7+7*week
    day = today-timedelta(days=age)
    last = (today.replace(day=1)-timedelta(days=1)).replace(day=1) <= day < today.replace(day=1)
    dispatch = age-(clock-travel)//86400
    rows.append(dict(w=w,c=c,b=b,s=s,k=k,g=g,v=v,price=price,age=age,last=last,
                     sent=(dispatch-1)%182+1,received=(dispatch+stock-1)%182+1,
                     travel=travel,late=max(0,travel-promise)))

def delay(group):
    late = sum(r['late'] for r in group)
    # Seconds are exact integers. Preserve decimal half-to-even ties in the
    # time report before serializing to a JSON number. Binary division can
    # displace a tie in either direction.
    hours = (Decimal(late) / 3600).quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN)
    fraction = (Decimal(late) / sum(r['travel'] for r in group)).quantize(
        Decimal('0.00001'), rounding=ROUND_HALF_EVEN)
    return float(hours), float(fraction)

def flow(w, days):
    def inside(n):
        return n<=days if days else (today-timedelta(days=n)).strftime('%Y%m')==(today.replace(day=1)-timedelta(days=1)).strftime('%Y%m')
    return [sum(inside(r[f]) for r in rows if r['w']==w) for f in ['received','sent']]

def freight(c,g,v):
    ranked = sorted([r for r in rows if r['c']==c and g/1.5<=r['g']<=g*1.5 and v/1.5<=r['v']<=v*1.5],
                    key=lambda r:log(r['g']/g)**2+log(r['v']/v)**2)
    return median_low(r['price'] for r in ranked[:25])/100

def by(key,names,fn):
    return {name:fn([r for r in rows if r[key]==i]) for i,name in enumerate(names)}

def rates(w,c,h=None,n=182,last=False):
    def rate(group):
        eligible=[r for r in group if r['w']==w and r['c']==c and (r['last'] if last else r['age']<=n)]
        return round(100*mean(r['travel']<=h*3600 if h else r['late']==0 for r in eligible),2)
    return by('k',cars,rate)

def top(key,names):
    i,n=Counter(r[key] for r in rows).most_common(1)[0]
    return names[i],n

answers = dict(
 A1=delay([r for r in rows if r['b']==2 and r['last']]),
 A2=delay([r for r in rows if r['s']==0 and r['age']<=30]),
 A3=flow(0,30), A4=freight(1,1000,10000), A5=rates(1,2,336,90),
 B1=delay([r for r in rows if r['b']==1 and r['age']<=45]),
 B2=delay([r for r in rows if r['b']==3 and r['age']<=14]),
 B3=delay([r for r in rows if r['s']==1 and r['last']]),
 B4=delay([r for r in rows if r['s']==3 and r['age']<=60]),
 B5=flow(1,21), B6=flow(0,None), B7=freight(0,500,5000), B8=freight(2,1200,12000),
 B9=rates(1,1,240), B10=rates(0,0,last=True),
 C1=len(set(r['s'] for r in rows)), C2=top('c',cities),
 C3=by('w',['SP01','IB01'],lambda rs:mean(r['g'] for r in rs)/1000),
 C4=by('c',cities,lambda rs:sum(r['late']>0 for r in rs)),
 C5=max(r['g'] for r in rows if r['c']==1)/1000,
 C6=sum(r['price'] for r in rows if r['c']==2)/100,
 C7=by('k',cars,lambda rs:mean(r['travel'] for r in rs)/3600),
 C8=sum(r['g']>5000 for r in rows), C9=top('b',buyers),
 C10=sum(r['w']==1 and r['c']==0 and r['age']<=14 for r in rows))
if '--heldout' in sys.argv:
    warehouses = ['SP01','IB01']
    senders = ['Atlas Supply','Nova Trade','Cedar Textiles','Vale Goods']

    def winners(key, names, eligible, fn):
        counts = Counter(r[key] for r in rows if eligible(r))
        return {names[i]: n for i,n in counts.items() if n == fn(counts.values())}

    answers.update(
        H1=by('w',warehouses,lambda rs:sum(r['sent']==1 for r in rs)),
        H2=flow(0,None)[1],
        H3=winners('w',warehouses,lambda r:r['sent']<=9,max),
        H4=by('w',warehouses,lambda rs:sum(r['received']<=10 for r in rs)),
        H5=by('w',warehouses,lambda rs:sum(r['last'] for r in rs)),
        H6=by('c',cities,lambda rs:median(r['g'] for r in rs)/1000),
        H7=mean(r['v'] for r in rows if r['w']==1 and r['age']<=42)/1000,
        H8=sum(r['c']==0 and r['age']<=7 and not r['late'] for r in rows),
        E1=delay([r for r in rows if r['b']==5 and r['last']]),
        E2=delay([r for r in rows if r['s']==2 and r['age']<=21]),
        E3=flow(0,42), E4=freight(0,2000,20000), E5=rates(1,0,288,60),
        E6=delay([r for r in rows if r['b']==0 and r['last']]),
        E7=flow(1,1), E8=rates(0,2,last=True),
        F1=mean(r['g'] for r in rows if r['last'] and r['c']==0)/1000,
        F2=winners('w',warehouses,lambda r:r['sent']<=28,min),
        F3=by('k',cars,lambda rs:max(r['v'] for r in rs)/1000),
        F4=len({r['b'] for r in rows if r['w']==0}),
        F5=sum(r['c']==1 and r['age']<=7 and not r['late'] for r in rows),
        F6=by('c',cities,lambda rs:mean(r['price'] for r in rs if r['age']<=45)/100),
        F7=sum(r['w']==1 and r['g']<750 for r in rows),
        F8=by('s',senders,lambda rs:sum(r['g'] for r in rs if r['last'])/1000),
        F9=winners('c',cities,lambda r:r['age']<=90 and r['late']>0,max),
        F10=sum(r['k']==1 and r['c']==2 and r['age']<=21 for r in rows),
        F11=by('w',warehouses,lambda rs:min(r['travel'] for r in rs if r['c']==1)/3600),
        F12=sum(r['age']==1 and r['w']==0 and r['c']==0 for r in rows),
        F13=by('b',buyers,lambda rs:median(r['price'] for r in rs)/100),
        F14=sum(r['age']<=14 and r['c']==2 and r['g']>=3000 for r in rows))
print(json.dumps(answers))

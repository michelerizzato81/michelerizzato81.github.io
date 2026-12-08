#!/usr/bin/env python3
"""MIDAS independent synthetic property and protocol benchmark, v0.1.
All samples are generated locally. No live RPC, accounts, credentials or signing.
The runner uses exact Git archives and a separate process per project.
"""
import copy, datetime as dt, hashlib, io, itertools, json, os, pathlib, random, re, socket, subprocess, sys, tarfile, tempfile, time
from decimal import Decimal as D, localcontext

ROOT=pathlib.Path(__file__).resolve().parent
SEED=20261208
PINS={
 "observatory":("midas-solana-observatory","4510e4ddbe29929c9a325031e0014703d65e9c42","."),
 "sentinel":("midas-treasury-sentinel","87141d196dfe5cc63cfe33bb949a46c39aafedc4","."),
 "receipt":("midas-receipt-lens","011b93ee08a59c40361ea3a6df11276d9de39ca3","."),
 "range":("midas-range-lab","36b34bf48c6438fbb4120efe52b179489c2eace4","."),
 "pocket":("midas-pocket-scan","01abe5a24cab80cb025e8f977926a2731ef6555f","backend")}
CASES=[]
def case(name, kind, samples, fn):
    failed=[]; errors=[]; total=0; start=time.monotonic()
    for i,x in enumerate(samples):
        total+=1
        try:
            if not fn(x):failed.append(i)
        except Exception as e:errors.append({"sample":i,"type":type(e).__name__})
    CASES.append({"case":name,"kind":kind,"samples":total,"passed_samples":total-len(failed)-len(errors),"failed_samples":len(failed),"errors":len(errors),"failure_indices":failed[:12],"error_examples":errors[:8],"pass":not failed and not errors,"seconds":round(time.monotonic()-start,4)})
def rejected(fn):
    try:fn()
    except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError):return True
    return False
def blocked(*a,**k):raise RuntimeError("Network disabled in synthetic benchmark")
def near(a,b,tol="0.00000006"):return abs(D(a)-D(b))<=D(tol)

def observatory():
    import observatory as o
    rng=random.Random(SEED)
    def shuffled(seed):
        s,r=o.demo(); b=o.report(s,r,o.DEMO_TIME);random.Random(seed).shuffle(s["data"]);a=o.report(s,r,o.DEMO_TIME)
        return all(a[k]==b[k] for k in ("row_count","unique_valid_addresses","flagged_rows","flag_counts","rpc_counts"))
    # Duplicate row in this fixture is identical in validation flags; aggregate order should not matter.
    case("market-row permutation preserves aggregate evidence","metamorphic",range(64),shuffled)
    def quality_input(vals):
        s,r=o.demo();s["data"]=s["data"][:1];a=s["data"][0]["attributes"]
        p,v=vals;a["base_token_price_usd"]=p;a["reserve_in_usd"]=v
        rr=o.report(s,r,o.DEMO_TIME)["rows"][0]
        def ok(x,pos):
            if isinstance(x,bool) or x is None:return False
            try:d=D(str(x));return d.is_finite() and (d>0 if pos else d>=0)
            except ArithmeticError:return False
        return ("invalid_or_missing_price" in rr["flags"])== (not ok(p,True)) and ("invalid_or_missing_reserve" in rr["flags"])==(not ok(v,False))
    vals=[None,True,False,"NaN","Infinity","-Infinity","-1","0","0.001","1e-12",1,100,"-0.00"]
    case("independent numeric validity truth table","oracle",itertools.product(vals,repeat=2),quality_input)
    def ages(age):
        s,r=o.demo();now=o.DEMO_TIME+dt.timedelta(seconds=age)
        flags=o.report(s,r,now)["flag_counts"]
        return ("collection_timestamp_future" in flags)==(age<0) and ("collection_stale" in flags)==(age>300)
    case("snapshot freshness boundary sweep","boundary",[-301,-1,0,1,299,300,301,900],ages)
    a="1"*32
    def rpc_mutation(mut):
        rep={"jsonrpc":"2.0","id":1,"result":{"context":{"slot":12},"value":[{"owner":a,"executable":False}]}}
        rep.update(mut)
        return rejected(lambda:o.rpc_result([a],lambda *args:rep))
    case("reject noninteger response identifier","protocol",[{"id":True},{"id":1.0}],rpc_mutation)
    case("reject unsupported JSON-RPC version","protocol",[{"jsonrpc":"1.0"},{"jsonrpc":None}],rpc_mutation)
    case("reject contradictory result and error","protocol",[{"error":{"code":-32000,"message":"synthetic unavailable"}}],rpc_mutation)

def sentinel():
    import portfolio as p, ask
    rng=random.Random(SEED)
    def numbers():
        return [str(rng.randrange(1,10000)) for _ in range(3)]+[str(D(rng.randrange(1,100000))/100) for _ in range(3)]
    def f(c,slot,z):return p.fixture(c,slot,sol=z[0],msol=z[1],usdc=z[2],solprice=z[3],msolprice=z[4],usdcprice=z[5])
    def oracle(z):
        old,new=z;c=p.demo_config();a=f(c,100,old);b=f(c,101,new);r=p.report(c,b,a)
        expected=sum(D(new[i])*D(new[i+3]) for i in range(3))
        if D(r["total_usd"])!=expected or not r["valuation_complete"]:return False
        for i,row in enumerate(r["details"]):
            before=D(old[i])*D(old[i+3]);after=D(new[i])*D(new[i+3])
            if D(row["net_usd"])!=after-before or D(row["balance_effect_usd"])+D(row["price_effect_usd"])!=after-before:return False
        return True
    case("randomized exact valuation and change decomposition","oracle",[(numbers(),numbers()) for _ in range(128)],oracle)
    def order(z):
        c=p.demo_config();x=f(c,100,z);a=p.report(c,x);cc=copy.deepcopy(c);cc["accounts"].reverse();b=p.report(cc,x)
        return all(a[k]==b[k] for k in ("total_usd","allocation","runway","valuation_complete"))
    case("watchlist order does not change valuation","metamorphic",[numbers() for _ in range(64)],order)
    def scaling(z):
        vals,k=z;c=p.demo_config();x=f(c,100,vals);a=p.report(c,x);cc=copy.deepcopy(c);cc["monthly_expense_usd"]=str(D(c["monthly_expense_usd"])*k)
        b=p.report(cc,f(cc,100,[str(D(v)*k) if i<3 else v for i,v in enumerate(vals)]))
        return D(b["total_usd"])==D(a["total_usd"])*k and all(near(x["percent"],y["percent"],"1e-50") for x,y in zip(a["allocation"],b["allocation"])) and near(a["runway"]["indicative_months"],b["runway"]["indicative_months"],"1e-50")
    case("capital and expense scaling preserves allocation/runway","metamorphic",[(numbers(),k) for k in (2,3,7,10) for _ in range(16)],scaling)
    def split(k):
        c=p.demo_config();x=p.fixture(c);a=p.report(c,x);cc=copy.deepcopy(c);xx=copy.deepcopy(x);s=next(z for z in cc["accounts"] if z["asset"]==p.USDC);v=copy.deepcopy(s);v["address"]=p.synthetic_address("split"+str(k));v["label"]="Synthetic split reserve";cc["accounts"].append(v);row=xx["rows"][s["address"]];n=int(row["raw"]);n1=n*k//100;row["raw"]=str(n1);xx["rows"][v["address"]]={**row,"raw":str(n-n1)};b=p.report(cc,xx)
        return a["total_usd"]==b["total_usd"] and a["allocation"]==b["allocation"] and a["runway"]["indicative_months"]==b["runway"]["indicative_months"]
    case("split identical-authority reserve across accounts","metamorphic",[1,7,25,49,50,73,99],split)
    def missing(n):
        c=p.demo_config();x=p.fixture(c);s,r=p.step(p.initial(c),c,x);anchor=copy.deepcopy(s["last_good"])
        for i in range(n):
            bad=p.fixture(c,101+i);bad["prices"][p.USDC]=None;s,r=p.step(s,c,bad)
            if r["decision"]!="BACKOFF" or r["total_usd"] is not None or s["last_good"]!=anchor:return False
        s,r=p.step(s,c,p.fixture(c,101+n))
        return s["failures"]==0 and any(e["kind"]=="source_recovered" for e in r["new_events"])
    case("multi-cycle outage preserves last good observation","state",range(1,13),missing)
    def strict_address(i):
        c=p.demo_config();r=p.report(c,p.fixture(c));a=r["details"][i]["address"]
        # Choose a different valid Base58 identifier differing only in ASCII case.
        for j,ch in enumerate(a):
            if not ch.isalpha() or ch.swapcase()==ch:continue
            q=a[:j]+ch.swapcase()+a[j+1:]
            try:p.core.public_address(q)
            except ValueError:continue
            if q!=a and q not in [z["address"] for z in r["details"]]:
                return isinstance(ask.execute(r,"account",q)["result"],str)
        return True
    case("case-sensitive public-address identity in exact lookup","identity",range(3),strict_address)
    def envmut(mut):
        c=p.demo_config();response={"jsonrpc":"2.0","id":1,"result":{"context":{"slot":12},"value":[None]*len(c["accounts"])}}
        response.update(mut);return rejected(lambda:p.rpc_balances(c,fetch=lambda *a,**k:response,clock=lambda:1000))
    case("reject noninteger response identifier","protocol",[{"id":True},{"id":1.0}],envmut)
    case("reject unsupported JSON-RPC version","protocol",[{"jsonrpc":"1.0"},{"jsonrpc":None}],envmut)
    case("reject contradictory result and error","protocol",[{"error":{"code":-32000}}],envmut)

def receipt():
    import receipt as r
    rng=random.Random(SEED)
    def native(q):
        raw,fee,offset=q;c,t=r.fixture("SOL");c["expected_raw"]=raw
        i=t["transaction"]["message"]["instructions"][0]["parsed"]["info"];i["lamports"]=raw
        t["meta"].update(fee=fee,preBalances=[raw+fee+offset,offset],postBalances=[offset,offset+raw])
        a=r.inspect(c,t,"synthetic","synthetic")
        b=r.inspect({**c,"expected_raw":raw+1},t,"synthetic","synthetic")
        return a["status"]=="MATCH" and D(a["transfer_amount"])==D(raw)/D(10**9) and b["status"]=="MISMATCH"
    case("native exact net-credit oracle across amount/fee/offset","oracle",[(rng.randrange(1,10**12),rng.randrange(1,100000),rng.randrange(0,10**10)) for _ in range(128)],native)
    def token(q):
        raw,offset,swap=q;c,t=r.fixture("USDC");c["expected_raw"]=raw
        i=t["transaction"]["message"]["instructions"][0]["parsed"]["info"];i["tokenAmount"]["amount"]=str(raw);m=t["meta"]
        for k,amounts in (("preTokenBalances",(raw+offset,offset)),("postTokenBalances",(offset,raw+offset))):
            for row,a in zip(m[k],amounts):row["uiTokenAmount"]["amount"]=str(a)
            if swap:m[k].reverse()
        a=r.inspect(c,t,"synthetic","synthetic")
        return a["status"]=="MATCH" and D(a["transfer_amount"])==D(raw)/D(10**6)
    case("SPL exact credit and balance-array permutation","metamorphic",[(rng.randrange(1,10**12),rng.randrange(0,10**10),bool(i%2)) for i in range(128)],token)
    def partial(n):
        c,t=r.fixture();m=t["meta"];m["postBalances"][1]+=n;return r.inspect(c,t,"synthetic","synthetic")["status"]!="MATCH"
    case("reject perturbations of recipient net credit","oracle",[-100000,-2,-1,1,2,100000],partial)
    def max_units(dec):
        limit=2**64-1;v=format(D(limit).scaleb(-dec),"f");over=format(D(limit+1).scaleb(-dec),"f")
        return r.raw_amount(v,dec)==limit and rejected(lambda:r.raw_amount(over,dec))
    case("exact u64 boundary at SOL and USDC precision","boundary",[6,9],max_units)
    def envmut(mut):
        c,t=r.fixture();rep={"jsonrpc":"2.0","id":1,"result":t};rep.update(mut)
        return rejected(lambda:r.fetch_tx(c["signature"],"mainnet",fetch=lambda *a,**k:rep))
    case("reject noninteger response identifier","protocol",[{"id":True},{"id":1.0}],envmut)
    case("reject unsupported JSON-RPC version","protocol",[{"jsonrpc":"1.0"},{"jsonrpc":None}],envmut)
    case("reject contradictory result and error","protocol",[{"error":{"code":-32000}}],envmut)

def range_lab():
    import range_lab as r
    rng=random.Random(SEED)
    def bundle(prices):
        b=r.fixture();rows=b["ohlcv"]["data"]["attributes"]["ohlcv_list"];start=min(x[0] for x in rows);rows=[]
        for i,p in enumerate(prices):
            o=prices[i-1] if i else p;rows.append([start+3600*i,str(o),str(max(o,p)+1),str(max(1,min(o,p)-1)),str(p),"100"])
        b["as_of"]=start+3600*len(rows);b["ohlcv"]["data"]["attributes"]["ohlcv_list"]=rows
        return b
    paths=[[100]+[rng.randint(20,250) for _ in range(rng.randint(2,24))] for _ in range(96)]
    def oracle(prices):
        b=bundle(prices);lo=D(75);hi=D(140);capital=D(10000);rr=r.simulate(r.normalize_bundle(b),str(capital),str(lo),str(hi))
        # Independent piecewise value function, evaluated at 60 decimal digits.
        with localcontext() as ctx:
            ctx.prec=60
            a=lo.sqrt();z=hi.sqrt();entry=D(prices[0]);s=entry.sqrt()
            x0=1/s-1/z;y0=s-a;L=capital/(entry*x0+y0)
            for pp,row in zip(prices,rr["series"]):
                p=D(pp)
                v=L*(p*(1/a-1/z) if p<=lo else (z-a) if p>=hi else 2*p.sqrt()-p/z-a)
                h=L*(x0*p+y0)
                if not near(row["lp_value"],v) or not near(row["hold_value"],h) or not near(row["fee_hurdle_quote"],max(D(0),h-v)):return False
        return True
    case("independent piecewise LP value oracle","oracle",paths,oracle)
    def permutation(prices):
        b=bundle(prices);a=r.simulate(r.normalize_bundle(b),"10000","75","140");rng.shuffle(b["ohlcv"]["data"]["attributes"]["ohlcv_list"]);return a==r.simulate(r.normalize_bundle(b),"10000","75","140")
    case("OHLCV delivery order invariance","metamorphic",paths[:64],permutation)
    def scale(prices):
        b=bundle(prices);e=r.normalize_bundle(b);a=r.simulate(e,"10000","75","140");c=r.simulate(e,"70000","75","140")
        for x,y in zip(a["series"],c["series"]):
            if any(not near(D(x[k])*7,y[k]) for k in ("lp_value","hold_value","fee_hurdle_quote")) or x["relative_shortfall_pct"]!=y["relative_shortfall_pct"]:return False
        return True
    case("capital scaling preserves normalized loss and linear values","metamorphic",paths[:64],scale)
    def price_scale(prices):
        a=r.simulate(r.normalize_bundle(bundle(prices)),"10000","75","140");b=r.simulate(r.normalize_bundle(bundle([p*10 for p in prices])),"10000","750","1400")
        # Generated +/-1 wicks differ after rescaling, so compare close-based values only.
        return all(all(x[k]==y[k] for k in ("lp_value","hold_value","fee_hurdle_quote","relative_shortfall_pct","range_state")) for x,y in zip(a["series"],b["series"]))
    case("price unit rescaling preserves close-based monetary marks","metamorphic",paths[:64],price_scale)
    def endpoint(i):
        p=paths[i];q=[p[0]]+[rng.randint(20,250) for _ in p[1:-1]]+[p[-1]]
        a=r.simulate(r.normalize_bundle(bundle(p)),"10000","75","140");b=r.simulate(r.normalize_bundle(bundle(q)),"10000","75","140")
        return a["final"]==b["final"]
    case("fixed-range final mark is path independent","metamorphic",range(64),endpoint)
    def envmut(mut):
        b=r.fixture();b["rpc"]["jsonrpc"]="2.0";b["rpc"].update(mut);return rejected(lambda:r.normalize_bundle(b))
    case("reject noninteger response identifier","protocol",[{"id":True},{"id":1.0}],envmut)
    case("reject unsupported JSON-RPC version","protocol",[{"jsonrpc":"1.0"},{"jsonrpc":None}],envmut)
    case("reject contradictory result and error","protocol",[{"error":{"code":-32000}}],envmut)

def pocket():
    import pocket_backend as b, gateway as g
    import test_pocket_backend as fixture
    rng=random.Random(SEED)
    def proj(vals):
        dec,supply,init=vals;a=fixture.account();i=a["result"]["value"]["data"]["parsed"]["info"];i.update(decimals=dec,supply=supply,isInitialized=init);_,valid=b.project_rpc(a)
        return valid==(type(dec) is int and 0<=dec<=255 and type(supply) is str and bool(re.fullmatch(r"[0-9]{1,20}",supply)) and int(supply)<=2**64-1 and init is True)
    case("mint initialization/precision/supply truth table","oracle",itertools.product([-1,0,6,255,256,True],["0","1",str(2**64-1),str(2**64),"-1","1.0"],[True,False]),proj)
    def boundary(size):
        req=json.dumps(fixture.request(),separators=(",",":")).encode();raw=req+b" "*(size-len(req))
        if size<=b.BODY_LIMIT:return b.parse_request(raw)==fixture.request()
        return rejected(lambda:b.parse_request(raw))
    case("request byte limit with valid JSON padding","boundary",[1023,1024,1025,2048],boundary)
    def quote(ts):
        scope=g.scope({"project":"pocket-scan","operation":"token_price","currency":"eur","mints":[g.USDC]})
        now=fixture.NOW;payload=json.dumps({g.USDC:{"eur":"0.95","last_updated_at":now-ts}}).encode()
        try:g.validate(payload,scope,now);accepted=True
        except g.Denied:accepted=False
        return accepted==(-30<=ts<=g.MAX_PRICE_AGE)
    case("provider quote age exact boundaries","boundary",[-31,-30,-29,0,g.MAX_PRICE_AGE-1,g.MAX_PRICE_AGE,g.MAX_PRICE_AGE+1],quote)
    def budget(n):
        gate=fixture.FakeGate();calls=[];clock=[fixture.NOW]
        def rpc(m):calls.append(m);return fixture.account()
        i=b.Inspector(gate,rpc,lambda:clock[0],budget=n)
        for k in range(n):
            i.inspect(fixture.request(r=format(k,"032x")));clock[0]+=10
        try:i.inspect(fixture.request(r=format(n,"032x")));return False
        except g.Denied:return len(calls)==n and len(gate.calls)==n
    case("budget exhaustion prevents additional RPC and market calls","state",[1,2,5,12,24],budget)
    def envmut(mut):
        a=fixture.account();a.update(mut);return rejected(lambda:b.project_rpc(a))
    case("reject noninteger response identifier","protocol",[{"id":True},{"id":1.0}],envmut)
    case("reject unsupported JSON-RPC version","protocol",[{"jsonrpc":"1.0"},{"jsonrpc":None}],envmut)
    case("reject contradictory result and error","protocol",[{"error":{"code":-32000}}],envmut)


def extra(project):
    """Positive control and explicit missing-version test on all five target paths."""
    if project=="observatory":
        import observatory as o
        address="1"*32
        rep={"jsonrpc":"2.0","id":1,"result":{"context":{"slot":12},"value":[{"owner":address,"executable":False}]}}
        evaluate=lambda v:o.rpc_result([address],lambda *a:v)
        valid=lambda x:x["accounts"][address]["state"]=="observed"
    elif project=="sentinel":
        import portfolio as p, ask
        c=p.demo_config()
        rep={"jsonrpc":"2.0","id":1,"result":{"context":{"slot":12},"value":[None]*len(c["accounts"])}}
        evaluate=lambda v:p.rpc_balances(c,fetch=lambda *a,**k:v,clock=lambda:1000)
        valid=lambda x:x["slot"]==12 and all(r["status"]=="missing" for r in x["rows"].values())
        report=p.report(c,p.fixture(c))
        def lookup(row):
            a=ask.execute(report,"account",row["address"])["result"]
            z=ask.execute(report,"account",row["account"].swapcase())["result"]
            return a==row and z==row
        case("exact address and case-insensitive label positive controls","identity",report["details"],lookup)
    elif project=="receipt":
        import receipt as r
        c,t=r.fixture()
        rep={"jsonrpc":"2.0","id":1,"result":t}
        evaluate=lambda v:r.fetch_tx(c["signature"],"mainnet",fetch=lambda *a,**k:v)
        valid=lambda x:x==t
    elif project=="range":
        import range_lab as r
        b=r.fixture();rep=copy.deepcopy(b["rpc"]);rep["jsonrpc"]="2.0"
        evaluate=lambda v:r.normalize_bundle({**b,"rpc":v})
        valid=lambda x:x["slot"]==123456
    else:
        import pocket_backend as p, test_pocket_backend as t
        rep=t.account()
        evaluate=lambda v:p.project_rpc(v)
        valid=lambda x:x[1] is True and x[0]["result"]["context"]["slot"]==123456
    case("valid JSON-RPC 2.0 response accepted","positive-control",[rep],lambda v:valid(evaluate(v)))
    missing={k:v for k,v in rep.items() if k!="jsonrpc"}
    case("missing JSON-RPC version rejected","protocol",[missing],lambda v:rejected(lambda:evaluate(v)))

RUNNERS={"observatory":observatory,"sentinel":sentinel,"receipt":receipt,"range":range_lab,"pocket":pocket}
def child(project):
    socket.create_connection=blocked;socket.socket.connect=blocked;socket.socket.connect_ex=blocked;socket.getaddrinfo=blocked
    sys.path.insert(0,os.getcwd())
    RUNNERS[project]()
    extra(project)
    print(json.dumps({"project":project,"cases":CASES}))
if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1]!="--child" or sys.argv[2] not in RUNNERS: raise SystemExit("Use runner.py")
    child(sys.argv[2])

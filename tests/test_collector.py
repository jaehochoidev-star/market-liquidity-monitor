import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo
from copy import deepcopy
from collector import empty,validate,refresh,fetch_range,DataError,SERIES
def body(rows,total=None,size=1000,page=1):
    return {"totalCount":len(rows) if total is None else total,"numOfRows":size,"pageNo":page,"items":{"item":rows}}
def row(d,field="invrDpsgAmt",v="1000000000000",**kw):
    return {"basDt":d,field:v,**kw}
class Tests(unittest.TestCase):
    def test_empty(self):
        d=empty();validate(d);refresh(d,"");self.assertTrue(all(x["status"]=="unconfigured" for x in d["series"].values()))
    def test_pagination(self):
        calls=[]
        def fake(url,key,p):
            calls.append(p["pageNo"])
            return body([row("20261223" if p["pageNo"]==1 else "20261224")],total=2,size=1,page=p["pageNo"])
        r=fetch_range(SERIES["deposit"],"key",date(2026,12,23),date(2026,12,25),fake)
        self.assertEqual(calls,[1,2]);self.assertEqual(r["2026-12-24"],10**12)
    def test_date_wrong(self):
        with self.assertRaises(DataError):
            fetch_range(SERIES["deposit"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261225")]))
    def test_missing_page(self):
        with self.assertRaises(DataError):
            fetch_range(SERIES["deposit"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([],total=2,size=1))
    def test_cma_requires_exact_aggregate(self):
        with self.assertRaises(DataError):
            fetch_range(SERIES["cma"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261224","actBal",mngInvTgt="RP형",invrCtg="합계")]))
        r=fetch_range(SERIES["cma"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261224","actBal",mngInvTgt="합계",invrCtg="합계")]))
        self.assertEqual(r["2026-12-24"],10**12)
    def test_wrong_index(self):
        with self.assertRaises(DataError):
            fetch_range(SERIES["kospi"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261224","clpr","2800.2",idxNm="코스닥")]))
    def test_duplicate_dates(self):
        with self.assertRaises(DataError):
            fetch_range(SERIES["deposit"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261224"),row("20261224")]))
    def test_preserve_old_on_error(self):
        d=empty()
        for s in d["series"].values():s["observations"]={"2026-12-23":1000}
        old=deepcopy(d)
        def failed(*a):raise DataError("response error")
        refresh(d,"k",datetime(2026,12,26,tzinfo=ZoneInfo("Asia/Seoul")),request=failed)
        for k in SERIES:
            self.assertEqual(old["series"][k]["observations"],d["series"][k]["observations"]);self.assertEqual(d["series"][k]["status"],"error")
    def test_revision_merge_no_removal(self):
        d=empty()
        for s in d["series"].values():s["observations"]={"2026-12-22":1000,"2026-12-23":2000}
        def fake(url,key,p):
            spec=next(v for v in SERIES.values() if v["url"]==url and all(p.get(k)==val for k,val in v["filters"].items()))
            return body([row("20261223",spec["field"],"2500",**spec["filters"]),row("20261224",spec["field"],"3000",**spec["filters"])])
        refresh(d,"k",datetime(2026,12,26,tzinfo=ZoneInfo("Asia/Seoul")),request=fake)
        self.assertEqual(d["series"]["deposit"]["observations"],{"2026-12-22":1000,"2026-12-23":2500,"2026-12-24":3000})
        validate(d)
    def test_nonfinite_rejected(self):
        for v in ("NaN","Infinity","0","-1"):
            with self.assertRaises(DataError):
                fetch_range(SERIES["deposit"],"k",date(2026,12,23),date(2026,12,25),lambda *a:body([row("20261224",v=v)]))
if __name__=="__main__":unittest.main()

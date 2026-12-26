"""FSC public data only: no KRX website scraping, trading API or account data."""
import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, unquote
from urllib.request import urlopen
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
KOFIA = "https://apis.data.go.kr/1160100/service/GetKofiaStatisticsInfoService/"
INDEX = "https://apis.data.go.kr/1160100/GetMarketIndexInfoService_V3/getStockMarketIndex_V3"
SERIES = {
    "deposit": {"label":"투자자예탁금", "unit":"KRW", "url":KOFIA+"getSecuritiesMarketTotalCapitalInfo", "field":"invrDpsgAmt", "filters":{}, "source":"KOFIA"},
    "credit": {"label":"신용거래융자 잔고", "unit":"KRW", "url":KOFIA+"getGrantingOfCreditBalanceInfo", "field":"crdTrFingWhl", "filters":{}, "source":"KOFIA"},
    "cma": {"label":"CMA 계좌잔액", "unit":"KRW", "url":KOFIA+"getCMAStatus", "field":"actBal", "filters":{"mngInvTgt":"합계","invrCtg":"합계"}, "local_aggregate":True, "source":"KOFIA"},
    "kospi": {"label":"코스피", "unit":"index", "url":INDEX, "field":"clpr", "filters":{"idxNm":"코스피"}, "source":"FSC/KRX"},
    "kosdaq": {"label":"코스닥", "unit":"index", "url":INDEX, "field":"clpr", "filters":{"idxNm":"코스닥"}, "source":"FSC/KRX"},
}
PAGE_SIZE = 1000
MAX_PAGES = 30

class DataError(RuntimeError):
    pass


def empty():
    return {"schema_version":1,"updated_at":None,"series":{
        k: {"label":v["label"],"unit":v["unit"],"source":v["source"],"observations":{},
            "status":"unconfigured","last_success":None,"last_attempt":None,"detail":"인증키 및 실데이터 확인 대기"}
        for k,v in SERIES.items()}}


def request_page(url,key,params,opener=urlopen):
    query=url+"?"+urlencode({"serviceKey":unquote(key),"resultType":"json",**params})
    for attempt in range(3):
        try:
            with opener(query,timeout=15) as response:
                payload=json.load(response)
            data=payload["response"]
            code=str(data["header"]["resultCode"])
            if code not in ("00","0"):
                raise DataError("API 응답 오류 ("+ (code if re.fullmatch(r"\d{1,3}",code) else "unknown") + ")")
            return data["body"]
        except HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or attempt==2:
                raise DataError(f"HTTP {exc.code}; 인증·활용신청·주소 또는 서비스 상태 확인") from None
        except (URLError,TimeoutError,OSError):
            if attempt==2:
                raise DataError("API 네트워크 오류") from None
        except (ValueError,KeyError,TypeError):
            raise DataError("API 응답 형식 오류") from None
        time.sleep(attempt+1)
    raise DataError("API 요청 실패")


def iso(value):
    s=str(value)
    if not re.fullmatch(r"\d{8}",s):
        raise DataError("기준일 형식 오류")
    try:
        return datetime.strptime(s,"%Y%m%d").date().isoformat()
    except ValueError:
        raise DataError("기준일 값 오류") from None


def value(row,field,unit):
    try:
        number=Decimal(str(row[field]).strip())
        if not number.is_finite() or number<=0:
            raise DataError("값 누락 또는 비양수")
        if unit=="KRW":
            if number!=number.to_integral_value():
                raise DataError("금액 단위 확인 필요")
            return int(number)
        return float(number)
    except (KeyError,InvalidOperation,ValueError,TypeError):
        raise DataError("응답 필드/단위 확인 필요: "+field) from None


def fetch_range(spec,key,start,end,request=request_page):
    """Date range [start,end), all pages, exact aggregate categories."""
    result={}
    size_expected=total_expected=None
    seen=0
    categories=set()
    all_dates=set()
    for page in range(1,MAX_PAGES+1):
        body=request(spec["url"],key,{"beginBasDt":start.strftime("%Y%m%d"),
             "endBasDt":end.strftime("%Y%m%d"),"pageNo":page,"numOfRows":PAGE_SIZE,
             **({} if spec.get("local_aggregate") else spec["filters"])})
        try:
            total=int(body["totalCount"]); size=int(body["numOfRows"]); returned=int(body["pageNo"])
            items=body.get("items") or {}
            rows=items.get("item",[]) if isinstance(items,dict) else []
            if isinstance(rows,dict): rows=[rows]
            if total<0 or size<1 or returned!=page or not isinstance(rows,list):
                raise DataError("페이지 메타데이터 오류")
            if total_expected is None: total_expected,size_expected=total,size
            if total!=total_expected or size!=size_expected or len(rows)!=min(size,max(0,total-(page-1)*size)):
                raise DataError("페이지 중복/누락 또는 수집 중 데이터 변경")
            for row in rows:
                day=iso(row["basDt"])
                if not start.isoformat()<=day<end.isoformat():
                    raise DataError("응답 기준일 범위 불일치")
                if spec.get("local_aggregate"):
                    # Fetch all public CMA categories, not a possibly unsupported server filter.
                    # Retain only one explicitly reported aggregate for every observed date.
                    all_dates.add(day)
                    pair=tuple(str(row.get(k,"")).strip()[:24] for k in spec["filters"])
                    categories.add(pair)
                    if any(str(row.get(k,"")).strip()!=v for k,v in spec["filters"].items()):
                        continue
                elif any(str(row.get(k,"")).strip()!=v for k,v in spec["filters"].items()):
                    raise DataError("응답 시장/집계 구분 불일치")
                if day in result:
                    raise DataError("같은 기준일의 중복 행: 집계 기준 확인 필요")
                result[day]=value(row,spec["field"],spec["unit"])
            seen+=len(rows)
        except (ValueError,TypeError,KeyError,AttributeError):
            raise DataError("페이지 응답 형식 오류") from None
        if seen==total:
            if spec.get("local_aggregate") and all_dates!=set(result):
                # Only public category labels, not credentials/URLs or raw values.
                observed=", ".join("/".join(re.sub(r"[^가-힣a-zA-Z0-9 +_()-]", "", v) for v in pair)
                                  for pair in sorted(categories)[:24])
                raise DataError("CMA 합계 행 미확인. 공개 구분값: "+observed)
            return result
    raise DataError("페이지 제한 초과")


def fetch_chunk(spec,key,start,end,request=request_page):
    """Split only a failed transient range, keeping an all-or-nothing result."""
    try:
        return fetch_range(spec,key,start,end,request=request)
    except DataError as exc:
        transient=str(exc)=="API 네트워크 오류" or str(exc).startswith(("HTTP 429","HTTP 500","HTTP 502","HTTP 503","HTTP 504"))
        if not transient or (end-start).days<=30:
            raise
        midpoint=start+timedelta(days=(end-start).days//2)
        return {**fetch_chunk(spec,key,start,midpoint,request=request),
                **fetch_chunk(spec,key,midpoint,end,request=request)}


def three_years(today):
    try: return today.replace(year=today.year-3)
    except ValueError: return today.replace(year=today.year-3,day=28)


def refresh(data,key,now=None,full=False,request=request_page):
    now=now or datetime.now(KST)
    today=now.astimezone(KST).date()
    stamp=now.isoformat()
    for name,spec in SERIES.items():
        target=data["series"][name]
        old=target["observations"]
        target["last_attempt"]=stamp
        if not key:
            target.update(status="unconfigured", detail="공공데이터 인증키 등록 대기")
            continue
        start=three_years(today) if not old or full else max(three_years(today),date.fromisoformat(max(old))-timedelta(days=10))
        fresh={}
        try:
            cur=start
            while cur<today:
                end=min(cur+timedelta(days=45 if spec.get("local_aggregate") else 120),today)
                part=fetch_chunk(spec,key,cur,end,request=request)
                if not part and (end-cur).days>=30:
                    raise DataError("장기간 응답 없음; 이력 누락 방지")
                fresh.update(part)
                cur=end
            if not fresh:
                target.update(status="no_new", detail="새 관측값 없음; 이전 이력 유지")
                continue
            if (not old or full) and date.fromisoformat(min(fresh))-start>timedelta(days=14):
                raise DataError("최초 이력 시작일 누락")
            # A revision may update values, but never silently remove already observed dates.
            union={**old,**fresh}
            target["observations"]={k:union[k] for k in sorted(union)}
            newest=date.fromisoformat(max(union))
            target.update(status="ok" if today-newest<=timedelta(days=7) else "stale",
                          detail="실제 최신 기준일 표시" if today-newest<=timedelta(days=7) else "최신 관측일이 7일 이상 이전",
                          last_success=stamp)
        except DataError as exc:
            target.update(status="error",detail=str(exc))
    data["updated_at"]=stamp
    return data


def validate(data):
    if data.get("schema_version")!=1 or set(data.get("series",{}))!=set(SERIES):
        raise DataError("데이터 스키마 불일치")
    for k,spec in SERIES.items():
        item=data["series"][k]
        if item["unit"]!=spec["unit"] or item["source"]!=spec["source"]:
            raise DataError("단위/출처 불일치")
        if item["status"] not in ("ok","stale","error","no_new","unconfigured"):
            raise DataError("상태 불일치")
        for day,num in item["observations"].items():
            if date.fromisoformat(day).isoformat()!=day or isinstance(num,bool) or not isinstance(num,(int,float)) or not Decimal(str(num)).is_finite() or num<=0:
                raise DataError("보존 데이터 오류")
            if spec["unit"]=="KRW" and not isinstance(num,int):
                raise DataError("보존 금액 단위 오류")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--file",type=Path,default=Path("data/history.json"))
    p.add_argument("--backfill",action="store_true")
    p.add_argument("--validate-only",action="store_true")
    args=p.parse_args()
    data=json.loads(args.file.read_text()) if args.file.exists() else empty()
    validate(data)
    if args.validate_only: return
    key=os.environ.get("FSC_PUBLIC_DATA_KEY","").strip()
    refresh(data,key,full=args.backfill)
    validate(data)
    args.file.parent.mkdir(parents=True,exist_ok=True)
    tmp=args.file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(args.file)
    for name,s in data["series"].items():
        print(name,s["status"],"as_of",max(s["observations"],default="none"),"count",len(s["observations"]))
        if s["status"]!="ok":print(f"::warning::{name}: {s['detail']}")

if __name__=="__main__": main()

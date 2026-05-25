"""
scrape_region.py — 한국관광공사 TourAPI v4.4 지역별 관광정보 수집기
=====================================================================
지역명과 ServiceKey만 바꾸면 어느 시군구든 재사용 가능합니다.

사용법:
    python scrape_region.py --region 산청군 --output ./data/raw

환경변수 (.env):
    TOUR_API_KEY=발급받은 서비스키
"""

import os
import sys
import requests
import json
import time
import argparse
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# ── 기본 설정 ──────────────────────────────────────────────────
BASE_URL = "http://apis.data.go.kr/B551011/KorService2"

CATEGORIES = [
    {
        "name":          "축제공연행사",
        "label":         "축제/공연/행사",
        "endpoint":      "searchFestival2",
        "contentTypeId": "15",
        "extra_params":  {"eventStartDate": "20000101", "eventEndDate": "20991231"},
    },
    {
        "name":          "체험관광",
        "label":         "체험관광",
        "endpoint":      "areaBasedList2",
        "contentTypeId": "12",
        "extra_params":  {"cat2": "A0203"},
    },
    {
        "name":          "역사관광",
        "label":         "역사관광",
        "endpoint":      "areaBasedList2",
        "contentTypeId": "12",
        "extra_params":  {"cat2": "A0201"},
    },
    {
        "name":          "레저스포츠",
        "label":         "레저스포츠",
        "endpoint":      "areaBasedList2",
        "contentTypeId": "28",
        "extra_params":  {},
    },
    {
        "name":          "자연관광",
        "label":         "자연관광",
        "endpoint":      "areaBasedList2",
        "contentTypeId": "12",
        "extra_params":  {"cat1": "A01"},
    },
    {
        "name":          "문화관광",
        "label":         "문화관광",
        "endpoint":      "areaBasedList2",
        "contentTypeId": "14",
        "extra_params":  {},
    },
]


def get_service_key():
    key = os.getenv("TOUR_API_KEY")
    if not key:
        raise EnvironmentError("TOUR_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.")
    return key


def base_params(service_key, num_of_rows=1000):
    return {
        "serviceKey": service_key,
        "MobileOS":   "ETC",
        "MobileApp":  "TourAPI-Scraper",
        "_type":      "json",
        "numOfRows":  num_of_rows,
        "pageNo":     1,
    }


# ── Step 1: 법정동 코드로 지역 코드 조회 ─────────────────────────
def find_ldong_codes(service_key, region_name):
    """region_name(예: '산청군')에 해당하는 lDongRegnCd, lDongSignguCd 반환"""
    print(f"[코드 조회] '{region_name}' 법정동 코드 검색 중...")
    bp = base_params(service_key, num_of_rows=50)

    r = requests.get(f"{BASE_URL}/ldongCode2", params=bp, timeout=30)
    sido_list = r.json()["response"]["body"]["items"]["item"]
    if not isinstance(sido_list, list):
        sido_list = [sido_list]

    for sido in sido_list:
        sido_cd = sido.get("code") or sido.get("lDongRegnCd")
        r2 = requests.get(f"{BASE_URL}/ldongCode2",
                          params={**bp, "numOfRows": 100, "lDongRegnCd": sido_cd},
                          timeout=30)
        body2 = r2.json()["response"]["body"]["items"]
        if not body2 or not body2.get("item"):
            continue
        sigs = body2["item"]
        if not isinstance(sigs, list):
            sigs = [sigs]
        for sig in sigs:
            nm = sig.get("name") or sig.get("lDongSignguNm", "")
            if region_name in nm:
                sig_cd = sig.get("code") or sig.get("lDongSignguCd")
                sido_nm = sido.get("name") or sido.get("lDongRegnNm", "")
                print(f"  발견: {sido_nm}(lDongRegnCd={sido_cd}), {nm}(lDongSignguCd={sig_cd})")
                return sido_cd, sig_cd
        time.sleep(0.3)

    raise ValueError(f"'{region_name}'에 해당하는 법정동 코드를 찾을 수 없습니다.")


# ── Step 2: 페이지네이션 수집 ────────────────────────────────────
def fetch_all_pages(service_key, endpoint, params, label):
    all_items = []
    page = 1
    while True:
        params["pageNo"] = page
        resp = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        header = data.get("response", {}).get("header", {})
        if header.get("resultCode") != "0000":
            print(f"  [{label}] API 오류: {header.get('resultMsg')}")
            break
        body = data["response"]["body"]
        items_raw = body.get("items", {})
        if not items_raw or not items_raw.get("item"):
            if page == 1:
                print(f"  [{label}] 데이터 없음")
            break
        items = items_raw["item"]
        if not isinstance(items, list):
            items = [items]
        all_items.extend(items)
        total = int(body.get("totalCount", 0))
        print(f"  [{label}] 페이지 {page}: {len(items)}건 (누적 {len(all_items)}/{total})")
        if len(all_items) >= total:
            break
        page += 1
        time.sleep(0.5)
    return all_items


# ── Step 3: 카테고리별 수집 메인 ─────────────────────────────────
def scrape(service_key, l_rgn_cd, l_sig_cd, region_name, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    slug = region_name.replace(" ", "_")

    area_params = {
        **base_params(service_key),
        "lDongRegnCd":   l_rgn_cd,
        "lDongSignguCd": l_sig_cd,
    }

    all_result = {}
    total = 0

    for cat in CATEGORIES:
        print(f"\n[{cat['label']}] 수집 중...")
        params = {**area_params, "contentTypeId": cat["contentTypeId"], **cat["extra_params"]}
        items = fetch_all_pages(service_key, cat["endpoint"], params, cat["label"])
        all_result[cat["label"]] = items
        total += len(items)
        print(f"  → {len(items)}건")

        path = os.path.join(output_dir, f"{slug}_{cat['name']}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        time.sleep(1)

    # 통합 저장
    combined = {
        "meta": {
            "region":        region_name,
            "lDongRegnCd":   l_rgn_cd,
            "lDongSignguCd": l_sig_cd,
            "scraped_at":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_count":   total,
            "by_category":   {k: len(v) for k, v in all_result.items()},
        },
        "data": all_result,
    }
    out = os.path.join(output_dir, f"{slug}_tourism_all.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(combined, f, ensure_ascii=False, indent=2)

    print(f"\n총 {total}건 수집 완료 → {out}")
    return combined


# ── CLI ──────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="TourAPI 지역별 관광정보 수집기")
    parser.add_argument("--region",  required=True, help="수집할 시군구명 (예: 산청군)")
    parser.add_argument("--output",  default="./data/raw", help="출력 디렉토리 (기본: ./data/raw)")
    parser.add_argument("--l-rgn",   default=None, help="법정동 시도 코드 (직접 지정 시)")
    parser.add_argument("--l-sig",   default=None, help="법정동 시군구 코드 (직접 지정 시)")
    args = parser.parse_args()

    service_key = get_service_key()

    print("=" * 60)
    print(f"  TourAPI 지역 관광정보 수집기 (v4.4)")
    print(f"  대상 지역: {args.region}")
    print(f"  시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    if args.l_rgn and args.l_sig:
        l_rgn_cd, l_sig_cd = args.l_rgn, args.l_sig
        print(f"  코드 직접 지정: lDongRegnCd={l_rgn_cd}, lDongSignguCd={l_sig_cd}")
    else:
        l_rgn_cd, l_sig_cd = find_ldong_codes(service_key, args.region)

    scrape(service_key, l_rgn_cd, l_sig_cd, args.region, args.output)


if __name__ == "__main__":
    main()

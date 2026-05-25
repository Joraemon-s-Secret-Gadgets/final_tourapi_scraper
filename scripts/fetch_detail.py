"""
fetch_detail.py — detailCommon2 API로 overview 수집 + RAG chunk 생성
====================================================================
사용법:
    python fetch_detail.py --input ./data/raw/산청군_tourism_all.json \
                           --output ./data/chunks
"""

import os
import requests
import json
import time
import argparse
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "http://apis.data.go.kr/B551011/KorService2"

CONTENT_TYPE_LABEL = {
    "12": "관광지", "14": "문화시설", "15": "축제/공연/행사",
    "25": "여행코스", "28": "레포츠", "32": "숙박", "38": "쇼핑", "39": "음식점",
}


def get_service_key():
    key = os.getenv("TOUR_API_KEY")
    if not key:
        raise EnvironmentError("TOUR_API_KEY가 설정되지 않았습니다.")
    return key


def fetch_overview(service_key, content_id):
    params = {
        "serviceKey": service_key, "MobileOS": "ETC", "MobileApp": "TourAPI-Scraper",
        "_type": "json", "numOfRows": 1, "pageNo": 1, "contentId": content_id,
    }
    try:
        resp = requests.get(f"{BASE_URL}/detailCommon2", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if data.get("response", {}).get("header", {}).get("resultCode") != "0000":
            return {}
        items_raw = data["response"]["body"].get("items", {})
        if not items_raw or not items_raw.get("item"):
            return {}
        item = items_raw["item"]
        return item[0] if isinstance(item, list) else item
    except Exception as e:
        return {"error": str(e)}


def main():
    parser = argparse.ArgumentParser(description="TourAPI 상세(overview) 수집 + RAG chunk 생성")
    parser.add_argument("--input",  required=True, help="tourism_all.json 경로")
    parser.add_argument("--output", default="./data/chunks", help="출력 디렉토리")
    parser.add_argument("--delay",  type=float, default=0.3, help="요청 간 딜레이(초)")
    args = parser.parse_args()

    service_key = get_service_key()
    os.makedirs(args.output, exist_ok=True)

    with open(args.input, encoding="utf-8") as f:
        tourism_all = json.load(f)

    region = tourism_all["meta"]["region"]
    slug   = region.replace(" ", "_")

    # 전체 항목 flat list
    all_items = []
    for category, items in tourism_all["data"].items():
        for item in items:
            item["_category"] = category
            all_items.append(item)

    total  = len(all_items)
    chunks = []
    failed = []

    print(f"[{region}] 총 {total}건 overview 수집 시작")

    for i, item in enumerate(all_items, 1):
        content_id = item.get("contentid", "")
        ct         = item.get("contenttypeid", "")
        title      = item.get("title", "")
        category   = item.get("_category", "")

        print(f"  [{i:3d}/{total}] {title} (id={content_id})", end=" ... ")
        detail = fetch_overview(service_key, content_id)

        if "error" in detail:
            print(f"실패: {detail['error']}")
            failed.append({"contentid": content_id, "title": title, "error": detail["error"]})
            time.sleep(args.delay)
            continue

        overview = detail.get("overview", "").strip()
        homepage = detail.get("homepage", "").strip()
        print(f"{len(overview)}자")

        chunk = {
            "chunk_id":      f"{slug}_{content_id}",
            "region":        region,
            "category":      category,
            "content_type":  CONTENT_TYPE_LABEL.get(ct, ct),
            "title":         title,
            "address":       item.get("addr1", ""),
            "tel":           item.get("tel", ""),
            "homepage":      homepage,
            "mapx":          item.get("mapx", ""),
            "mapy":          item.get("mapy", ""),
            "firstimage":    item.get("firstimage", ""),
            "contentid":     content_id,
            "contenttypeid": ct,
            "lclsSystm1":    item.get("lclsSystm1", ""),
            "lclsSystm2":    item.get("lclsSystm2", ""),
            "lclsSystm3":    item.get("lclsSystm3", ""),
            "overview":      overview,
            "chunk_text":    f"[{category}] {title}\n주소: {item.get('addr1','')}\n{overview}".strip(),
        }
        chunks.append(chunk)
        time.sleep(args.delay)

    # 저장
    chunk_path = os.path.join(args.output, f"{slug}_chunks.json")
    with open(chunk_path, "w", encoding="utf-8") as f:
        json.dump({
            "meta": {
                "region": region, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_chunks": len(chunks), "failed_count": len(failed),
                "note": "chunk_text 필드를 임베딩/검색에 활용하세요.",
            },
            "chunks": chunks,
        }, f, ensure_ascii=False, indent=2)

    if failed:
        fail_path = os.path.join(args.output, f"{slug}_failed.json")
        with open(fail_path, "w", encoding="utf-8") as f:
            json.dump(failed, f, ensure_ascii=False, indent=2)

    print(f"\n완료: 성공 {len(chunks)}건 / 실패 {len(failed)}건 → {chunk_path}")


if __name__ == "__main__":
    main()

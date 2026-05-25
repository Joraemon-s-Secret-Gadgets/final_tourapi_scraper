"""
convert_to_graphdb.py — chunks.json → Property Graph JSON 변환
=============================================================
사용법:
    python convert_to_graphdb.py --input ./data/chunks/산청군_chunks.json \
                                  --output ./data/graphdb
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

CONTENT_TYPE_MAP = {
    "12": "관광지", "14": "문화시설", "15": "축제/공연/행사",
    "25": "여행코스", "28": "레포츠", "32": "숙박", "38": "쇼핑", "39": "음식점",
}


def get_service_key():
    return os.getenv("TOUR_API_KEY", "")


def fetch_lclssystm_codes(service_key):
    """신분류체계 대/중/소분류 코드 + 명칭 전체 조회 (캐시 우선)"""
    cache_path = "lclssystm_codes.json"
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)

    bp = {"serviceKey": service_key, "MobileOS": "ETC", "MobileApp": "TourAPI-Scraper",
          "_type": "json", "numOfRows": 1000, "pageNo": 1}
    code_map = {}

    r = requests.get(f"{BASE_URL}/lclsSystmCode2", params=bp, timeout=30)
    lv1_items = r.json()["response"]["body"]["items"]["item"]
    if not isinstance(lv1_items, list):
        lv1_items = [lv1_items]

    for item in lv1_items:
        code = item.get("lclsSystmCd1", "")
        if code:
            code_map[code] = {"code": code, "name": item.get("lclsSystmNm1", code), "level": 1, "parentCode": None}

    for lv1 in lv1_items:
        lv1_code = lv1.get("lclsSystmCd1", "")
        r2 = requests.get(f"{BASE_URL}/lclsSystmCode2", params={**bp, "lclsSystm1": lv1_code}, timeout=30)
        body2 = r2.json()["response"]["body"]["items"]
        if not body2 or not body2.get("item"):
            continue
        lv2_items = body2["item"]
        if not isinstance(lv2_items, list):
            lv2_items = [lv2_items]
        for item2 in lv2_items:
            code2 = item2.get("lclsSystmCd2", "")
            if code2:
                code_map[code2] = {"code": code2, "name": item2.get("lclsSystmNm2", code2), "level": 2, "parentCode": lv1_code}
            if not code2:
                continue
            r3 = requests.get(f"{BASE_URL}/lclsSystmCode2",
                              params={**bp, "lclsSystm1": lv1_code, "lclsSystm2": code2}, timeout=30)
            body3 = r3.json()["response"]["body"]["items"]
            if not body3 or not body3.get("item"):
                continue
            lv3_items = body3["item"]
            if not isinstance(lv3_items, list):
                lv3_items = [lv3_items]
            for item3 in lv3_items:
                code3 = item3.get("lclsSystmCd3", "")
                if code3:
                    code_map[code3] = {"code": code3, "name": item3.get("lclsSystmNm3", code3), "level": 3, "parentCode": code2}
            time.sleep(0.2)
        time.sleep(0.3)

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(code_map, f, ensure_ascii=False, indent=2)
    return code_map


def build_graph(chunks, code_map, region_meta):
    nodes = {}
    relationships = []
    rid = [0]

    def nrel():
        rid[0] += 1
        return f"rel_{rid[0]:05d}"

    def add_node(nid, labels, props):
        if nid not in nodes:
            nodes[nid] = {"id": nid, "labels": labels, "properties": props}

    def add_rel(rtype, src, dst, props=None):
        relationships.append({"id": nrel(), "type": rtype,
                               "startNodeId": src, "endNodeId": dst, "properties": props or {}})

    l_rgn  = region_meta.get("lDongRegnCd", "")
    l_sig  = region_meta.get("lDongSignguCd", "")
    region = region_meta.get("region", "")

    add_node(f"region_{l_rgn}", ["Region"], {"name": "시도", "level": "시도", "lDongRegnCd": l_rgn})
    add_node(f"region_{l_rgn}_{l_sig}", ["Region"],
             {"name": region, "level": "시군구", "lDongRegnCd": l_rgn, "lDongSignguCd": l_sig})
    add_rel("PART_OF", f"region_{l_rgn}_{l_sig}", f"region_{l_rgn}")

    categories = list({c["category"] for c in chunks})
    for cat in categories:
        add_node(f"cat_{cat}", ["Category"], {"name": cat})

    for chunk in chunks:
        sid  = chunk["chunk_id"]
        ct   = chunk.get("contenttypeid", "")
        cat  = chunk.get("category", "")
        lv1  = chunk.get("lclsSystm1", "")
        lv2  = chunk.get("lclsSystm2", "")
        lv3  = chunk.get("lclsSystm3", "")

        add_node(sid, ["TourismSpot"], {
            "contentid":  chunk.get("contentid", ""),
            "title":      chunk.get("title", ""),
            "address":    chunk.get("address", ""),
            "tel":        chunk.get("tel", ""),
            "homepage":   chunk.get("homepage", ""),
            "mapx":       float(chunk["mapx"]) if chunk.get("mapx") else None,
            "mapy":       float(chunk["mapy"]) if chunk.get("mapy") else None,
            "firstimage": chunk.get("firstimage", ""),
            "overview":   chunk.get("overview", ""),
            "chunk_text": chunk.get("chunk_text", ""),
        })

        add_rel("LOCATED_IN", sid, f"region_{l_rgn}_{l_sig}")
        if cat:
            add_rel("IN_CATEGORY", sid, f"cat_{cat}")
        if ct:
            ct_id = f"ct_{ct}"
            add_node(ct_id, ["ContentType"], {"code": ct, "name": CONTENT_TYPE_MAP.get(ct, ct)})
            add_rel("HAS_CONTENT_TYPE", sid, ct_id)
        if lv1:
            add_node(f"cls_{lv1}", ["LclsSystm"],
                     {"code": lv1, "name": code_map.get(lv1, {}).get("name", lv1), "level": 1})
        if lv2:
            add_node(f"cls_{lv2}", ["LclsSystm"],
                     {"code": lv2, "name": code_map.get(lv2, {}).get("name", lv2), "level": 2})
            if lv1:
                add_rel("BELONGS_TO", f"cls_{lv2}", f"cls_{lv1}")
        if lv3:
            add_node(f"cls_{lv3}", ["LclsSystm"],
                     {"code": lv3, "name": code_map.get(lv3, {}).get("name", lv3), "level": 3})
            if lv2:
                add_rel("BELONGS_TO", f"cls_{lv3}", f"cls_{lv2}")
            add_rel("CLASSIFIED_AS", sid, f"cls_{lv3}")

    return list(nodes.values()), relationships


def main():
    parser = argparse.ArgumentParser(description="chunks.json → GraphDB Property Graph JSON 변환")
    parser.add_argument("--input",  required=True, help="chunks.json 경로")
    parser.add_argument("--output", default="./data/graphdb", help="출력 디렉토리")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)
    service_key = get_service_key()

    with open(args.input, encoding="utf-8") as f:
        chunks_data = json.load(f)

    chunks = chunks_data["chunks"]
    meta   = chunks_data["meta"]
    region = meta.get("region", "unknown")
    slug   = region.replace(" ", "_")

    print(f"[{region}] {len(chunks)}개 chunk → GraphDB 변환 중...")

    code_map = fetch_lclssystm_codes(service_key) if service_key else {}
    nodes, rels = build_graph(chunks, code_map, meta)

    label_cnt = {}
    for n in nodes:
        for l in n["labels"]:
            label_cnt[l] = label_cnt.get(l, 0) + 1
    rel_cnt = {}
    for r in rels:
        rel_cnt[r["type"]] = rel_cnt.get(r["type"], 0) + 1

    output = {
        "metadata": {
            "region": region, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "한국관광공사 TourAPI v4.4",
            "total_nodes": len(nodes), "total_rels": len(rels),
            "stats": {"nodes_by_label": label_cnt, "rels_by_type": rel_cnt},
            "node_labels": ["TourismSpot", "Region", "Category", "ContentType", "LclsSystm"],
            "rel_types": ["LOCATED_IN", "IN_CATEGORY", "HAS_CONTENT_TYPE",
                          "CLASSIFIED_AS", "BELONGS_TO", "PART_OF"],
        },
        "nodes": nodes,
        "relationships": rels,
    }

    out_path = os.path.join(args.output, f"{slug}_graphdb.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"완료: 노드 {len(nodes)}개, 관계 {len(rels)}개 → {out_path}")
    for l, c in label_cnt.items():
        print(f"  [{l}] {c}개")
    for r, c in rel_cnt.items():
        print(f"  -{r}-> {c}개")


if __name__ == "__main__":
    main()

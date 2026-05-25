# TourAPI Scraper

한국관광공사 TourAPI v4.4를 활용하여 **시군구 단위 관광정보를 수집**하고,  
RAG 파이프라인 및 GraphDB 적재에 적합한 형태로 변환하는 스크립트 모음입니다.

## 주요 기능

- 시군구명만 입력하면 법정동 코드 자동 조회
- 6개 카테고리 전체 수집 (축제/공연/행사, 체험, 역사, 레저, 자연, 문화)
- `detailCommon2` API로 overview 텍스트 수집 → RAG chunk 생성
- Property Graph JSON 변환 (Neo4j / ArangoDB 호환)

## 빠른 시작

```bash
# 1. 의존성 설치
pip install -r requirements.txt

# 2. 환경변수 설정
cp .env.example .env
# .env 파일에서 TOUR_API_KEY 값 입력

# 3. 목록 수집
python scripts/scrape_region.py --region 산청군 --output ./data/raw

# 4. 상세(overview) 수집
python scripts/fetch_detail.py \
    --input ./data/raw/산청군_tourism_all.json \
    --output ./data/chunks

# 5. GraphDB 변환
python scripts/convert_to_graphdb.py \
    --input ./data/chunks/산청군_chunks.json \
    --output ./data/graphdb
```

## 디렉토리 구조

```
tourapi_scraper/
├── scripts/
│   ├── scrape_region.py       # Step 1: 목록 수집
│   ├── fetch_detail.py        # Step 2: 상세(overview) 수집
│   └── convert_to_graphdb.py  # Step 3: GraphDB JSON 변환
├── data/
│   ├── raw/                   # 수집된 원본 목록 데이터
│   ├── chunks/                # RAG chunk JSON
│   └── graphdb/               # Property Graph JSON
├── docs/
│   ├── manual.md              # TourAPI v4.4 맞춤 매뉴얼
│   └── graphdb_schema.md      # GraphDB 스키마 설계서
├── .env.example
├── .gitignore
└── requirements.txt
```

## 출력 파일

| 파일 | 설명 |
|---|---|
| `{지역}_tourism_all.json` | 카테고리별 통합 목록 |
| `{지역}_chunks.json` | RAG용 chunk (chunk_text 필드 포함) |
| `{지역}_graphdb.json` | Property Graph (nodes + relationships) |

## 상세 문서

- 📖 [TourAPI v4.4 맞춤 매뉴얼](docs/manual.md)
- 🗂️ [GraphDB 스키마 설계서](docs/graphdb_schema.md)

## API 한도

개발계정 기준 **일 1,000건**. 산청군(106개 항목) 전체 파이프라인 실행 시 약 156회 사용.

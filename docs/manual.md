# 한국관광공사 TourAPI v4.4 활용 맞춤 매뉴얼

> 작성일: 2026-05-25 | 기반 버전: TourAPI v4.4 (KorService2)  
> 실전 작업(산청군 스크래핑)에서 확인된 내용을 중심으로 작성한 실용 가이드입니다.

---

## 목차
1. [핵심 변경사항 (v4.4)](#1-핵심-변경사항-v44)
2. [API 기본 정보](#2-api-기본-정보)
3. [지역 코드 조회 전략](#3-지역-코드-조회-전략)
4. [카테고리별 수집 파라미터](#4-카테고리별-수집-파라미터)
5. [자주 발생하는 오류와 해결법](#5-자주-발생하는-오류와-해결법)
6. [일일 요청 한도 관리](#6-일일-요청-한도-관리)
7. [데이터 파이프라인 전체 흐름](#7-데이터-파이프라인-전체-흐름)
8. [GraphDB 스키마 요약](#8-graphdb-스키마-요약)
9. [신규 지역 추가 체크리스트](#9-신규-지역-추가-체크리스트)

---

## 1. 핵심 변경사항 (v4.4)

> [!IMPORTANT]
> v4.3 → v4.4에서 **파라미터가 대폭 변경**되었습니다. 이전 코드를 그대로 쓰면 오류가 납니다.

### 삭제된 파라미터 (더 이상 사용 불가)

| 파라미터 | 설명 | 오류 코드 |
|---|---|---|
| `areaCode` | 광역시도 코드 | `INVALID_REQUEST_PARAMETER_ERROR` |
| `sigunguCode` | 시군구 코드 | `INVALID_REQUEST_PARAMETER_ERROR` |
| `listYN` | 목록 구분 | `INVALID_REQUEST_PARAMETER_ERROR` |
| `overviewYN` | 개요 조회 여부 | 자동 응답으로 변경 |
| `defaultYN` | 기본정보 조회 여부 | 삭제 |
| `contentTypeId` (키워드 검색) | 키워드 검색의 관광타입 | 삭제 |

### 새로 추가된 파라미터

| 파라미터 | 설명 | 예시 |
|---|---|---|
| `lDongRegnCd` | **법정동 시도 코드** (areaCode 대체) | `48` (경상남도) |
| `lDongSignguCd` | **법정동 시군구 코드** (sigunguCode 대체) | `860` (산청군) |
| `lclsSystm1` | 신분류체계 대분류 | `NA`, `HS`, `EV` 등 |
| `lclsSystm2` | 신분류체계 중분류 | `NA01`, `HS01` 등 |
| `lclsSystm3` | 신분류체계 소분류 | `NA010400` 등 |

### 추가된 API

| 오퍼레이션 | 설명 |
|---|---|
| `ldongCode2` | 법정동 코드 조회 (시도 / 시군구) |
| `lclsSystmCode2` | 신분류체계 코드 조회 (대/중/소분류) |

---

## 2. API 기본 정보

```
Base URL : http://apis.data.go.kr/B551011/KorService2
프로토콜 : HTTP / HTTPS 모두 지원
인증 방식 : serviceKey 파라미터 (URL 인코딩 불필요 — requests 라이브러리가 자동 처리)
응답 형식 : XML (기본) / JSON (_type=json 파라미터 추가)
일일 한도 : 개발계정 1,000건
```

### 공통 필수 파라미터

```python
{
    "serviceKey": "발급받은 서비스키",
    "MobileOS":   "ETC",          # IOS | AND | WEB | ETC
    "MobileApp":  "앱이름",        # 통계 집계용, 필수
    "_type":      "json",
    "numOfRows":  1000,            # 1회 최대 요청 (한도 절약)
    "pageNo":     1,
}
```

---

## 3. 지역 코드 조회 전략

### ❌ 예전 방식 (v4.3 이하, 더 이상 안 됨)
```
areaCode=36 (경상남도) + sigunguCode=9 (산청군)
```

### ✅ v4.4 방식: 법정동 코드 사용

**Step 1.** 시도 목록 조회
```
GET /ldongCode2?serviceKey=...&numOfRows=50&_type=json
```
응답 예: `{"code": "48", "name": "경상남도"}`

**Step 2.** 해당 시도의 시군구 조회
```
GET /ldongCode2?serviceKey=...&lDongRegnCd=48&numOfRows=100&_type=json
```
응답 예: `{"code": "860", "name": "산청군"}`

### 주요 지역 코드 참고표 (실측값)

| 시도 | lDongRegnCd | 시군구 | lDongSignguCd |
|---|---|---|---|
| 서울특별시 | 11 | (구별 조회 필요) | — |
| 부산광역시 | 26 | (구별 조회 필요) | — |
| 경상남도 | 48 | 산청군 | 860 |
| 경상남도 | 48 | 거창군 | — |
| 전라남도 | 46 | — | — |
| 경기도 | 41 | — | — |
| 강원특별자치도 | 51 | — | — |
| 제주특별자치도 | 50 | — | — |

> [!TIP]
> `scrape_region.py --region 지역명` 실행 시 자동으로 법정동 코드를 조회합니다.  
> 코드를 이미 알고 있다면 `--l-rgn 48 --l-sig 860` 옵션으로 직접 지정해 API 호출을 절약하세요.

---

## 4. 카테고리별 수집 파라미터

### 엔드포인트 선택 기준

| 카테고리 | 엔드포인트 | 핵심 파라미터 |
|---|---|---|
| **축제/공연/행사** | `searchFestival2` | `eventStartDate` (필수!), `eventEndDate` |
| **체험관광** | `areaBasedList2` | `contentTypeId=12`, `cat2=A0203` |
| **역사관광** | `areaBasedList2` | `contentTypeId=12`, `cat2=A0201` |
| **레저스포츠** | `areaBasedList2` | `contentTypeId=28` |
| **자연관광** | `areaBasedList2` | `contentTypeId=12`, `cat1=A01` |
| **문화관광** | `areaBasedList2` | `contentTypeId=14` |

> [!WARNING]
> `searchFestival2`는 `eventStartDate`가 **필수 파라미터**입니다. 없으면 오류 발생.  
> 전체 기간 조회 시: `eventStartDate=20000101`, `eventEndDate=20991231`

### ContentTypeId 코드표

| ID | 분류 |
|---|---|
| 12 | 관광지 |
| 14 | 문화시설 |
| 15 | 축제/공연/행사 |
| 25 | 여행코스 |
| 28 | 레포츠 |
| 32 | 숙박 |
| 38 | 쇼핑 |
| 39 | 음식점 |

### cat1 / cat2 주요 코드

| cat1 | 의미 | cat2 | 의미 |
|---|---|---|---|
| A01 | 자연 | A0101 | 자연관광지 |
| A01 | 자연 | A0102 | 관광자원 |
| A02 | 인문(문화/교육) | A0201 | 역사관광지 |
| A02 | 인문(문화/교육) | A0202 | 휴양관광지 |
| A02 | 인문(문화/교육) | A0203 | 체험관광지 |
| A03 | 레포츠 | A0302 | 육상 레포츠 |
| A03 | 레포츠 | A0303 | 수상 레포츠 |

### 신분류체계 (lclsSystm) 주요 코드

| lclsSystm1 | 의미 | lclsSystm2 예시 |
|---|---|---|
| NA | 자연 | NA01(산/계곡), NA02(강/바다) |
| HS | 역사/문화/기념물 | HS01(역사유적), HS03(사찰/성지) |
| EV | 이벤트/축제 | EV01(축제), EV03(공연/행사) |
| EX | 체험관광 | EX03(농촌/어촌) |
| LS | 레저스포츠 | LS02(수상레저) |
| AC | 숙박/캠핑 | AC05(캠핑) |

---

## 5. 자주 발생하는 오류와 해결법

### `INVALID_REQUEST_PARAMETER_ERROR(listYN)`
- **원인**: v4.4에서 삭제된 `listYN` 파라미터 사용
- **해결**: 파라미터 제거

### `INVALID_REQUEST_PARAMETER_ERROR(areaCode)`
- **원인**: v4.4에서 삭제된 `areaCode` 파라미터 사용
- **해결**: `lDongRegnCd` + `lDongSignguCd`로 교체

### `totalCount=0` (데이터 없음)
- **원인 1**: 해당 지역에 데이터가 실제로 없음 (정상)
- **원인 2**: `sigunguCode` 대신 `lDongSignguCd`를 쓰지 않았거나, 코드값 오류
- **확인법**: `lDongSignguCd` 없이 `lDongRegnCd`만으로 먼저 조회하여 totalCount 확인

### JSON 파싱 실패 (XML 응답)
- **원인**: `_type=json` 파라미터 누락
- **해결**: `"_type": "json"` 추가

### `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`
- **원인**: 키 미등록 또는 활용 신청 미완료
- **해결**: https://data.go.kr/ 에서 신청 후 약 10분 대기

---

## 6. 일일 요청 한도 관리

> 개발계정: **일 1,000건**

### 한도 최적화 전략

| 전략 | 절감 효과 |
|---|---|
| `numOfRows=1000` 설정 | 페이지 수 최소화 |
| 법정동 코드 캐싱 (`ldong_sido.json`) | 재실행 시 코드 조회 생략 |
| 신분류체계 코드 캐싱 (`lclssystm_codes.json`) | 재실행 시 코드 조회 생략 |
| 코드 직접 지정 (`--l-rgn`, `--l-sig`) | 코드 조회 API 생략 |

### 산청군 실전 사용량

| 단계 | 요청 수 | 누적 |
|---|---|---|
| 법정동 코드 조회 (시도 1회 + 시군구 13회) | 14 | 14 |
| 카테고리별 수집 6회 | 6 | 20 |
| overview 수집 106회 | 106 | 126 |
| 신분류체계 코드 조회 | ~30 | 156 |
| **합계** | **~156회** | 1,000 중 **15.6%** |

---

## 7. 데이터 파이프라인 전체 흐름

```
[환경 준비]
.env 파일에 TOUR_API_KEY 설정

    ↓

[Step 1] 목록 수집
python scripts/scrape_region.py --region 지역명 --output ./data/raw
  → {지역}_tourism_all.json     (카테고리별 통합)
  → {지역}_축제공연행사.json 등  (카테고리별 개별)

    ↓

[Step 2] 상세(overview) 수집
python scripts/fetch_detail.py \
  --input ./data/raw/{지역}_tourism_all.json \
  --output ./data/chunks
  → {지역}_chunks.json  (RAG chunk 텍스트 포함)

    ↓

[Step 3] GraphDB 변환
python scripts/convert_to_graphdb.py \
  --input ./data/chunks/{지역}_chunks.json \
  --output ./data/graphdb
  → {지역}_graphdb.json  (nodes + relationships)

    ↓

[활용]
- chunk_text 필드 → 임베딩 모델 → 벡터 DB
- graphdb.json → Neo4j / ArangoDB 적재
```

---

## 8. GraphDB 스키마 요약

### 노드 타입

| Label | 주요 속성 | 수량(산청군 기준) |
|---|---|---|
| `TourismSpot` | contentid, title, address, overview, chunk_text, mapx, mapy | 106 |
| `Region` | name, level, lDongRegnCd, lDongSignguCd | 2 |
| `Category` | name | 6 |
| `ContentType` | code, name | 4 |
| `LclsSystm` | code, name, level(1/2/3) | 58 |

### 관계 타입

```
(TourismSpot)-[LOCATED_IN]→(Region)
(TourismSpot)-[IN_CATEGORY]→(Category)
(TourismSpot)-[HAS_CONTENT_TYPE]→(ContentType)
(TourismSpot)-[CLASSIFIED_AS]→(LclsSystm{level=3})
(LclsSystm{level=3})-[BELONGS_TO]→(LclsSystm{level=2})
(LclsSystm{level=2})-[BELONGS_TO]→(LclsSystm{level=1})
(Region:시군구)-[PART_OF]→(Region:시도)
```

---

## 9. 신규 지역 추가 체크리스트

- [ ] `.env` 파일에 `TOUR_API_KEY` 설정 확인
- [ ] `scrape_region.py --region {지역명}` 실행
  - [ ] 법정동 코드 자동 탐색 성공 확인
  - [ ] 카테고리별 totalCount 확인 (0이면 해당 카테고리 데이터 없음 — 정상)
- [ ] `fetch_detail.py` 실행 → `_chunks.json` 생성 확인
  - [ ] 실패 건수 확인 (`_failed.json` 존재 여부)
- [ ] `convert_to_graphdb.py` 실행 → `_graphdb.json` 생성 확인
- [ ] `chunk_text` 샘플 육안 검토 (한글 깨짐 없는지)
- [ ] 노드/관계 수 이상 없는지 확인

---

## 참고 링크

- 공공데이터포털: https://data.go.kr/
- TourAPI 활용가이드: https://api.visitkorea.or.kr/
- 개방데이터 문의: tourapi@knto.or.kr / 070-4287-3219

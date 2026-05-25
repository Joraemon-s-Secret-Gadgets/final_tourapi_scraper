# 산청군 관광 정보 GraphDB 스키마 설계

## 개요

산청군 관광 데이터(106개 항목)를 **Property Graph** 모델로 설계합니다.  
Neo4j / Amazon Neptune / ArangoDB 등 표준 Property Graph DB와 호환되는 구조입니다.

---

## Node (노드) 정의

### 1. `Region` — 지역

| 속성 | 타입 | 설명 | 예시 |
|---|---|---|---|
| `id` | String (PK) | 고유 식별자 | `region_48`, `region_48_860` |
| `name` | String | 지역명 | `경상남도`, `산청군` |
| `level` | String | 행정 단위 | `시도`, `시군구` |
| `lDongRegnCd` | String | 법정동 시도 코드 | `48` |
| `lDongSignguCd` | String | 법정동 시군구 코드 | `860` (시군구만) |

### 2. `TourismSpot` — 관광 콘텐츠 (핵심 노드)

| 속성 | 타입 | 설명 |
|---|---|---|
| `id` | String (PK) | `sancheong_{contentid}` |
| `contentid` | String | TourAPI 콘텐츠 ID |
| `title` | String | 명칭 |
| `address` | String | 주소 (addr1) |
| `tel` | String | 전화번호 |
| `homepage` | String | 홈페이지 URL |
| `mapx` | Float | 경도 (WGS84) |
| `mapy` | Float | 위도 (WGS84) |
| `firstimage` | String | 대표 이미지 URL |
| `overview` | String | 개요 텍스트 |
| `chunk_text` | String | RAG 임베딩용 텍스트 |

### 3. `Category` — 수집 카테고리 (6종)

| 속성 | 타입 | 설명 | 값 |
|---|---|---|---|
| `id` | String (PK) | `cat_{name}` | `cat_역사관광` |
| `name` | String | 카테고리명 | `역사관광`, `자연관광` 등 |

### 4. `ContentType` — TourAPI 콘텐츠 타입

| 속성 | 타입 | 설명 | 예시 |
|---|---|---|---|
| `id` | String (PK) | `ct_{code}` | `ct_12` |
| `code` | String | ContentTypeId | `12`, `14`, `15`, `28` |
| `name` | String | 타입명 | `관광지`, `문화시설`, `축제/공연/행사`, `레포츠` |

### 5. `LclsSystm` — 신분류체계 노드 (대/중/소분류 통합)

| 속성 | 타입 | 설명 | 예시 |
|---|---|---|---|
| `id` | String (PK) | `cls_{code}` | `cls_HS`, `cls_HS01`, `cls_HS010900` |
| `code` | String | 분류 코드 | `HS`, `HS01`, `HS010900` |
| `name` | String | 분류명 | `역사/문화/기념물`, `역사유적지구` 등 |
| `level` | Integer | 분류 레벨 | `1`, `2`, `3` |

---

## Relationship (관계) 정의

### 지역 계층
```
(Region:시군구)-[:PART_OF]->(Region:시도)
```
- 산청군 → 경상남도

### 관광지 ↔ 지역
```
(TourismSpot)-[:LOCATED_IN]->(Region)
```
- 속성: 없음

### 관광지 ↔ 카테고리
```
(TourismSpot)-[:IN_CATEGORY]->(Category)
```
- 우리가 수집 시 분류한 카테고리 (6종)

### 관광지 ↔ 콘텐츠 타입
```
(TourismSpot)-[:HAS_CONTENT_TYPE]->(ContentType)
```
- TourAPI의 공식 분류 (contenttypeid)

### 관광지 ↔ 신분류체계
```
(TourismSpot)-[:CLASSIFIED_AS]->(LclsSystm{level=3})
```
- 소분류 노드와 직접 연결

### 신분류체계 계층
```
(LclsSystm{level=3})-[:BELONGS_TO]->(LclsSystm{level=2})-[:BELONGS_TO]->(LclsSystm{level=1})
```
- 소분류 → 중분류 → 대분류

---

## 그래프 구조 다이어그램

```
[경상남도:Region] <--PART_OF-- [산청군:Region]
                                      ^
                                 LOCATED_IN
                                      |
                              [TourismSpot]
                             /      |      \
                   IN_CATEGORY  HAS_TYPE  CLASSIFIED_AS
                        |          |           |
                   [Category] [ContentType] [LclsSystm lv3]
                                                |
                                           BELONGS_TO
                                                |
                                          [LclsSystm lv2]
                                                |
                                           BELONGS_TO
                                                |
                                          [LclsSystm lv1]
```

---

## 예상 노드/관계 수

| 항목 | 수량 |
|---|---|
| TourismSpot 노드 | 106 |
| Region 노드 | 2 (경상남도, 산청군) |
| Category 노드 | 6 |
| ContentType 노드 | 4 (12, 14, 15, 28) |
| LclsSystm 노드 | 대분류 + 중분류 + 소분류 (동적 집계) |
| **LOCATED_IN** 관계 | 106 |
| **IN_CATEGORY** 관계 | 106 |
| **HAS_CONTENT_TYPE** 관계 | 106 |
| **CLASSIFIED_AS** 관계 | 106 |
| **BELONGS_TO** 관계 | (소분류→중분류) + (중분류→대분류) |
| **PART_OF** 관계 | 1 |

---

## 출력 파일 형식 (Property Graph JSON)

```json
{
  "metadata": { "region": "산청군", ... },
  "nodes": [
    { "id": "...", "labels": ["NodeType"], "properties": { ... } }
  ],
  "relationships": [
    {
      "id": "...",
      "type": "RELATIONSHIP_TYPE",
      "startNodeId": "...",
      "endNodeId": "...",
      "properties": {}
    }
  ]
}
```

> [!TIP]
> Neo4j의 경우 `LOAD CSV` 또는 `neo4j-admin import` 명령으로 직접 적재 가능합니다.  
> ArangoDB는 nodes → collections, relationships → edge collections로 매핑합니다.

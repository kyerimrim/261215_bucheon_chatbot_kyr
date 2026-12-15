# 261215_bucheon_chatbot_kyr

> Groq API로 만든 터미널 챗봇
>
> **Poké Coach — AI 포켓몬 도감 및 배틀 코치**
>
> PokéAPI를 활용하여 포켓몬 정보를 조회하고, 타입 상성과
> 능력치를 분석하여 맞춤형 배틀 전략을 제공하는 AI 챗봇

## 1. 기능

- **포켓몬 도감 검색**
  - 포켓몬 이름 및 도감 번호 조회
  - 타입, 특성, 기본 종족값 조회
  - 한글 이름 및 도감 설명 제공

- **타입 상성 분석**
  - 포켓몬 타입별 약점 및 저항 분석
  - 복합 타입 상성 계산
  - 공격 타입에 따른 데미지 배율 계산 (0배, 0.25배, 0.5배, 1배, 2배, 4배)

- **포켓몬 배틀 분석**
  - 사용자 포켓몬과 상대 포켓몬 비교
  - 공격, 방어, 스피드 등 기본 종족값 비교
  - 타입 상성에 따른 유불리 분석

- **AI 배틀 전략 추천**
  - Groq API를 활용한 맞춤형 배틀 전략 제공
  - PokéAPI 조회 데이터 및 상성 계산 결과 기반 답변
  - 상대 포켓몬의 약점을 활용한 공격 전략 추천

- **타입별 포켓몬 목록**
  - 타입에 속한 포켓몬 전체 목록과 마리 수 조회 (기본 모습 기준)

- **종족값 순위**
  - HP, 공격, 방어, 특수공격, 특수방어, 스피드, 합계 기준 정렬
  - 타입별 또는 전체 포켓몬에서 높은 순 / 낮은 순 조회 (기본 5마리, 최대 20마리)

- **대화형 챗봇**
  - 터미널 기반 사용자 입력 및 AI 답변 출력
  - 이전 대화 기록 유지 및 연속 질문 지원 (예: "그럼 이상해꽃은 어때?", "그중에 스피드 빠른 애는?")
  - Groq 호출 실패(사용 한도 초과 등) 시 Gemini API로 자동 전환
  - 시작 로고(pyfiglet) 및 색상 구분(termcolor): 질문 노란색, AI 답변 하늘색, 주요 분석 결과 초록색
  - 종료 명령어를 통한 챗봇 종료

## 2. 파일 구성

```text
261215_bucheon_chatbot_kyr/
├── chatbot.py        # 챗봇 실행 파일 (질문 분석, Groq/Gemini 호출, 화면 출력)
├── battle.py         # 타입 상성 계산, 두 포켓몬 비교
├── pokeapi.py        # PokéAPI 조회 (도감, 한글 이름, 타입 목록, 종족값)
├── ko_names.json     # 한글 이름 → 도감 번호 (자동 생성)
├── type_chart.json   # 18개 타입 상성표 (자동 생성)
├── all_stats.json    # 전체 포켓몬 종족값 (자동 생성)
├── requirements.txt  # 필요한 라이브러리 목록
└── README.md
```

> `*.json` 파일은 없으면 처음 실행할 때 PokéAPI에서 받아 자동으로 만들어집니다.

## 3. 설치

아래 두 방법 중 하나를 골라 이 폴더의 터미널에서 실행합니다.

### 방법 1. Anaconda 사용

```bash
conda create -n poketmon python=3.11
conda activate poketmon
pip install -r requirements.txt
```

### 방법 2. Anaconda 없이 설치 (venv)

1. [python.org](https://www.python.org/downloads/)에서 Python 3.11을 설치합니다. (Windows는 설치 첫 화면에서 **Add python.exe to PATH** 체크)
2. 가상환경을 만들고 라이브러리를 설치합니다.

**Windows**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> PowerShell에서 "스크립트를 실행할 수 없습니다" 오류가 나면 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`를 한 번 실행한 뒤 다시 시도합니다.

**Mac / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 4. API 키 설정

`.env` 파일을 이 폴더 또는 상위 폴더에 만들고 아래처럼 작성합니다.

```env
POKETMON_GROQ_KEY=발급받은_Groq_키
POKETMON_GEMINI_KEY=발급받은_Gemini_키
```

> `.env` 파일은 GitHub에 올리지 않습니다. (`.gitignore`에 등록)

### Groq API

- 기본으로 사용하는 LLM
- 키 발급: https://console.groq.com/keys

### Gemini API

- Groq 호출에 실패했을 때 사용하는 예비 LLM
- 키 발급: https://aistudio.google.com/apikey

### PokéAPI

- 별도의 API 키 발급 없이 사용 가능
- 공식 문서: https://pokeapi.co/docs/v2
- 타입 상성 데이터 출처: `type` 엔드포인트의 `damage_relations`

## 5. 실행

설치할 때 만든 가상환경을 켠 상태에서 실행합니다.

```bash
python chatbot.py
```

> 가상환경 켜기: Anaconda는 `conda activate poketmon`, venv는 `.venv\Scripts\activate` (Mac / Linux는 `source .venv/bin/activate`)

| 질문 예시 | 기능 |
|------|------|
| `피카츄 알려줘`, `25번` | 도감 검색 |
| `전기 타입 약점은?` | 타입 상성 |
| `얼음 타입엔 뭐 있어?` | 타입별 포켓몬 목록 |
| `불꽃 포켓몬 중 종족값 높은 순으로 3마리` | 종족값 순위 |
| `피카츄로 리자몽 이길 수 있어?` | 배틀 분석 (먼저 적은 쪽이 내 포켓몬) |
| `exit` | 종료 |

## 6. 동작 흐름도 (Flowchart)

```mermaid
flowchart TD
    A([시작]) --> B[이름, 상성표, 종족값 데이터 준비]
    B --> C[/질문 입력/]
    C --> D{exit?}
    D -- 예 --> Z([종료])
    D -- 아니오 --> E{질문에 포켓몬 이름이나 번호가 있나?}
    E -- 있음 --> F[도감 조회 + 상성 계산<br/>2마리면 배틀 비교]
    E -- 없음 --> G{종족값 순위 질문인가?}
    G -- 예 --> H[종족값 정렬]
    G -- 아니오 --> I{타입 질문인가?}
    I -- 예 --> J[타입 상성 + 포켓몬 목록]
    I -- 아니오 --> L
    F --> K[/분석 결과 출력/]
    H --> K
    J --> K
    K --> L[질문 + 조회 데이터 + 최근 대화를 Groq에 전달]
    L --> M{Groq 성공?}
    M -- 예 --> O[/AI 답변 출력/]
    M -- 아니오 --> N[Gemini에 전달]
    N --> O
    O --> P[대화 기록에 저장]
    P --> C
```

> 상성과 종족값은 파이썬이 계산하고, LLM은 그 결과를 바탕으로 설명과 전략을 답합니다.

## 7. 실행 화면

### 포켓몬 도감 검색

```text
나 : 피카츄 알려줘

[No.25] 피카츄
타입 : 전기
특성 : 정전기, 피뢰침(숨겨진 특성)
  HP : 35
  공격 : 55
  방어 : 40
  특수공격 : 50
  특수방어 : 50
  스피드 : 90
설명 : 뺨의 양쪽에 작은 전기 주머니가 있다. 위기 상황일 때 방전한다.
[피카츄 상성] 타입 : 전기
  받는 데미지 2배 : 땅
  받는 데미지 0.5배 : 전기, 비행, 강철
```

### 타입 상성 분석

```text
나 : 전기 타입 약점은?

[전기 타입 상성]
  공격할 때 2배 : 물, 비행
  공격받을 때 2배 : 땅
  공격할 때 0.5배 : 전기, 풀, 드래곤
  공격받을 때 0.5배 : 전기, 비행, 강철
  공격할 때 0배 : 땅
  공격받을 때 0배 : 없음
```

### 종족값 순위

```text
나 : 그중에 스피드 빠른 애 3마리

[전기 타입 스피드 높은 순위]
  1. 레지에레키 : 200
  2. 붐볼 : 150
  3. 제라오라 : 143
```

### AI 배틀 전략 추천

```text
나 : 데구리로 피카츄 이길 수 있어?

(도감, 상성 출력 생략)
[배틀 분석] 나 : 데구리 / 상대 : 피카츄
  HP : 55 vs 35 (데구리 우세)
  공격 : 95 vs 55 (데구리 우세)
  방어 : 115 vs 40 (데구리 우세)
  특수공격 : 45 vs 50 (피카츄 우세)
  특수방어 : 45 vs 50 (피카츄 우세)
  스피드 : 35 vs 90 (피카츄 우세)
  합계 : 390 vs 320
  데구리의 공격 : 땅 타입 2배
  피카츄의 공격 : 전기 타입 0배
  타입 상성 결과 : 데구리 유리

AI 답변 : 데구리가 피카츄에 비해 유리해. HP·공격·방어가 모두 높아 피카츄의 전기 공격을 견딜 수 있어. 피카츄는 전기 타입이라 데구리에게 0배 데미지이고, 데구리의 땅 타입 물리 공격은 2배가 돼. 물리 공격으로 먼저 눌러서 피카츄를 제압하고, 방어를 유지하면서 전기 공격을 무시해.
```

> AI 답변은 실행할 때마다 달라질 수 있습니다. 기술, 레벨, 특성은 계산에 포함되지 않습니다.

## 8. 사용 모델

| 항목 | 내용 |
|------|------|
| LLM | Groq API (기본), Gemini API (예비) |
| 모델명 | `openai/gpt-oss-120b` (Groq), `gemini-flash-lite-latest` (Gemini) |
| 외부 API | PokéAPI |
| 개발 언어 | Python 3.11 |
| 개발 환경 | VSCode |
| 사용 패키지 | groq, python-dotenv, termcolor, pyfiglet |
| 인터페이스 | Terminal |

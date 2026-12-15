import json
import os
import re
import urllib.request

import pyfiglet
from dotenv import load_dotenv
from groq import Groq, GroqError
from termcolor import colored

from battle import get_defense, load_type_chart, make_battle_report, make_type_report
from pokeapi import (TYPE_KO, find_names, get_pokemon, get_type_numbers,
                     load_all_stats, load_ko_names, make_pokemon_report)

# 1. .env 가져오기
load_dotenv()

# 2. 키 가져오기 (max_retries=0 : 한도 초과면 기다리지 않고 바로 Gemini로)
client = Groq(api_key=os.getenv("POKETMON_GROQ_KEY"), max_retries=0)
GEMINI_KEY = os.getenv("POKETMON_GEMINI_KEY")

GROQ_MODEL = "openai/gpt-oss-120b"
GEMINI_MODEL = "gemini-flash-lite-latest"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MAX_HISTORY = 10    # AI에게 보낼 최근 대화 개수 (너무 길면 한도를 빨리 씀)

# 3. 페르소나
SYSTEM = {"role": "system", "content": """너는 포켓몬 배틀 코치 'Poké Coach'야.
- 항상 한국어로, 터미널에서 읽기 쉽게 짧은 문장으로 답해. 표와 마크다운 기호(**, #, |)는 쓰지 마.
- 질문에 [조회 데이터]가 있으면 그 안의 타입, 배율, 종족값만 사실로 사용하고 직접 다시 계산하지 마.
- 배틀 질문에는 유불리를 먼저 한 문장으로 말하고, 이유와 추천 전략을 합쳐 5문장 이내로 알려줘.
- 두 포켓몬 사이의 배율은 [배틀 분석]에 적힌 것만 말해. 거기 없는 배율은 추측하지 말고 언급하지 마.
- 조회 데이터에 없는 포켓몬 이름이나 마리 수는 말하지 마.
- [순위] 데이터가 있으면 그 순서와 수치 그대로 말해. 순위 데이터 없이 누가 더 빠르거나 강한지 추측하지 마.
- 타입 상성만 보지 말고 종족값 차이도 함께 고려해.
- 조회 데이터에 없는 기술 이름, 아이템 이름, 수치는 말하지 마. 기술은 "전기 타입 공격"처럼 타입으로만 말해."""}

names = load_ko_names()
numbers = {number: name for name, number in names.items()}  # {25: "피카츄", ...}
chart = load_type_chart()
all_stats = load_all_stats(names)
cache = {}  # 한 번 조회한 포켓몬은 다시 요청하지 않기
type_cache = {}     # 한 번 조회한 타입 목록도 다시 요청하지 않기
last_battle = {"enemy": None}   # 직전 배틀의 상대 (이어지는 질문에 사용)
last_type = {"types": []}       # 직전에 물어본 타입 ("그중에 빠른 애는?"에 사용)
BATTLE_WORDS = ("그럼", "그러면", "어때", "이길", "이겨", "상대", "싸우")


# 4. 포켓몬 조회 (cache에 있으면 꺼내 쓰기)
def lookup(name: str):
    if name not in cache:
        cache[name] = get_pokemon(names[name])
    return cache[name]


# 5. 타입 하나의 상성 글  예) "전기 타입은 뭐에 약해?"
def make_single_type_report(type_en: str):
    lines = [f"[{TYPE_KO[type_en]} 타입 상성]"]
    for multiplier in (2, 0.5, 0):
        attack = [TYPE_KO[t] for t in TYPE_KO if chart[type_en][t] == multiplier]
        defend = get_defense([type_en], chart)[multiplier]
        lines.append(f"  공격할 때 {multiplier}배 : {', '.join(attack) or '없음'}")
        lines.append(f"  공격받을 때 {multiplier}배 : {', '.join(defend) or '없음'}")
    return "\n".join(lines)


# 타입에 속한 포켓몬 목록 글  예) "얼음 타입엔 뭐 있어?"
MATCHUP_WORDS = ("약점", "약해", "약한", "강해", "강한", "상성", "저항", "몇 배", "몇배")

def get_type_names(type_en: str):
    if type_en not in type_cache:
        type_cache[type_en] = [numbers[n] for n in get_type_numbers(type_en) if n in numbers]
    return type_cache[type_en]

def make_type_list(type_en: str):
    type_names = get_type_names(type_en)
    lines = [f"[{TYPE_KO[type_en]} 타입 포켓몬] 총 {len(type_names)}마리"]
    for i in range(0, len(type_names), 10):     # 한 줄에 10마리씩
        lines.append(f"  {', '.join(type_names[i:i + 10])}")
    return "\n".join(lines)


# 질문 속 타입 찾기  예) "얼음 타입", "얼음 포켓몬" => ["ice"]
def find_types(q: str):
    if "타입" in q or "상성" in q:
        return [en for en, ko in TYPE_KO.items() if ko in q]
    return [en for en, ko in TYPE_KO.items() if re.search(rf"{ko} ?포켓몬", q)]


# 종족값 순위  예) "얼음 타입 중 스피드 빠른 5마리"
# "특수공격"에 "공격"이 들어 있으니 특수공격, 특수방어를 먼저 확인
STAT_WORDS = {
    "특수공격": ("특수공격", "특수 공격", "특공"),
    "특수방어": ("특수방어", "특수 방어", "특방"),
    "스피드": ("스피드", "속도", "빠른", "빨라", "빠르", "느린", "느려"),
    "공격": ("공격",),
    "방어": ("방어",),
    "HP": ("HP", "hp", "체력"),
    "합계": ("종족값", "합계", "총합", "제일 강", "가장 강", "제일 센", "가장 센"),
}
LOW_WORDS = ("낮은", "느린", "느려", "낮아")
RANK_WORDS = LOW_WORDS + ("높은", "빠른", "순위", "순서", "순으로", "가장", "제일", "좋은")

def find_rank_stat(q: str):
    # "얼음 타입 공격에 제일 약한 타입은?" 같은 상성 질문은 순위가 아님
    if any(word in q for word in ("약점", "약한", "약해", "상성", "저항", "몇 배", "몇배", "타입에 강")):
        return None
    if not any(word in q for word in RANK_WORDS):
        return None
    for stat, words in STAT_WORDS.items():
        if any(word in q for word in words):
            return stat
    return None

def make_rank_report(title: str, group: list, stat: str, q: str):
    low = any(word in q for word in LOW_WORDS)
    count = re.search(r"(\d+) ?(마리|위|명|개)", q)
    count = max(1, min(int(count[1]), 20)) if count else 5     # 기본 5마리, 최대 20마리
    ranking = sorted(group, key=lambda name: all_stats[name][stat], reverse=not low)
    lines = [f"[{title} {stat} {'낮은' if low else '높은'} 순위]"]
    for i, name in enumerate(ranking[:count], start=1):
        lines.append(f"  {i}. {name} : {all_stats[name][stat]}")
    return "\n".join(lines)


# 6. 질문에 필요한 데이터 모으기 (없으면 빈 글자)
def make_data(q: str):
    # 6-1. "25번" 또는 "25" => "피카츄"로 바꾼 뒤 이름 찾기
    text = re.sub(r"(\d+)번(?!째)|^(\d+)$", lambda m: numbers.get(int(m[1] or m[2]), m[0]), q)
    found = find_names(text, names)
    if len(found) > 2:
        print(f"(한 번에 2마리까지 분석해요 : {found[0]}, {found[1]})")
    found = found[:2]

    # "그럼 이상해꽃은 어때?" => 직전 상대와 다시 비교
    enemy = last_battle["enemy"]
    if len(found) == 1 and enemy and enemy != found[0] and any(word in q for word in BATTLE_WORDS):
        found.append(enemy)
    pokemons = [lookup(name) for name in found]
    if len(found) == 2:
        last_battle["enemy"] = found[1]

    # 6-2. 포켓몬이 있으면 도감 + 상성, 2마리면 배틀 비교까지
    reports = []
    for pokemon in pokemons:
        reports.append(make_pokemon_report(pokemon))
        reports.append(make_type_report(pokemon, chart))
    if len(pokemons) == 2:
        reports.append(make_battle_report(pokemons[0], pokemons[1], chart))

    if pokemons:
        last_type["types"] = []     # 화제가 바뀌었으니 직전 타입은 잊기
        return "\n".join(reports)

    # 6-3. 종족값 순위를 물어본 경우 (타입을 안 적었으면 직전 타입 사용)
    types = find_types(q)
    if types:
        last_type["types"] = types
    stat = find_rank_stat(q)
    if stat:
        everyone = "전체" in q or "모든" in q
        rank_types = types or ([] if everyone else last_type["types"])
        for en in rank_types:
            reports.append(make_rank_report(f"{TYPE_KO[en]} 타입", get_type_names(en), stat, q))
        if not rank_types and (everyone or "포켓몬" in q):
            reports.append(make_rank_report("전체 포켓몬", list(names), stat, q))
        if reports:
            return "\n".join(reports)

    # 6-4. 타입만 물어본 경우
    for en in types:
        reports.append(make_single_type_report(en))
        # 상성만 물어본 질문이면 목록은 생략
        if not any(word in q for word in MATCHUP_WORDS):
            reports.append(make_type_list(en))
    return "\n".join(reports)


# 7. Groq에게 질문
def ask_groq(messages: list):
    res = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.3     # 낮을수록 데이터에 충실한 답
    )
    return res.choices[0].message.content


# 8. Gemini에게 질문 (Groq와 같은 messages 모양을 그대로 사용)
def ask_gemini(messages: list):
    body = json.dumps({"model": GEMINI_MODEL, "messages": messages, "temperature": 0.3})
    request = urllib.request.Request(
        GEMINI_URL,
        data=body.encode("utf-8"),
        headers={"Authorization": f"Bearer {GEMINI_KEY}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())["choices"][0]["message"]["content"]


# 9. Groq 먼저, 실패하면 Gemini
def ask_ai(messages: list):
    try:
        return ask_groq(messages)
    except GroqError as e:
        print(f"(Groq 사용 불가 : {type(e).__name__} => Gemini로 답변할게요)")
        return ask_gemini(messages)


# 10. 질문 입력 받기 (입력하는 글자까지 노란색)
RESET = "\033[0m"    # 색을 원래대로 돌리는 코드

def ask_user():
    # colored()는 끝에 RESET이 붙어서 "나 : "만 노란색이 됨
    # => RESET을 떼어내고, 입력이 끝난 뒤에 직접 원래 색으로 돌리기
    print(colored("\n나 : ", "yellow").removesuffix(RESET), end="", flush=True)
    try:
        return input().strip()
    finally:
        print(RESET, end="", flush=True)


# 11. 분석 글에서 중요한 부분만 초록색으로 (화면 출력용, AI에게는 색 없는 글을 보냄)
def green(text):
    return colored(text, "green")

def color_data(data: str):
    mine = ""       # 내 포켓몬 이름
    lines = []
    for line in data.split("\n"):
        battle = re.match(r"\[배틀 분석\] 나 : (.+) / 상대 : ", line)
        stat = re.match(r"(  .+ : )(\d+) vs (\d+)(.*)", line)
        if battle:
            mine = battle[1]
        # 11-1. 도감 제목  예) [No.25] 피카츄
        elif line.startswith("[No."):
            line = green(line)
        # 11-2. 종족값 비교 : 높은 수치, 내 포켓몬이 우세한 결과
        elif stat:
            title, my_value, enemy_value, result = stat.groups()
            my_number, enemy_number = int(my_value), int(enemy_value)
            if my_number > enemy_number:
                my_value = green(my_value)
            elif my_number < enemy_number:
                enemy_value = green(enemy_value)
            if result == f" ({mine} 우세)":
                result = green(result)
            line = f"{title}{my_value} vs {enemy_value}{result}"
        # 11-3. 타입 상성 결과
        elif line.startswith("  타입 상성 결과 : "):
            title, result = line.split(" : ", 1)
            line = f"{title} : {green(result)}"
        lines.append(line)
    return "\n".join(lines)


# 12. 대화 진행
def main():
    message = []    # 대화 기록
    os.system("")   # 윈도우 터미널에서 색상 코드 켜기
    print(colored(pyfiglet.figlet_format("Pocketmon", font="slant"), "yellow"))
    print("WELCOME! 포켓몬 배틀 코치 Poké Coach 입니다. (종료: exit)")
    print("예) 피카츄 알려줘 / 25번 / 피카츄로 리자몽 이길 수 있어? / 전기 타입 약점은?")

    while True:
        q = ask_user()
        if q == "exit":
            print("대화를 종료합니다.")
            break
        if not q:
            continue

        # 12-1. 데이터를 조회해서 화면에 보여주고, 질문에도 붙이기
        try:
            data = make_data(q)
        except OSError as e:
            print(f"포켓몬 조회 실패 : {e}")
            continue
        content = q
        if data:
            print(f"\n{color_data(data)}")
            content = f"{q}\n\n[조회 데이터]\n{data}"
            # 타입 목록이 있을 때만 붙이는 안내 (없을 때 붙이면 목록을 지어냄)
            if "타입 포켓몬] 총" in data:
                content += "\n\n목록은 화면에 이미 보이니 총 마리 수와 목록 속 대표 포켓몬 5마리만 소개해."
        message.append({"role": "user", "content": content})

        # 12-2. 페르소나 + 최근 대화만 보내기
        try:
            answer = ask_ai([SYSTEM] + message[-MAX_HISTORY:])
        except OSError as e:
            print(f"AI 답변 실패 : {e}")
            message.pop()   # 답을 못 받은 질문은 기록에서 빼기
            continue
        print(colored(f"\nAI 답변 : {answer}", "cyan"))
        message.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()

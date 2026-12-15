import csv              # CSV 글자를 표처럼 읽는 도구
import difflib          # 비슷한 글자를 찾아주는 도구 (오타 처리)
import json             # 글자로 된 자료를 dict 모양으로 변경
import os
import urllib.request   # 인터넷 주소로 자료 요청

API_URL = "https://pokeapi.co/api/v2"
NAMES_URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_species_names.csv"
NAMES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ko_names.json")

STATS_URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_stats.csv"
STATS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "all_stats.json")

# API가 주는 영어 이름 => 한글 이름
TYPE_KO = {
    "normal": "노말", "fire": "불꽃", "water": "물", "electric": "전기",
    "grass": "풀", "ice": "얼음", "fighting": "격투", "poison": "독",
    "ground": "땅", "flying": "비행", "psychic": "에스퍼", "bug": "벌레",
    "rock": "바위", "ghost": "고스트", "dragon": "드래곤", "dark": "악",
    "steel": "강철", "fairy": "페어리",
}
STAT_KO = {
    "hp": "HP", "attack": "공격", "defense": "방어",
    "special-attack": "특수공격", "special-defense": "특수방어", "speed": "스피드",
}


# 1. 주소로 요청해서 글자(str)로 받기
def get_text(url: str):
    # User-Agent가 없으면 PokéAPI가 403 에러로 막음
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8")


# 2. 여러 언어의 이름 중에서 한글 이름만 고르기
def pick_korean(data: dict):
    for item in data["names"]:
        if item["language"]["name"] == "ko":
            return item["name"]
    return data["name"]     # 한글 이름이 없으면 영어 이름


# 3. {"피카츄": 25, ...} 사전 만들기
def load_ko_names():
    # 3-1. 저장해 둔 파일이 있으면 그대로 사용
    if os.path.exists(NAMES_FILE):
        with open(NAMES_FILE, encoding="utf-8") as f:
            return json.load(f)

    # 3-2. 없으면 CSV를 받아서 한국어(3번) 줄만 담기
    names = {}
    for row in csv.DictReader(get_text(NAMES_URL).splitlines()):
        if row["local_language_id"] == "3":
            names[row["name"]] = int(row["pokemon_species_id"])

    # 3-3. 다음 실행을 위해 저장
    with open(NAMES_FILE, "w", encoding="utf-8") as f:
        json.dump(names, f, ensure_ascii=False)
    return names


# 4. 문장 속에서 포켓몬 이름 찾기 (문장에 나온 순서대로 반환)
def find_names(text: str, names: dict):
    found = []
    # 긴 이름부터 찾아야 "뮤츠"를 "뮤"로 착각하지 않음
    for name in sorted(names, key=len, reverse=True):
        position = text.find(name)
        if position != -1:
            found.append((position, name))
            text = text.replace(name, " " * len(name))  # 찾은 이름은 지우기
    return [name for position, name in sorted(found)]


# 5. 오타일 때 비슷한 이름 추천
def suggest_names(word: str, names: dict):
    return difflib.get_close_matches(word, names, n=3, cutoff=0.5)


# 6. 도감 번호로 포켓몬 정보 조회
def get_pokemon(number: int):
    # 6-1. pokemon: 타입, 특성, 종족값 / species: 한글 이름, 도감 설명
    pokemon = json.loads(get_text(f"{API_URL}/pokemon/{number}"))
    species = json.loads(get_text(f"{API_URL}/pokemon-species/{number}"))

    # 6-2. 특성은 한글 이름을 알려면 특성 주소로 한 번 더 요청
    abilities = []
    for item in pokemon["abilities"]:
        ability = pick_korean(json.loads(get_text(item["ability"]["url"])))
        if item["is_hidden"]:
            ability += "(숨겨진 특성)"
        abilities.append(ability)

    # 6-3. 한글 도감 설명 (여러 개면 마지막 것 사용)
    description = "한글 설명이 없습니다."
    for item in species["flavor_text_entries"]:
        if item["language"]["name"] == "ko":
            description = " ".join(item["flavor_text"].split())

    # 6-4. 필요한 정보만 dict로 정리
    return {
        "number": number,
        "name": pick_korean(species),
        "types": [item["type"]["name"] for item in pokemon["types"]],   # 상성 계산용 영어
        "abilities": abilities,
        "stats": {STAT_KO[item["stat"]["name"]]: item["base_stat"] for item in pokemon["stats"]},
        "description": description,
    }


# 7. 도감 글 만들기 (화면 출력, Groq 전달에 같이 사용)
def make_pokemon_report(pokemon: dict):
    lines = [
        f"[No.{pokemon['number']}] {pokemon['name']}",
        f"타입 : {', '.join(TYPE_KO[t] for t in pokemon['types'])}",
        f"특성 : {', '.join(pokemon['abilities'])}",
    ]
    for stat, value in pokemon["stats"].items():
        lines.append(f"  {stat} : {value}")
    lines.append(f"설명 : {pokemon['description']}")
    return "\n".join(lines)


# 8. 도감 출력
def print_pokemon(pokemon: dict):
    print(f"\n{make_pokemon_report(pokemon)}\n")


# 9. 타입에 속한 포켓몬의 도감 번호 목록  예) "ice" => [87, 91, 124, ...]
def get_type_numbers(type_en: str):
    data = json.loads(get_text(f"{API_URL}/type/{type_en}"))
    numbers = []
    for item in data["pokemon"]:
        # 주소 끝이 번호  예) https://pokeapi.co/api/v2/pokemon/87/
        number = int(item["pokemon"]["url"].rstrip("/").split("/")[-1])
        if number < 10000:      # 10001번부터는 메가진화, 리전폼 같은 다른 모습이라 제외
            numbers.append(number)
    return sorted(numbers)


# 10. 모든 포켓몬의 종족값  예) {"피카츄": {"HP": 35, ..., "합계": 320}, ...}
def load_all_stats(names: dict):
    if os.path.exists(STATS_FILE):
        with open(STATS_FILE, encoding="utf-8") as f:
            return json.load(f)

    numbers = {number: name for name, number in names.items()}
    stat_names = list(STAT_KO.values())     # CSV의 stat_id 1~6번과 같은 순서
    all_stats = {name: {} for name in names}
    for row in csv.DictReader(get_text(STATS_URL).splitlines()):
        number = int(row["pokemon_id"])
        if number in numbers:               # 메가진화 같은 다른 모습은 제외
            stat = stat_names[int(row["stat_id"]) - 1]
            all_stats[numbers[number]][stat] = int(row["base_stat"])
    for stats in all_stats.values():
        stats["합계"] = sum(stats.values())

    with open(STATS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_stats, f, ensure_ascii=False)
    return all_stats


# 이 파일을 직접 실행했을 때만 동작 (import 할 때는 실행 안 됨)
if __name__ == "__main__":
    names = load_ko_names()
    while True:
        q = input("포켓몬 이름 또는 번호 (종료: exit) : ").strip()
        if q == "exit":
            break

        # 번호로 입력한 경우
        if q.isdecimal():
            numbers = [int(q)] if int(q) in names.values() else []
        # 이름이나 문장으로 입력한 경우
        else:
            numbers = [names[name] for name in find_names(q, names)]

        if not numbers:
            print(f"찾을 수 없어요. 비슷한 이름 : {suggest_names(q, names)}")
        for number in numbers:
            try:
                print_pokemon(get_pokemon(number))
            except OSError as e:    # 인터넷 연결, 응답 에러
                print(f"조회 실패 : {e}")

import json
import os
from pokeapi import API_URL, TYPE_KO, find_names, get_pokemon, get_text, load_ko_names

CHART_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "type_chart.json")

# 1. 타입 상성표 만들기  예) chart["electric"]["water"] => 2
def load_type_chart():
    # 1-1. 저장해 둔 파일이 있으면 그대로 사용
    if os.path.exists(CHART_FILE):
        with open(CHART_FILE, encoding="utf-8") as f:
            return json.load(f)

    # 1-2. 없으면 18개 타입을 하나씩 조회
    chart = {}
    for attack in TYPE_KO:
        relations = json.loads(get_text(f"{API_URL}/type/{attack}"))["damage_relations"]
        chart[attack] = {defend: 1 for defend in TYPE_KO}   # 기본은 1배
        for item in relations["double_damage_to"]:
            chart[attack][item["name"]] = 2
        for item in relations["half_damage_to"]:
            chart[attack][item["name"]] = 0.5
        for item in relations["no_damage_to"]:
            chart[attack][item["name"]] = 0

    # 1-3. 다음 실행을 위해 저장
    with open(CHART_FILE, "w", encoding="utf-8") as f:
        json.dump(chart, f)
    return chart


# 2. 데미지 배율 계산 (복합 타입은 배율끼리 곱하기)
def get_multiplier(attack: str, defend_types: list, chart: dict):
    result = 1
    for defend in defend_types:
        result *= chart[attack][defend]
    return result


# 3. 공격받을 때의 배율별로 타입 묶기  예) {4: ["바위"], 2: ["물", "전기"], ...}
def get_defense(types: list, chart: dict):
    groups = {4: [], 2: [], 1: [], 0.5: [], 0.25: [], 0: []}
    for attack in TYPE_KO:
        groups[get_multiplier(attack, types, chart)].append(TYPE_KO[attack])
    return groups


# 4. 내 타입 중에서 상대에게 가장 잘 통하는 공격 타입 찾기
def get_best_attack(attacker: dict, defender: dict, chart: dict):
    best = max(attacker["types"], key=lambda t: get_multiplier(t, defender["types"], chart))
    return TYPE_KO[best], get_multiplier(best, defender["types"], chart)


# 5. 포켓몬 한 마리의 상성 분석 글
def make_type_report(pokemon: dict, chart: dict):
    lines = [f"[{pokemon['name']} 상성] 타입 : {', '.join(TYPE_KO[t] for t in pokemon['types'])}"]
    for multiplier, types in get_defense(pokemon["types"], chart).items():
        if types and multiplier != 1:   # 1배(보통)는 생략
            lines.append(f"  받는 데미지 {multiplier}배 : {', '.join(types)}")
    return "\n".join(lines)


# 6. 두 포켓몬 비교 글 (화면 출력, Groq 전달에 같이 사용)
def make_battle_report(mine: dict, enemy: dict, chart: dict):
    lines = [f"[배틀 분석] 나 : {mine['name']} / 상대 : {enemy['name']}"]

    # 6-1. 종족값 비교
    for stat, my_value in mine["stats"].items():
        enemy_value = enemy["stats"][stat]
        if my_value > enemy_value:
            winner = f"{mine['name']} 우세"
        elif my_value < enemy_value:
            winner = f"{enemy['name']} 우세"
        else:
            winner = "동일"
        lines.append(f"  {stat} : {my_value} vs {enemy_value} ({winner})")
    lines.append(f"  합계 : {sum(mine['stats'].values())} vs {sum(enemy['stats'].values())}")

    # 6-2. 서로의 자기 타입 공격 배율 비교
    my_type, my_multiplier = get_best_attack(mine, enemy, chart)
    enemy_type, enemy_multiplier = get_best_attack(enemy, mine, chart)
    lines.append(f"  {mine['name']}의 공격 : {my_type} 타입 {my_multiplier}배")
    lines.append(f"  {enemy['name']}의 공격 : {enemy_type} 타입 {enemy_multiplier}배")

    # 6-3. 타입 상성 유불리
    if my_multiplier > enemy_multiplier:
        result = f"{mine['name']} 유리"
    elif my_multiplier < enemy_multiplier:
        result = f"{enemy['name']} 유리"
    else:
        result = "비슷함"
    lines.append(f"  타입 상성 결과 : {result}")
    return "\n".join(lines)


# 이 파일을 직접 실행했을 때만 동작
if __name__ == "__main__":
    names = load_ko_names()
    chart = load_type_chart()
    while True:
        q = input("포켓몬 1마리(상성) 또는 2마리(배틀: 나, 상대 순서) (종료: exit) : ").strip()
        if q == "exit":
            break

        found = find_names(q, names)
        if not found:
            print("포켓몬 이름을 찾을 수 없어요.")
            continue

        try:
            # 앞에서부터 최대 2마리만 사용
            pokemons = [get_pokemon(names[name]) for name in found[:2]]
        except OSError as e:    # 인터넷 연결, 응답 에러
            print(f"조회 실패 : {e}")
            continue

        for pokemon in pokemons:
            print(make_type_report(pokemon, chart))
        if len(pokemons) == 2:
            print(make_battle_report(pokemons[0], pokemons[1], chart))

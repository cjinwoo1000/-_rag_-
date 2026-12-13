import json
import re
import time
from pathlib import Path
from urllib.parse import unquote
import requests
from bs4 import BeautifulSoup

DATA_DIR = Path(__file__).resolve().parent
OUTPUT_DOC_PATH = DATA_DIR / "tekken8_docs.json"

FALLBACK_CHARACTERS = [
    "Alisa", "Anna", "Armor_King", "Asuka", "Azucena",
    "Bryan", "Claudio", "Clive", "Devil_Jin", "Dragunov",
    "Eddy", "Fahkumram", "Feng", "Heihachi", "Hwoarang",
    "Jack-8", "Jin", "Jun", "Kazuya", "King",
    "Kuma", "Lars", "Law", "Lee", "Leo",
    "Leroy", "Lidia", "Lili", "Miary_Zo", "Nina",
    "Panda", "Paul", "Raven", "Reina", "Shaheen",
    "Steve", "Victor", "Xiaoyu", "Yoshimitsu", "Zafina",
]

BASE_WIKI_URL = "https://wavu.wiki/t/"


def get_character_list(session):
    """Wavu Wiki에서 전체 캐릭터 슬러그 목록을 가져옵니다."""
    urls = [
        BASE_WIKI_URL + "Category:Tekken_8_movetables",
        BASE_WIKI_URL + "Main_Page",
    ]
    slugs = set()

    for url in urls:
        try:
            res = session.get(url, timeout=12)
            res.raise_for_status()
            soup = BeautifulSoup(res.text, "html.parser")
            for a_tag in soup.find_all("a", href=True):
                href = unquote(a_tag["href"])
                match = re.search(r"/t/([A-Za-z0-9_\-]+)_movetable$", href)
                if match:
                    slug = match.group(1)
                    if slug.lower() not in {"template", "example", "test"}:
                        slugs.add(slug)
        except requests.RequestException:
            continue

    if slugs:
        return sorted(slugs, key=lambda s: s.lower())
    return FALLBACK_CHARACTERS


def clean_startup(raw):
    text = raw.strip(" ,").replace(" ", "")
    text = re.sub(r"^i(?=\d)", "", text, flags=re.IGNORECASE)
    match = re.search(r"(\d+(?:~\d+)?)", text)
    return f"{match.group(1)}f" if match else text


def clean_hit_level(raw):
    if not raw:
        return "Special"
    parts = [p.strip().lower() for p in re.split(r"[,/]", raw.strip(" ,")) if p.strip()]
    result = []
    for p in parts:
        if p.startswith("sm") or "special mid" in p:
            result.append("Special Mid")
        elif p.startswith("h") or "high" in p:
            result.append("High")
        elif p.startswith("m") or "mid" in p:
            result.append("Mid")
        elif p.startswith("l") or "low" in p:
            result.append("Low")
        elif "throw" in p or p.startswith("t"):
            result.append("Throw")
        else:
            result.append(p.upper())
    return ", ".join(dict.fromkeys(result))


def extract_properties(notes, command, move_name):
    text = f"{notes} {command} {move_name}".lower()
    props = []
    checks = [
        (["power crush", "pc", "armor"], "Power Crush"),
        (["homing"], "Homing"),
        (["high crush", "cs", "crouch status", "full crouch", "fc"], "High Crush"),
        (["low crush", "js", "jump status", "airborne"], "Low Crush"),
        (["heat engager"], "Heat Engager"),
        (["heat dash"], "Heat Dash"),
        (["heat smash"], "Heat Smash"),
        (["rage art"], "Rage Art"),
        (["tornado", "tailspin"], "Tornado"),
        (["wall splat", "w!"], "Wall Splat"),
    ]
    for keywords, label in checks:
        if any(k in text for k in keywords):
            props.append(label)
    return props


def parse_movetable(html, slug, char_name):
    soup = BeautifulSoup(html, "html.parser")
    moves = []

    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue

        headers = [c.get_text(" ", strip=True).lower() for c in rows[0].find_all(["th", "td"])]
        if not any("startup" in h for h in headers) or not any("block" in h for h in headers):
            continue

        col = {}
        for i, h in enumerate(headers):
            if "move" in h or "command" in h:
                col.setdefault("move", i)
            elif "hit level" in h or h == "hit":
                col.setdefault("hit_level", i)
            elif "startup" in h:
                col.setdefault("startup", i)
            elif "block" in h:
                col.setdefault("on_block", i)
            elif "on hit" in h or (h == "hit" and "hit_level" in col):
                col.setdefault("on_hit", i)
            elif "note" in h or "state" in h or "prop" in h:
                col.setdefault("notes", i)

        for row in rows[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) < 4:
                continue

            def get_val(key):
                idx = col.get(key)
                return cells[idx].get_text(" ", strip=True) if idx is not None and idx < len(cells) else ""

            move_cell = cells[col.get("move", 0)]
            full_text = move_cell.get_text(" ", strip=True)
            if not full_text:
                continue

            tag = move_cell.find(["b", "strong", "code", "a"])
            if tag:
                cmd = tag.get_text(" ", strip=True)
                name = full_text.replace(cmd, "", 1).strip(" -–—:")
            else:
                parts = full_text.split(" ", 1)
                cmd = parts[0]
                name = parts[1] if len(parts) > 1 else parts[0]

            prefix = re.compile(rf"^(?:{re.escape(slug)}|{re.escape(char_name)})-", re.IGNORECASE)
            cmd = prefix.sub("", cmd).strip()
            name = prefix.sub("", name).strip() or cmd

            raw_startup = get_val("startup")
            if not raw_startup or raw_startup.strip(" ,") in {"", "-"}:
                continue

            moves.append({
                "character": char_name,
                "move_name": name,
                "command": cmd,
                "hit_level": clean_hit_level(get_val("hit_level")),
                "startup": clean_startup(raw_startup),
                "on_block": get_val("on_block").strip() or "0",
                "on_hit": get_val("on_hit").strip() or "0",
                "properties": extract_properties(get_val("notes"), cmd, name),
            })

    return moves


def main():
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    slugs = get_character_list(session)
    print(f"총 {len(slugs)}명 캐릭터 수집 시작")

    all_moves = []
    for idx, slug in enumerate(slugs, start=1):
        char_name = slug.replace("_", " ").strip()
        url = f"{BASE_WIKI_URL}{slug}_movetable"
        try:
            res = session.get(url, timeout=12)
            res.raise_for_status()
            moves = parse_movetable(res.text, slug, char_name)
            print(f"[{idx}/{len(slugs)}] {char_name}: {len(moves)}개")
            all_moves.extend(moves)
            time.sleep(0.8)
        except requests.RequestException as e:
            print(f"[{idx}/{len(slugs)}] {char_name} 실패: {e}")

    docs = []
    for idx, m in enumerate(all_moves, start=1):
        props_str = ", ".join(m["properties"]) if m["properties"] else "None"
        slug_url = m["character"].replace(" ", "_")
        docs.append({
            "id": f"t8_{idx:05d}",
            "title": f"{m['character']} - {m['move_name']} ({m['command']})",
            "source": f"{BASE_WIKI_URL}{slug_url}_movetable",
            "content": (
                f"Character: {m['character']} | Move: {m['move_name']} | Command: {m['command']} | "
                f"Hit Level: {m['hit_level']} | Startup: {m['startup']} | "
                f"On Block: {m['on_block']} | On Hit: {m['on_hit']} | Properties: {props_str}"
            ),
            "meta": m,
        })

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_DOC_PATH, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False, indent=2)

    print(f"저장 완료: {OUTPUT_DOC_PATH} (총 {len(docs)}개)")


if __name__ == "__main__":
    main()
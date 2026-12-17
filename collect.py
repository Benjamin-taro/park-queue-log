"""Queue-Times.com からディズニーの12パークの待ち時間を1回分取得し、CSVに追記する。

使い方: python3 collect.py
書き出し先: data/<パークのフォルダ名>/<パーク現地の日付>.csv

Powered by Queue-Times.com (https://queue-times.com/)
"""
import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# park_id: (フォルダ名, パーク現地のタイムゾーン)
PARKS = {
    4: ("paris-disneyland-park", "Europe/Paris"),
    28: ("paris-adventure-world", "Europe/Paris"),
    274: ("tokyo-disneyland", "Asia/Tokyo"),
    275: ("tokyo-disneysea", "Asia/Tokyo"),
    16: ("anaheim-disneyland", "America/Los_Angeles"),
    17: ("anaheim-california-adventure", "America/Los_Angeles"),
    6: ("orlando-magic-kingdom", "America/New_York"),
    5: ("orlando-epcot", "America/New_York"),
    7: ("orlando-hollywood-studios", "America/New_York"),
    8: ("orlando-animal-kingdom", "America/New_York"),
    30: ("shanghai-disneyland", "Asia/Shanghai"),
    31: ("hong-kong-disneyland", "Asia/Hong_Kong"),
}
URL = "https://queue-times.com/parks/{}/queue_times.json"
USER_AGENT = "park-queue-log/1.0 (personal learning project)"
DATA_DIR = Path(__file__).parent / "data"
HEADER = ["fetched_at_utc", "local_time", "land", "ride_id", "ride_name",
          "is_open", "wait_time", "last_updated"]


def fetch(park_id):
    req = urllib.request.Request(URL.format(park_id), headers={"User-Agent": USER_AGENT})
    # 12パークを順に取るので、1つが詰まっても収集の制限時間（5分）に収まるよう短めに切る
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)


def to_rows(data, fetched_at, local_time):
    """lands の中の rides と、直下の rides（どの land にも属さないもの）を1行ずつにする。"""
    pairs = [(land["name"], ride) for land in data.get("lands", []) for ride in land["rides"]]
    pairs += [("", ride) for ride in data.get("rides", [])]
    if not pairs:
        raise ValueError("返り値にアトラクションが1つもない")
    return [[fetched_at, local_time, land, ride["id"], ride["name"],
             1 if ride["is_open"] else 0, ride["wait_time"], ride["last_updated"]]
            for land, ride in pairs]


def append_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(HEADER)
        writer.writerows(rows)


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    fetched_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    failed = 0
    for park_id, (folder, tz) in PARKS.items():
        local = now.astimezone(ZoneInfo(tz))
        try:
            rows = to_rows(fetch(park_id), fetched_at, local.isoformat())
            path = DATA_DIR / folder / f"{local.date().isoformat()}.csv"
            append_csv(path, rows)
            print(f"{folder}: {len(rows)} rides -> {path.relative_to(DATA_DIR.parent)}")
        except Exception as e:  # 1パークの失敗で止めず、残りを続ける
            failed += 1
            print(f"{folder}: 取得失敗 ({e})", file=sys.stderr)
    if failed == len(PARKS):
        sys.exit("全パークの取得に失敗した")


if __name__ == "__main__":
    main()

"""記録した CSV から、分析ページ（analysis.html）が読む集計を作る。

使い方: python3 stats.py            # まだ集計していない日（パーク現地でもう終わった日）だけ足す
        python3 stats.py --rebuild  # 全部作り直す（集計の決め方を変えたとき）
書き出し先: stats/<パークのフォルダ名>/<年-月>.json と stats/index.json

CSV は1日に1パーク 1MB ほどあり、ブラウザで何か月分も読むと重すぎる。
そこで1日分を、アトラクションごとの15分おきの平均待ちと、止まった記録だけに縮める（1日 数KB）。
collect.yml が収集のたびに呼ぶが、書き換えるのは日付が変わって新しく終わった日があるときだけ。
"""
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from collect import DATA_DIR, PARKS

OUT = Path(__file__).parent / "stats"
SLOT = 15                        # 平均待ちを出す区切り（分）
STALE = timedelta(minutes=60)    # Queue-Times 側でこれより長く更新されていない値は捨てる
GAP = timedelta(minutes=20)      # 記録がこれより空いたら、その間に止まったかどうかは数えない
TAIL = timedelta(minutes=60)     # 止まったまま再開しなかったものは、閉園のこれより前に止まったときだけ数える

# 香港の記録に入っているレストラン。待ちはいつも 0分 で、平均待ちが低く出るので集計しない（index.html の RESTAURANTS と同じ）
RESTAURANTS = {"8287", "8288", "8289", "9010", "16639", "17931", "17932", "17933", "17934"}


def utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def read_day(path):
    """1日分の CSV を、取得時刻ごとの {ride_id: (営業中か, 待ち時間)} にする。

    シングルライダーは本体と同じ動きをするので外す。レストランも外す（RESTAURANTS）。
    パリでは夜中に値が固まり、閉園後も「営業中」が残ったことがある（2026-12-19。last_updated が前の晩の23時のまま）。
    そうした古い値は捨てる。
    """
    snaps, rides = {}, {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if "single rider" in r["ride_name"].lower() or r["ride_id"] in RESTAURANTS:
                continue
            t = utc(r["fetched_at_utc"])
            try:
                if t - utc(r["last_updated"]) > STALE:
                    continue
            except ValueError:
                continue
            rides[r["ride_id"]] = [r["ride_name"], r["land"]]
            local = datetime.fromisoformat(r["local_time"])
            snaps.setdefault(t, (local, {}))[1][r["ride_id"]] = (r["is_open"] == "1", int(r["wait_time"] or 0))
    return rides, [snaps[t] for t in sorted(snaps)]


def hours_of(snaps):
    """記録から営業していた時間を割り出す（index.html の hoursOf と同じ決め方）。

    その日いちばん多く開いていたときの3割（3つ以上）が開いている時刻を営業中とみなし、
    2時間未満のすき間はつないで、いちばん長く続いた分を選ぶ。0〜4時は前の日の営業の続きなので数えない。
    """
    counts = [(local, sum(o for o, _ in v.values())) for local, v in snaps]
    if not counts:
        return None
    need = max(3, int(max(c for _, c in counts) * 0.3 + 0.5))
    best = cur = None
    for local, c in counts:
        if c < need or local.hour < 4:
            continue
        if cur and local - cur[1] < timedelta(hours=2):
            cur[1] = local
        else:
            cur = [local, local]
        if not best or cur[1] - cur[0] > best[1] - best[0]:
            best = list(cur)
    return best if best and best[1] > best[0] else None


def minute(local):
    return local.hour * 60 + local.minute


def stops_of(seq, end):
    """1つのアトラクションの記録 [(時刻, 営業中か, 待ち)] から、営業中に止まった回を拾う。

    開いていたのに閉じ、あとでまた開いたものを1回と数える。返すのは
    [止まった時刻(分), 止まっていた長さ(分), 止まる前の待ち, 再開したときの待ち, 再開しなかったら1]。
    止まったまま再開しなかったものは、閉園の1時間以上前に止まったときだけ数える（長さは閉園まで）。
    """
    out, last_open, stop, prev = [], None, None, None
    for t, is_open, wait in seq:
        if prev and t - prev > GAP:          # 記録が抜けている間のことはわからない
            last_open = stop = None
        if is_open:
            if stop:
                out.append([minute(stop[0]), round((t - stop[0]).total_seconds() / 60), stop[1], wait, 0])
                stop = None
            last_open = wait
        elif stop is None and last_open is not None:
            stop = (t, last_open)
            last_open = None
        prev = t
    if stop and end - stop[0] >= TAIL:
        out.append([minute(stop[0]), round((end - stop[0]).total_seconds() / 60), stop[1], None, 1])
    return out


def summarize(path):
    """1日分を {"h": [開園, 閉園], "s0": 最初の区切り, "w": {ride_id: [区切りごとの平均待ち]}, "x": [止まった回]} にする。

    時刻はどれもパーク現地の0時からの分。区切りごとの平均待ちは営業中の記録だけで出し、
    その区切りにずっと休止していたら null。一度も開かなかったアトラクションは載せない。
    記録を始めたときにもう開いていた日や、営業中の記録が8割に満たない日は "p": 1 を付ける（曜日の比較には使わない）。
    """
    rides, snaps = read_day(path)
    h = hours_of(snaps)
    if not h:
        return rides, {"h": None}
    inside = [(local, v) for local, v in snaps if h[0] <= local <= h[1]]
    s0, s1 = minute(h[0]) // SLOT, minute(h[1]) // SLOT
    day = {"h": [minute(h[0]), minute(h[1])], "s0": s0, "w": {}, "x": []}
    expected = (h[1] - h[0]) / timedelta(minutes=5) + 1
    if h[0] == snaps[0][0] or len(inside) < expected * 0.8:
        day["p"] = 1
    for rid in sorted({rid for _, v in inside for rid in v}, key=int):
        seq = [(local, *v[rid]) for local, v in inside if rid in v]
        if not any(o for _, o, _ in seq):
            continue
        sums = [[0, 0] for _ in range(s1 - s0 + 1)]
        for local, is_open, wait in seq:
            if is_open:
                s = sums[minute(local) // SLOT - s0]
                s[0] += wait
                s[1] += 1
        day["w"][rid] = [round(a / n) if n else None for a, n in sums]
        day["x"] += [[int(rid), *x] for x in stops_of(seq, h[1])]
    return rides, day


def load(path, empty):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return empty


def dump_month(path, month):
    """1日1行で書く。日が足されるときの差分が、その1行だけになる。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    rides = json.dumps(month["rides"], ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    days = ",\n".join(f"{json.dumps(d)}:{json.dumps(month['days'][d], separators=(',', ':'))}" for d in sorted(month["days"]))
    path.write_text(f'{{"rides":{rides},\n"days":{{\n{days}\n}}}}\n', encoding="utf-8")


def main():
    rebuild = "--rebuild" in sys.argv
    index = {"parks": {}} if rebuild else load(OUT / "index.json", {"parks": {}})
    changed = False
    for folder, tz in PARKS.values():
        today = datetime.now(ZoneInfo(tz)).date().isoformat()
        months = {}
        for csv_path in sorted((DATA_DIR / folder).glob("*.csv")):
            d = csv_path.stem
            if d >= today:                     # 今日の分はまだ終わっていない
                continue
            m = d[:7]
            if m not in months:
                months[m] = {"rides": {}, "days": {}} if rebuild else load(OUT / folder / f"{m}.json", {"rides": {}, "days": {}})
                months[m]["dirty"] = False
            if d in months[m]["days"]:
                continue
            rides, day = summarize(csv_path)
            months[m]["rides"].update(rides)
            months[m]["days"][d] = day
            months[m]["dirty"] = True
            print(f"{folder} {d}: " + (f"{len(day['w'])} rides, {len(day['x'])} stops" if day["h"] else "営業時間がわからない日"))
        for m, month in months.items():
            if month.pop("dirty"):
                dump_month(OUT / folder / f"{m}.json", month)
                changed = True
        have = sorted(set(index["parks"].get(folder, [])) | set(months))
        if have != index["parks"].get(folder):
            index["parks"][folder] = have
            changed = True
    if changed:
        index["slot"] = SLOT
        (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    else:
        print("新しく終わった日はない")


if __name__ == "__main__":
    main()

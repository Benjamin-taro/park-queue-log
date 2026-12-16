"""園内マップ（map/<パーク>.svg）を OpenStreetMap のデータから作る。Python 標準ライブラリのみ。

  python3 tools/make_maps.py           # OpenStreetMap から取り直して作る
  python3 tools/make_maps.py --cached  # 前回取ったデータ（.cache/osm/）から作り直す

地図データは © OpenStreetMap contributors（ODbL）。ボードでは地図の隅と下の注記に出典を出している。
一度作れば足りるので、5分おきの収集とは関係なく、手元で必要なときだけ実行する。
"""
import csv, glob, json, math, os, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "osm")
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
UA = "park-queue-log/1.0 (map builder)"
M_PER_UNIT = 0.5   # SVG の 1 単位 = 0.5 m
EPS = 1.2          # 線を間引くときの許容誤差（単位）

# boundary: パークの敷地を表す OpenStreetMap の way。rotate: 入口が下に来るように回す角度（度）
# pins: アトラクションの位置。OpenStreetMap の要素（n=node, w=way, r=relation と番号）か (緯度, 経度)。
#       後ろの番号は Queue-Times の ride_id。シングルライダーは本体と同じ位置に並べる
PARKS = {
    "paris-park": {"folder": "paris-disneyland-park", "boundary": 775180147, "rotate": 40, "pins": [
        ("w26625259", 2702), ("n14355009864", 2, 7306), ("w1230887898", 1), ("w1234456621", 2703), ("w54032696", 2705),
        ("w1243661105", 3), ("w204210418", 4), ("w555537392", 5), ("n258856876", 2706), ("n11251510637", 6),
        ("n5041144695", 2707), ("w296573532", 7), ("n11309964890", 9), ("n11251453535", 8, 7278), ("w78037572", 4573),
        ("n11308499084", 19), ("n905816888", 14), ("w1267201555", 15), ("n1012694152", 17), ("n258856870", 2711),
        ("n258856843", 2708, 11), ("w51551435", 18), ("n905816849", 2710), ("w302301688", 16), ("n1012678087", 21),
        ("w1267201556", 23), ("w78038415", 20), ("n11309964892", 13), ("w555315790", 22), ("w159671422", 24),
        ("n1011446599", 25), ("n258856858", 2714), ("w78039222", 26), ("w1224807682", 2712), ("w1224802967", 28),
        ("n2999825244", 12), ((48.872725, 2.773756), 2704), ((48.870351, 2.774189), 2713),
    ]},
    "paris-adventure": {"folder": "paris-adventure-world", "boundary": 205734843, "rotate": -232, "pins": [
        ("w1271516009", 10848, 10849), ("w1271516013", 10845, 10846), ("w1469626867", 40), ("w78038327", 30),
        ("w52027319", 31), ("w1570946161", 29), ("n11263162318", 32, 7277), ("n11276030959", 33), ("w51547889", 34, 7280),
        ("w1269073076", 37, 7279), ("w1269081340", 36), ("w1271483949", 35, 7281), ("n14211776384", 15413, 15422),
        ("w1338725879", 15415),
    ]},
    "tdl": {"folder": "tokyo-disneyland", "boundary": 1282875870, "rotate": -155, "pins": [
        ("n2713524339", 7987), ("w72865092", 7986), ("w97767482", 7996), ("w72443625", 8007), ("w72443624", 8004),
        ("n1272804708", 8000), ("n12074662873", 8003), ("w754497701", 8255), ("w72865097", 8005), ("n13713865561", 8001),
        ("n13713865570", 7998), ("n13713865562", 8002), ("w217842052", 8008), ("n12385810200", 7999), ("w217870337", 8006),
        ("w217930681", 8018), ("w217930682", 8015), ("n12074896868", 8254), ("w265740138", 8011), ("w265739438", 8013),
        ("w97767501", 8012), ("w97767438", 8014), ("w97767459", 8010), ("w217929348", 8009), ("w265740446", 8020),
        ("n854584575", 7994), ("w218979636", 7993), ((35.6330125, 139.8796956), 7985), ("n3692911380", 8019),
        ((35.6332742, 139.8817526), 7989), ((35.6330894, 139.8822299), 7990), ((35.6337187, 139.8823855), 7988),
        ((35.6309898, 139.8838289), 7997), ((35.6323158, 139.8791583), 8021), ((35.6325284, 139.8824532), 7992),
        ((35.6319288, 139.8837474), 7995), ((35.6326107, 139.8832544), 7991),
    ]},
    "tds": {"folder": "tokyo-disneysea", "boundary": 203538370, "rotate": -195, "pins": [
        ("n12091087402", 8047), ("w218690025", 8023), ("n2770417080", 8050), ("n13727535320", 8040), ("w272116601", 8025),
        ("w988169388", 8039), ("n2770484862", 8030), ("w1281631824", 13559), ("w1303006953", 13562), ("w1299613463", 13561),
        ("w939103423", 13560), ("n12037599769", 8027), ("w848506227", 8046), ("n12072953869", 8048, 8049), ("w671983231", 8024),
        ((35.626147, 139.8879186), 8034), ("n2770576798", 8022), ("n2770537440", 8044), ("n2770501380", 8041), ("n2770551169", 8043),
        ("n2770551173", 8026), ("n12069723032", 8042), ("n2770540436", 8045), ("n2770576773", 8029), ("n2770576786", 8028),
        ("w236522880", 8051), ("n859682633", 8035), ("n859682692", 8036), ((35.624289, 139.8870333), 8037),
        ((35.6243216, 139.8857837), 8032), ((35.6268061, 139.8818041), 8033), ((35.6264823, 139.8859334), 8031),
    ]},
}

# 描く層（下から順）。タグからどの層に入れるかは layer() で決める
WALK = ("footway", "pedestrian", "path", "steps", "living_street", "platform")
LAYERS = ["grass", "wood", "sand", "rock", "water", "plaza", "stream", "path", "rail", "track", "bldg", "ride"]


def overpass(q):
    body = urllib.parse.urlencode({"data": q}).encode()
    for i in range(8):
        url = OVERPASS[i % len(OVERPASS)]
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)
        except Exception as e:  # 公開サーバーは混みやすいので、間をあけてやり直す
            print(f"  やり直し（{e}）", file=sys.stderr)
            time.sleep(15 * (i + 1))
    sys.exit("Overpass から取れませんでした。時間をおいて実行してください")


def fetch(key, boundary):
    path = os.path.join(CACHE, key + ".json")
    if "--cached" in sys.argv:
        return json.load(open(path)) if os.path.exists(path) else None
    b = overpass(f"[out:json];way({boundary});out bb;")["elements"][0]["bounds"]
    m = 0.0004
    box = f'{b["minlat"] - m},{b["minlon"] - m},{b["maxlat"] + m},{b["maxlon"] + m}'
    d = overpass(f"""[out:json][timeout:240][bbox:{box}];
(way({boundary}); way["building"]; way["building:part"]; nwr["natural"~"^(water|wood|scrub|grassland|bare_rock|rock|cliff|sand|beach)$"];
 way["waterway"]; nwr["water"];
 way["highway"~"^({"|".join(WALK)})$"]; way["railway"];
 nwr["landuse"~"^(grass|forest|meadow|village_green|flowerbed)$"]; nwr["leisure"~"^(garden|park)$"];
 nwr["attraction"]; nwr["tourism"="attraction"];);
out geom;""")
    os.makedirs(CACHE, exist_ok=True)
    json.dump(d, open(path, "w"))
    return d


def layer(t, is_ride):
    if t.get("natural") == "water" or "water" in t: return "water"
    if t.get("waterway") in ("river", "stream", "canal", "ditch", "drain"): return "stream"
    if t.get("railway") in ("narrow_gauge", "monorail", "rail", "light_rail", "miniature", "tram"): return "rail"
    if t.get("attraction") == "roller_coaster" and "building" not in t: return "track"
    if "building" in t or "building:part" in t: return "ride" if is_ride or t.get("amenity") == "theatre" else "bldg"
    if t.get("landuse") == "forest" or t.get("natural") in ("wood", "scrub"): return "wood"
    if t.get("landuse") in ("grass", "meadow", "village_green", "flowerbed") or t.get("leisure") in ("garden", "park") or t.get("natural") == "grassland": return "grass"
    if t.get("natural") in ("bare_rock", "rock", "cliff"): return "rock"
    if t.get("natural") in ("sand", "beach"): return "sand"
    if t.get("highway") in WALK: return "plaza" if t.get("area") == "yes" else "path"
    return None


def rings(e):
    """要素の形を [(点の列, 閉じているか)] で返す。マルチポリゴンは部品の線をつないで輪にする"""
    if e["type"] == "way":
        pts = [(g["lat"], g["lon"]) for g in e.get("geometry", []) if g]
        return [(pts, len(pts) > 2 and pts[0] == pts[-1])]
    if e["type"] == "node":
        return [([(e["lat"], e["lon"])], False)]
    segs = [[(g["lat"], g["lon"]) for g in m["geometry"] if g] for m in e.get("members", []) if m["type"] == "way" and "geometry" in m]
    out = []
    while segs:
        cur = segs.pop(0)
        joined = True
        while cur[0] != cur[-1] and joined:
            joined = False
            for i, s in enumerate(segs):
                if s[0] == cur[-1]: cur += s[1:]
                elif s[-1] == cur[-1]: cur += s[-2::-1]
                elif s[-1] == cur[0]: cur = s[:-1] + cur
                elif s[0] == cur[0]: cur = s[:0:-1] + cur
                else: continue
                segs.pop(i); joined = True; break
        out.append((cur, cur[0] == cur[-1]))
    return out


def inside(p, poly):
    x, y = p; c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def simplify(pts, eps):
    """Douglas-Peucker 法で線を間引く"""
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1; n = math.hypot(dx, dy)
    far, at = -1, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        d = abs(dy * (x - x1) - dx * (y - y1)) / n if n else math.hypot(x - x1, y - y1)
        if d > far: far, at = d, i
    if far <= eps: return [pts[0], pts[-1]]
    return simplify(pts[:at + 1], eps)[:-1] + simplify(pts[at:], eps)


def make(key, park):
    got = fetch(key, park["boundary"])
    if not got:
        return print(f"{key}: 前回のデータがないので飛ばしました")
    els = got["elements"]
    edge = next(e for e in els if e["type"] == "way" and e["id"] == park["boundary"])
    poly = rings(edge)[0][0]
    lat0 = sum(p[0] for p in poly) / len(poly); lon0 = sum(p[1] for p in poly) / len(poly)
    k = 111320 / M_PER_UNIT; kx = k * math.cos(math.radians(lat0))
    a = math.radians(park["rotate"]); ca, sa = math.cos(a), math.sin(a)

    def turn(p):
        x, y = (p[1] - lon0) * kx, (lat0 - p[0]) * k
        return x * ca - y * sa, x * sa + y * ca

    edge_xy = [turn(p) for p in poly]
    x0 = min(x for x, _ in edge_xy) - 20; y0 = min(y for _, y in edge_xy) - 20
    w = max(x for x, _ in edge_xy) - x0 + 20; h = max(y for _, y in edge_xy) - y0 + 20

    def xy(p):
        x, y = turn(p); return round(x - x0), round(y - y0)

    def d(pts, closed):
        q = [(round(x), round(y)) for x, y in simplify([(x - x0, y - y0) for x, y in map(turn, pts)], EPS)]
        steps = [f"{x - px} {y - py}" for (px, py), (x, y) in zip(q, q[1:]) if (x, y) != (px, py)]
        if not steps: return ""
        return f"M{q[0][0]} {q[0][1]}l" + " ".join(steps).replace(" -", "-") + ("z" if closed else "")

    by_ref = {e["type"][0] + str(e["id"]): e for e in els}
    paths = {name: [] for name in LAYERS}
    for e in els:
        if e is edge or e["type"] == "node": continue
        t = e.get("tags", {})
        name = layer(t, "attraction" in t or t.get("tourism") == "attraction")
        if not name: continue
        for pts, closed in rings(e):
            if len(pts) < 2 or not any(inside(p, poly) for p in pts[:: max(1, len(pts) // 20)] + pts[-1:]): continue
            if name not in ("path", "stream", "rail", "track") and not closed: continue
            s = d(pts, closed)
            if s: paths[name].append(s)

    anchors = []
    for ref, *ids in park["pins"]:
        if isinstance(ref, tuple):
            p = ref
        else:
            pts = [q for r, _ in rings(by_ref[ref]) for q in r]
            p = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
        x, y = xy(p)
        anchors.append(f'<circle r="0" cx="{x}" cy="{y}" data-rides="{" ".join(map(str, ids))}"/>')

    outline = d(poly, True)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {round(w)} {round(h)}">',
           "<!-- 地図データ © OpenStreetMap contributors (ODbL) https://www.openstreetmap.org/copyright -->",
           f'<defs><clipPath id="clip-{key}"><path d="{outline}"/></clipPath></defs>',
           f'<path class="m-land" d="{outline}"/>', f'<g clip-path="url(#clip-{key})">']
    svg += [f'<path class="m-{name}" d="{"".join(ps)}"/>' for name, ps in paths.items() if ps]
    svg += ["</g>", f'<path class="m-edge" d="{outline}"/>', '<g class="m-anchors">', *anchors, "</g>", "</svg>"]
    os.makedirs(os.path.join(ROOT, "map"), exist_ok=True)
    open(os.path.join(ROOT, "map", key + ".svg"), "w").write("\n".join(svg) + "\n")

    # 記録に出てくるのに地図に位置がないアトラクションを知らせる
    placed = {str(i) for _, *ids in park["pins"] for i in ids}
    seen = {}
    for f in glob.glob(os.path.join(ROOT, "data", park["folder"], "*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            seen[r["ride_id"]] = r["ride_name"]
    missing = [f"{i} {n}" for i, n in seen.items() if i not in placed]
    print(f"{key}: {len(anchors)} か所", f"／位置がないもの: {', '.join(missing)}" if missing else "")


if __name__ == "__main__":
    for key, park in PARKS.items():
        make(key, park)

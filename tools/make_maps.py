"""園内マップ（map/<パーク>.svg）を OpenStreetMap のデータから作る。Python 標準ライブラリのみ。

  python3 tools/make_maps.py           # OpenStreetMap から取り直して作る
  python3 tools/make_maps.py --cached  # 前回取ったデータ（.cache/osm/）から作り直す
  python3 tools/make_maps.py mk epcot  # 名前を書いたパークだけ作る
  python3 tools/make_maps.py --cached tokyo  # 同じリゾートのパークをまとめた地図（RESORTS）も、名前で選べる

トイレの位置は軽いので、建物などとは別に取って .cache/osm/<パーク>-wc.json に置く。
--cached でも、このファイルがまだなければトイレだけ取りに行く。

地図データは © OpenStreetMap contributors（ODbL）。ボードでは地図の隅と下の注記に出典を出している。
一度作れば足りるので、5分おきの収集とは関係なく、手元で必要なときだけ実行する。
"""
import csv, glob, html, json, math, os, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "osm")
# Overpass の公開サーバー。混んでいて断られたら次のサーバーでやり直す
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
UA = "park-queue-log/1.0 (map builder)"
M_PER_UNIT = 0.5   # SVG の 1 単位 = 0.5 m
EPS = 1.2          # 線を間引くときの許容誤差（単位）

# boundary: パークの敷地を表す OpenStreetMap の要素（w=way, r=relation と番号）。rotate: 入口が下に来るように回す角度（度）
# pins: アトラクションの位置。OpenStreetMap の要素（n=node, w=way, r=relation と番号）か (緯度, 経度)。
#       後ろの番号は Queue-Times の ride_id。シングルライダーは本体と同じ位置に並べる
PARKS = {
    "paris-park": {"folder": "paris-disneyland-park", "boundary": "w775180147", "rotate": 40, "pins": [
        ("w26625259", 2702), ("n14355009864", 2, 7306), ("w1230887898", 1), ("w1234456621", 2703), ("w54032696", 2705),
        ("w1243661105", 3), ("w204210418", 4), ("w555537392", 5), ("n258856876", 2706), ("n11251510637", 6),
        ("n5041144695", 2707), ("w296573532", 7), ("n11309964890", 9), ("n11251453535", 8, 7278), ("w78037572", 4573),
        ("n11308499084", 19), ("n905816888", 14), ("w1267201555", 15), ("n1012694152", 17), ("n258856870", 2711),
        ("n258856843", 2708, 11), ("w51551435", 18), ("n905816849", 2710), ("w302301688", 16), ("n1012678087", 21),
        ("w1267201556", 23), ("w78038415", 20), ("n11309964892", 13), ("w555315790", 22), ("w159671422", 24),
        ("n1011446599", 25), ("n258856858", 2714), ("w78039222", 26), ("w1224807682", 2712), ("w1224802967", 28),
        ("n2999825244", 12), ((48.872725, 2.773756), 2704), ((48.870351, 2.774189), 2713),
    ]},
    "paris-adventure": {"folder": "paris-adventure-world", "boundary": "w205734843", "rotate": -232, "pins": [
        ("w1271516009", 10848, 10849), ("w1271516013", 10845, 10846), ("w1469626867", 40), ("w78038327", 30),
        ("w52027319", 31), ("w1570946161", 29), ("n11263162318", 32, 7277), ("n11276030959", 33), ("w51547889", 34, 7280),
        ("w1269073076", 37, 7279), ("w1269081340", 36), ("w1271483949", 35, 7281), ("n14211776384", 15413, 15422),
        ("w1338725879", 15415),
    ]},
    "tdl": {"folder": "tokyo-disneyland", "boundary": "w1282875870", "rotate": -155, "pins": [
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
    "tds": {"folder": "tokyo-disneysea", "boundary": "w203538370", "rotate": -195, "pins": [
        ("n12091087402", 8047), ("w218690025", 8023), ("n2770417080", 8050), ("n13727535320", 8040), ("w272116601", 8025),
        ("w988169388", 8039), ("n2770484862", 8030), ("w1281631824", 13559), ("w1303006953", 13562), ("w1299613463", 13561),
        ("w939103423", 13560), ("n12037599769", 8027), ("w848506227", 8046), ("n12072953869", 8048, 8049), ("w671983231", 8024),
        ((35.626147, 139.8879186), 8034), ("n2770576798", 8022), ("n2770537440", 8044), ("n2770501380", 8041), ("n2770551169", 8043),
        ("n2770551173", 8026), ("n12069723032", 8042), ("n2770540436", 8045), ("n2770576773", 8029), ("n2770576786", 8028),
        ("w236522880", 8051), ("n859682633", 8035), ("n859682692", 8036), ((35.624289, 139.8870333), 8037),
        ((35.6243216, 139.8857837), 8032), ((35.6268061, 139.8818041), 8033), ((35.6264823, 139.8859334), 8031),
    ]},
    "mk": {"folder": "orlando-magic-kingdom", "boundary": "w297428432", "rotate": 0, "pins": [
        ("w297689299", 125), ("w296370636", 126), ("w296373910", 127), ("w296374538", 128), ("w1313242613", 129),
        ("w324922684", 130), ("w779986016", 131), ("w1313879104", 132), ("w699034483", 133), ("w296367720", 135),
        ("w296377266", 136), ("w310187834", 137), ("w296326395", 138), ("w41831418", 140), ("w699096734", 141),
        ("w296376464", 142), ("n4003537873", 143), ("w296371384", 144, 145), ("n4003344587", 146), ("n2724827340", 147),
        ("w296376958", 161), ("w296376960", 171), ("n3000151783", 248), ("w266522864", 334), ("w43169685", 355),
        ("w296781801", 356), ("w296311178", 457), ("w1351939281", 1179), ("w296370643", 1181), ("n11164112405", 1184),
        ("w401514029", 1188), ("w296125663", 1189), ("n3000151784", 1190), ("w154916755", 1214),
        ("w699183486", 6699, 6700), ("w804994339", 11527), ("w297695136", 13630), ("w121516748", 13763),
        ("w296369697", 13764), ("w236952531", 17950),
    ]},
    "epcot": {"folder": "orlando-epcot", "boundary": "w805298160", "rotate": 180, "pins": [
        ("n2990152020", 152), ("w307684414", 153, 13782), ("n2989730651", 155), ("w295316766", 158), ("w146221550", 159),
        ("w295315993", 160, 10900), ("n2441107360", 466), ("w295396535", 829), ("n4009891497", 2495),
        ("n4213210754", 2679), ("w685999005", 6701), ("w782275579", 7323), ("w688994559", 8956, 10915),
        ("w719079634", 10093), ("r21099075", 12387), ("n11998956198", 13627), ("r10729202", 16467), ("w958012721", 17914),
    ]},
    "shanghai": {"folder": "shanghai-disneyland", "boundary": "w494725605", "rotate": 45, "pins": [
        ("w495378407", 2985), ("n4062613409", 2986), ("n4062601091", 2987), ("w404362685", 2988), ("w483567883", 2989),
        ("n4062586398", 2990, 13818), ("w494342315", 2991), ("n4062597432", 2992), ("w494510470", 2993),
        ("n4062656450", 2994), ("w494343263", 2995), ("w495387203", 2996), ("n4062601538", 2997), ("n4062608061", 2998),
        ("n4062667712", 2999), ("w494979837", 3000), ("n4062667177", 3001), ("w494352071", 3002), ("n4062601619", 3080),
        ("w483567881", 3082, 3896), ("n11464749602", 3893), ("n4062612683", 3901), ("n4763201289", 4076),
        ("n5599528012", 5633), ("n5599528013", 5634), ("n5599528014", 5635), ("w1234934044", 12392, 13819),
        ("n11464749637", 16370),
    ]},
    "hongkong": {"folder": "hong-kong-disneyland", "boundary": "w377094298", "rotate": 100, "pins": [
        ("w160185421", 2820), ("w353784762", 2823, 9010), ("w492164537", 2824), ("w492164531", 2825), ("r16321615", 2826),
        ("w1207392010", 2827), ("n4842097917", 2828), ("w157472722", 2829), ("r16321613", 2830), ("w353783063", 2831),
        ("r16321608", 2835), ("w120619373", 2837), ("n3595893523", 2838, 2839), ("w1207392012", 2840),
        ("w295776230", 2841), ("w795214584", 2842, 10908), ("n1842182078", 2843, 15426), ("w494338968", 2844),
        ("w111784781", 3822, 14864), ("w494339244", 4435), ("n4601765212", 4436), ("w158266299", 6415),
        ("w158266252", 8288), ("w112658730", 8289), ("w353783304", 8293, 17931), ("w795128134", 9014),
        ("w484134890", 9015), ("w795128125", 9016), ("w802061958", 9018), ("n1696925558", 9020),
        ("w163051794", 11790, 13863, 13864, 13865, 13866, 13867, 13868, 13869), ("w904373921", 12432),
        ("w798801004", 12433), ("w1314873808", 15410), ("w494338967", 16639), ("w160185433", 17932), ("w353782544", 17933),
        ("w532379347", 17934),
    ]},
    "hs": {"folder": "orlando-hollywood-studios", "boundary": "w806728401", "rotate": 160, "pins": [
        ("w294905178", 117, 17951), ("w294899629", 120), ("w530750421", 123), ("w235996925", 1174), ("n6486085107", 1176),
        ("w412885186", 5145, 12430), ("w685092736", 5476), ("w685092734", 5477), ("w294898804", 6361),
        ("w688502132", 6368, 10902), ("w751722737", 6369, 14531), ("w42910942", 6702), ("w294905560", 6704),
        ("w530251994", 7333), ("w294905186", 14859), ("w357021885", 16342, 16343), ("w294898783", 16641),
    ]},
    "ak": {"folder": "orlando-animal-kingdom", "boundary": "w297441457", "rotate": 10, "pins": [
        ("r3937134", 110, 14533), ("w296032245", 112), ("w43589046", 113, 18096), ("n4011508691", 116),
        ("n6351547864", 651), ("w43303936", 655), ("w295881759", 657), ("n4836286981", 4438), ("n4836297934", 4439),
        ("w296060954", 10920), ("w295879946", 13751), ("w43657088", 13806, 17661), ("n6426930672", 13808),
        ("n2996393908", 13811), ("w295764093", 13812), ("n2996391880", 14943),
    ]},
    "dl": {"folder": "anaheim-disneyland", "boundary": "r5586855", "rotate": 0, "pins": [
        ("w363559932", 273), ("w77339842", 274), ("r7752012", 275), ("n632049645", 276), ("w129691054", 277),
        ("w109506979", 278), ("w107280556", 279), ("n632049635", 280), ("n632049634", 281), ("n1430268903", 282),
        ("n632049636", 283), ("w122090695", 284), ("n1444178750", 285), ("w169215396", 286), ("w761611922", 287),
        ("w653252856", 288), ("w595640723", 289), ("w194261873", 296), ("n1232033966", 303), ("w107526234", 304),
        ("w107526246", 305), ("w122744025", 306), ("w168833464", 317), ("w266074156", 323), ("w107280551", 324),
        ("w178254960", 325), ("w824031782", 326), ("n1231834589", 328, 456), ("n632049617", 331), ("w133337113", 332),
        ("w107804132", 675), ("w107403768", 676), ("n1256492372", 679), ("w49884532", 684),
        ("n1231987282", 686), ("n632049629", 687), ("w132551289", 690, 695, 14915, 14923), ("w653252855", 691),
        ("w421940771", 692), ("w186539115", 709), ("w77339841", 5517), ("w515673763", 6339, 10903), ("w607524502", 6340),
        ("w202732666", 6711), ("w868763698", 11526), ("w1156522384", 11980), ("w1058667880", 12428),
        ("w1156522368", 13814), ("w361504826", 14168, 14326), ("w153044358", 674, 17954),
    ]},
    "dca": {"folder": "anaheim-california-adventure", "boundary": "r15626312", "rotate": -170, "pins": [
        ("w188171538", 291), ("w414353231", 293), ("w184541144", 294), ("w753161662", 295, 10904), ("w342771469", 298),
        ("n1149646454", 300), ("w364262516", 301, 10905), ("w100300449", 302), ("w120639750", 310),
        ("w123138989", 311, 5557), ("w113878103", 313), ("w337426362", 316), ("w108865231", 319), ("n1232033931", 321),
        ("w194882116", 322, 10906), ("w313039853", 329), ("n1149646876", 866), ("n1149646322", 868), ("n1149646295", 869),
        ("w113656587", 5274), ("w336617708", 5275), ("w121783269", 6440), ("w690246998", 6643), ("w107141625", 7298),
        ("w721810397", 8843, 10907), ("w312369808", 17129),
    ]},
}

# 同じリゾートのパークを1枚に描いた地図（ボードの「全パーク」で使う）。parts のパークの地図を、同じ向き・同じ縮尺で並べる。
# rotate: パークどうしが左右に並ぶように回す角度（度）。pack: パークが離れているリゾート（オーランドは数km）では、
# 向きは実際のまま、敷地どうしのすき間がこの長さ（単位）になるまで寄せる。ないときは実際の位置のまま
RESORTS = {
    "tokyo": {"parts": ["tdl", "tds"], "rotate": -64},
    "paris": {"parts": ["paris-park", "paris-adventure"], "rotate": -94},
    "orlando": {"parts": ["mk", "epcot", "hs", "ak"], "rotate": -90, "pack": 160},
    "anaheim": {"parts": ["dl", "dca"], "rotate": -90},
}

# 描く層（下から順）。タグからどの層に入れるかは layer() で決める
WALK = ("footway", "pedestrian", "path", "steps", "living_street", "platform")
# 3D の建物に使うタグ（OpenStreetMap の Simple 3D Buildings）。高さはメートルのまま SVG に書き、ボードの 3D が読む
ROOFS = {"flat", "gabled", "hipped", "half-hipped", "side_half-hipped", "saltbox", "gambrel", "mansard", "round",
         "pyramidal", "cone", "dome", "onion", "skillion"}
LEVEL_M = 3.0      # 階数しかないときの1階あたりの高さ


def num(v):
    """「12」「12 m」「12.5m」を数にする。読めなければ None"""
    try: return float(str(v).strip().lower().replace(",", ".").removesuffix("m").split()[0])
    except (ValueError, IndexError, AttributeError): return None


def solid_of(t):
    """建物の 3D のタグを、高さ（m）・下端・屋根の形・屋根の高さ・色にまとめる。高さも階数もなければ None"""
    h, lv = num(t.get("height")), num(t.get("building:levels"))
    rh = num(t.get("roof:height"))
    if rh is None and num(t.get("roof:levels")) is not None: rh = num(t.get("roof:levels")) * LEVEL_M
    if h is None and lv is not None: h = lv * LEVEL_M + (rh or 0)
    if h is None: return None
    mh = num(t.get("min_height"))
    if mh is None and num(t.get("building:min_level")) is not None: mh = num(t.get("building:min_level")) * LEVEL_M
    roof = t.get("roof:shape") if t.get("roof:shape") in ROOFS else None   # None: 書かれていない（3D が形から決める）
    return {"h": h, "mh": mh or 0, "roof": roof, "rh": rh, "c": t.get("building:colour"), "rc": t.get("roof:colour")}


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
    edge = {"w": "way", "r": "rel"}[boundary[0]] + f"({boundary[1:]})"
    b = overpass(f"[out:json];{edge};out bb;")["elements"][0]["bounds"]
    m = 0.0004
    box = f'{b["minlat"] - m},{b["minlon"] - m},{b["maxlat"] + m},{b["maxlon"] + m}'
    d = overpass(f"""[out:json][timeout:240][bbox:{box}];
({edge}; way["building"]; way["building:part"]; nwr["natural"~"^(water|wood|scrub|grassland|bare_rock|rock|cliff|sand|beach)$"];
 way["waterway"]; nwr["water"];
 way["highway"~"^({"|".join(WALK)})$"]; way["railway"];
 nwr["landuse"~"^(grass|forest|meadow|village_green|flowerbed)$"]; nwr["leisure"~"^(garden|park)$"];
 nwr["attraction"]; nwr["tourism"="attraction"];);
out geom;""")
    os.makedirs(CACHE, exist_ok=True)
    json.dump(d, open(path, "w"))
    return d


def fetch_wc(key, poly):
    """敷地のまわりのトイレ（amenity=toilets）。点で描かれたものも建物で描かれたものも、真ん中の位置で受け取る"""
    path = os.path.join(CACHE, key + "-wc.json")
    if "--cached" in sys.argv and os.path.exists(path):
        return json.load(open(path))
    lats, lons = [p[0] for p in poly], [p[1] for p in poly]
    d = overpass(f'[out:json][timeout:60];nwr["amenity"="toilets"]({min(lats)},{min(lons)},{max(lats)},{max(lons)});out center tags;')
    os.makedirs(CACHE, exist_ok=True)
    json.dump(d, open(path, "w"))
    return d


def toilets(key, poly):
    """敷地の中のトイレを [[(緯度, 経度), {"wheelchair", "changing"}]] で返す。
    15 m 以内に並ぶもの（男女別の点や、建物と点の二重登録）は1つにまとめる"""
    out = []
    for e in fetch_wc(key, poly)["elements"]:
        t, c = e.get("tags", {}), e.get("center") or e
        if "lat" not in c or t.get("access") in ("private", "no"): continue
        p = (c["lat"], c["lon"])
        if not inside(p, poly): continue
        flags = set()
        if t.get("wheelchair") in ("yes", "designated") or t.get("toilets:wheelchair") in ("yes", "designated"): flags.add("wheelchair")
        if t.get("changing_table") == "yes": flags.add("changing")
        kx = 111320 * math.cos(math.radians(p[0]))
        near = next((w for w in out if math.hypot((w[0][0] - p[0]) * 111320, (w[0][1] - p[1]) * kx) < 15), None)
        if near: near[1].update(flags)
        else: out.append([p, flags])
    return out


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


gathered = {}
def gather(key):
    """パークの敷地・描く線・ピンの位置を、緯度経度のまま集める。同じ実行の中では一度だけ読む"""
    if key in gathered: return gathered[key]
    park = PARKS[key]
    got = fetch(key, park["boundary"])
    if not got:
        print(f"{key}: 前回のデータがないので飛ばしました")
        gathered[key] = None; return None
    els = got["elements"]
    by_ref = {e["type"][0] + str(e["id"]): e for e in els}
    edge = by_ref[park["boundary"]]
    poly = max(rings(edge), key=lambda r: len(r[0]))[0]  # relation のときは、いちばん大きい輪を敷地とする
    items, blds, parts = [], [], []
    for e in els:
        if e is edge or e["type"] == "node": continue
        t = e.get("tags", {})
        name = layer(t, "attraction" in t or t.get("tourism") == "attraction")
        if not name: continue
        kept = []
        for pts, closed in rings(e):
            if len(pts) < 2 or not any(inside(p, poly) for p in pts[:: max(1, len(pts) // 20)] + pts[-1:]): continue
            if name not in ("path", "stream", "rail", "track") and not closed: continue
            items.append((name, pts, closed)); kept.append(pts)
        if kept and name in ("bldg", "ride"):
            outer = max(kept, key=len)
            rec = {"rings": kept, "outer": outer, "ride": name == "ride", "s": solid_of(t),
                   "c": (sum(p[0] for p in outer) / len(outer), sum(p[1] for p in outer) / len(outer))}
            (parts if "building:part" in t else blds).append(rec)
    # 3D の建物。部品（building:part）を持つ建物は、部品だけを立てて、建物の輪郭は立てない（Simple 3D Buildings の決まり）。
    # 高さのない部品は、同じ建物のほかの部品のうち、いちばん低い高さにする（城の土台のように、塔のあいだを埋める部分が多いため）。
    # ほかの部品にも高さがなければ建物の高さ、それもなければ 8m にする
    solids = []
    for b in blds:
        inner = [q for q in parts if inside(q["c"], b["outer"])]
        known = [q["s"]["h"] for q in inner if q["s"]]
        for q in inner:
            if q["s"]: continue
            if known: q["s"] = {"h": min(known), "mh": 0, "roof": None, "rh": None, "c": None, "rc": None}
            elif b["s"]: q["s"] = dict(b["s"], mh=0, roof=None, rh=None)
        if inner: solids.append(dict(b, s={"h": 0}))   # 立てない印。3D はこの輪郭の作りものの建物も立てない
        elif b["s"]: solids.append(b)
    for q in parts:
        if not q["s"]: q["s"] = {"h": 8, "mh": 0, "roof": None, "rh": None, "c": None, "rc": None}
        solids.append(q)
    anchors = []
    for ref, *ids in park["pins"]:
        if isinstance(ref, tuple):
            p = ref
        else:
            pts = [q for r, _ in rings(by_ref[ref]) for q in r]
            p = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
        anchors.append((p, ids))
    gathered[key] = {"key": key, "poly": poly, "items": items, "solids": solids, "anchors": anchors, "wc": toilets(key, poly),
                     "c": (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))}
    return gathered[key]


def render(key, groups, rotate, origin):
    """集めたパーク（groups）を1枚の SVG にする。origin（緯度, 経度）を中心に rotate 度回し、パークごとに off だけずらす"""
    lat0, lon0 = origin
    k = 111320 / M_PER_UNIT; kx = k * math.cos(math.radians(lat0))
    a = math.radians(rotate); ca, sa = math.cos(a), math.sin(a)

    def turn(p, off=(0, 0)):
        x, y = (p[1] - lon0) * kx, (lat0 - p[0]) * k
        return x * ca - y * sa + off[0], x * sa + y * ca + off[1]

    edge_xy = [turn(p, g.get("off", (0, 0))) for g in groups for p in g["poly"]]
    x0 = min(x for x, _ in edge_xy) - 20; y0 = min(y for _, y in edge_xy) - 20
    w = max(x for x, _ in edge_xy) - x0 + 20; h = max(y for _, y in edge_xy) - y0 + 20

    def d(pts, closed, off):
        q = [(round(x), round(y)) for x, y in simplify([(x - x0, y - y0) for x, y in (turn(p, off) for p in pts)], EPS)]
        steps = [f"{x - px} {y - py}" for (px, py), (x, y) in zip(q, q[1:]) if (x, y) != (px, py)]
        if not steps: return ""
        return f"M{q[0][0]} {q[0][1]}l" + " ".join(steps).replace(" -", "-") + ("z" if closed else "")

    one = len(groups) == 1
    clips, layers, anchors, outlines, names, wcs, solids = [], [], [], [], [], [], []
    for g in groups:
        off = g.get("off", (0, 0))
        cid = f"clip-{key}" if one else f"clip-{key}-{g['key']}"
        outline = d(g["poly"], True, off)
        outlines.append(outline)
        clips.append(f'<clipPath id="{cid}"><path d="{outline}"/></clipPath>')
        paths = {name: [] for name in LAYERS}
        for name, pts, closed in g["items"]:
            s = d(pts, closed, off)
            if s: paths[name].append(s)
        for b in g["solids"]:  # 3D の建物。2D の地図には描かない（<defs> の中に置く）。高さはメートル
            ds = "".join(d(pts, True, off) for pts in b["rings"])
            if not ds: continue
            sd = b["s"]
            at = [f'data-h="{sd["h"]:g}"']
            if sd["h"]:
                if sd["mh"]: at.append(f'data-mh="{sd["mh"]:g}"')
                if sd["roof"]: at.append(f'data-roof="{sd["roof"]}"')
                if sd["rh"] is not None: at.append(f'data-rh="{sd["rh"]:g}"')
                for ck in ("c", "rc"):
                    if sd.get(ck): at.append(f'data-{ck}="{html.escape(sd[ck].strip(), quote=True)}"')
                if b["ride"]: at.append('data-ride="1"')
            solids.append(f'<path d="{ds}" {" ".join(at)}/>')
        layers += [f'<g clip-path="url(#{cid})">'] + [f'<path class="m-{name}" d="{"".join(ps)}"/>' for name, ps in paths.items() if ps] + ["</g>"]
        for p, ids in g["anchors"]:
            x, y = turn(p, off)
            anchors.append(f'<circle r="0" cx="{round(x - x0)}" cy="{round(y - y0)}" data-rides="{" ".join(map(str, ids))}"/>')
        for p, flags in g["wc"]:  # トイレ。data-wc には車いすで使えるか（wheelchair）・おむつ替え台（changing）を書く
            x, y = turn(p, off)
            wcs.append(f'<circle r="0" cx="{round(x - x0)}" cy="{round(y - y0)}" data-wc="{" ".join(sorted(flags))}"/>')
        if not one:
            # パークの名前を出す位置: 敷地のいちばん上の部分の真ん中
            pts = [turn(p, off) for p in g["poly"]]
            top = min(y for _, y in pts); band = [x for x, y in pts if y < top + 0.12 * (max(y for _, y in pts) - top)]
            names.append(f'<circle r="0" cx="{round((min(band) + max(band)) / 2 - x0)}" cy="{round(top - y0 + 40)}" data-park="{g['key']}"/>')

    outline = "".join(outlines)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {round(w)} {round(h)}">',
           "<!-- 地図データ © OpenStreetMap contributors (ODbL) https://www.openstreetmap.org/copyright -->",
           f'<defs>{"".join(clips)}' + (f'<g class="m-3d">{"".join(solids)}</g>' if solids else "") + "</defs>", f'<path class="m-land" d="{outline}"/>']
    svg += layers + [f'<path class="m-edge" d="{outline}"/>', '<g class="m-anchors">', *anchors, "</g>"]
    if wcs: svg += ['<g class="m-wc">', *wcs, "</g>"]
    if names: svg += ['<g class="m-parks">', *names, "</g>"]
    svg += ["</svg>"]
    os.makedirs(os.path.join(ROOT, "map"), exist_ok=True)
    open(os.path.join(ROOT, "map", key + ".svg"), "w").write("\n".join(svg) + "\n")
    return len(anchors), len(wcs)


def make(key, park):
    g = gather(key)
    if not g: return
    n, nwc = render(key, [g], park["rotate"], g["c"])

    # 記録に出てくるのに地図に位置がないアトラクションを知らせる
    placed = {str(i) for _, *ids in park["pins"] for i in ids}
    seen = {}
    for f in glob.glob(os.path.join(ROOT, "data", park["folder"], "*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            seen[r["ride_id"]] = r["ride_name"]
    missing = [f"{i} {n}" for i, n in seen.items() if i not in placed]
    print(f"{key}: {n} か所・トイレ {nwc}", f"／位置がないもの: {', '.join(missing)}" if missing else "")


def gap_between(a, b):
    """2つの輪（点の列）のすき間。重なっていれば 0"""
    if inside(a[0], b) or inside(b[0], a): return 0
    def seg(p, q, r):
        (x, y), (x1, y1), (x2, y2) = p, q, r
        dx, dy = x2 - x1, y2 - y1; L = dx * dx + dy * dy
        t = 0 if not L else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L))
        return math.hypot(x - x1 - t * dx, y - y1 - t * dy)
    return min(min(seg(p, q, r) for q, r in zip(b, b[1:] + b[:1])) for p in a)


def make_resort(key, resort):
    groups = [gather(k) for k in resort["parts"]]
    if not all(groups): return print(f"{key}: パークの地図データが足りないので飛ばしました")
    origin = (sum(g["c"][0] for g in groups) / len(groups), sum(g["c"][1] for g in groups) / len(groups))
    for g in groups: g.pop("off", None)
    if resort.get("pack"):
        # 真ん中に近いパークから置く。次のパークは、実際にある向きへ、置いたパークとのすき間が pack になるまで離していく
        k = 111320 / M_PER_UNIT; kx = k * math.cos(math.radians(origin[0]))
        a = math.radians(resort["rotate"]); ca, sa = math.cos(a), math.sin(a)
        def turn(p):
            x, y = (p[1] - origin[1]) * kx, (origin[0] - p[0]) * k
            return x * ca - y * sa, x * sa + y * ca
        placed = []
        for g in sorted(groups, key=lambda g: math.hypot(*turn(g["c"]))):
            cx, cy = turn(g["c"]); r = math.hypot(cx, cy) or 1; ux, uy = cx / r, cy / r
            ring = simplify([turn(p) for p in g["poly"]], 8)
            t = 0
            while True:
                off = (ux * t - cx, uy * t - cy)
                moved = [(x + off[0], y + off[1]) for x, y in ring]
                if not placed or min(gap_between(moved, p) for p in placed) >= resort["pack"]: break
                t += 10
            g["off"] = off; placed.append(moved)
    n, nwc = render(key, groups, resort["rotate"], origin)
    print(f"{key}: {n} か所・トイレ {nwc}（{'・'.join(resort['parts'])}）")


if __name__ == "__main__":
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for key, park in PARKS.items():
        if not only or key in only:
            make(key, park)
    for key, resort in RESORTS.items():
        if not only or key in only:
            make_resort(key, resort)

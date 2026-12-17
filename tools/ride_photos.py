"""アトラクションの写真の一覧（ride-photos.json）を作る。Python 標準ライブラリのみ。

  python3 tools/ride_photos.py

下の PHOTOS に書いた Wikimedia Commons のファイルについて、撮影者・ライセンス・縮小版の URL を
Commons から取って ride-photos.json に書く。写真そのものはリポジトリに置かず、ボードが
Wikimedia の縮小版を直接読み込む。Commons で削除された写真は、ボードでも出なくなる。
写真を替えるときは PHOTOS を書き換えて、もう一度実行する。
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://commons.wikimedia.org/w/api.php"
UA = "park-queue-log/1.0 (ride photo list)"
FREE = re.compile(r"^(CC0|CC BY(-SA)? [0-9.]+|Public domain|PD)", re.I)

# (ride_id, Commons のファイル名) か (ride_id, ファイル名, 切り抜くときに残す位置)。
# ride_id はタプルで複数書ける（シングルライダーは本体と同じ写真）
PHOTOS = [
    # ディズニーランド・パーク
    (2702, "Floating bridge Disneyland paris may 2005.jpg"),  # Adventure Isle
    ((2, 7306), "DSC 0324 (9638699266).jpg"),  # Indiana Jones and the Temple of Peril
    (1, "DLP LaCabanedesRobinson.jpg"),  # La Cabane des Robinson
    (3, "Pirates of the Caribbean - panoramio.jpg"),  # Pirates of the Caribbean
    (5, "Buzz Lightyear Laser Blast, Disneyland Paris (4204176527).jpg"),  # Buzz Lightyear Laser Blast
    (14, "Alice’s Curious Labyrinth.jpg"),  # Alice's Curious Labyrinth
    (6, "Les Mystères du Nautilus - Disneyland Paris - sign.jpg"),  # Les Mystères du Nautilus
    (17, "Train ride in Disneyland Paris - panoramio.jpg"),  # Casey Jr. – le Petit Train du Cirque
    (2710, "La Tanière du Dragon, Disneyland Paris (11581977695).jpg"),  # La Tanière du Dragon
    (2705, "Jolly Roger inside DLP 20180603.jpg"),  # Pirate Galleon
    (4, "77700 Chessy, France - panoramio (6).jpg"),  # Autopia, presented by Avis
    (7, "Orbitron, Disneyland Paris (9163315260).jpg"),  # Orbitron
    ((8, 7278), "Ingresso Hyperspace Mountain.jpeg", "50% 40%"),  # Star Wars Hyperspace Mountain
    (19, "It's a small world, Disneyland Paris (49715454757).jpg"),  # "it's a small world"
    (16, "Le Carrousel de Lancelot.jpg", "50% 0%"),  # Le Carrousel de Lancelot
    (21, "Massifs végétaux Pays des Contes de Fées.jpg"),  # Le Pays des Contes de Fées, presented by Vittel
    (23, "DLP lesvoyagesdepinocchio logo.jpg"),  # Les Voyages de Pinocchio
    (26, "Phantom Manor à Disneyland Paris.jpg"),  # Phantom Manor
    (12, "Disneyland Paryż 2013 (14).JPG"),  # Main Street Vehicles
    (2706, "Disney Land Paris - 2017 (10).JPG"),  # Disneyland Railroad Discoveryland Station
    (2711, "CK Holliday at Fantasyland Station (4259069196).jpg"),  # Disneyland Railroad Fantasyland Station
    (2714, "George Washington at Frontierland (4258325549).jpg"),  # Disneyland Railroad Frontierland Depot
    ((2708, 11), "Le train de Disney Land Paris en 2017.jpg"),  # Disneyland Railroad Main Street Station
    (25, "Le train de la mine - Echinocactus.jpg"),  # Big Thunder Mountain
    (28, "Molly Brown - 20150802 11h08 (10662).jpg"),  # Thunder Mesa Riverboat Landing
    # ディズニー・アドベンチャー・ワールド
    ((10848, 10849), "Disneyland Paris' Avengers Quinjet.png"),  # Avengers Assemble: Flight Force
    ((32, 7277), "Crush’s Coaster, Worlds of Pixar, Disney Adventure World, Disneyland Paris.jpg"),  # Crush's Coaster
    ((37, 7279), "Toon Studio Ratatouille area.jpg"),  # Ratatouille : L’Aventure Totalement Toquée de Rémy
    ((34, 7280), "RC Racer Disneyland Paris.jpg"),  # RC Racer
    ((35, 7281), "Walt Disney Studios (5977882831).jpg"),  # Toy Soldiers Parachute Drop
    (40, "The Twilight Zone Tower of Terror - Walt Disney Studios Park sign.jpg"),  # The Twilight Zone Tower of Terror
    (31, "Cars Quatre Roues Rallye, Disney Adventure World (4480797857).jpg"),  # Cars Quatre Roues Rallye
    # 東京ディズニーランド
    (7987, "Jungle Cruise (Tokyo Disneyland) 1.jpg"),  # Jungle Cruise: Wildlife Expeditions
    (7986, "Pirates of the Caribbean façade TDL.JPG"),  # Pirates of the Caribbean
    (7990, "The Enchanted Tiki Room Stitch Presents Aloha E Komo Mai.jpg"),  # The Enchanted Tiki Room: Stitch Presents “Aloha E Komo Mai!”
    (7988, "Tokyo Western River Railroad.jpg"),  # Western River Railroad
    (7996, "Chickapin Hill (Tokyo Disneyland).jpg"),  # Splash Mountain
    (8006, "It's a Small World, Tokyo Disneyland (9407124751).jpg"),  # “it's a small world”
    (8007, "Alice's Tea Party.JPG"),  # Alice's Tea Party
    (8004, "Cinderella's Golden Carrousel TDL.JPG"),  # Castle Carrousel
    (8003, "Dumbo the Flying Elephant TDL.JPG"),  # Dumbo The Flying Elephant
    (8001, "Mickey's PhilharMagic TDL.JPG"),  # Mickey's PhilharMagic
    (7998, "Peter Pan's Flight Tokyo Disneyland - 5886484431.jpg"),  # Peter Pan's Flight
    (8002, "Pinocchio's Daring JourneyTDL.JPG"),  # Pinocchio's Daring Journey
    (8008, "Pooh's Hunny Hunt scene TDL.JPG"),  # Pooh's Hunny Hunt
    (7999, "Snow White's Adventures at TDL.jpg"),  # Snow White's Adventures
    (8255, "Tokyo Disneyland Enchanted Tale of Beauty and the Beast (53440877792).jpg"),  # Enchanted Tale of Beauty and the Beast
    (8005, "Haunted Mansion, Tokyo Disneyland (9407212583).jpg"),  # Haunted Mansion “Holiday Nightmare”
    (8018, "Monsters, Inc. Ride & Go Seek 2.jpg"),  # Monsters, Inc. Ride & Go Seek!
    (8015, "Star Tours, Tokyo Disneyland (9409916496).jpg"),  # Star Tours: The Adventures Continue
    (8012, "Gadget's Go Coaster - Tokyo Disneyland.jpg"),  # Gadget's Go Coaster
    (8014, "Goofy House TDL.JPG"),  # Goofy's Paint 'n' Play House
    (8009, "Roger Rabbit's Car Toon Spin TDL.JPG"),  # Roger Rabbit's Car Toon Spin
    (8254, "Tokyo Disneyland The Happy Ride with Baymax (53442209535).jpg"),  # The Happy Ride with Baymax
    (7994, "Tokyo Disneyland inside.JPG"),  # Big Thunder Mountain
    (7993, "Tokyo Disneyland - Splash Mountain and Riverboat.jpg"),  # Mark Twain Riverboat
    (7985, "Tokyo Disneyland Cinderella Castle (53441965298).jpg"),  # Omnibus
    # 東京ディズニーシー
    ((8036, 8035), "Tokyo DisneySea Electric Railway.jpg"),  # DisneySea Electric Railway
    ((8032, 8033, 8031), "TDS DisneySea Transit Steamer Line.jpg"),  # DisneySea Transit Steamer Line
    (8047, "Tokyo DisneySea - 5887232560.jpg"),  # Tower of Terror
    (8023, "Toy Story Mania (Tokyo DisneySea) 1.jpg"),  # Toy Story Mania!
    (8050, "SS Columbia at Tokyo DisneySea (Nov 2019).jpg"),  # Turtle Talk
    (8040, "Tokyo Disney Sea (52853566495).jpg"),  # Caravan Carousel
    (8025, "Tokyo DisneySea The Magic Carpets of Aladdin 201306.jpg"),  # Jasmine's Flying Carpets
    (8039, "Sindbad's Storybook Voyage Tokyo DisneySea 01.jpg"),  # Sindbad's Storybook Voyage
    (13559, "Building in Fantasy Springs, Tokyo Disney Sea.jpg"),  # Anna and Elsa's Frozen Journey
    (13562, "Fairy Tinker Bell’s Busy Buggies - Sprinting Thistle.jpg"),  # Fairy Tinker Bell's Busy Buggies
    (13561, "Fantasy Springs - Peter Pan’s Never Land.jpg"),  # Peter Pan's Never Land Adventure
    (13560, "Fantasy Springs - Rapunzel’s Forest.jpg"),  # Rapunzel's Lantern Festival
    (8027, "印第安那瓊斯冒險旅程：水晶骷髏頭魔宮 02.jpg"),  # Indiana Jones Adventure: Temple of the Crystal Skull
    (8046, "Maihama, Urayasu, Chiba Prefecture 279-0031, Japan - panoramio - jetsun (25).jpg"),  # Raging Spirits
    ((8048, 8049), "Tokyo DisneySea-Volcania.jpg"),  # Fortress Explorations
    (8024, "Soaring - Fantastic Flight, Tokyo DisneySea (53427552464).jpg"),  # Soaring: Fantastic Flight
    (8034, "Disneyland gondola.jpg"),  # Venetian Gondolas
    (8041, "Flounder's Flying Fish Coaster.JPG"),  # Flounder's Flying Fish Coaster
    (8029, "Tokyo Disney Sea (52853566295).jpg"),  # 20,000 Leagues Under the Sea
    (8028, "Journey to the Center of the Earth Tokyo DisneySea 01.jpg"),  # Journey to the Center of the Earth
    (8051, "Nemo & Friends SeaRider 1.jpg"),  # Nemo & Friends SeaRider
    (8037, "Maihama, Urayasu, Chiba Prefecture 279-0031, Japan - panoramio - jetsun (54).jpg"),  # Big City Vehicles
    (8042, "Scuttle's Scooters, Tokyo DisneySea (5886741575).jpg", "50% 45%"),  # Scuttle's Scooters
    (8044, "Laika ac Tokyo DisneySea (7861688912).jpg"),  # Blowfish Balloon Race
    (8045, "Tokyo DisneySea (24276983924).jpg", "50% 90%"),  # The Whirlpool
]

# アトラクションの写真が見つからないときに代わりに出すエリアの写真。(ride_id, ファイル名, エリア名, 切り取り位置)
# ボードでは写真の左上にエリア名を出し、アトラクションそのものの写真ではないとわかるようにする
AREAS = [
    ((8022, 8026, 8043), "Tokyo DisneySea Mermaid Lagoon.jpg", "マーメイドラグーン", "50% 70%"),  # Ariel's Playground, Mermaid Lagoon Theater, Jumpin' Jellyfish
]


def api(**p):
    p.update(format="json", formatversion=2)
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(p), headers={"User-Agent": UA})
    for i in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:  # 混んでいるときは言われた秒数だけ待つ
            time.sleep(int(e.headers.get("retry-after", 10)) + 2)
        except OSError:
            time.sleep(5)
    sys.exit("Commons から取れませんでした。時間をおいて実行してください")


def text(md, key):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", md.get(key, {}).get("value", ""))).strip()


def main():
    files = sorted({"File:" + f for _, f, *_ in PHOTOS + AREAS})
    meta = {}
    for i in range(0, len(files), 40):
        r = api(action="query", prop="imageinfo", titles="|".join(files[i:i + 40]), iiprop="url|size|extmetadata", iiurlwidth=500)
        names = {n["to"]: n["from"] for n in r["query"].get("normalized", [])}
        for p in r["query"]["pages"]:
            ii = (p.get("imageinfo") or [None])[0]
            if not ii:
                print("見つからない:", p["title"]); continue
            md = ii["extmetadata"]
            lic = text(md, "LicenseShortName")
            if not FREE.match(lic):
                print("自由ライセンスではない:", p["title"], lic); continue
            small = ii["thumburl"].split("?")[0]  # 計測用の ?utm_… は外す
            big = small.replace("/500px-", "/960px-") if ii["width"] > 960 else ii["url"].split("?")[0]
            meta[names.get(p["title"], p["title"])] = {
                "page": ii["descriptionurl"], "by": re.sub(r"^.*taken by | and released .*$", "", text(md, "Artist"))[:60] or "不明", "lic": lic,
                "licUrl": md.get("LicenseUrl", {}).get("value", ""), "src": small, "src2": big}
        time.sleep(1)
    out = {}

    def put(ids, f, **extra):
        m = meta.get("File:" + f)
        if not m: return
        for i in ids if isinstance(ids, tuple) else (ids,):
            out[str(i)] = dict(m, **extra)

    for ids, f, *pos in PHOTOS:
        put(ids, f, **({"pos": pos[0]} if pos else {}))
    for ids, f, area, pos in AREAS:
        put(ids, f, area=area, pos=pos)
    json.dump(out, open(os.path.join(ROOT, "ride-photos.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{len(out)} 件を ride-photos.json に書きました")


if __name__ == "__main__":
    main()

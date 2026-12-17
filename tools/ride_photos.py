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
    # 上海ディズニーランド
    (2985, "TRON Lightcycle Power Run, attraction exterior.jpg"),  # TRON Lightcycle Power Run – Presented by Chevrolet
    (2986, "Roaring Rapids at Shanghai Disneyland.jpg"),  # Roaring Rapids
    (2988, "Hunny Pot Spin (29331029240).jpg"),  # Hunny Pot Spin
    (2989, "Peter Pan's Flight (29540292401).jpg"),  # Peter Pan’s Flight
    (2991, "The Many Adventures of Winnie the Pooh (29621357505).jpg"),  # The Many Adventures of Winnie the Pooh
    (2992, "Voyage to the Crystal Grotto (28995724964).jpg"),  # Voyage to the Crystal Grotto
    (2993, "Dumbo the Flying Elephant (29331970430).jpg"),  # Dumbo the Flying Elephant
    (2994, "Fantasia Carousel (28998208983).jpg"),  # Fantasia Carousel
    (2996, "Entrane to Pirates of the Caribbean Battle for the Sunken Treasure at Shanghai Disneyland Park.jpg"),  # Pirates of the Caribbean Battle for the Sunken Treasure
    (2998, "Siren's Revenge (29510741002).jpg"),  # Siren's Revenge
    (2999, "Buzz Lightyear Planet Rescue (29541310141).jpg"),  # Buzz Lightyear Planet Rescue
    (3000, "Jet Packs (28995777684).jpg"),  # Jet Packs
    (3893, "Camp Discovery Challenge Trails (29622350195).jpg"),  # Challenge Trails at Camp Discovery
    (3901, "Camp Discovery (29622315835).jpg"),  # Vista Trail at Camp Discovery
    ((12392, 13819), "Shanghai Zootopia Hot Pursuit.jpg"),  # Zootopia: Hot Pursuit
    # 香港ディズニーランド
    (2822, "HK Disneyland Railroad 1b.jpg"),  # Hong Kong Disneyland Railroad - Main Street Station
    (2824, "HKDL The Many Adventures of Winnie the Pooh Interior 2007.jpg"),  # The Many Adventures of Winnie the Pooh
    (2825, "HKDL CINDERELLA CAROUSEL.jpg"),  # Cinderella Carousel
    (2826, "HK Disneyland 小飛象 Dumbo the Flying Elephant Oct-2013 Kiddie Plane Ride.JPG"),  # Dumbo the Flying Elephant
    (2828, "HKDL Fantasy Gardens Fountain 2005.jpg"),  # Fantasy Gardens
    (2829, "Disneyland Hong Kong - It's a small world IMG 5418.JPG"),  # "it's a small world"
    (2830, "HKDL Mad Hatter Tea Cups 2012.jpg"),  # Mad Hatter Tea Cups
    (2831, "HK Disneyland Mickeys Philhar Magic by Dave Q.jpg"),  # Mickey's PhilharMagic
    (2835, "HKDL Tomorrowland Orbitron 2007.jpg"),  # Orbitron
    (2840, "RC Racer HK.jpg"),  # RC Racer
    (2841, "HKDL Toy Storyland Slinky Dog Spi 2012.jpg"),  # Slinky Dog Spin
    ((2842, 10908), "Disneyland Hong Kong - Toy Story Land IMG 5466.JPG"),  # Toy Soldier Parachute Drop
    ((2843, 15426), "Big Grizzly Mountain Runaway Mine Cars IMG 5503.JPG"),  # Big Grizzly Mountain Runaway Mine Cars
    (2844, "Disneyland Hong Kong Mystic Manor IMG 5473.JPG"),  # Mystic Manor
    ((3822, 14864), "Hyperspace Mountain (Hong Kong Disneyland) 2.jpg"),  # Hyperspace Mountain
    (4435, "Iron Man Experience Presented by AIA.jpg"),  # Iron Man Experience - Presented by AIA
    (6415, "Ant-Man and The Wasp, Nano Battle! Disneyland Hong Kong.jpg"),  # Ant-Man and The Wasp: Nano Battle!
    (8286, "HK Disneyland Fantasyland Station a.jpg"),  # Hong Kong Disneyland Railroad – Fantasyland Station
    (9014, "HKDL Geyser Gulch 2012.jpg"),  # Geyser Gulch
    (9018, "20201019 Castle of Magical Dreams.jpg"),  # Castle of Magical Dreams
    (9020, "HKDL Liki Tikis 2007.jpg"),  # Liki Tikis
    ((11790, 13863, 13864, 13865, 13866, 13867, 13868, 13869), "The Duffy and Friends Play House, Hong Kong Disneyland 2023.jpg"),  # Duffy and Friends Play House
    (12432, "Wandering Oaken's Sliding Sleighs, Hong Kong Disneyland 2023.jpg"),  # Wandering Oaken’s Sliding Sleighs
    (12433, "Entrance of Frozen Ever After, Hong Kong Disneyland 2023.jpg"),  # Frozen Ever After – Presented by Blue Cross
    # マジックキングダム
    (125, "Monsters Inc Queue.jpg"),  # Monsters, Inc. Laugh Floor
    (126, "Barnstormer at Magic Kingdom - turn.jpg"),  # The Barnstormer
    (129, "Seven Dwarfs Mine Train (Magic Kingdom) 1.jpg"),  # Seven Dwarfs Mine Train
    (130, "Big Thunder Mountain at Magic Kingdom 01.jpg"),  # Big Thunder Mountain Railroad
    (131, "Buzz Lightyear's Space Ranger Spin Entrance (4730826024).jpg"),  # Buzz Lightyear’s Space Ranger Spin
    (132, "Dumbo MK.jpg"),  # Dumbo the Flying Elephant
    (133, "The loading area of it's a small world at Walt Disney World.jpg"),  # "it's a small world"
    (135, "Mad Tea Part WDW.jpg"),  # Mad Tea Party
    (136, "Peter Pan's Flight at Magic Kingdom.jpg"),  # Peter Pan's Flight
    (137, "Pirates of the Caribbean at Walt Disney World January 2012.jpg"),  # Pirates of the Caribbean
    (138, "Space Mountain, from Mono Rail, Magic Kingdom - panoramio.jpg"),  # Space Mountain
    (140, "The Haunted Mansion (Magic Kingdom, Walt Disney World).jpg"),  # Haunted Mansion
    (141, "Camel statue spraying water on the Magic Carpets of Aladdin - Magic Kingdom - Flickr - JeffChristiansen.jpg"),  # The Magic Carpets of Aladdin
    (143, "Tomorrowland Speedway (23346020711).jpg"),  # Tomorrowland Speedway
    (147, "Ariel's Grotto, Fantasyland.jpg"),  # Meet Ariel at Her Grotto
    (161, "US Magic Kingdom 1211 (60) (17247599812).jpg"),  # Prince Charming Regal Carrousel
    (171, "Mickey's PhilharMagic, Magic Kingdom (8209367531).jpg"),  # Mickey's PhilharMagic
    (248, "Astro Orbiter (28581637303).jpg"),  # Astro Orbiter
    (356, "Hall of Presidents MK.JPG"),  # The Hall of Presidents
    (457, "Walt Disney's Carousel of Progress (29419641154).jpg"),  # Walt Disney's Carousel of Progress
    (1179, "WDWRR - Big Thunder Mountain Railroad.jpg"),  # Walt Disney World Railroad - Frontierland
    (1181, "WDWRR - Fantasyland Station.jpg"),  # Walt Disney World Railroad - Fantasyland
    (1188, "Main Street Vehicles (Magic Kingdom) - Jitney.jpg"),  # Main Street Vehicles
    (1189, "Walt Disney World Railroad Main Street station.jpg"),  # Walt Disney World Railroad - Main Street, U.S.A.
    (1190, "Tomorrowland Transit Authority PeopleMover (29419644654).jpg"),  # Tomorrowland Transit Authority PeopleMover
    (1214, "Country Bear Musical Jamboree.jpg"),  # Country Bear Musical Jamboree
    (11527, "Tron Lightcycle Power Run (Magic Kingdom) 4.jpg"),  # TRON Lightcycle / Run
    (13630, "Tiana's Bayou Adventure (Magic Kingdom) 1.jpg"),  # Tiana's Bayou Adventure
    (13763, "WDW Cinderella Castle.JPG"),  # Cinderella Castle
    (13764, "Casey Junior.jpg"),  # Casey Jr. Splash 'N' Soak Station
    # エプコット
    (152, "Turtle Talk with Crush, Epcot.jpg"),  # Turtle Talk With Crush
    (153, "The entrance to 'The Seas With Nemo & Friends' at Epcot.jpg"),  # The Seas with Nemo & Friends
    (155, "Bâtiment de Journey Into Imagination (Epcot) en janvier 2022.JPG"),  # Journey Into Imagination With Figment
    (158, "Mission Space à Epcot en janvier 2022.JPG"),  # Mission: SPACE
    (159, "1 epcot spaceship earth 2010a.JPG"),  # Spaceship Earth
    (160, "TestTrackEpcot.JPG"),  # Test Track
    (466, "Inside EPCOT Mexico.jpg"),  # Gran Fiesta Tour Starring The Three Caballeros
    (2495, "Theme Park Tourist - 23752085632.jpg"),  # Disney and Pixar Short Film Festival
    (2679, "Frozen Ever After (27235371283).jpg"),  # Frozen Ever After
    (6701, "New Frozen Meet and Greet (27124755614).jpg"),  # Meet Anna and Elsa at Royal Sommerhus
    (7323, "Epcot - 54164153323.jpg"),  # Awesome Planet
    ((8956, 10915), "Epcot - 52635509207.jpg"),  # Remy's Ratatouille Adventure
    (10093, "Guardians of the Galaxy Cosmic Rewind at EPCOT.jpg"),  # Guardians of the Galaxy: Cosmic Rewind
    (12387, "Journey of Water, EPCOT (2014).jpg"),  # Journey of Water, Inspired by Moana
    (13782, "Fish at the Seas Pavillion, Epcot.jpg"),  # SeaBase Aquarium
    (16467, "Soarin - EPCOT.jpg"),  # Soarin' Across America
    (17914, "The Land, Epcot en fin de journée en janvier 2022 (2).JPG"),  # Living with the Land – Glimmering Greenhouses
    # ハリウッド・スタジオ
    (117, "Toy Story Mania (Disney's Hollywood Studios) 1.jpg"),  # Toy Story Mania!
    (120, "Star Tours (Disney's Hollywood Studios) 1.jpg"),  # Star Tours – The Adventures Continue
    (123, "MGM Studios Tower of Terror.jpg"),  # The Twilight Zone™ Tower of Terror
    (1176, "Beauty and the Beast Live on Stage at Disney's Hollywood Studios in Orlando, FL.jpg"),  # Beauty and the Beast – Live on Stage
    ((5145, 12430), "Walt Disney, One Man's Dream entrance.jpg"),  # Walt Disney Presents
    (5476, "Slinky Dog Dash (Orlando) May 2023.JPG"),  # Slinky Dog Dash
    (5477, "Alien Swirling Saucers (42415768554).jpg"),  # Alien Swirling Saucers
    (6361, "Runaway Railway Chinese Theater.jpg"),  # Mickey & Minnie's Runaway Railway
    ((6368, 10902), "Millennium Falcon- Smugglers Run at Disney's Hollywood Studios May 2023 (2).JPG"),  # Millennium Falcon: Smugglers Run
    ((6369, 14531), "Rise of the Resistance Entrance (48512194827).jpg"),  # Star Wars: Rise of the Resistance
    (6702, "Indiana Jones Epic Stunt Spectacular! entrance.jpg"),  # Indiana Jones™ Epic Stunt Spectacular!
    (14859, "The Little Mermaid a Musical Adventure.png"),  # The Little Mermaid – A Musical Adventure
    ((16342, 16343), "Rock 'n' Roller Coaster (42346710065).jpg"),  # Rock ’n’ Roller Coaster Starring The Muppets
    # アニマルキングダム
    ((110, 14533), "Expedition Everest overview (Disney's Animal Kingdom).jpg"),  # Expedition Everest - Legend of the Forbidden Mountain
    (112, "Kali River Rapids 1.jpg"),  # Kali River Rapids
    ((113, 18096), "On Kilimanjaro Safaris vehicle.JPG"),  # Kilimanjaro Safaris
    (651, "Suricata suricatta in the Gorilla falls Exploration Trail at Disney's Animal Kingdom.jpg"),  # Gorilla Falls Exploration Trail
    (655, "Animal Kingdom Wildlife Express Train 01.jpg"),  # Wildlife Express Train
    (657, "Festival of the Lion King (33395866133).jpg"),  # Festival of the Lion King
    (4438, "Na'vi River Journey - Disney's Animal Kingdom 03.jpg"),  # Na'vi River Journey
    (4439, "Avatar Flight of Passage (33825582954).jpg"),  # Avatar Flight of Passage
    (10920, "Theater in the Wild - Finding Nemo The Big Blue... And Beyond.jpg"),  # Finding Nemo: The Big Blue... and Beyond!
    (13751, "Tree of Life, Disney's Animal Kingdom.jpg"),  # Tree of Life
    # ディズニーランド（アナハイム）
    (273, "Buzz Lightyear Astro Blasters sign at Disneyland, 2026.jpg"),  # Buzz Lightyear Astro Blasters
    (275, "Dumbo Ride, Dumbo proves that Disneyland is truly the magic kingdom as he soars through... (NBY 863).jpg"),  # Dumbo the Flying Elephant
    (276, "Disneyland 2 2015-01-11.JPG"),  # Finding Nemo Submarine Voyage
    (277, "Disneyland park - Anaheim Los Angeles California USA (9894056214) (3).jpg"),  # King Arthur Carrousel
    (278, "Jean and Louise, Mad Tea Party, Disneyland, 12-29-1968.jpg"),  # Mad Tea Party
    (279, "Matterhorn (27805290585).jpg"),  # Matterhorn Bobsleds
    (280, "Mr Toad's Wild Ride.JPG"),  # Mr. Toad's Wild Ride
    (281, "Disneyland Fantasyland IMG 3950.jpg"),  # Peter Pan's Flight
    (283, "Snow White's Enchanted Wish (Disneyland) 1.jpg"),  # Snow White's Enchanted Wish
    (284, "Space Mountain Top Platform.JPG"),  # Space Mountain
    (285, "Alice in Wonderland Dark Ride.JPG"),  # Alice in Wonderland
    (286, "Disneyland Star Tours The Adventures Continue Entrance.jpg"),  # Star Tours - The Adventures Continue
    (287, "Astro Orbitor at Disneyland.jpg"),  # Astro Orbitor
    (288, "Walt Disney's Enchanted Tiki Room sign, Disneyland, 2026.jpg"),  # Walt Disney's Enchanted Tiki Room
    (289, "Pirates of the Caribbean at Disneyland - Sign in July 2022.JPG"),  # Pirates of the Caribbean
    (296, "Disneyland-JungleCruise-sign.jpg"),  # Jungle Cruise
    (303, "CaseyJrCircusTrain at Disneyland.JPG"),  # Casey Jr. Circus Train
    (304, "Disneyland-DavyCrockettcanoes-sign.jpg"),  # Davy Crockett's Explorer Canoes
    (305, "Storybook Land Canal Boats Disneyland, Anna and Elsa's castle,.jpg"),  # Storybook Land Canal Boats
    (306, "The Many Adventures of Winnie the Pooh.jpg"),  # The Many Adventures of Winnie the Pooh
    (317, "Autopia sign - Disneyland - 47063538784.jpg"),  # Autopia
    (325, "Haunted Mansion Holiday Sign.JPG"),  # Haunted Mansion Holiday
    (326, "Sign for Indiana Jones attraction, Disneyland Park.jpg"),  # Indiana Jones™ Adventure
    (328, "Sailing Ship Columbia, Disneyland, 11-27-1959.jpg"),  # Sailing Ship Columbia
    (331, "Pirates' Lair.JPG"),  # Pirate's Lair on Tom Sawyer Island
    (332, "Roger Rabbit's Car Toon Spin.JPG"),  # Roger Rabbit's Car Toon Spin
    (456, "Mark Twain Riverboat at Disneyland.jpg"),  # Mark Twain Riverboat
    ((674, 17954, 675, 692), "Disneyland Railroad Locomotive 01.jpg"),  # Disneyland Railroad
    (676, "Disneyland-TomorrowlandDepot.jpg"),  # Disneyland Railroad - Tomorrowland
    (686, "Disneyland-MainStreetCinema full.jpg"),  # Main Street Cinema
    (687, "Sleeping Beauty Castle 2019.jpg"),  # Sleeping Beauty Castle Walkthrough
    (690, "Mr Lincoln animatronic 2, Great Moments With Mr Lincoln, Main Street, Disneyland, Anaheim, California.jpg"),  # Great Moments with Mr. Lincoln
    (691, "Disneyland-Omnibus01.jpg"),  # Main Street Vehicles
    (695, "Disneyland-Gallerysign.jpg"),  # The Disney Gallery
    (709, "Disneyland, Los Angeles - panoramio (3).jpg"),  # Mickey's House and Meet Mickey Mouse
    (5517, "Disneyland Small World Facade From Left 2013.JPG"),  # "it's a small world" Holiday
    ((6339, 10903), "Disneyland - 49590448028.jpg"),  # Millennium Falcon: Smugglers Run
    (6340, "Rise of the Resistance at Disneyland 01.jpg"),  # Star Wars: Rise of the Resistance
    (11526, "Runaway Railway Disneyland entrance.jpg"),  # Mickey & Minnie's Runaway Railway
    (12428, "DisneylandTarzanTreehouse wb.jpg"),  # Adventureland Treehouse inspired by Walt Disney’s Swiss Family Robinson
    ((14168, 14326), "Tiana's Bayou Adventure at Disneyland.jpg"),  # Tiana's Bayou Adventure
    ((14915, 14923), "Main Street Opera House 2026.jpg"),  # Opera House - Walt Disney - A Magical Life
    # ディズニー・カリフォルニア・アドベンチャー
    (291, "Monsters, Inc. Mike & Sulley to the Rescue! 11.jpg"),  # Monsters, Inc. Mike & Sulley to the Rescue!
    (293, "Redwood Creek Challenge trail sign.jpg"),  # Redwood Creek Challenge Trail
    (294, "Dca turtletalk.jpg"),  # Turtle Talk with Crush
    ((295, 10904), "Radiator Springs Racers - DCA.JPG"),  # Radiator Springs Racers
    (298, "Golden Zephyr.jpg"),  # Golden Zephyr
    (300, "Jumpin Jellyfish.jpg"),  # Jumpin' Jellyfish
    ((301, 10905), "Silly Symphony Swings (28698608282).jpg"),  # Silly Symphony Swings
    (302, "Grizzly River Run - DCA.JPG"),  # Grizzly River Run
    (310, "Jessie's Critter Carousel 1.jpg"),  # Jessie's Critter Carousel
    (311, "Pixar Pal-A-Round 2019.jpg"),  # Pixar Pal-A-Round - Swinging
    (313, "Toy Story Midway Mania.JPG"),  # Toy Story Midway Mania!
    (316, "The Little Mermaid - Ariels Undersea Adventure building.jpg"),  # The Little Mermaid - Ariel's Undersea Adventure
    (319, "Goofy's Sky School DCA.jpg"),  # Goofy's Sky School
    ((321, 868), "Animation Academy.jpg"),  # Animation Academy
    ((322, 10906), "View of Incredicoaster and Pixar Pal-A-Round (Disney California Adventure Park) July 2023 (2).JPG"),  # Incredicoaster
    (329, "Guardians of the Galaxy – Mission Breakout! 1 2023-06-03.jpeg"),  # Guardians of the Galaxy - Mission: BREAKOUT!
    (869, "Bakery Tour sign at Disney California Adventure.jpg"),  # The Bakery Tour
    (5274, "Luigi's Rollickin' Roadsters (28099329900).jpg"),  # Luigi's Joy to the Whirl
    (5275, "Mater's Junkyard Jamboree (9761223271).jpg"),  # Mater's Jingle Jamboree
    (6643, "Inside Out Emotional Whirlwind in motion.jpg"),  # Inside Out Emotional Whirlwind
    (7298, "Disney's California Adventure World of Color IMG 4142.jpg"),  # World of Color - Season of Light
    ((8843, 10907), "Disney California Adventure (51241253571).jpg"),  # WEB SLINGERS: A Spider-Man Adventure
]

# アトラクションの写真が見つからないときに代わりに出すエリアの写真。(ride_id, ファイル名, エリア名, 切り取り位置)
# ボードでは写真の左上にエリア名を出し、アトラクションそのものの写真ではないとわかるようにする
AREAS = [
    ((8022, 8026, 8043), "Tokyo DisneySea Mermaid Lagoon.jpg", "マーメイドラグーン", "50% 70%"),  # Ariel's Playground, Mermaid Lagoon Theater, Jumpin' Jellyfish
    # 香港ディズニーランド
    (2823, "Hong Kong Disneyland Resort Main Street overivew 200705.jpg", "メインストリート USA", "50% 50%"),  # Main Street Vehicles
    (9012, "World of Frozen, Hong Kong Disneyland 2023.jpg", "ワールド・オブ・フローズン", "50% 50%"),  # Barrel of Fun
    # マジックキングダム
    ((334, 355, 1184), "Adventureland at Magic Kingdom.jpg", "アドベンチャーランド", "50% 50%"),  # Walt Disney's Enchanted Tiki Room, Swiss Family Treehouse, A Pirate's Adventure ~ Treasures of the Seven Seas
    # エプコット
    (829, "Canada Pavilion (41459068040).jpg", "カナダ館", "50% 50%"),  # Canada Far and Wide in Circle-Vision 360
    # ハリウッド・スタジオ
    (17951, "Toy Story Land sign WDW.jpg", "トイ・ストーリー・ランド", "50% 50%"),  # Meet the Toys in Toy Story Land
    # アニマルキングダム
    (13811, "Tree of Life, Disney's Animal Kingdom.jpg", "ディスカバリー・アイランド", "50% 40%"),  # Discovery Island Trails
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

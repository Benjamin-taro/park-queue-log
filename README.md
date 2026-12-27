# park-queue-log

**[Powered by Queue-Times.com](https://queue-times.com/)**

ボードの営業時間の予定: [Powered by ThemeParks.wiki](https://themeparks.wiki/)

ディズニーの12パーク（東京、上海、香港、パリ、フロリダ、カリフォルニア）の表示待ち時間を、5分おきに記録するリポジトリです。
待ち列シミュレーションの結果を実測と比べるための材料にします。

## ファイル

| ファイル | 役割 |
|---|---|
| `collect.py` | 12パークの待ち時間を1回分取得し、CSVに追記する（Python 標準ライブラリのみ） |
| `.github/workflows/collect.yml` | `collect.py` と `stats.py` を実行し、`data/` と `stats/` の変更をコミットする GitHub Actions。外部の cron-job.org から5分おきに起動する（下の「5分おきの起動」を参照） |
| `data/<パーク>/<現地の日付>.csv` | 記録したデータ |
| `index.html` | 記録をパークの画面のように見るボード（下を参照） |
| `analysis.html` | 記録を曜日・時刻・休止の起き方で集計して見る分析ページ（下の「分析ページ」を参照） |
| `stats.py` | `data/` の CSV を、分析ページが読む集計にまとめる（Python 標準ライブラリのみ）。`collect.yml` が収集のたびに呼ぶ |
| `stats/<パーク>/<年-月>.json` | 分析ページが読む集計（1日1行）。`stats/index.json` には、パークごとに集計のある月を書く |
| `board3d.js` | ボードの「3D」表示。園内マップを立体にし、待ち時間を柱の高さで、混み具合を行列と歩く人で見せる（下の「3D の園内」を参照） |
| `img/` | ボードの背景写真（Wikimedia Commons の自由ライセンスの写真を縮小したもの） |
| `map/<パーク>.svg` | ボードの園内マップ。`tools/make_maps.py` が OpenStreetMap のデータから作る。3D 用の建物の高さ・屋根の形も、2D には描かれない形で入っている。`tokyo.svg` など都市の名前のものは、「全パーク」用にパークを並べた地図 |
| `tools/make_maps.py` | 園内マップを作り直すスクリプト（Python 標準ライブラリのみ。手元で必要なときだけ実行する） |
| `ride-photos.json` | マップのピンを押したときに出すアトラクションの写真の一覧（写真の場所・撮影者・ライセンス）。`tools/ride_photos.py` が作る |
| `tools/ride_photos.py` | `ride-photos.json` を作り直すスクリプト（Python 標準ライブラリのみ。写真を入れ替えるときだけ実行する） |

手元で1回分を取るときは `python3 collect.py` を実行します。

## 5分おきの起動は cron-job.org から手動実行を呼んでいる

GitHub Actions の `schedule` は、このリポジトリでは一度も動きませんでした（2026-12-15、リポジトリを作ってから5時間待って0回）。そこで、外部の無料サービス [cron-job.org](https://cron-job.org/) から5分おきに `collect.yml` の手動実行（`workflow_dispatch`）を呼んでいます。`collect.yml` に `schedule` を戻すと外部からの起動と重なり、取得間隔が5分より短くなるので戻さないでください。

設定するのは次の2つです。cron-job.org の項目名は、2026-12-16 時点の画面に合わせています。

1. GitHub でトークンを作る。Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token
   - Repository access は Only select repositories にして、`park-queue-log` だけを選ぶ
   - Repository permissions の Actions を Read and write にする。ほかの権限は付けない
   - 有効期限が来ると収集が止まるので、期限の日付を控えておく
2. cron-job.org で cronjob を作る
   - URL: `https://api.github.com/repos/Benjamin-taro/park-queue-log/actions/workflows/collect.yml/dispatches`
   - 実行間隔: 5分おき（これより短くしない）
   - 詳細設定（Advanced）で、リクエストメソッドを `POST`、本文（Request body）を `{"ref":"main"}` にして、次のヘッダーを足す

     | ヘッダー | 値 |
     |---|---|
     | `Accept` | `application/vnd.github+json` |
     | `Authorization` | `Bearer <1で作ったトークン>` |
     | `X-GitHub-Api-Version` | `2022-11-28` |
     | `Content-Type` | `application/json` |
     | `User-Agent` | `park-queue-log` |

保存する前に cron-job.org の TEST RUN を押し、応答が `204 No Content` なら設定は合っています。保存後は、GitHub の Actions タブに `workflow_dispatch` の collect が5分おきに増えていることを確かめます。

期限があるものが2つあります。

- トークンの期限（今のトークンは 2027-03-16 まで）。切れる前に作り直して `Authorization` を差し替える
- `X-GitHub-Api-Version: 2022-11-28` は GitHub が非推奨にしていて、2028-03-10 に使えなくなる。それまでに新しい版の日付へ変える

このトークンでできるのは、このリポジトリの Actions の操作（実行、取り消し、実行記録の削除など）だけです。コードやデータは直接には書き換えられません。漏れたときや期限が切れたときは、GitHub でトークンを消して作り直し、cron-job.org の `Authorization` を差し替えます。

## 待ち時間ボード（index.html）

たまった記録を、パーク現地の時刻と景色といっしょに見るページです。上の写真は、パーク現地の太陽の高さに合わせて昼・夕方・夜が切り替わります。記録を再生しているときは、その記録の時刻の景色になります。
GitHub 上の `data/` から CSV を読み込み、開いている間は5分ごとに読み直します。
その日の記録はタイムラインで再生でき、アトラクションごとに一日の推移も出ます。再生の速さは ×0.5〜×4 から選べます（×1 で記録1回分の5分を0.32秒で進めます）。
アトラクションは、園内マップの上のピン、園内を立体にした 3D、エリア別・待ち時間順のリストのどれかで見ます。どちらで見たかはブラウザが覚えています。
上のタブは都市ごとにまとめ、東の都市から順に並べています。初めて開いたときは、現地が8〜22時のパークを東から探して出します。

見る日は、日付のボタンを押して出るカレンダーで選びます。色の付いた日が記録のある日で、日付はパーク現地のものです。記録のある日は、カレンダーを初めて開いたときに GitHub の API で `data/` のファイル一覧を1回読んで調べます。

「この日の流れ」のグラフは、その日の営業時間の前後30分だけを出し、営業時間の部分に色を付けています。営業時間は2つの出どころを並べて出します。

- 予定: [ThemeParks.wiki](https://themeparks.wiki/) の月ごとの予定（`https://api.themeparks.wiki/v1/entity/<パークの id>/schedule/<年>/<月>`）を、ボードを開いたブラウザが直接読む。過去の月も読める。アーリーエントリーや別チケットのイベント（夜のパーティーなど）は、薄い帯で分けて出す
- 記録では: 集めた記録から割り出した、実際に開いていた時間。Queue-Times.com の API には営業時間がないため、こちらで計算する

予定はリポジトリに保存しません。ThemeParks.wiki の利用条件（https://themeparks.wiki/terms）は、データを公開の場所に写して置くこと（publish、mirror）を禁じているためです。同じ条件で、予定を画面に出すときは「Powered by ThemeParks.wiki」の表示とリンクが要るので、グラフの下とページの下に出しています。あとで分析に使うときも、そのつど同じ API から読みます。

「記録では」の時間の決め方は次のとおりです。予定が読めなかった日は、こちらを営業時間として使います。

- その日いちばん多く開いていたときの3割（3つ以上）のアトラクションが「営業中」の時刻を、営業中とみなす。1つでも開いていれば営業中、にしないのは、閉園後も「営業中」のまま残るショーがあるため（2026-12-18 のアニマルキングダムでは、夜中も3つが「営業中」で待ち0分だった）
- 0〜4時の記録は、前の日の営業の続き（深夜まで開く日）として数えない。日付をまたいで開いていた日は「〜翌日」と出す
- 今日の分は、閉園後も最新の記録まで出す

記録上の時刻は、予定より少し遅れます。東京ディズニーランドの 2026-12-18 は、予定が 9:00〜21:00、記録では 9:10〜21:05 でした。

2026-12-17 に足した上海・香港・フロリダ・カリフォルニアの8パークも、背景写真と園内マップ、アトラクションの写真がそろっています。園内マップのあるパークは、`index.html` の `PARKS` で `map:true` を付けています。

公開先: https://benjamin-taro.github.io/park-queue-log/
分析ページ: https://benjamin-taro.github.io/park-queue-log/analysis.html
（`.github/workflows/pages.yml` が、`index.html`、`analysis.html`、`board3d.js`、`img/`、`map/`、`ride-photos.json` のどれかを変えたときだけ公開し直します）

手元で見るときは、リポジトリの直下で次を実行して http://localhost:8000/ を開きます。

```bash
python3 -m http.server 8000
```

### 全パーク

パークが2つ以上ある都市（東京・パリ・オーランド・アナハイム）には、タブの最後に「全パーク」があります。その都市のパークを、1つのパークのようにまとめて見る表示です。

- 数字とグラフ: パークごとの記録を、同じ時刻どうしで足し合わせる。営業中の数・平均待ち・いちばん長い待ちは全パーク分で、いちばん長いアトラクションにはパークの名前を添える。記録はどのパークも同じ5分おきの時刻に取っているので、そのまま足せる。あるパークの記録だけが抜けた時刻は、そのアトラクションの直前の値（15分以内）で埋める
- リスト: エリアの名前の前にパークの名前を付け、パークの順に並べる
- 営業時間: パークごとの予定を並べて書く。どのパークも同じ時間なら1回だけ書く。グラフの帯は、重なった時間を1本にまとめる
- カレンダー: どれかのパークに記録がある日を選べる
- 地図: `tools/make_maps.py` の `RESORTS` が、パークを同じ向き・同じ縮尺で1枚に並べた `map/<都市>.svg`（tokyo・paris・orlando・anaheim）を作る。東京・パリ・アナハイムは実際の位置のまま並べる。オーランドは4つのパークが数km離れているので、パークのある向きは実際のまま、敷地のすき間が80mになるまで寄せている。パークの名前は敷地の上の端に出す
- 3D: 歩く人の多さは、パークごとの平均待ちで決める。全パークの平均で決めると、シーが混んでランドが空いている時間に、両方が同じくらいの人出に見えてしまう
- 背景写真: 最初のパーク（東京ならディズニーランド）の写真を使う

### 園内マップ

地図は [OpenStreetMap](https://www.openstreetmap.org/) のデータ（© OpenStreetMap contributors、[ODbL](https://www.openstreetmap.org/copyright)）から描いています。公式のマップは使っていません。ボードでは地図の右下と下の注記に出典を出しています。

ピンを押すと、そのアトラクションの待ち時間と一日の推移が出ます。シングルライダーは本体と同じピンにまとめています。地図に位置がないアトラクションは、地図の下にボタンで並びます。

地図の青い「WC」はトイレです。OpenStreetMap にトイレ（`amenity=toilets`）として載っているものだけを出すので、公式のマップより少ないことがあります。2026-12-20 時点で、パークごとに9〜26か所です。寄ると、車いすで使えるトイレには ♿、おむつ替え台があるトイレには 🚼 が付きます。この印も OpenStreetMap に情報があるものだけで、パリとオーランドには多く、東京にはほとんどありません。男女別に描かれた点のように 15m 以内に並ぶものは、1つにまとめています。地図の右上の「トイレ」で出すか隠すかを切り替えられ、選んだほうを次に開いたときも覚えています。

地図を作り直すときは、リポジトリの直下で次を実行します。OpenStreetMap の公開サーバー（Overpass API）から建物・水辺・通路・アトラクションを取り、`map/` の SVG を書き直します。公開サーバーは混んでいて断られることが多いので、断られたら別のサーバーに替えてやり直します。取ったデータは `.cache/osm/` に残り（Git には入れない）、`--cached` を付けるとそれを使って作り直せます。パーク名を書くと、そのパークだけ作ります。`tokyo` のように都市の名前を書くと、全パーク用の地図を作ります。全パーク用の地図は、パークごとに取ったデータを並べて描くので、パークの地図と同じデータから作れます。トイレは建物などとは別に取り、`.cache/osm/<パーク>-wc.json` に残します。軽い問い合わせなので、`--cached` を付けたときも、このファイルがまだなければトイレだけ取りに行きます。

```bash
python3 tools/make_maps.py
python3 tools/make_maps.py --cached mk epcot
python3 tools/make_maps.py --cached tokyo
```

- 新しいアトラクションが記録に出てきたら、実行したときに「位置がないもの」として名前が出ます。`tools/make_maps.py` の `pins` に、OpenStreetMap の要素の番号か緯度・経度を足します
- 地図の向きは、入口が下に来るようにパークごとに回しています（`rotate`）。東京ディズニーシーだけは、横長の画面に収まるよう斜めにしています
- ショー・グリーティング・鉄道の駅などで OpenStreetMap に専用の要素がないものは、上演する建物や乗り場、そのエリアの建物にピンを置いています
- 位置がわからないものは推測では置かず、地図の下のボタンに回しています。2026-12-17 時点で次の19です

| パーク | 地図に位置がないもの |
|---|---|
| ディズニーランド・パーク | River Rogue Keelboats、Meet Spider Man |
| マジックキングダム | クリスマスパーティーだけのグリーティング2つ |
| ディズニー・ハリウッド・スタジオ | Celebrity Spotlight のグリーティング2つ、Edna Mode Experience、Olaf Draws!、Once Upon a Studio Theater |
| ディズニー・アニマルキングダム | Feathered Friends in Flight!、Jumping Junction、Meet Moana at Character Landing |
| 上海ディズニーランド | Pixar Adventurous Journey |
| 香港ディズニーランド | 鉄道の駅2つ、Barrel of Fun、Clopin's Festival of Foods、Garden of Wonders |
| ディズニーランド（アナハイム） | Pixar Short Film Spotlight |

### 3D の園内

表示の切り替えで「3D」を押すと、園内マップが立体のジオラマになります。待ち時間は柱の高さで、混み具合は並んでいる人と歩いている人の数で見ます。作りは `board3d.js` にあり、`index.html` は「3D」を押すまでこれを読み込みません。3D の部品の three.js（0.187.0）は jsDelivr から読むので、初めて押したときだけ表示まで少しかかります。

画面に出るものと、その決め方は次のとおりです。

- 土台と建物: `map/<パーク>.svg` の絵を土台の上面に貼り、建物・森の木・ジェットコースターの線路を立ち上げる
- 実際の高さで立つ建物: OpenStreetMap に高さ（`height`、なければ階数 `building:levels` × 3m）が載っている建物は、その高さで立てる。屋根の形（`roof:shape`）・屋根の高さ・壁と屋根の色が載っていれば、それも使う。塔などの部品（`building:part`）に分けて描かれた建物は、部品だけを立てる。屋根の形が載っていない細長い建物（高さが短い辺の1.5倍以上）は、とがった屋根の塔として描く
- 作りものの高さの建物: 高さが載っていない建物は、見た目のために高さを決める。園路の行列や人が陰に隠れないよう低めにしてある。線路の起伏も作りもの
- 柱: 高さが待ち時間で、1分で地図の2.4単位（1.2m）伸びる。色と上の数字は 2D のピンと同じで、押すと 2D と同じ詳しい表示が出る
- 行列: 営業中のアトラクションにいちばん近い園路を先頭に、待ち1分につき1.2人（最大150人）を2人ずつ並べる。列はつながった園路を乗り継いで伸ばし、行き止まりで折り返す。並ぶ人の服は柱と同じ色なので、色と列の長さでどこが混んでいるかがわかる。待ちが長いアトラクションほど、列はゆっくり進む
- 歩く人: 園路の長さ7単位につき1人（1,500〜16,000人）を用意し、そのうち何人を見せるかを場所ごとに決める。園内全体の人の多さはボードの「平均待ち」で決まり、5分でほぼ無人、60分で最も多くなる。その中で、近くのアトラクションの待ち時間を100mほど離れると薄れるように足し合わせ、待ちの長いアトラクションのまわりへ人を寄せる。アトラクションから離れた所の人は、全体の多さの3割ほどになる。全パークの地図では、パークごとの平均待ちで決める。閉園中は誰も歩いていない
- 人の大きさ: 見えるように実物よりかなり大きくしてあり、引いて見るときはさらに最大2.6倍まで大きくする
- 人の見た目: 服・ズボン・肌・髪の色がひとりずつ違い、2割ほどは子どもの大きさにする。リボンかネコ耳のカチューシャを着けた人が3割弱、帽子の人が1割いて、風船を持つ人もいる（子どもに多い）。小物は見えるように大きめにしてある。耳が2つ丸く付いたカチューシャは、ディズニーの商標の形なので作らない
- トイレ: 2D の「WC」と同じ場所に、細い柱と青い看板を立てる。看板はいつもこちらを向き、夜も明るいまま。引いて見るときは最大3倍まで大きくする。右上の「トイレ」で、2D と一緒に隠せる
- 空と明るさ: パーク現地の太陽の高さと方位から、空の色と影の向きを決める。夕方と夜は土台・建物・木の色だけを沈め、柱と人は昼と同じ色のまま見せる

人の数は待ち時間から割り出した目安で、実際の入園者数ではありません。ボードの下の注記にも同じことを書いています。

影の向きを現地の太陽に合わせるため、`index.html` の `PARKS` と `RESORTS` には地図を回した角度 `rot` を入れています。`tools/make_maps.py` でパークや都市の `rotate` を変えたときは、`rot` も同じ値に直してください。

地図が画面の外にあるときと、ほかの表示に切り替えたときは、3D を描くのを止めて電池を使わないようにしています。WebGL が使えない端末などで 3D を出せなかったときは、マップの表示に戻り、それからは「3D」のボタンが押せなくなります。

ディズニーの建物の 3D モデルは使いません。建物は OpenStreetMap の外形と高さ・屋根の形のデータから立てるだけで、こちらで形を作り込むことはしません。城などを作り込むと、権利の問題が出るためです。

2026-12-20 時点で、高さが載っている建物は、マジックキングダムが608のうち359、アナハイムのディズニーランドが1,047のうち244と多く、城は塔の集まりとして立ちます。東京・上海・香港はほとんど載っていないので、見た目はあまり変わりません。高さのデータは、`tools/make_maps.py` が地図の SVG の `<defs>` の中（`m-3d`）にメートルで書き出します。2D の地図には描かれません。

### アトラクションの写真

ピンを押すと、地図の上に出る詳細の先頭に、そのアトラクションの写真が出ます。写真はどれも [Wikimedia Commons](https://commons.wikimedia.org/) の自由ライセンス（CC0、CC BY、CC BY-SA、パブリックドメイン）のものです。このリポジトリには置かず、Wikimedia のサーバーから縮小版（幅500pxと960px）を直接読み込み、枠に合わせて切り取って出しています。撮影者とライセンスは写真の右下に出していて、押すと Commons の写真のページが開きます。

2026-12-17 時点で写真があるのは、記録に出てくるアトラクション398（シングルライダーを除く）のうち274です。ほかに11は、アトラクションの写真の代わりにエリアの写真を出しています。

| パーク | アトラクションの写真 | エリアの写真 |
|---|---|---|
| ディズニーランド・パーク | 40 のうち 26 | なし |
| ディズニー・アドベンチャー・ワールド | 15 のうち 7 | なし |
| 東京ディズニーランド | 37 のうち 25 | なし |
| 東京ディズニーシー | 33 のうち 29 | 3（マーメイドラグーンの屋内） |
| 上海ディズニーランド | 30 のうち 15 | なし |
| 香港ディズニーランド | 53 のうち 31 | 2（メインストリート USA、ワールド・オブ・フローズン） |
| マジックキングダム | 44 のうち 30 | 3（アドベンチャーランド） |
| エプコット | 19 のうち 17 | 1（カナダ館） |
| ハリウッド・スタジオ | 24 のうち 14 | 1（トイ・ストーリー・ランド） |
| アニマルキングダム | 21 のうち 11 | 1（ディスカバリー・アイランド） |
| ディズニーランド（アナハイム） | 56 のうち 46 | なし |
| ディズニー・カリフォルニア・アドベンチャー | 26 のうち 23 | なし |

写真がないのは、Commons にそのパークで撮った写真が見つからなかったものです。多いのはグリーティング施設や小さな遊び場です。パリは背景写真と同じ事情（下の「背景写真の出典」を参照）で写真が少なくなっています。東京ディズニーシーのマーメイドラグーンでは、屋内の3つ（アリエルのプレイグラウンド、マーメイドラグーンシアター、ジャンピン・ジェリーフィッシュ）が見つからなかったので、代わりにマーメイドラグーンの屋内の写真を出しています。エリアの写真のときは、写真の左上に「エリアの写真: マーメイドラグーン」のようにエリア名が出ます。写真がないアトラクションも、ピンを押すと待ち時間と一日の推移は出ます。

上海・香港・フロリダ・カリフォルニアの写真は、Commons の説明文とカテゴリで撮影したパークを確かめてから選びました。同じ名前のアトラクションがほかのパークにあっても、そちらの写真は使っていません。たとえばマジックキングダムの「くまのプーさん」は、Commons で見つかったのが香港の写真だけだったので、写真なしにしています。そのほかの決めごとは次のとおりです。

- 建物の中で会うグリーティングには、その建物の写真を出す（香港のダッフィー・アンド・フレンズ・プレイハウスの7人、ハリウッド・スタジオの Walt Disney Presents のアリエル）
- 季節の間だけ名前が変わるアトラクションには、もとのアトラクションの写真を出す（カリフォルニア・アドベンチャーの Luigi's Joy to the Whirl と Mater's Jingle Jamboree）
- 香港ディズニーランドの記録にはレストランも9店入っている。レストランには写真を付けていないので、香港の割合は低めになる

写真を足したり入れ替えたりするときは、次の手順で進めます。

1. Commons で写真を探し、ファイル名を控える。ライセンスが上の4種類のものだけを使う
2. `tools/ride_photos.py` の `PHOTOS` に `(ride_id, "ファイル名")` を書き足す。シングルライダーのように同じピンに載る ID は `((2, 7306), "ファイル名")` とまとめて書く。見せたい部分が切れるときは、3つめに `"50% 30%"` のような切り取り位置（CSS の `object-position`）を書く。アトラクションの写真がなくエリアの写真で代えるときは、`PHOTOS` ではなく `AREAS` に `(ride_id, "ファイル名", "エリア名", "切り取り位置")` を書く
3. リポジトリの直下で `python3 tools/ride_photos.py` を実行し、`ride-photos.json` を作り直す

Commons で写真が削除されたり名前が変わったりすると、ボードではその写真が出なくなります。`tools/ride_photos.py` を実行し直すと、見つからない写真の名前が表示されるので、別の写真に差し替えてください。

### 背景写真の出典

どれも [Wikimedia Commons](https://commons.wikimedia.org/) の写真で、縮小して使っています。画面では形に合わせて切り取って表示します。ライセンスの条件として、撮影者とライセンスをボードの右上と下の注記にも出しています。

| パーク | 時間帯 | 写真 | 撮影者 | ライセンス |
|---|---|---|---|---|
| ディズニーランド・パーク | 昼 | [Disneyland Paris Fantasyland Panorama](https://commons.wikimedia.org/wiki/File:Disneyland_Paris_Fantasyland_Panorama.jpg) | CetusCetus (H.G. Alexander) | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| ディズニーランド・パーク | 夕方 | [Parc Disneyland - Chessy (FR77) - 2025-10-13 - 3](https://commons.wikimedia.org/wiki/File:Parc_Disneyland_-_Chessy_(FR77)_-_2025-10-13_-_3.jpg) | Chabe01 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニーランド・パーク | 夜 | [Parc Disneyland - Chessy (FR77) - 2025-10-13 - 39](https://commons.wikimedia.org/wiki/File:Parc_Disneyland_-_Chessy_(FR77)_-_2025-10-13_-_39.jpg) | Chabe01 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニー・アドベンチャー・ワールド | 昼 | [Crush’s Coaster, Worlds of Pixar, Disney Adventure World, Disneyland Paris](https://commons.wikimedia.org/wiki/File:Crush%E2%80%99s_Coaster,_Worlds_of_Pixar,_Disney_Adventure_World,_Disneyland_Paris.jpg) | Florent Pécassou | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニー・アドベンチャー・ワールド | 夕方・夜 | [Toon Studio Ratatouille area](https://commons.wikimedia.org/wiki/File:Toon_Studio_Ratatouille_area.jpg) | Gonzabar77 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| 東京ディズニーランド | 昼 | [Tokyo Disneyland Cinderella Castle (53441923868)](https://commons.wikimedia.org/wiki/File:Tokyo_Disneyland_Cinderella_Castle_(53441923868).jpg) | Dick Thomas Johnson | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 東京ディズニーランド | 夕方 | [Tokyo Disneyland Fantasyland (53441974288)](https://commons.wikimedia.org/wiki/File:Tokyo_Disneyland_Fantasyland_(53441974288).jpg) | Dick Thomas Johnson | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 東京ディズニーランド | 夜 | [Tokyo Disneyland Cinderella Castle (53440904042)](https://commons.wikimedia.org/wiki/File:Tokyo_Disneyland_Cinderella_Castle_(53440904042).jpg) | Dick Thomas Johnson | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 東京ディズニーシー | 昼 | [Tokyo Disney Sea (52853629683)](https://commons.wikimedia.org/wiki/File:Tokyo_Disney_Sea_(52853629683).jpg) | othree | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 東京ディズニーシー | 夕方 | [Mt Prometheus at Tokyo DisneySea](https://commons.wikimedia.org/wiki/File:Mt_Prometheus_at_Tokyo_DisneySea.jpg) | Louiemantia | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| 東京ディズニーシー | 夜 | [Maihama, Urayasu, Chiba Prefecture 279-0031, Japan - panoramio (10)](https://commons.wikimedia.org/wiki/File:Maihama,_Urayasu,_Chiba_Prefecture_279-0031,_Japan_-_panoramio_(10).jpg) | Fumihiko Ueno | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| 上海ディズニーランド | 昼 | [上海迪士尼乐园奇幻童话城堡正面](https://commons.wikimedia.org/wiki/File:%E4%B8%8A%E6%B5%B7%E8%BF%AA%E5%A3%AB%E5%B0%BC%E4%B9%90%E5%9B%AD%E5%A5%87%E5%B9%BB%E7%AB%A5%E8%AF%9D%E5%9F%8E%E5%A0%A1%E6%AD%A3%E9%9D%A2.jpg) | MasaneMiyaPA | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| 上海ディズニーランド | 夕方・夜 | [Ignite the Dream - A Nighttime Spectacular of Magic and Light (28995480544)](https://commons.wikimedia.org/wiki/File:Ignite_the_Dream_-_A_Nighttime_Spectacular_of_Magic_and_Light_(28995480544).jpg) | Jeremy Thompson | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 香港ディズニーランド | 昼 | [Hong Kong Disneyland Castle in 2024-08](https://commons.wikimedia.org/wiki/File:Hong_Kong_Disneyland_Castle_in_2024-08.jpg) | NNNH | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| 香港ディズニーランド | 夕方 | [Hong Kong Disneyland Castle](https://commons.wikimedia.org/wiki/File:Hong_Kong_Disneyland_Castle.jpg) | Ashwin Kumar | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| 香港ディズニーランド | 夜 | [Hong Kong Disneyland - 53433035653](https://commons.wikimedia.org/wiki/File:Hong_Kong_Disneyland_-_53433035653.jpg) | Jeremy Thompson | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| マジックキングダム | 昼 | [Walt Disney World Cinderella Castle in 2021](https://commons.wikimedia.org/wiki/File:Walt_Disney_World_Cinderella_Castle_in_2021.jpg) | Kaleeb18 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| マジックキングダム | 夕方 | [Mickey's Not So Scary (29173039223)](https://commons.wikimedia.org/wiki/File:Mickey's_Not_So_Scary_(29173039223).jpg) | Theme Park Tourist | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| マジックキングダム | 夜 | [Cinderella's Castle at night](https://commons.wikimedia.org/wiki/File:Cinderella's_Castle_at_night.jpg) | Pcaponebk | Public domain |
| エプコット | 昼 | [Spaceship Earth, EPCOT](https://commons.wikimedia.org/wiki/File:Spaceship_Earth,_EPCOT.jpg) | Jedi94 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| エプコット | 夕方 | [Sunset At Epcot (48339230)](https://commons.wikimedia.org/wiki/File:Sunset_At_Epcot_(48339230).jpeg) | Niel F | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| エプコット | 夜 | [Spaceship Earth 2021 night lighting](https://commons.wikimedia.org/wiki/File:Spaceship_Earth_2021_night_lighting.jpg) | Jedi94 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニー・ハリウッド・スタジオ | 昼 | [The Twilight Zone Tower of Terror, 2024](https://commons.wikimedia.org/wiki/File:The_Twilight_Zone_Tower_of_Terror,_2024.jpg) | Jedi94 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニー・ハリウッド・スタジオ | 夕方・夜 | [Sunset Boulevard (32166203893)](https://commons.wikimedia.org/wiki/File:Sunset_Boulevard_(32166203893).jpg) | Tim Corradino | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| ディズニー・アニマルキングダム | 昼 | [Tree of Life at Animal Kingdom, Discovery Island, Disney's Animal Kingdom, June 2006 - ThrillZing](https://commons.wikimedia.org/wiki/File:Tree_of_Life_at_Animal_Kingdom,_Discovery_Island,_Disney's_Animal_Kingdom,_June_2006_-_ThrillZing.jpg) | ThrillZing | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| ディズニー・アニマルキングダム | 夕方・夜 | [Night at the Forbidden Mountain (35548330320)](https://commons.wikimedia.org/wiki/File:Night_at_the_Forbidden_Mountain_(35548330320).jpg) | Chad Sparkes | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| ディズニーランド（アナハイム） | 昼 | [Sleeping Beauty Castle 2019](https://commons.wikimedia.org/wiki/File:Sleeping_Beauty_Castle_2019.jpg) | CrispyCream27 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニーランド（アナハイム） | 夕方・夜 | [Sleeping Beauty Castle At Night (28139046101)](https://commons.wikimedia.org/wiki/File:Sleeping_Beauty_Castle_At_Night_(28139046101).jpg) | Sam Howzit | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| ディズニー・カリフォルニア・アドベンチャー | 昼 | [Incredicoaster](https://commons.wikimedia.org/wiki/File:Incredicoaster.jpg) | Mignon Pelletier | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| ディズニー・カリフォルニア・アドベンチャー | 夕方 | [Pixarpiersunset2019](https://commons.wikimedia.org/wiki/File:Pixarpiersunset2019.jpg) | CrispyCream27 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| ディズニー・カリフォルニア・アドベンチャー | 夜 | [California Adventure Entrance Night 2015](https://commons.wikimedia.org/wiki/File:California_Adventure_Entrance_Night_2015.jpg) | HarshLight | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |

パリの写真は少なめです。フランスでは建物を写した写真の扱いが厳しく、Commons ではパリの城を大きく写した写真の多くが削除されています。ここで使っている写真も、あとで Commons から消える可能性があります。消えたら差し替えを検討してください。

## 分析ページ（analysis.html）

たまった記録を、曜日・時刻・休止の起き方で集計して見るページです。ボードの上のバーにある「曜日・時刻の分析」から開きます。地図のピンを押して出る詳細の下の「曜日・時刻ごとの傾向と、止まった記録を見る」から開くと、そのアトラクションを選んだ状態になります。アドレスは `analysis.html#tdl/7987` のように、パークの名前とアトラクションの ID を書いた形です。

パークごとに、次のものが出ます。

- 曜日と時刻の表: パーク全体の平均待ちを、曜日（行）と1時間ごと（列）に並べる。色が濃いほど混んでいる
- 混みやすいアトラクション: 平均待ちの長い順に10まで。60分以上だった時間の割合、長いときの待ち、パークの上位5に入った日数、混み方の型（下を参照）を添える
- 曜日ごと・日ごとの平均待ち
- 止まりやすい時刻と、よく突然止まるアトラクション

アトラクションを選ぶと、平均待ちとパーク内の順位・開園から1時間と閉園前1時間の平均・日中に空く時刻と混む時刻・混む曜日・止まり方を短い文でまとめたあとに、次のグラフと表が出ます。

- 時刻ごとの平均待ち: 30分ごとの平均を太い線で、1日ずつの動きを細い線で描く
- 曜日ごとの平均待ちと、曜日と時刻の表
- 止まり始めた時刻と、止まった記録の一覧（止まっていた時間、止まる前と再開したときの待ち）

ページの下の一覧では、アトラクションを平均待ち・60分以上だった時間の割合・上位5に入った日数・開園から1時間の平均・空く時刻・混む時刻・突然止まる回数などで並べ替えられます。上の「全期間」「直近4週」「直近8週」で集計する期間を選べて、選んだものはブラウザが覚えています。

### 集計の作り方

CSV は1日1パークで約1MBあり、何か月分もブラウザで読むと重すぎます。そこで `stats.py` が1日分を、アトラクションごとの15分おきの平均待ちと、止まった回の一覧に縮めます。縮めた後は1日1パークで3〜12KBです（2026-12-20 時点。いちばん大きいのは、アトラクションの多いアナハイムのディズニーランド）。12パークで1年に約25MB増える見込みです。

`collect.yml` は収集のたびに `stats.py` を呼びます。ただ、集計を書き足すのは、パーク現地で日付が変わって前の日の記録が終わったときだけです。今日の分は分析ページに入らないので、今日の動きはボードで見ます。

営業時間の予定は集計に入れず、分析ページがボードと同じく ThemeParks.wiki から開くたびに読みます（上の「予定はリポジトリに保存しません」を参照）。分析ページは、ボードが CSV を読むのと同じく、GitHub 上の `stats/` を直接読みます。手元（localhost）で開いたときは、手元の `stats/` を読みます。集計の決め方を変えたときは、リポジトリの直下で次を実行して全部作り直します。

```bash
python3 stats.py --rebuild
```

数字の決め方は次のとおりです。

- 平均待ち: 営業中の記録だけで出す。休止中の時刻とシングルライダーは入れない。香港の記録に入っているレストラン9店も、待ちがいつも0分で平均が低く出るので入れない（`stats.py` と `index.html` の `RESTAURANTS`。店が増えたら両方に足す）。パーク全体の値は、時刻ごとに開いていたアトラクションの待ちを平均したもの（ボードの「平均待ち」と同じ）
- 営業時間: ThemeParks.wiki の予定のうち、通常営業（`OPERATING`）の時間だけを使う。アーリーエントリー、パリのエクストラ・マジック・アワー、別チケットの夜のイベント（`TICKETED_EVENT`・`EXTRA_HOURS`）の時間の記録は、平均にも止まった回にも入れない。予定を読めなかった日は、ボードの「記録では」と同じ決め方で割り出した時間を使い、ページにその日数を出す。`stats.py` は予定を持たないので、記録から割り出した時間で集計し、営業時間の外を消すのは分析ページの側でする
- 古い値: Queue-Times 側で60分以上更新されていない値は捨てる。2026-12-19 のパリでは、夜中に値が固まり、閉園後も「営業中」が朝まで残っていた
- 開園から1時間・閉園前1時間: どのパークでも待ちが短めに出る（開園直後は列ができる前で、閉園前は列を締め切るため）。この2つの時間は平均を別に出し、空く時刻・混む時刻の候補には入れない。2026-12-17〜20 の記録では、パーク全体の平均待ちは開園から1.5〜2.5時間かけて上がり、閉園の30〜90分前から下がっていた
- 混む時刻: 開園から1時間と閉園前1時間を除いた「日中」で、30分ごとの平均がいちばん長い時刻。比べるのは、記録した日の半分以上で営業していた時刻だけ
- 空く時刻: 日中の待ちも朝から昼へ上がり、夕方から下がるので、日中でいちばん短い時刻を選ぶと、ほとんどが日中の最初か最後になる（1時間ずつ外す前は開園直後か閉園間際、外した後も「開園1時間後」になった）。そこで、前後の30分より待ちが短くなる時刻（谷）のうち、いちばん短いものを選ぶ。記録のばらつきで小さな谷だらけにならないよう、前後の30分とならした値で比べる。谷がないときは出さない
- 曜日の比較: 途中から記録を始めた日と、営業中の記録が2割以上欠けた日は使わない
- 止まった回: 営業時間の中で、開いていたアトラクションが休止になり、あとで再開したものを1回と数える。再開しないまま閉園の1時間以上前に止まったものも数える。記録が20分以上抜けた間と、アーリーエントリーやイベントの時間に止まったものは数えない
- 決まった時刻: ほかの日にも前後30分の時刻に止まっていて、そういう日が運営した日の半分以上（2日以上）あるものは、「突然」と分けて「決まった時刻」にする。パレードやショーの間の休止、日没で早く終わるものなどがここに入る。たとえば東京ディズニーランドのオムニバスはパレードの時間に、東京ディズニーシーの蒸気船とゴンドラは港のショーの前に、毎日止まっている

混みやすさは、次の数字で見ます。

- 60分以上の割合: 営業中の時間のうち、待ちが60分以上だった割合
- 長いときの待ち: 営業中の時間を待ちの長い順に並べて、上から1割目にあたる待ち
- 上位5に入った日数: 丸一日記録した日ごとに、1日の平均待ちでパーク内の上位5を出し、そこに入った日を数える

混み方の型は、次の決め方で付けます。待ちの平均が10分に満たないアトラクションには、「よく止まる」以外は付けません。ページでは、印に触れると決め方が出ます。

| 型 | 決め方 |
|---|---|
| 毎日のように上位 | 丸一日記録した日の8割以上で、パークの上位5に入っている（3日分以上で判定） |
| 朝から混む | 開園から1時間の平均待ちが、日中の平均より1割以上長い |
| 夜まで混む | 閉園前1時間の平均待ちが、日中の平均の9割以上ある |
| 週末に混む | 土日の1日の平均待ちが、平日の1.25倍以上（土日と平日がそれぞれ2日分以上で判定） |
| 日によって差が大きい | 1日の平均待ちのばらつき（標準偏差÷平均）が0.35以上（4日分以上で判定） |
| よく止まる | 決まった時刻の休止を除いて、運営した日1日あたり1回以上止まっている |

待ち時間は人気そのものではありません。待ちは「来る人の多さ」を「1時間に乗れる人数」で割ったものなので、たくさん乗せられるアトラクションは、人気でも待ちが短く出ます。乗った人数はデータにないので、ページでは「人気」ではなく「混みやすさ」として出しています。有料で先に乗れる仕組み（ディズニー・プレミアアクセスやライトニングレーン）の売れ方も、表示待ちに効きます。

「決まった時刻」の幅を前後30分にしたのは、東京ディズニーシーのゴンドラと蒸気船が、ショーの前に止まる時刻が日によって20分ほどずれるためです。2026-12-17〜20 の記録で比べると、ゴンドラと3つの蒸気船が止まった43回のうち、前後15分では9回を「突然」と数えていました。前後30分にすると3回です。

### 読むときの注意

2026-12-20 時点で、集計できた日はパークごとに3〜4日です。曜日ごとの値はどれも1日分なので、曜日の差はたまたまかもしれません。曜日ごとの記録が3日分に満たないうちは、ページの文章にもそう書き添えます。

- 予定の営業時間を読めなかった日は、記録から割り出した営業時間を使うので、アーリーエントリーや別チケットのイベントの時間が混ざる。たとえばマジックキングダムの 2026-12-17・18 は、通常営業が8〜18時で、19〜24時が別チケットのイベントだった。予定を読めればこの夜の分は外れるが、読めないと23時台が「空く時刻」に出てしまう
- 混み方の型も、記録が少ないうちは偏る。2026-12-20 時点では、記録が4日分の東京ディズニーランドで、9つのアトラクションに「日によって差が大きい」が付いている。4日分では、1日だけ特に混んだり空いたりした日があると、ばらつきが大きく出る
- 記録が少ないうちは、谷が浅くても「空く時刻」に出る。2026-12-20 時点のマジックキングダムでは、日中でいちばん混む13:30（平均24分）のすぐ後の14:30（平均23分）が出ている
- 祝日や季節のイベントは区別していない
- 記録が少ないうちは、同じアトラクションの故障がたまたま同じような時刻に2回起きると、「決まった時刻」に入ることがある

## 対象パーク

取得先は `https://queue-times.com/parks/{park_id}/queue_times.json` です。

| park_id | パーク | フォルダ | タイムゾーン |
|---|---|---|---|
| 4 | Disneyland Park Paris | `paris-disneyland-park` | Europe/Paris |
| 28 | Disney Adventure World Paris | `paris-adventure-world` | Europe/Paris |
| 274 | Tokyo Disneyland | `tokyo-disneyland` | Asia/Tokyo |
| 275 | Tokyo DisneySea | `tokyo-disneysea` | Asia/Tokyo |
| 30 | Shanghai Disneyland | `shanghai-disneyland` | Asia/Shanghai |
| 31 | Disneyland Hong Kong | `hong-kong-disneyland` | Asia/Hong_Kong |
| 6 | Disney Magic Kingdom | `orlando-magic-kingdom` | America/New_York |
| 5 | Epcot | `orlando-epcot` | America/New_York |
| 7 | Disney Hollywood Studios | `orlando-hollywood-studios` | America/New_York |
| 8 | Animal Kingdom | `orlando-animal-kingdom` | America/New_York |
| 16 | Disneyland | `anaheim-disneyland` | America/Los_Angeles |
| 17 | Disney California Adventure | `anaheim-california-adventure` | America/Los_Angeles |

上海・香港・フロリダ・カリフォルニアの8パークは 2026-12-17 から記録しています。それより前の日のファイルはありません。

記録の CSV は、1日に1パークでおよそ 0.7〜2MB 増えます（アトラクションの数で決まります）。12パークで1日約15MB です。GitHub 上のリポジトリの大きさは、2026-12-17 時点の実績（4パークの約2.5日分で約10MB）から見て、12パークでは1日約12MB、1年で4GB余り増える見込みです。GitHub はリポジトリを5GBより小さく保つよう勧めているので、1年近く続けるなら、記録の置き方を考え直してください。

## CSVの列

1行が、ある時刻のアトラクション1つ分です。ファイルはパーク現地の日付で分けています。

| 列 | 意味 |
|---|---|
| `fetched_at_utc` | 取得した時刻（UTC） |
| `local_time` | 取得した時刻（パーク現地。末尾に UTC との時差がつく） |
| `land` | エリア名。どのエリアにも属さないアトラクションは空 |
| `ride_id` | Queue-Times のアトラクション ID |
| `ride_name` | アトラクション名 |
| `is_open` | 運営中なら 1、休止中なら 0 |
| `wait_time` | 表示待ち時間（分） |
| `last_updated` | Queue-Times 側でその値が更新された時刻（UTC） |

読むときの注意:

- 休止中（`is_open` が 0）のときも `wait_time` は 0 になります。「待ち0分」と区別するときは `is_open` を見てください。
- `last_updated` はアトラクションごとに違います。取得のたびに新しくなるとは限らず、同じ `last_updated` の行が続けて記録されることがあります。

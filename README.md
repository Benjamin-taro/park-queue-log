# park-queue-log

**[Powered by Queue-Times.com](https://queue-times.com/)**

ディズニーランド・パリと東京ディズニーリゾートの表示待ち時間を、5分おきに記録するリポジトリです。
待ち列シミュレーションの結果を実測と比べるための材料にします。

## ファイル

| ファイル | 役割 |
|---|---|
| `collect.py` | 4パークの待ち時間を1回分取得し、CSVに追記する（Python 標準ライブラリのみ） |
| `.github/workflows/collect.yml` | GitHub Actions で5分おきに `collect.py` を実行し、`data/` の変更をコミットする。手動実行もできる |
| `data/<パーク>/<現地の日付>.csv` | 記録したデータ |
| `index.html` | 記録をパークの画面のように見るボード（下を参照） |

手元で1回分を取るときは `python3 collect.py` を実行します。

## 待ち時間ボード（index.html）

たまった記録を、パーク現地の時刻と空の色といっしょに見るページです。
GitHub 上の `data/` から CSV を読み込み、開いている間は5分ごとに読み直します。
その日の記録はタイムラインで再生でき、アトラクションごとに一日の推移も出ます。

公開先: https://benjamin-taro.github.io/park-queue-log/
（`.github/workflows/pages.yml` が、`index.html` を変えたときだけ公開し直します）

手元で見るときは、リポジトリの直下で次を実行して http://localhost:8000/ を開きます。

```bash
python3 -m http.server 8000
```

## 対象パーク

取得先は `https://queue-times.com/parks/{park_id}/queue_times.json` です。

| park_id | パーク | フォルダ | タイムゾーン |
|---|---|---|---|
| 4 | Disneyland Park Paris | `paris-disneyland-park` | Europe/Paris |
| 28 | Disney Adventure World Paris | `paris-adventure-world` | Europe/Paris |
| 274 | Tokyo Disneyland | `tokyo-disneyland` | Asia/Tokyo |
| 275 | Tokyo DisneySea | `tokyo-disneysea` | Asia/Tokyo |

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

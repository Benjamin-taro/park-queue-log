# park-queue-log

**[Powered by Queue-Times.com](https://queue-times.com/)**

ディズニーランド・パリと東京ディズニーリゾートの表示待ち時間を、5分おきに記録するリポジトリです。
待ち列シミュレーションの結果を実測と比べるための材料にします。

## ファイル

| ファイル | 役割 |
|---|---|
| `collect.py` | 4パークの待ち時間を1回分取得し、CSVに追記する（Python 標準ライブラリのみ） |
| `.github/workflows/collect.yml` | `collect.py` を実行し、`data/` の変更をコミットする GitHub Actions。外部の cron-job.org から5分おきに起動する（下の「5分おきの起動」を参照） |
| `data/<パーク>/<現地の日付>.csv` | 記録したデータ |
| `index.html` | 記録をパークの画面のように見るボード（下を参照） |

手元で1回分を取るときは `python3 collect.py` を実行します。

## 5分おきの起動は cron-job.org から手動実行を呼んでいる

GitHub Actions の `schedule` は、このリポジトリでは一度も動きませんでした（2026-12-15、リポジトリを作ってから5時間待って0回）。そこで、外部の無料サービス [cron-job.org](https://cron-job.org/) から5分おきに `collect.yml` の手動実行（`workflow_dispatch`）を呼んでいます。`collect.yml` に `schedule` を戻すと外部からの起動と重なり、取得間隔が5分より短くなるので戻さないでください。

設定するのは次の2つです。cron-job.org の画面の項目名は、この手順を書いた時点では実際の画面で確かめていません。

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

動いているかどうかは2か所で確かめます。cron-job.org の実行履歴で応答が `204` になっていること、GitHub の Actions タブに `workflow_dispatch` の collect が5分おきに増えていることです。

このトークンでできるのは、このリポジトリの Actions の操作（実行、取り消し、実行記録の削除など）だけです。コードやデータは直接には書き換えられません。漏れたときや期限が切れたときは、GitHub でトークンを消して作り直し、cron-job.org の `Authorization` を差し替えます。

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

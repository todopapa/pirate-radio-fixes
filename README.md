# Pirate Radio 起動スクリプトの修正 (Pimoroni pHAT BEAT)

Raspberry Pi Zero WH と pHAT BEAT で作る Pimoroni の「Pirate Radio」(インターネットラジオ)が、突然鳴らなくなった問題の復旧と、その後に行った起動スクリプトの修正を記録したものです。

This repository documents the troubleshooting and bug fixes for Pimoroni's Pirate Radio (Raspberry Pi Zero WH + pHAT BEAT) on Debian 11 (Bullseye). It resolves startup failures and VLC crashes (`Segmentation fault`) by replacing `su -c` with `runuser` in init scripts, adding Wi-Fi/DNS connection wait logic, and removing the unstable `volnorm` audio filter.

- 復旧編(原因の解析と手順): https://note.com/todopapa/n/n896d5e9e6ac6
- OLED増設編: https://note.com/todopapa/n/nda2a3ca7b67c

## 確認した環境

- Raspberry Pi Zero WH + pHAT BEAT
- Raspbian GNU/Linux 11 (bullseye)

他の環境での動作は確認していません。

## 修正の一覧

| # | 対象 | 内容 | 確認の状況 |
|---|---|---|---|
| 1 | `/etc/init.d/vlcd`、`/etc/init.d/phatbeatd` | `su -c` を `runuser` に変更 | 確認済み(起動時の不具合が解消) |
| 2 | `/usr/bin/vlcd` | 固定の待ちをやめ、ネットワークがつながるまで待つ | 確認済み(待ちが発生した起動でも動作) |
| 3 | `/usr/bin/vlcd` | `volnorm` を外し、待ちのあとに `sleep 3` を足す | 切り分けとして試したが、その後もまれに再発あり。根本原因は未特定（2つの変更の切り分けは未実施） |
| 4 | `/usr/bin/phatbeatd` | OFFボタンで `pause` ではなく `stop` を送り、2回目以降のイベントを無視する | 約30回で再発なし。イベントが重複した理由は未確認 |
| 5 | 見張り役(任意) | VLCが消えたら、`vlcd` と `phatbeatd` を起動し直す | `pkill` での起動し直しを確認。原因は未解決 |

## クイックスタート(推奨)

自分で設定を変えている場合でも、必要な箇所だけを、その場で書き換えるスクリプトです。何回実行しても、同じ修正を重ねて入れることはありません。

```
git clone https://github.com/todopapa/pirate-radio-fixes.git
cd pirate-radio-fixes
python3 apply_fixes.py --check     # 変更される内容を表示します(何も書き換えません)
sudo python3 apply_fixes.py        # 適用します
sudo reboot
```

- 書き換える前に、文法を確認します。失敗したファイルは、そのままにします。
- 元のファイルは、`.orig` として、1回だけ保存します。
- 見つからなかった箇所は、`NOT FOUND` と表示して、触りません。その場合は、下の「各項目の説明」を見て、手で直してください。

## 元に戻す

```
sudo cp /usr/bin/vlcd.orig /usr/bin/vlcd
sudo cp /usr/bin/phatbeatd.orig /usr/bin/phatbeatd
sudo cp /etc/init.d/vlcd.orig /etc/init.d/vlcd
sudo cp /etc/init.d/phatbeatd.orig /etc/init.d/phatbeatd
sudo systemctl daemon-reload
sudo reboot
```

## このリポジトリの内容

ラズパイ上の配置と同じ構成で、修正後のファイルを入れています。

```
apply_fixes.py                         既存の環境へ上記の修正を一括適用するスクリプト
usr/bin/vlcd                           VLC本体の起動スクリプト(ネットワーク待ちを追加)
usr/bin/phatbeatd                      ボタン制御デーモン本体(OFFボタン二重押し対策済み)
usr/local/bin/vlcwatchdog.sh           見張り役スクリプト(任意)
etc/init.d/vlcd                        VLCの起動ラッパ(runuser を使用)
etc/init.d/phatbeatd                   ボタン制御デーモンの起動ラッパ(runuser を使用)
etc/systemd/system/vlcwatchdog.service 見張り役サービス定義(任意)
```

## 修正の内容

### 1. `su -c` を `runuser` に置き換える

`/etc/init.d/phatbeatd` の起動処理(修正後)

```sh
runuser -u root -- "$DAEMON"
```

`/etc/init.d/vlcd` の起動処理(修正後)

```sh
runuser -u pi -- "$DAEMON"
```

### 2. Wi-Fiが使えるまで待つ

起動直後にWi-Fiがまだつながっていないことがあり、固定の待ち時間では不安定でした。`/usr/bin/vlcd` の1行目(`#!/usr/bin/env bash`)の直後に、DNSが引けるまで(最大60秒)待つ処理を追加しています。

```bash
# Wi-Fi・DHCP・DNSが使えるまで待つ(最大60秒)
for i in $(seq 1 60); do
    if getent hosts www.google.com >/dev/null 2>&1; then
        echo "network ready after ${SECONDS}s"
        break
    fi
    sleep 1
done
```

接続が早いときはすぐ次へ進みます。60秒たっても接続できないときは、そのままVLCを起動します。

## 適用手順

編集する前に、バックアップを取ります。

```
sudo cp /usr/bin/vlcd /usr/bin/vlcd.bak
sudo cp /etc/init.d/vlcd /etc/init.d/vlcd.bak
sudo cp /etc/init.d/phatbeatd /etc/init.d/phatbeatd.bak
```

上の修正を手で入れるか、このリポジトリのファイルをコピーします。**再生リストや音量の設定を自分で変えている場合は、全文をコピーせず、修正部分だけを入れてください。**

```
sudo cp usr/bin/vlcd /usr/bin/vlcd
sudo cp etc/init.d/vlcd /etc/init.d/vlcd
sudo cp etc/init.d/phatbeatd /etc/init.d/phatbeatd
sudo chmod +x /usr/bin/vlcd /etc/init.d/vlcd /etc/init.d/phatbeatd
```

構文を確認して、再起動します。

```
bash -n /usr/bin/vlcd && echo OK
sudo systemctl daemon-reload
sudo reboot
```

## 動作確認

```
journalctl -b | grep -i "network ready"
systemctl status vlcd --no-pager
```

- `network ready after 〇s` が出ていれば、待ちの処理が動いています。
- `vlcd` が `active (running)` で、音が鳴り、ボタンが効けば完了です。

確認できたこと: ネットワークがすぐ使える起動、接続まで待ちが発生した起動、どちらでも音が鳴りました。

## 追加修正
### 3. 起動直後のVLC突然終了対策（試した変更と現状）

Wi-Fi接続直後の不安定なストリーム（16000Hz・モノラルの低レートAAC受信時）において、VLCが起動後数秒で強制終了するケースがありました。

当初の切り分けとして、 `/usr/bin/vlcd` に対して以下の2点の修正を行いました。

- ネットワーク接続確認（`network ready`）の直後に `sleep 3`（3秒の安定待機）を追加
- `--audio-filter compressor,volnorm` から `volnorm` を削除し、`--audio-filter compressor` に変更

※その後もまれに再発することが確認されており、根本原因の特定には至っていません。プレイリスト（`~/.config/vlc/playlist.m3u`）の1番目の局を標準的なMP3ストリームに変更するか、プロセス終了時に `vlcd` を自動再起動する監視設定を入れるのが実用的な回避策になりそうです。

#### 既存ファイルにコマンドで修正だけを適用する場合
プレイリストや音量設定などを個別にカスタマイズしており、ファイルを丸ごと上書きしたくない場合は、以下のコマンドで該当箇所だけを安全に書き換えられます。

```bash
sudo cp /usr/bin/vlcd /usr/bin/vlcd.bak
sudo sed -i 's/compressor,volnorm/compressor/' /usr/bin/vlcd
sudo sed -i '/network ready:/a \        sleep 3' /usr/bin/vlcd

```
### 4. OFFボタンで、シャットダウン中に音が止まらない問題の修正

**症状**: OFFボタンを1回押すと、音とVUメーターのLEDが、約3秒続いて断続することがありました。もう1回押すと止まりました。

**ログで確認したこと**: 症状が出た回に、`pause` コマンドがVLCへ約0.4秒間隔で2回送られていました。

**コードの見立て**: `/usr/bin/phatbeatd` のOFFボタン(`BTN_ONOFF`)の処理は、`pause` を送ってから `sudo shutdown -h now` を実行します。`pause` は押すたびに「一時停止」と「再生」が入れ替わる命令です(再生・一時停止ボタンも同じ命令です)。OFFのイベントが2回処理されると、止めた音が再生に戻ります。

**イベントが2回起きた理由**: 確認できていません。私のOFFボタンは、基板の外に配線した外付けスイッチなので、接点のバタつきなどの可能性がありますが、未確認です。

**修正**: `stop` に変更し、最初のイベント以降を無視します。

```diff
-        @phatbeat.on(phatbeat.BTN_ONOFF)
-        def perform_shutdown(pin):
-            log(vlc.communicate("pause"))
-            os.system("sudo shutdown -h now")
+        shutdown_started = [False]
+
+        @phatbeat.on(phatbeat.BTN_ONOFF)
+        def perform_shutdown(pin):
+            if shutdown_started[0]:
+                log("OFF button: duplicate event ignored")
+                return
+            shutdown_started[0] = True
+            log("OFF button: shutdown requested")
+            vlc.send("stop")
+            log("OFF button: calling shutdown")
+            os.system("sudo shutdown -h now")
```

**確認結果**: ON/OFFを約30回繰り返して、OFFは毎回確実に停止しました。修正前は、約2回に1回の頻度で症状が出ていました。1台での確認です。

**適用の注意**: `usr/bin/phatbeatd` を、そのままコピーすると、自分で変更した部分が消えます。変更している場合は、上の差分の部分だけを、手で入れてください。

## 【任意】VLCが消えたら自動で起動し直す(見張り役)

**背景**: 私の環境では、起動の約8秒後にVLCが消えて、音が出ないまま止まることが、時々あります(再起動すると直ります)。**原因は、まだ分かっていません。**`volnorm` を外したあとも、発生しています。そこで、VLCが消えたら、自動で起動し直す、小さなサービスを作りました。**症状を自動で回復するもので、原因を直すものではありません。**

**仕組み**

- 3秒おきにVLCの有無を調べ、いなければ、念のため、もう一度確認します。
- それでもいなければ、消える直前のVLCのログを、ジャーナルに残してから、`vlcd` と `phatbeatd` を起動し直します。`phatbeatd`(ボタンを読むプログラム)は、新しいVLCに、つなぎ直す必要があるためです。
- 10分間に5回起動し直しても直らなければ、無限に繰り返さず、しばらく待ちます。
- 時間の計算には、起動からの経過時間(`/proc/uptime`)を使います。時計が飛んでも、影響を受けません。
- シャットダウンのときは、見張り役が、VLCより先に止まる順序にしてあります。

**インストール**(クローンしたフォルダの中で)

```
sudo install -m 755 usr/local/bin/vlcwatchdog.sh /usr/local/bin/vlcwatchdog.sh
sudo install -m 644 etc/systemd/system/vlcwatchdog.service /etc/systemd/system/vlcwatchdog.service
sudo systemctl daemon-reload
sudo systemctl enable --now vlcwatchdog.service
systemctl status vlcwatchdog --no-pager
```

`active (running)` と出れば、動き始めています。

**テスト**

```
sudo pkill -x vlc
```

数十秒で、VLCが起動し直されて、音が鳴り始めます。そのあと、記録を確認します。

```
journalctl -u vlcwatchdog -b --no-pager
```

`vlc is gone` の行と、消える直前のログ(`last vlc log:`)が出ていれば、成功です。

**ログの読み方(目安)**: ログの最後が `lua error: ... Interrupted.` と `-- logger module stopped --` なら、VLCが順序立てて終了した形です(`pkill` や、シャットダウンで、こうなります)。この2行がなく、途中で切れている場合は、VLCが急に死んだ可能性があります。

**確認の状況**

- `sudo pkill -x vlc` で、VLCが起動し直されることは、確認済みです(1台)。
- シャットダウンのときに、誤って起動し直さないことは、(確認後に書きます)。

**注意**

- 自分でVLCを止めたいとき(保守など)は、先に、見張り役を止めてください。止めないと、すぐ起動し直されます。`sudo systemctl stop vlcwatchdog`(終わったら `start` で戻します)。
- VLCが固まって、プロセスは残っているだけの状態は、検知できません。

**削除**

```
sudo systemctl disable --now vlcwatchdog.service
sudo rm /etc/systemd/system/vlcwatchdog.service /usr/local/bin/vlcwatchdog.sh
sudo systemctl daemon-reload
```

## 注意

- VLCのリモート操作(ポート9294はパスワードなし、ポート8080はパスワード `raspberry`)が、すべてのネットワークに向けて開いています。家庭内LANでの利用を前提としてください。
- これらのスクリプトは、Pimoroni の Pirate Radio / phat-beat のものを改変したものです。出典は https://github.com/pimoroni/phat-beat です。元のライセンスに従ってください。
- 自己責任でお使いください。

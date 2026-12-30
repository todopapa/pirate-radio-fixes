# Pirate Radio 起動スクリプトの修正 (Pimoroni pHAT BEAT)

Raspberry Pi Zero WH と pHAT BEAT で作る Pimoroni の「Pirate Radio」(インターネットラジオ)が、突然鳴らなくなった問題の復旧と、その後に行った起動スクリプトの修正を記録したものです。

This repository documents the troubleshooting and bug fixes for Pimoroni's Pirate Radio (Raspberry Pi Zero WH + pHAT BEAT) on Debian 11 (Bullseye). It resolves startup failures and VLC crashes (`Segmentation fault`) by replacing `su -c` with `runuser` in init scripts, adding Wi-Fi/DNS connection wait logic, and removing the unstable `volnorm` audio filter.

- 復旧編(原因の解析と手順): https://note.com/todopapa/n/n896d5e9e6ac6
- OLED増設編: https://note.com/todopapa/n/nda2a3ca7b67c

## 確認した環境

- Raspberry Pi Zero WH + pHAT BEAT
- Raspbian GNU/Linux 11 (bullseye)

他の環境での動作は確認していません。

## このリポジトリの内容

ラズパイ上の配置と同じ構成で、修正後のファイルを入れています。

```
usr/bin/vlcd              VLC本体の起動スクリプト(ネットワーク待ちを追加)
etc/init.d/vlcd           VLCの起動ラッパ(runuser を使用)
etc/init.d/phatbeatd      ボタン制御デーモンの起動ラッパ(runuser を使用)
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
### 3. 起動直後のVLCクラッシュ対策（volnormの除外と安定待機）

Wi-Fi接続直後の不安定なストリーム（16000Hz・モノラルの低レートAACや空サンプル受信時）において、音声フィルター `volnorm` が処理エラー（Segmentation fault）を起こし、VLCが起動後数秒で強制終了するケースがありました。

`/usr/bin/vlcd` に対して以下の2点の修正を行っています。

- ネットワーク接続確認（`network ready`）の直後に `sleep 3`（3秒の安定待機）を追加
- `--audio-filter compressor,volnorm` から `volnorm` を削除し、`--audio-filter compressor` に変更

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


## 注意

- VLCのリモート操作(ポート9294はパスワードなし、ポート8080はパスワード `raspberry`)が、すべてのネットワークに向けて開いています。家庭内LANでの利用を前提としてください。
- これらのスクリプトは、Pimoroni の Pirate Radio / phat-beat のものを改変したものです。出典は https://github.com/pimoroni/phat-beat です。元のライセンスに従ってください。
- 自己責任でお使いください。

#!/bin/bash
# Restart vlcd/phatbeatd if VLC disappears
now() { awk '{print int($1)}' /proc/uptime; }
restarts=()
while true; do
    sleep 3
    pgrep -x vlc >/dev/null && continue
    sleep 3
    pgrep -x vlc >/dev/null && continue
    t=$(now)
    new=()
    for r in "${restarts[@]}"; do
        if [ $((t - r)) -lt 600 ]; then new+=("$r"); fi
    done
    restarts=("${new[@]}")
    if [ "${#restarts[@]}" -ge 5 ]; then
        echo "vlcwatchdog: 5 restarts in 10 min, waiting"
        sleep 60
        continue
    fi
    echo "vlcwatchdog: vlc is gone (uptime ${t}s), restarting vlcd"
    tail -10 /var/run/vlcd/vlcd.log 2>/dev/null | sed 's/^/vlcwatchdog: last vlc log: /'
    systemctl restart vlcd
    restarts+=("$t")
    for i in $(seq 1 30); do
        ss -ltn | grep -q ':9294 ' && break
        sleep 1
    done
    systemctl restart phatbeatd
    sleep 20
done

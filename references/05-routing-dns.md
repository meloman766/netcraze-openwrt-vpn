# 5. RU-vs-world split routing and DNS

## Routing rules

```json
"routing": {
  "domainStrategy": "IPIfNonMatch",
  "rules": [
    { "type": "field", "ip": ["geoip:private"], "outboundTag": "direct" },
    { "type": "field", "domain": ["geosite:private", "geosite:category-ru",
                                  "domain:ru", "domain:su", "domain:xn--p1ai"], "outboundTag": "direct" },
    { "type": "field", "ip": ["geoip:ru"], "outboundTag": "direct" },
    { "type": "field", "network": "tcp,udp", "outboundTag": "proxy" }
  ]
}
```

Order matters: private networks and Russia are handled before the catch-all.

## Geodata: the shipped files are often broken

Symptoms:

- `xray run -test` fails with `illegal domain rule: geosite:ru ... EOF` — truncated file;
- the config validates, but **all** traffic goes to `proxy`, Russian included — `geoip.dat`
  yields no matches and `geoip:ru` silently never applies.

Config validation (`Configuration OK`) does not catch this: it checks syntax, not data.

### Replacing the files

1. Download current `geoip.dat` + `geosite.dat` (Loyalsoldier/v2ray-rules-dat). GitHub is
   often unreachable from a Russian ISP, so fetch them from the PC **through the tunnel**:

   ```powershell
   curl.exe -sL --socks5 192.168.1.1:1080 -o geoip.dat `
     "https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geoip.dat"
   ```

2. Copy to the router (Windows `scp` picks the password up from `SSH_ASKPASS`):

   ```powershell
   $env:SSH_ASKPASS='askpass.cmd'; $env:SSH_ASKPASS_REQUIRE='force'
   scp -O geoip.dat geosite.dat root@192.168.1.1:/tmp/
   ```

3. Swap and restart:

   ```sh
   cp /usr/share/v2ray/geoip.dat /usr/share/v2ray/geoip.dat.old
   mv /tmp/geoip.dat /usr/share/v2ray/geoip.dat
   mv /tmp/geosite.dat /usr/share/v2ray/geosite.dat
   chmod 644 /usr/share/v2ray/*.dat
   /etc/init.d/xray-custom restart
   ```

The dat files are wired in through symlinks `/usr/share/xray/*.dat -> ../v2ray/*.dat`, so
replace the targets.

### About the `ru` code

The Loyalsoldier dataset has **no `ru` code**, only `category-ru`. A `geosite:ru` rule
aborts startup. Use `geosite:category-ru`; to check a code exists, validate a throwaway
config:

```sh
printf '{"inbounds":[{"port":1099,"protocol":"socks"}],"outbounds":[{"protocol":"freedom"}],
"routing":{"rules":[{"type":"field","domain":["geosite:category-ru"],"outboundTag":"direct"}]}}' > /tmp/t.json
xray run -test -c /tmp/t.json
```

## DNS — the most painful part

**Never route client DNS through the tunnel over UDP.** XUDP over XHTTP performs badly:
each new name costs one to three one-second retries, 4–12 seconds in total. The dnsmasq
cache hides it, and the bug surfaces after a reboot when the cache is empty:
"everything opens instantly by IP and hangs by name".

One-command diagnostic — compare access by IP and by name:

```powershell
curl.exe -s -o NUL -w "%{http_code} %{time_total}`n" --max-time 12 http://213.180.193.9/
curl.exe -s -o NUL -w "%{http_code} %{time_total}`n" --max-time 25 https://www.google.com/
```

The working arrangement:

- dnsmasq hands LAN clients the **ISP resolvers** (remove `noresolv` and any custom
  `server` entries; upstreams come from `/tmp/resolv.conf.d/resolv.conf.auto`);
- **reject QUIC (UDP/443)** on the proxied interface so browsers fall back to TCP, where
  the tunnel behaves:

  ```sh
  nft add rule inet xray_tproxy prerouting iifname @wlan udp dport 443 \
    reject with icmpx type port-unreachable
  ```

  `reject`, not `drop`: an ICMP port-unreachable makes the client switch to TCP
  immediately instead of waiting for a timeout.

Trade-off: sites blocked via DNS poisoning may still fail to resolve. Check real examples;
add domains to `direct`/`proxy` explicitly when needed.

## Proving the split works

Log level `warning` (anything higher floods RAM). Decisions are visible by outbound tag:

```sh
logread | grep xray | grep -E 'tproxy-in|socks' | tail -n 10
```

Expected:

```
tcp:87.240.137.164:443  [tproxy-in -> direct]    # vk.com
tcp:140.82.121.3:443    [tproxy-in -> proxy]     # github
tcp:213.180.193.9:80    [tproxy-in -> direct]    # yandex by IP
```

Client-side: `ifconfig.me` shows the server IP; `internetometer.yandex.ru` shows the home
IP (a `.ru` domain routed direct — correct).

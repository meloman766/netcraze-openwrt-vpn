# 4. xray + transparent proxy (tproxy)

## Config

Working example: `assets/xray-config.json`. Key parts:

```json
"inbounds": [
  { "tag": "tproxy-in", "port": 12345, "protocol": "dokodemo-door",
    "settings": { "network": "tcp,udp", "followRedirect": true },
    "streamSettings": { "sockopt": { "tproxy": "tproxy", "mark": 255 } },
    "sniffing": { "enabled": true, "destOverride": ["http","tls","quic"], "routeOnly": true } }
],
"outbounds": [
  { "tag": "proxy", "protocol": "vless",
    "settings": { "vnext": [ { "address": "<host>", "port": 8443,
      "users": [ { "id": "<uuid>", "encryption": "none", "flow": "" } ] } ] },
    "streamSettings": {
      "network": "xhttp",
      "xhttpSettings": { "host": "<host>", "path": "/assets/app", "mode": "auto" },
      "security": "reality",
      "realitySettings": { "serverName": "<host>", "fingerprint": "firefox",
        "publicKey": "<pbk>", "shortId": "<sid>", "spiderX": "/" } } }
]
```

Mapping from a `vless://` link: `pbk` → `publicKey`, `sid` → `shortId`, `spx`
(URL-encoded) → `spiderX`, `fp` → `fingerprint`, `path`/`host`/`mode` → `xhttpSettings`.

`"routeOnly": true` makes sniffing affect rule matching only, not the destination.

Validate before starting:

```sh
xray run -test -c /etc/xray/config.json
```

## nftables

On these builds `nft -f file` with a `table inet ... { }` declaration fails
(`No such file or directory; did you mean table 'fw4'`). Only step-by-step creation works:

```sh
nft add table inet xray_tproxy
nft add set inet xray_tproxy wlan '{ type ifname; }'
nft add chain inet xray_tproxy prerouting '{ type filter hook prerouting priority mangle; policy accept; }'
nft add rule inet xray_tproxy prerouting iifname @wlan ip daddr \
  '{ 0.0.0.0/8, 10.0.0.0/8, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.168.0.0/16, 224.0.0.0/4, 240.0.0.0/4 }' return
nft add rule inet xray_tproxy prerouting iifname @wlan udp dport 443 reject with icmpx type port-unreachable
nft add rule inet xray_tproxy prerouting iifname @wlan meta l4proto tcp tproxy ip to :12345 meta mark set 0x1 accept
nft add rule inet xray_tproxy prerouting iifname @wlan meta l4proto udp tproxy ip to :12345 meta mark set 0x1 accept
nft add element inet xray_tproxy wlan '{ br-wifi }'
```

Policy routing:

```sh
ip rule add fwmark 0x1 lookup 100
ip route add local 0.0.0.0/0 dev lo table 100
```

## How to choose what gets proxied

**The main trap.** Clients send packets to the router's MAC, so in `inet prerouting` a
wired client appears as `iifname br-lan`, not `lan1`. You cannot separate "wired vs
Wi-Fi" by physical port: this build has no `br_netfilter`, and
`bridge-nf-call-iptables` cannot be enabled.

The working answer is **a dedicated bridge and subnet for Wi-Fi**:

```sh
uci set network.br_wifi=device
uci set network.br_wifi.type='bridge'
uci set network.br_wifi.name='br-wifi'
uci set network.br_wifi.ports='phy0-ap0 phy1-ap0'
uci set network.wifi=interface
uci set network.wifi.device='br-wifi'
uci set network.wifi.proto='static'
uci set network.wifi.ipaddr='192.168.10.1'
uci set network.wifi.netmask='255.255.255.0'
uci set wireless.default_radio0.network='wifi'
uci set wireless.default_radio1.network='wifi'
uci add_list firewall.@zone[0].network='wifi'
```

Now `iifname @wlan` with the single element `br-wifi` is unambiguous. Cost: Wi-Fi
devices move to another subnet (DHCP handles it).

## Autostart

`assets/init.d-tproxy` creates the table, the policy route and adds `br-wifi` with a
retry loop (the interface appears late). Enable it after networking:

```sh
chmod +x /etc/init.d/tproxy
/etc/init.d/tproxy enable
```

`assets/hotplug-99-tproxy-wifi` re-adds `br-wifi` when the interface is recreated
(`wifi reload` and friends).

xray: `assets/init.d-xray-custom` is a procd wrapper around `/etc/xray/config.json` with
`START=90` (tproxy starts at 95, strictly after).

## Testing without a client

Add a temporary SOCKS inbound on `127.0.0.1:1080` and drive curl through it — that
exercises the tunnel and exposes routing decisions in the log. Bind it to localhost after
debugging: an open SOCKS port on the LAN is an unauthenticated proxy for the whole flat.

To validate tproxy itself before any Wi-Fi client is attached, temporarily add the wired
bridge to the set (`nft add element ... { "br-lan" }`), confirm from the PC that the
external IP becomes the server's, then remove it immediately.

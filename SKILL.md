---
name: netcraze-openwrt-vpn
description: Flash a Netcraze NC-1012 (Keenetic KN-1012) router to OpenWrt over TFTP recovery and run xray-core with VLESS+Reality+XHTTP, proxying only the Wi-Fi clients while wired LAN goes direct and Russian traffic bypasses the tunnel. Use for home-router VPN setup, Wi-Fi-only transparent proxying, xray on OpenWrt, geo-based split routing, or flashing NC-1012/KN-1012.
whenToUse: The user wants to replace stock firmware on a Netcraze Giga NC-1012 or Keenetic Giga KN-1012 with OpenWrt, run VLESS/Reality/XHTTP on a router, proxy only selected devices, split traffic by country, or fix a home network where a VPN router setup broke connectivity.
---

# Netcraze NC-1012 → OpenWrt + xray (RU-direct split, Wi-Fi-only proxy)

Full path: stock firmware → OpenWrt → transparent proxy for Wi-Fi only, Russian traffic
direct, everything else through VLESS+Reality+XHTTP.

Verified on Netcraze Giga NC-1012, OpenWrt SNAPSHOT r38668 (mediatek/filogic),
xray-core 26.11.9, 3x-ui server.

## Hard rules (violating these takes someone's network down)

1. **Never change the host's network adapters on a live link.** Any static-IP change
   drops the user's internet. Only do it when the cable already leads to a dead device,
   and restore DHCP immediately after.
2. **Never reboot the router without permission.** "Let's verify a reboot survives" is
   not a reason. Ask.
3. **Announce every disruptive step** before taking it: what breaks, for how long.
4. **Snapshot before changing.** Capture the old router's config before it is unplugged.
5. **Keep a rollback path** — the stock recovery image — for the whole session.

## Hardware

| | |
|---|---|
| NC-1012 = Keenetic KN-1012 (Giga VI) | MT7981B, 512 MiB RAM, 256 MiB SPI-NAND |
| Ports | blue = WAN (1G), three grey = lan1–lan3, orange = 2.5G combo (lan4), SFP cage |
| Firmware | Netcraze and Keenetic images are mutually incompatible (signed per brand) |
| OpenWrt | snapshot only, no stable release for this device |

The **orange combo port does not work with copper on snapshot** (EN8811H firmware loads
after the switch attaches the PHY). Never put the uplink or a PC there.

## Stages

1. **Snapshot the old router** — `references/01-snapshot.md`
2. **Flash via TFTP recovery** — `references/02-flashing.md`
   Main trap: `192.168.1.2` on the PC stays `Tentative` while the link is down, so the
   socket cannot bind to it. Listen on `0.0.0.0`; replies still come from `.2`.
3. **OpenWrt base** (apk, LuCI, network, DHCP, Wi-Fi, port forwards) — `references/03-openwrt-base.md`
4. **xray + tproxy** — `references/04-xray-tproxy.md`
5. **RU/world split and DNS** — `references/05-routing-dns.md`
6. **Troubleshooting** — `references/06-troubleshooting.md`

## Top pitfalls (all hit in practice)

| Symptom | Cause | Fix |
|---|---|---|
| `illegal domain rule: geosite:ru ... EOF` | shipped `geosite.dat` is truncated, no RU code | do not use `geosite:ru`; use `geosite:category-ru` |
| Everything goes through the tunnel, RU included | shipped `geoip.dat` is broken | replace `geoip.dat` from Loyalsoldier/v2fly |
| Sites open instantly by IP, hang for seconds by name | DNS over UDP inside the tunnel (XUDP) | keep LAN DNS on ISP resolvers, reject QUIC |
| tproxy rules never match `iifname lan1` | clients send to the router MAC, so the kernel sees `br-lan` | give Wi-Fi its own bridge and subnet |
| `no address range available for DHCP request via br-wifi` | section lacks `option dhcpv4 'server'` | add it |
| `nft ... tproxy` rejected | kernel module missing | `apk add kmod-nft-tproxy` |
| tproxy configured but traffic bypasses it | flow offloading enabled | disable both software and hardware offload |

## Error messages

Exact log strings, their cause and the fix — `ERRORS.md`. Search it by the error text:
`geosite:ru ... EOF`, `no address range available for DHCP request`, `WinError 10049`,
`Could not process rule ... tproxy`.

## Verifying the result

```sh
# routing decisions are visible in the xray log by outbound tag
logread | grep xray | grep -E 'tproxy-in|socks' | tail
# expect: Russian IPs -> direct, foreign IPs -> proxy
```

Client-side: `ifconfig.me` shows the server IP; `internetometer.yandex.ru` shows the home
IP (it is a `.ru` domain routed direct — correct behaviour, not a bug).

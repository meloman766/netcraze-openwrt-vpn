# netcraze-openwrt-vpn

**🇬🇧 English** · 🇷🇺 [Русская версия](README.ru.md)

An agent skill (Claude Code / DeepSeek Harness / any Agent-Skills-compatible host) for
**flashing a Netcraze NC-1012 (Keenetic KN-1012) to OpenWrt and running
VLESS+Reality+XHTTP so that only Wi-Fi clients are proxied, wired LAN stays direct, and
Russian traffic bypasses the tunnel.**

Written from a real deployment, including the mistakes: a production network was taken
down twice while learning some of these lessons. Everything here was verified on hardware.

## Contents

```
SKILL.md                      entry point: hard rules, top pitfalls, stage map
references/01-snapshot.md     capture the old router's config without breaking anything
references/02-flashing.md     TFTP recovery + the Windows traps
references/03-openwrt-base.md apk, LuCI, network, DHCP, Wi-Fi, port forwards
references/04-xray-tproxy.md  xray config, nftables, policy routing, autostart
references/05-routing-dns.md  RU/world split, geodata, why DNS must not go through the tunnel
references/06-troubleshooting.md  symptom → cause → action
ERRORS.md                     exact error strings → cause → fix (search by the message)
assets/                       working configs and scripts
```

## The findings worth reading

1. **Windows cannot have DHCP plus a second IP.** Adding an address "next to it, nothing
   breaks" flips the interface to static and drops the gateway — the owner's network dies.
2. **While the link is down, the address stays `Tentative`** and a socket cannot bind to
   it. The TFTP server must listen on `0.0.0.0`.
3. **The `geoip.dat` / `geosite.dat` shipped in OpenWrt packages are often truncated.**
   Result: either everything silently goes through the tunnel, or xray refuses to start on
   `geosite:ru`.
4. **Never route client DNS through the tunnel over UDP.** XUDP over XHTTP costs 4–12
   seconds per new name: "fast by IP, hanging by name", and it appears right after a
   reboot when the DNS cache is empty.
5. **`iifname` on a bridge is `br-lan`, not `lan1`.** Separating wired from Wi-Fi requires
   a dedicated bridge and subnet — these builds have no `br_netfilter`.
6. **Do not touch the customer's network adapters or reboot their router without explicit
   permission.** The most expensive lesson of the session.

## Install

```sh
git clone https://github.com/meloman766/netcraze-openwrt-vpn ~/.dsh/skills/netcraze-openwrt-vpn
```

Or copy the directory into `~/.dsh/skills/` (Claude Code: `~/.claude/skills/`). The host
picks the skill up from `name` and `description` in the `SKILL.md` front matter.

## Requirements

- Netcraze NC-1012 / Keenetic KN-1012, OpenWrt snapshot (mediatek/filogic)
- xray-core 26.x, a 3x-ui server with a VLESS+Reality inbound (XHTTP optional)
- A Windows PC for the TFTP flashing step

## Tested on

| | |
|---|---|
| Router | Netcraze Giga NC-1012 (MT7981B, 512 MiB) |
| OpenWrt | SNAPSHOT r38668-83fbea0d3a, target mediatek/filogic |
| xray-core | 26.11.9 (apk package) |
| Server | 3x-ui, VLESS + Reality + XHTTP, `mode: auto` |

## Limitations

- Snapshot firmware: no stable release exists for this board; a careless `sysupgrade` can
  break the install. The vendor bootloader stays intact and TFTP recovery remains the way
  back.
- No ready-made PPPoE/VLAN/IPTV recipes — only the principles for migrating them.

## License

MIT

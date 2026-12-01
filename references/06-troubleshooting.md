# 6. Troubleshooting: symptom → cause → action

## Network and flashing

| Symptom | Cause | Action |
|---|---|---|
| Bootloader ignores the image, stock firmware loads | no TFTP at `192.168.1.2`, wrong brand, firewall | check UDP/69 rule, file name `NC-1012_recovery.bin`, brand |
| TFTP "runs" but bind fails `WinError 10049` | address is `Tentative` while the link is down | listen on `0.0.0.0:69`, not a specific IP |
| Transfer happens, device does not boot | corrupt or foreign image | verify SHA256, use the `netcraze_*` file |
| No web UI after flashing | LuCI is not in the snapshot | `apk add luci`, enable `uhttpd` |
| SSH rejects the key | this dropbear build refuses key auth | use a password; for automation set `SSH_ASKPASS_REQUIRE=force` |

## OpenWrt

| Symptom | Cause | Action |
|---|---|---|
| `opkg: not found` | snapshot moved to apk | `apk update`, `apk add ...` |
| `no address range available for DHCP request via br-wifi` | section lacks `option dhcpv4 'server'` | add it |
| Port forward does nothing | `redirect` has no `dest` | `uci set firewall.@redirect[N].dest='lan'` |
| Wi-Fi not broadcasting | radios/AP disabled in uci | `disabled='0'`, `wifi reload` |

## xray

| Symptom | Cause | Action |
|---|---|---|
| `illegal domain rule: geosite:ru ... EOF` | broken/incomplete `geosite.dat`, no RU code | use `geosite:category-ru` |
| Config validates but everything uses proxy | `geoip.dat` yields no matches | replace the file, verify via logs |
| Fast by IP, hangs by name | DNS over UDP inside the tunnel | ISP DNS for LAN, reject QUIC |
| `nft ... tproxy` rejected | kernel module missing | `apk add kmod-nft-tproxy` |
| Rules exist, traffic bypasses them | flow offloading enabled | disable both offload kinds |
| `iifname lan1` never matches | traffic appears as `br-lan` | separate bridge/subnet for Wi-Fi |
| Worked, then stopped after a reboot | `br-wifi` missing from the set | hotplug script + retry in init |

## Useful commands

```sh
# what xray sees
logread | grep xray | tail -n 20

# service state
pgrep -f 'xray run' && echo xray ok
nft list table inet xray_tproxy
ip rule show | grep 100

# uplink and addresses
ubus call network.interface.wan status | grep -E '"up"|"address"'
ip addr show br-lan; ip addr show br-wifi

# Wi-Fi
ubus call network.wireless status | grep -E '"ssid"|"up"'

# leases
grep 192.168.10 /tmp/dhcp.leases

# config validation
xray run -test -c /etc/xray/config.json
```

## Post-reboot checklist

1. WAN received an address (`ubus call network.interface.wan status`)
2. xray process alive, no `Failed to start` in the log
3. `nft list set inet xray_tproxy wlan` contains `br-wifi`
4. Both SSIDs up, clients hold leases
5. From Wi-Fi: `ifconfig.me` shows the server IP; from wire: the home IP

## Conduct rules during the work

- Do not change the owner's PC network settings on a live link.
- Do not reboot the router without consent.
- Announce what will break before any disruptive step.
- Always keep the stock recovery image and a `sysupgrade -b` backup at hand.

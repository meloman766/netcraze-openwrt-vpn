# 1. Snapshot the old router (before it gets unplugged)

While the old router is still online, capture everything that will have to be
reproduced. Otherwise, after the swap you discover the WAN was PPPoE, five ports were
forwarded to `.229`, and the Wi-Fi had a different name — and nobody remembers the details.

## What to record

| Item | Why |
|---|---|
| WAN type (DHCP / PPPoE / static) and credentials | without it the WAN will not come up |
| **WAN MAC** | clone it on the new router if the ISP binds by MAC |
| Public IP vs WAN IP | equal → no CGNAT, port forwards work |
| LAN subnet, DHCP pool, static leases | avoids re-IP-ing every device |
| Wi-Fi SSID, passphrase, country, channels | devices reconnect on their own |
| Port forwards (proto/ext/int) | otherwise servers and torrents die |
| VLAN/IPTV, SIP, STB port | has to be rebuilt manually on OpenWrt |
| IPv6, UPnP, DMZ, NTP, TZ, remote access | small things noticed last |

## If the web UI is a custom one (example: SNR-CPE / Wive-NG)

Auth forms are usually plain: `POST /goform/auth` with `username`/`password`, then a
session cookie. The menu is a tree, and the full config lives in NVRAM:

```powershell
$s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest "http://192.168.1.1/goform/auth" -Method Post `
  -Body @{username='admin';password='***';'submit-url'='/'} -UseBasicParsing -WebSession $s

# every config variable on one page
(Invoke-WebRequest "http://192.168.1.1/js/nvram.js" -UseBasicParsing -WebSession $s).Content

# and a full settings dump in a single file
Invoke-WebRequest "http://192.168.1.1/goform/getDeviceConfig" -OutFile cfg.bin `
  -UseBasicParsing -WebSession $s
```

Such a dump is usually plain `key=value` text, easy to grep:
`grep -iE 'forward|route|vlan|ssid|dhcp' cfg.txt`.

## CGNAT check (always)

Compare the router's WAN IP with the external IP seen from the PC:

```powershell
(Invoke-RestMethod https://api.ipify.org?format=json).ip
```

Equal → port forwards will work after the swap. Different → the user sits behind the
ISP's NAT, forwards are pointless; warn before starting the work.

## WAN MAC clone

Cheap insurance. On OpenWrt:

```sh
uci set network.wan.macaddr='AA:BB:CC:DD:EE:FF'
uci commit network && /etc/init.d/network reload
```

If the ISP does not bind by MAC, the lease arrives anyway — then leave the hardware MAC
alone, because a foreign cloned MAC sometimes confuses the provider's DHCP.

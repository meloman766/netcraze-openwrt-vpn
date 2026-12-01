# Errors you will actually see

Exact strings from real logs, the cause behind each, and the fix. Search this file by the
error text — that is how it is meant to be found.

## Flashing (TFTP recovery)

### `OSError: [WinError 10049] The requested address is not valid in its context`

Binding the TFTP socket to `192.168.1.2` fails. Cause: while the Ethernet link is down the
address stays in `Tentative` state, so no socket can bind to it, and disabling DAD does not
help.

Fix: listen on `0.0.0.0:69`. Once the router powers on and the link comes up, the address
becomes `Preferred` and the server answers as `192.168.1.2` anyway.

Check: `Get-NetIPAddress -InterfaceAlias Ethernet | Select IPAddress, AddressState` —
`Tentative` means "link down, not usable yet".

### The bootloader ignores the image and the stock firmware loads

Cause: nothing is listening on `192.168.1.2:69`. The bootloader has no DHCP and no address
discovery; it hardcodes that address.

Check, in order:

1. TFTP process alive: `Get-NetUDPEndpoint -LocalPort 69`
2. Windows firewall allows UDP/69 for the Python binary
3. The file in the TFTP root is named exactly `NC-1012_recovery.bin`
4. The PC really has `192.168.1.2/24` with no gateway

### `Could not resolve host` / transfer aborted midway

Cause: the TFTP server replied from the wrong source address (for example `.229` instead of
`.2`). u-boot accepts packets only from the address it asked.

Fix: make `.2` the only address on that subnet during flashing, or bind the server to
`0.0.0.0` after removing every other IPv4 address from the adapter.

### `The stock recovery accepts only images signed for its own brand`

Keenetic and Netcraze images are not interchangeable. On an NC-1012 the file must be
`openwrt-mediatek-filogic-netcraze_nc-1012-squashfs-factory.bin`; the Keenetic one is
rejected without any useful message.

### No web interface after flashing (`ERR_CONNECTION_REFUSED` on port 80)

The snapshot image ships without LuCI. `ssh root@192.168.1.1` works, the browser does not.

Fix: `apk update && apk add luci && /etc/init.d/uhttpd enable && /etc/init.d/uhttpd start`

## OpenWrt base

### `opkg: not found`

Snapshots from 2025 use **apk**. Use `apk update`, `apk add <pkg>`, `apk search <name>`.

### `no address range available for DHCP request via br-wifi`

dnsmasq sees the interface but has no range for it: the DHCP section lacks an explicit
`server` role.

Fix:

```sh
uci set dhcp.wifi.dhcpv4='server'
uci set dhcp.wifi.dhcpv6='disabled'
uci set dhcp.wifi.ra='disabled'
uci commit dhcp && /etc/init.d/dnsmasq restart
grep dhcp-range /var/etc/dnsmasq.conf.*
```

### `[!] Section @redirect[0] (mc-server) does not specify a destination, assuming 'lan'`

A port forward without `dest`. It half-works and is fragile.

Fix: `uci set firewall.@redirect[N].dest='lan'`

### `udhcpc: no lease, failing`

Printed by the WAN client during a reload. Harmless if the interface gets an address a
moment later; a real problem only if it repeats forever (`ubus call network.interface.wan status`).

## SSH

### `Permission denied (publickey,password)` while a key is clearly authorized

The dropbear build in these images refuses key auth even with a correct
`/etc/dropbear/authorized_keys` (0600, root-owned). Both ed25519 and RSA fail; the server
even reports "Server accepts key" and then drops the session.

Fix: use a password for SSH, and for non-interactive automation on Windows feed it through
askpass:

```powershell
$env:SSH_ASKPASS='askpass.cmd'          # file containing: @echo <password>
$env:SSH_ASKPASS_REQUIRE='force'
ssh root@192.168.1.1 "uptime"
```

`scp` honours the same variables.

### `Exit before auth ... Error reading: Connection reset by peer`

Same root cause as above: the client aborts when the server refuses the key mid-handshake.

## xray

### `Failed to start: main: failed to load config files ... illegal domain rule: geosite:ru ... EOF`

The `geosite.dat` in the OpenWrt package is truncated and contains no `ru` code. Validation
of `geosite:cn` succeeds, which makes this look like a config bug — it is data.

Fix: use `geosite:category-ru` instead of `geosite:ru` (the Loyalsoldier dataset has no
`ru`), and replace the dat files with current ones — see
[references/05-routing-dns.md](references/05-routing-dns.md).

### `Configuration OK`, but every connection goes to `proxy`

`geoip.dat` is broken and `geoip:ru` never matches. Config validation only checks syntax,
not data. Confirm in the log: a Yandex or VK IP must show `-> direct`.

Fix: replace `geoip.dat` (`/usr/share/v2ray/geoip.dat`, reached through the
`/usr/share/xray/*.dat` symlinks) and restart the service.

### Sites open instantly by IP and hang for 4–12 seconds by name

Client DNS is being sent through the tunnel over UDP, and XUDP over XHTTP is unreliable:
each name triggers one to three one-second retries. Invisible while the dnsmasq cache is
warm, obvious right after a reboot.

Fix: keep LAN DNS on the ISP resolvers (remove `noresolv` and custom `server` entries) and
reject QUIC on the proxied interface — see
[references/05-routing-dns.md](references/05-routing-dns.md).

Diagnostic: compare `curl` by IP (fast) with `curl` by name (slow).

### `xray` starts, tproxy rules exist, but clients still go out directly

Flow offloading is enabled: packets bypass the netfilter hooks. Disable both kinds:

```sh
uci set firewall.@defaults[0].flow_offloading='0'
uci set firewall.@defaults[0].flow_offloading_hw='0'
uci commit firewall && /etc/init.d/firewall reload
```

Second candidate: the interface is missing from the nft set —
`nft list set inet xray_tproxy wlan` must contain `br-wifi`.

## nftables

### `Error: Could not process rule: No such file or directory` at `tproxy ip to :12345`

The kernel module is missing.

Fix: `apk add kmod-nft-tproxy` (pulls `kmod-nf-tproxy`), verify with
`lsmod | grep tproxy`.

### `Error: No such file or directory; did you mean table 'fw4' in family inet?`

`nft -f file` with a `table inet <name> { ... }` declaration does not work on these builds.
Create the table step by step with `nft add table/set/chain/rule` — the exact sequence is in
[references/04-xray-tproxy.md](references/04-xray-tproxy.md).

## Routing and expectations

### Everything is proxied even though the client is wired

Clients send frames to the router's MAC, so the kernel sees `iifname br-lan`, not `lan1`.
There is no `br_netfilter` in these images, so per-port matching is impossible. Give Wi-Fi
its own bridge and subnet and match on that interface.

### `ifconfig.me` shows the home IP on a phone connected to Wi-Fi

Check which site was tested. `internetometer.yandex.ru`, `2ip.ru` and other `.ru` domains
are routed `direct` on purpose. Use `ifconfig.me` or `ipinfo.io` to see the tunnel exit.

### After a reboot Wi-Fi clients silently lose the tunnel

`br-wifi` was recreated and is missing from the nft set. Install the hotplug script from
`assets/hotplug-99-tproxy-wifi`; the init script already retries for 40 seconds.

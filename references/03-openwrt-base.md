# 3. OpenWrt base after flashing

## Package manager

Snapshots from 2025 onward use **apk**; `opkg` no longer exists:

```sh
apk update
apk add luci                      # the image ships without a web UI
apk add xray-core v2ray-geoip v2ray-geosite kmod-nft-tproxy
```

`kmod-nft-tproxy` pulls `kmod-nf-tproxy`; without it `nft ... tproxy` fails with
`Could not process rule: No such file or directory`.

## Network

```sh
uci set network.lan.ipaddr='192.168.1.1'
uci set network.lan.netmask='255.255.255.0'
uci set network.wan.proto='dhcp'
uci set network.wan.macaddr='<old router WAN MAC>'   # only if the ISP binds by MAC
uci -q delete network.wan6                            # drop IPv6 unless needed
uci -q delete network.lan.ip6assign
uci commit network
```

Static leases, so forwards and devices keep their addresses:

```sh
uci add dhcp host
uci set dhcp.@host[-1].name='PC'
uci set dhcp.@host[-1].mac='AA:BB:CC:DD:EE:01'
uci set dhcp.@host[-1].ip='192.168.1.100'
uci set dhcp.@host[-1].leasetime='24h'
```

## DHCP: the mandatory bit

Recent builds require an explicit `dhcpv4='server'` in the section, otherwise dnsmasq
serves no range and the log repeats
`no address range available for DHCP request via ...`:

```sh
uci set dhcp.<iface>.start='2'
uci set dhcp.<iface>.limit='253'
uci set dhcp.<iface>.leasetime='24h'
uci set dhcp.<iface>.dhcpv4='server'
uci set dhcp.<iface>.dhcpv6='disabled'
uci set dhcp.<iface>.ra='disabled'
```

Confirm the range really reached the dnsmasq config:

```sh
grep dhcp-range /var/etc/dnsmasq.conf.*
```

## Wi-Fi

```sh
uci set wireless.radio0.country='RU'; uci set wireless.radio1.country='RU'
uci set wireless.default_radio0.ssid='HomeWiFi'
uci set wireless.default_radio0.encryption='psk2'
uci set wireless.default_radio0.key='<passphrase>'
uci set wireless.default_radio1.ssid='HomeWiFi-5G'
uci set wireless.default_radio1.encryption='psk2'
uci set wireless.default_radio1.key='<passphrase>'
uci commit wireless
wifi reload
```

Radios and AP interfaces are disabled by default (`disabled='1'`) — clear that.

## Port forwards

A `redirect` without `dest` logs a warning and produces a useless rule:

```sh
uci add firewall redirect
uci set firewall.@redirect[-1].target='DNAT'
uci set firewall.@redirect[-1].src='wan'
uci set firewall.@redirect[-1].dest='lan'        # mandatory
uci set firewall.@redirect[-1].src_dport='25565'
uci set firewall.@redirect[-1].dest_ip='192.168.1.100'
uci set firewall.@redirect[-1].dest_port='25565'
uci set firewall.@redirect[-1].proto='tcp udp'
```

Check: `uci show firewall | grep -E 'name|dest|proto'`.

## The rest

```sh
uci set system.@system[0].hostname='NC-1012'
uci set system.@system[0].timezone='MSK-3'
uci set system.@system[0].zonename='Europe/Moscow'
uci set firewall.@defaults[0].flow_offloading='0'
uci set firewall.@defaults[0].flow_offloading_hw='0'
```

Flow offloading **must** be disabled when tproxy is planned: with it, packets bypass the
rules and "the config looks right but nothing works".

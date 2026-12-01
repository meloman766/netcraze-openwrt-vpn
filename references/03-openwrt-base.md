# 3. База OpenWrt после прошивки

## Пакетный менеджер

Snapshot 2025+ живёт на **apk**, `opkg` отсутствует. Команды:

```sh
apk update
apk add luci                      # веб-интерфейса в образе нет
apk add xray-core v2ray-geoip v2ray-geosite kmod-nft-tproxy
```

`kmod-nft-tproxy` тянет `kmod-nf-tproxy`; без него `nft ... tproxy` падает с
`Could not process rule: No such file or directory`.

## Сеть

```sh
uci set network.lan.ipaddr='192.168.1.1'
uci set network.lan.netmask='255.255.255.0'
uci set network.wan.proto='dhcp'
uci set network.wan.macaddr='<MAC старого роутера>'   # при привязке по MAC
uci -q delete network.wan6                            # IPv6 выключить, если не нужен
uci -q delete network.lan.ip6assign
uci commit network
```

Резервация адресов (чтобы пробросы и клиенты не переезжали):

```sh
uci add dhcp host
uci set dhcp.@host[-1].name='PC'
uci set dhcp.@host[-1].mac='AA:BB:CC:DD:EE:01'
uci set dhcp.@host[-1].ip='192.168.1.100'
uci set dhcp.@host[-1].leasetime='24h'
```

## DHCP: обязательная мелочь

В свежих сборках в секцию DHCP нужно явно добавить `dhcpv4='server'`, иначе dnsmasq
не отдаёт диапазон и в логе висит `no address range available for DHCP request via ...`:

```sh
uci set dhcp.<iface>.start='2'
uci set dhcp.<iface>.limit='253'
uci set dhcp.<iface>.leasetime='24h'
uci set dhcp.<iface>.dhcpv4='server'
uci set dhcp.<iface>.dhcpv6='disabled'
uci set dhcp.<iface>.ra='disabled'
```

Проверка, что диапазон реально попал в конфиг dnsmasq:

```sh
grep dhcp-range /var/etc/dnsmasq.conf.*
```

## Wi-Fi

```sh
uci set wireless.radio0.country='RU'; uci set wireless.radio1.country='RU'
uci set wireless.default_radio0.ssid='HomeWiFi'
uci set wireless.default_radio0.encryption='psk2'
uci set wireless.default_radio0.key='<пароль>'
uci set wireless.default_radio1.ssid='HomeWiFi-5G'
uci set wireless.default_radio1.encryption='psk2'
uci set wireless.default_radio1.key='<пароль>'
uci commit wireless
wifi reload
```

По умолчанию радио и AP-интерфейсы выключены (`disabled='1'`) — снять.

## Пробросы портов

`redirect` без `dest` даёт предупреждение и правило-пустышку:

```sh
uci add firewall redirect
uci set firewall.@redirect[-1].target='DNAT'
uci set firewall.@redirect[-1].src='wan'
uci set firewall.@redirect[-1].dest='lan'        # обязательно
uci set firewall.@redirect[-1].src_dport='25565'
uci set firewall.@redirect[-1].dest_ip='192.168.1.100'
uci set firewall.@redirect[-1].dest_port='25565'
uci set firewall.@redirect[-1].proto='tcp udp'
```

Проверка: `uci show firewall | grep -E 'name|dest|proto'`.

## Прочее

```sh
uci set system.@system[0].hostname='NC-1012'
uci set system.@system[0].timezone='MSK-3'
uci set system.@system[0].zonename='Europe/Moscow'
uci set firewall.@defaults[0].flow_offloading='0'
uci set firewall.@defaults[0].flow_offloading_hw='0'
```

Flow offloading **обязательно** выключить, если планируется tproxy: с ним пакеты
идут мимо правил и «настройка верная, но не работает».

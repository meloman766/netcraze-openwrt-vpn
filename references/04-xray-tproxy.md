# 4. xray + прозрачный прокси (tproxy)

## Конфиг

Полный рабочий: `assets/xray-config.json`. Ключевые места:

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

Соответствие параметрам `vless://` ссылки: `pbk` → `publicKey`, `sid` → `shortId`,
`spx` (url-encoded) → `spiderX`, `fp` → `fingerprint`, `path`/`host`/`mode` → `xhttpSettings`.

`"routeOnly": true` в sniffing — чтобы домен использовался только для выбора правила,
но соединение шло на исходный IP.

Валидация перед запуском:

```sh
xray run -test -c /etc/xray/config.json
```

## nftables

В этой сборке `nft -f файл` с объявлением `table inet ... { }` падает
(`No such file or directory; did you mean table 'fw4'`). Работает только
пошаговое создание:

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

## Как выбрать, что проксировать

**Главная грабли.** Клиент шлёт пакеты на MAC роутера, поэтому в `inet prerouting`
для проводного клиента `iifname` = `br-lan`, а не `lan1`. Различить «вайфай vs провод»
по порту нельзя: `br_netfilter` в этой сборке нет, `bridge-nf-call-iptables` не включить.

Рабочее решение — **отдельный bridge и подсеть для Wi-Fi**:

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

После этого правило `iifname @wlan` с элементом `br-wifi` — однозначное.
Цена: Wi-Fi-устройства переезжают в другую подсеть (DHCP всё раздаст сам).

## Автозапуск

`assets/init.d-tproxy` — создаёт таблицу, правило policy routing и добавляет `br-wifi`
с ретраем (интерфейс появляется не сразу). Запускать после сети:

```sh
chmod +x /etc/init.d/tproxy
/etc/init.d/tproxy enable
```

`assets/hotplug-99-tproxy-wifi` — возвращает `br-wifi` в набор, если интерфейс
пересоздали (wifi reload и т.п.).

xray: `assets/init.d-xray-custom` — procd-обёртка над `/etc/xray/config.json`,
`START=90` (tproxy стартует на 95, строго после).

## Проверка без клиента

Добавить временный SOCKS-инбаунд на `127.0.0.1:1080` и гонять через него curl —
так видно и работу туннеля, и решения маршрутизации по логам. После отладки
закрыть на localhost (открытый SOCKS в LAN = прокси без пароля для всей квартиры).

Проверка самого tproxy до подключения клиентов: временно добавить в набор интерфейс
проводной подсети (`nft add element ... { "br-lan" }`), проверить с ПК, что внешний IP
сменился на серверный, и сразу убрать.

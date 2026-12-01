# 6. Диагностика: симптом → причина → что делать

## Сеть и прошивка

| Симптом | Причина | Действие |
|---|---|---|
| Загрузчик не забирает образ, грузится сток | нет TFTP на `192.168.1.2`, другой бренд образа, файрвол | проверить правило UDP/69, имя файла `NC-1012_recovery.bin`, бренд |
| TFTP «поднят», но bind падает `WinError 10049` | адрес `Tentative` при погашенном линке | слушать `0.0.0.0:69`, а не конкретный IP |
| Передача идёт, но устройство не грузится | образ битый/чужой | сверить SHA256, взять `netcraze_*` |
| После прошивки нет веб-интерфейса | LuCI не входит в snapshot | `apk add luci`, `uhttpd` в rc.d |
| SSH не пускает по ключу | dropbear этой сборки ключи не принимает | работать по паролю; для автоматизации — `SSH_ASKPASS_REQUIRE=force` |

## OpenWrt

| Симптом | Причина | Действие |
|---|---|---|
| `opkg: not found` | snapshot перешёл на apk | `apk update`, `apk add ...` |
| `no address range available for DHCP request via br-wifi` | нет `option dhcpv4 'server'` | добавить в секцию dhcp |
| Проброс не работает | у `redirect` нет `dest` | `uci set firewall.@redirect[N].dest='lan'` |
| Wi-Fi не вещает | радио/AP выключены в uci | `disabled='0'`, `wifi reload` |

## xray

| Симптом | Причина | Действие |
|---|---|---|
| `illegal domain rule: geosite:ru ... EOF` | битый/неполный `geosite.dat`, нет кода RU | использовать `geosite:category-ru` |
| Конфиг ок, но всё идёт в proxy | `geoip.dat` не отдаёт совпадений | заменить файл, проверить по логам |
| Сайты по IP летают, по имени висят | DNS по UDP через туннель | DNS — провайдера; QUIC прирезать |
| `tproxy` не принимается nft | нет модуля | `apk add kmod-nft-tproxy` |
| Правила есть, но трафик мимо | flow offloading включён | выключить оба вида в firewall defaults |
| `iifname lan1` не матчится | трафик виден как `br-lan` | отдельный bridge/подсеть для Wi-Fi |
| Всё работает и вдруг перестало после ребута | элемент `br-wifi` не добавлен в набор | hotplug-скрипт + ретрай в init |

## Полезные команды

```sh
# что видит xray
logread | grep xray | tail -n 20

# состояние сервисов
pgrep -f 'xray run' && echo xray ok
nft list table inet xray_tproxy
ip rule show | grep 100

# WAN и адреса
ubus call network.interface.wan status | grep -E '"up"|"address"'
ip addr show br-lan; ip addr show br-wifi

# Wi-Fi
ubus call network.wireless status | grep -E '"ssid"|"up"'

# аренды
grep 192.168.10 /tmp/dhcp.leases

# валидация конфига
xray run -test -c /etc/xray/config.json
```

## Что проверить после перезагрузки

1. WAN получил адрес (`ubus call network.interface.wan status`)
2. xray процесс живой, в логе нет `Failed to start`
3. `nft list set inet xray_tproxy wlan` содержит `br-wifi`
4. Оба SSID подняты, клиенты получили аренды
5. С Wi-Fi: `ifconfig.me` → IP сервера; с провода → домашний IP

## Правила поведения при работах

- Не менять сетевые настройки ПК владельца на живой сети.
- Не перезагружать роутер без согласия.
- Перед разрушающим шагом сообщить, что именно отвалится.
- Всегда иметь под рукой стоковый recovery-образ и бэкап `sysupgrade -b`.

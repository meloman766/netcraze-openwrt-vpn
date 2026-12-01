# 1. Слепок со старого роутера (до того, как его выключат)

Пока старый роутер в сети — снять всё, что придётся воспроизводить. Иначе после
замены выяснится, что «интернет был по PPPoE», «порты проброшены на .229» и «Wi-Fi
назывался иначе», а спросить уже некого.

## Что именно записать

| Параметр | Зачем |
|---|---|
| Тип подключения (DHCP / PPPoE / static) + креды | без этого не поднимется WAN |
| **WAN MAC** | если провайдер привязывает по MAC — клонировать на новом |
| Публичный IP vs WAN IP | совпадают → CGNAT нет, пробросы работают |
| LAN-подсеть, DHCP-пул, статические резервации | чтобы не переезжать на новые адреса |
| Wi-Fi: SSID, пароль, страна, каналы | устройства подключатся сами |
| Пробросы портов (proto/ext/int) | иначе серверы/торренты умрут |
| VLAN/IPTV, SIP, IPTV-порт | на OpenWrt придётся воспроизводить вручную |
| IPv6, UPnP, DMZ, NTP, TZ, remote access | мелочи, которые замечают позже всех |

## Как снять, если веб-морда самодельная (пример: SNR-CPE / Wive-NG)

Формы авторизации обычно простые: `POST /goform/auth` с `username`/`password`,
дальше — cookie-сессия. Меню отдаётся деревом, полный конфиг лежит в NVRAM:

```powershell
$s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest "http://192.168.1.1/goform/auth" -Method Post `
  -Body @{username='admin';password='***';'submit-url'='/'} -UseBasicParsing -WebSession $s

# все переменные конфига одной страницей
(Invoke-WebRequest "http://192.168.1.1/js/nvram.js" -UseBasicParsing -WebSession $s).Content

# и полный бэкап настроек одним файлом
Invoke-WebRequest "http://192.168.1.1/goform/getDeviceConfig" -OutFile cfg.bin `
  -UseBasicParsing -WebSession $s
```

Конфиг-бэкап такого класса — обычный текст `key=value`, его удобно грепать:
`grep -iE 'forward|route|vlan|ssid|dhcp' cfg.txt`.

## Проверка CGNAT (делать всегда)

Сравнить WAN-IP из статуса роутера с внешним IP с ПК:

```powershell
(Invoke-RestMethod https://api.ipify.org?format=json).ip
```

Совпало → пробросы будут работать после замены. Не совпало → за провайдерским NAT
пробросы бессмысленны, предупредить владельца до работ.

## Клон WAN MAC

Почти бесплатная страховка. На OpenWrt:

```sh
uci set network.wan.macaddr='AA:BB:CC:DD:EE:FF'
uci commit network && /etc/init.d/network reload
```

Если провайдер MAC не привязывает — IP придёт и без клона, тогда оставить как есть
(клонированный MAC от чужого вендора иногда мешает DHCP-серверу провайдера).

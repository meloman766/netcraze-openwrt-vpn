# 5. Сплит «РФ напрямую, остальное в туннель» и DNS

## Правила маршрутизации

```json
"routing": {
  "domainStrategy": "IPIfNonMatch",
  "rules": [
    { "type": "field", "ip": ["geoip:private"], "outboundTag": "direct" },
    { "type": "field", "domain": ["geosite:private", "geosite:category-ru",
                                  "domain:ru", "domain:su", "domain:xn--p1ai"], "outboundTag": "direct" },
    { "type": "field", "ip": ["geoip:ru"], "outboundTag": "direct" },
    { "type": "field", "network": "tcp,udp", "outboundTag": "proxy" }
  ]
}
```

Порядок важен: приватные сети и РФ отрабатывают раньше catch-all.

## Геоданные: пакетные файлы часто битые

Симптомы:

- `xray run -test` падает с `illegal domain rule: geosite:ru ... EOF` — файл обрезан;
- конфиг валиден, но **весь трафик уходит в proxy**, включая российский — `geoip.dat`
  не отдаёт совпадений, `geoip:ru` молча не срабатывает.

Валидация конфига (`Configuration OK`) этого не ловит: она проверяет синтаксис, а не данные.

### Замена

1. Скачать актуальные `geoip.dat` + `geosite.dat` (Loyalsoldier/v2ray-rules-dat).
   С RU-провайдера GitHub часто недоступен — качать с ПК **через туннель**:

   ```powershell
   curl.exe -sL --socks5 192.168.1.1:1080 -o geoip.dat `
     "https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geoip.dat"
   ```

2. Залить на роутер (scp с Windows работает, пароль подхватывается из `SSH_ASKPASS`):

   ```powershell
   $env:SSH_ASKPASS='askpass.cmd'; $env:SSH_ASKPASS_REQUIRE='force'
   scp -O geoip.dat geosite.dat root@192.168.1.1:/tmp/
   ```

3. Подменить и перезапустить:

   ```sh
   cp /usr/share/v2ray/geoip.dat /usr/share/v2ray/geoip.dat.old
   mv /tmp/geoip.dat /usr/share/v2ray/geoip.dat
   mv /tmp/geosite.dat /usr/share/v2ray/geosite.dat
   chmod 644 /usr/share/v2ray/*.dat
   /etc/init.d/xray-custom restart
   ```

Файлы подключены симлинками `/usr/share/xray/*.dat -> ../v2ray/*.dat` — менять цель.

### Про код `ru`

В наборе Loyalsoldier **нет кода `ru`**, есть `category-ru`. Правило `geosite:ru`
уронит запуск. Использовать `geosite:category-ru`; если нужна точность — проверить
наличие кода одноразовым конфигом:

```sh
printf '{"inbounds":[{"port":1099,"protocol":"socks"}],"outbounds":[{"protocol":"freedom"}],
"routing":{"rules":[{"type":"field","domain":["geosite:category-ru"],"outboundTag":"direct"}]}}' > /tmp/t.json
xray run -test -c /tmp/t.json
```

## DNS — самое болезненное место

**Не заворачивать DNS клиентов в туннель по UDP.** XUDP поверх XHTTP работает
отвратительно: каждый новый домен — 1–3 попытки по секунде, суммарно 4–12 секунд.
Кэш dnsmasq это маскирует, и баг вылезает после перезагрузки, когда кэш пуст:
«сайты по IP открываются мгновенно, по имени — висят».

Диагностика в одну команду: сравнить доступ по IP и по имени.

```powershell
curl.exe -s -o NUL -w "%{http_code} %{time_total}`n" --max-time 12 http://213.180.193.9/
curl.exe -s -o NUL -w "%{http_code} %{time_total}`n" --max-time 25 https://www.google.com/
```

Рабочая схема:

- dnsmasq отдаёт LAN-клиентам **DNS провайдера** (`noresolv`/кастомные `server` убрать,
  апстримы берутся из `/tmp/resolv.conf.d/resolv.conf.auto`);
- QUIC (UDP/443) для проксируемого интерфейса **прирезать** — браузеры сядут на TCP,
  где туннель ведёт себя нормально:

  ```sh
  nft add rule inet xray_tproxy prerouting iifname @wlan udp dport 443 \
    reject with icmpx type port-unreachable
  ```

  `reject`, а не `drop`: ICMP port-unreachable заставляет клиента мгновенно
  переключиться на TCP вместо ожидания таймаута.

Компромисс: заблокированные сайты, у которых провайдер подменяет DNS, могут не
резолвиться. Проверять на живых примерах; при необходимости добавлять домены
в `direct`/`proxy` точечно.

## Как убедиться, что сплит работает

Уровень логов `warning` (иначе писанина в RAM). Решения видны по тегу outbound:

```sh
logread | grep xray | grep -E 'tproxy-in|socks' | tail -n 10
```

Ожидаемо:

```
tcp:87.240.137.164:443  [tproxy-in -> direct]    # vk.com
tcp:140.82.121.3:443    [tproxy-in -> proxy]     # github
tcp:213.180.193.9:80    [tproxy-in -> direct]    # яндекс по IP
```

Клиентская проверка: `ifconfig.me` → IP сервера; `internetometer.yandex.ru` →
домашний IP (это `.ru`, идёт напрямую — правильное поведение).

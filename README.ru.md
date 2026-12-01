# netcraze-openwrt-vpn

🇬🇧 [English](README.md) · **🇷🇺 Русская версия**

Скилл для AI-агентов (Claude Code / DeepSeek Harness / любой хост с поддержкой
Agent Skills): **прошить Netcraze NC-1012 (Keenetic KN-1012) в OpenWrt и поднять
VLESS+Reality+XHTTP так, чтобы в туннель уходил только Wi-Fi, провод шёл напрямую,
а российский трафик — мимо туннеля.**

Написано по итогам реальной настройки, вместе с ошибками: чужую сеть дважды
уронили, пока разбирались. Всё проверено на живой железке.

## Что внутри

```
SKILL.md                      точка входа: правила, топ-грабли, карта этапов (англ.)
ERRORS.md                     точные строки ошибок → причина → решение
references/01-snapshot.md     снять конфиг старого роутера, ничего не сломав
references/02-flashing.md     TFTP-recovery + ловушки Windows
references/03-openwrt-base.md apk, LuCI, сеть, DHCP, Wi-Fi, пробросы
references/04-xray-tproxy.md  конфиг xray, nftables, policy routing, автозапуск
references/05-routing-dns.md  сплит РФ/мир, геоданные, почему DNS нельзя в туннель
references/06-troubleshooting.md  симптом → причина → действие
assets/                       рабочие конфиги и скрипты
```

Тело скилла на английском специально: он грузится в контекст агента, а кириллица
токенизируется в 1.5–2 раза дороже. Людям — этот файл и `ERRORS.md`.

## Ради чего это написано

1. **Windows не умеет DHCP + второй IP.** Кажущееся безобидным «добавлю адрес рядом»
   переводит интерфейс в статику и выбрасывает шлюз — интернет у владельца падает.
2. **Пока линк не поднят, адрес `Tentative`**, и сокет по нему не биндится. TFTP
   слушать на `0.0.0.0`.
3. **Пакетные `geoip.dat` / `geosite.dat` в OpenWrt бывают обрезанными.** Итог: либо
   весь трафик молча уходит в туннель, либо xray не стартует на `geosite:ru`.
4. **DNS клиентов нельзя гонять в туннель по UDP.** XUDP поверх XHTTP — это 4–12 секунд
   на новый домен: «по IP летает, по имени висит», и вылезает сразу после ребута,
   когда кэш пуст.
5. **`iifname` на бридже — это `br-lan`, а не `lan1`.** Чтобы разделить провод и вайфай,
   нужен отдельный бридж и подсеть: `br_netfilter` в этих сборках нет.
6. **Не трогать сеть клиента и не ребутать его роутер без разрешения.** Самое дорогое
   умозаключение за всю сессию.

## Установка

```sh
git clone https://github.com/meloman766/netcraze-openwrt-vpn ~/.dsh/skills/netcraze-openwrt-vpn
```

Или просто скопировать папку в `~/.dsh/skills/` (Claude Code: `~/.claude/skills/`).
Хост подхватывает скилл по `name` и `description` из заголовка `SKILL.md`.

## Требования

- Роутер Netcraze NC-1012 / Keenetic KN-1012, OpenWrt snapshot (mediatek/filogic)
- xray-core 26.x, сервер 3x-ui с инбаундом VLESS+Reality (XHTTP по желанию)
- ПК на Windows для шага с TFTP

## Проверено на

| | |
|---|---|
| Роутер | Netcraze Giga NC-1012 (MT7981B, 512 МБ) |
| OpenWrt | SNAPSHOT r38668-83fbea0d3a, target mediatek/filogic |
| xray-core | 26.11.9 (пакет apk) |
| Сервер | 3x-ui, VLESS + Reality + XHTTP, `mode: auto` |

## Ограничения

- Прошивка snapshot: стабильного релиза под эту плату нет, небрежный `sysupgrade`
  может сломать установку. Вендорский загрузчик остаётся целым, TFTP-recovery — путь назад.
- Готовых рецептов под PPPoE/VLAN/IPTV нет — только принципы переноса.

## Лицензия

MIT

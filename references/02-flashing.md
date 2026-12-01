# 2. Flashing NC-1012 to OpenWrt via TFTP recovery

The vendor bootloader stays in place — that is the rollback path. OpenWrt never
overwrites it.

## Image

No stable releases exist for this board, snapshot only:

```sh
# list images
curl -s https://downloads.openwrt.org/snapshots/targets/mediatek/filogic/profiles.json \
  | jq -r '.profiles["netcraze_nc-1012"].images[].name'
```

Take `openwrt-mediatek-filogic-netcraze_nc-1012-squashfs-factory.bin` and verify it
against the `sha256sums` file next to it. Rename to `NC-1012_recovery.bin`.

**Brand matters.** The bootloader only accepts images signed for its own brand: a
Keenetic image will not install on a Netcraze device and vice versa. For NC-1012 use the
`netcraze_nc-1012` file.

## Key requirement

The bootloader starts no DHCP and searches for nothing: it hardcodes a TFTP request to
**192.168.1.2**. No server on that address means the device simply boots stock firmware
and no flashing happens.

## Windows traps (both cost the owner an outage)

1. **Windows cannot have DHCP plus a second IP.** Both `New-NetIPAddress` and
   `netsh add address` flip the interface to static and drop the gateway. There is no
   "just add an address next to it, nothing breaks". Change the IP only when the cable
   already leads to a dead device, and restore DHCP right away:

   ```bat
   netsh interface ipv4 delete address name="Ethernet" address=192.168.1.2
   netsh interface ipv4 set address name="Ethernet" source=dhcp
   ipconfig /renew "Ethernet"
   ```

2. **The address stays `Tentative` until the link comes up.** `bind(('192.168.1.2', 69))`
   fails with `WinError 10049`. Fix: listen on `0.0.0.0:69`; the server answers as `.2`
   as soon as the link is up and the address becomes `Preferred`. Disabling DAD does not
   help while media is disconnected.

Also add an inbound firewall rule for UDP/69 for the Python process, otherwise the very
first bootloader request is silently dropped.

## Procedure

1. PC → grey LAN port, ISP cable → blue WAN port, power off.
2. On the PC: address `192.168.1.2/24` **without a gateway**, start TFTP with
   `--bind 0.0.0.0` and `--only NC-1012_recovery.bin`.
3. Hold Reset, apply power, keep holding ~10 s, release.
4. The TFTP log shows a ~14.68 MB transfer (seconds over LAN).
5. Wait 2–3 minutes. OpenWrt comes up on `192.168.1.1`.

Ready-made server and scripts: `assets/tftpd.py`, `assets/1_TFTP.bat`.

## Right after boot

- There is **no web UI** (LuCI is not preinstalled in snapshot). SSH only:
  `ssh root@192.168.1.1`, empty password.
- Set a password first: `printf 'pass\npass\n' | passwd root`.
- Check the uplink: `ubus call network.interface.wan status`.

## Reverting to stock

`NC-1012-Recovery.zip` from the vendor site → `.bin` → drop into the TFTP root as
`NC-1012_recovery.bin` → same Reset procedure. The bootloader is intact as long as it is
not rewritten.

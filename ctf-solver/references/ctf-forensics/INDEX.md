# Forensics — Quick Index

## 快速路由

| 信号 | 查阅 |
|------|------|
| 磁盘镜像、分区、文件恢复 | `disk-and-memory.md` → `disk-advanced.md` → `disk-recovery.md` |
| 内存 dump | `disk-and-memory.md` (Volatility) |
| 流量包 (PCAP) | `network.md` → `network-advanced.md` |
| 图片隐写 | `stego-image.md` |
| 音频/视频隐写 | `stego-advanced.md` → `stego-advanced-2.md` |
| 通用隐写 | `steganography.md` |
| Windows 取证 | `windows.md` |
| Linux/App 取证 | `linux-forensics.md` |
| 硬件信号 | `signals-and-hardware.md` |
| 3D 打印 | `3d-printing.md` |

## 第一轮快速检查

```bash
# 文件识别
file suspicious_file && exiftool suspicious_file
binwalk suspicious_file && strings -n 8 suspicious_file
hexdump -C suspicious_file | head

# 磁盘
sudo mount -o loop,ro image.dd /mnt/evidence
fls -r image.dd && photorec image.dd

# 内存 (Volatility 3)
vol3 -f memory.dmp windows.pslist
vol3 -f memory.dmp windows.cmdline
vol3 -f memory.dmp windows.netscan
strings -a -n 6 memory.dmp | grep -iE "flag|SSH_CLIENT"

# PCAP
tshark -r capture.pcap -q
strings -a capture.pcap | grep -i "flag{"
tshark -r capture.pcap --export-objects http,./exported/

# 隐写
steghide extract -sf image.jpg -p ""
zsteg image.png -a
exiftool image.jpg | grep -i "comment\|description\|flag"

# ZIP 密码
zip2john challenge.zip > hash.txt
john hash.txt --wordlist=/usr/share/wordlists/rockyou.txt
```

## 常见 Flag 位置

- PDF 元数据 (Author, Title, Keywords)
- 图片 EXIF 数据
- 回收站 `$R` 文件
- 注册表键值
- 浏览器历史 (`places.sqlite`, `Login Data`)
- 日志文件片段
- 内存字符串

## 常见编码速查

```bash
echo "base64string" | base64 -d
echo "hexstring" | xxd -r -p
# ROT13: tr 'A-Za-z' 'N-ZA-Mn-za-m'
```

# CTF MISC 子技能

## 总体流程

```
识别文件/数据类型 → 选择对应解法 → 解码/提取/分析 → 获取 flag
```

---

## 基础识别

```bash
file <attachment>          # 文件类型（可能与扩展名不符）
xxd <file> | head -20      # 查看 magic bytes
strings <file> | grep -i flag
binwalk <file>             # 嵌套文件检测
binwalk -e <file>          # 自动提取嵌套文件
exiftool <file>            # 元数据（图片/PDF等）
```

**常见 Magic Bytes：**
| 开头 | 类型 |
|------|------|
| `FF D8 FF` | JPEG |
| `89 50 4E 47` | PNG |
| `50 4B 03 04` | ZIP |
| `25 50 44 46` | PDF |
| `37 7A BC AF` | 7z |
| `1F 8B` | GZIP |

---

## 编码 / 解码

### Base 系列

```python
import base64
# Base64/32/16/85
base64.b64decode(data)
base64.b32decode(data)
bytes.fromhex("48656c6c6f")
base64.b85decode(data)

# 多层嵌套循环解码
result = data.encode()
for _ in range(20):
    try:
        result = base64.b64decode(result)
        if b'flag' in result.lower(): break
    except: break
```

### 凯撒 / ROT

```python
import codecs
codecs.decode("synt{uryyb}", 'rot_13')

# 暴力枚举所有位移
for shift in range(26):
    result = ''.join(chr((ord(c)-ord('a')+shift)%26+ord('a')) if c.isalpha() else c for c in text.lower())
    if 'flag' in result: print(shift, result)
```

### 其他编码

```python
# Morse → 搜索 "CTF morse decoder"
# 二进制转文本
''.join(chr(int(b,2)) for b in bits.split())
# 八进制
''.join(chr(int(o,8)) for o in "146 154 141 147".split())
# URL 编码
from urllib.parse import unquote; unquote("%66%6c%61%67")
# Unicode
"flag"
```

---

## 密码学

```python
# RSA 基本解密
from Crypto.Util.number import inverse, long_to_bytes
p,q,e,c = ...
n = p*q; phi = (p-1)*(q-1)
d = inverse(e, phi); m = pow(c, d, n)
print(long_to_bytes(m))

# RSA 小指数攻击 (e=3)
import gmpy2
m, ok = gmpy2.iroot(c, e)
print(long_to_bytes(int(m)))

# XOR 爆破
ct = bytes.fromhex("...")
for k in range(256):
    pt = bytes(b^k for b in ct)
    if b'flag' in pt.lower(): print(k, pt)

# 多字节 XOR key 探测
```

---

## 压缩包密码

```bash
zip2john challenge.zip > hash.txt
john hash.txt --wordlist=/usr/share/wordlists/rockyou.txt

# CRC 碰撞（ZIP 小文件 ≤5 字节）
# 枚举所有可能，匹配 CRC32
```

---

## 二维码 / 条形码

```bash
pip install qrcode Pillow zxing --break-system-packages
python3 -c "
import zxing
print(zxing.BarCodeReader().decode('qrcode.png').parsed)
"
```

> 取证/隐写/流量分析/内存取证 → 见 `references/ctf-forensics/INDEX.md`

---

## 常用在线工具

- CyberChef: https://gchq.github.io/CyberChef/
- dcode.fr: https://www.dcode.fr/

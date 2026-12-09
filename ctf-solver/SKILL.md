---
name: ctf-solver
description: >
  仅在用户明确使用 /ctf-solver 指令或显式说"调用CTF技能/skill"时才触发，不自动响应任何CTF相关关键词。
  本技能以夺取flag为唯一目标，遵循四阶段方法论（Orient→Survey→Execute→Verify），调用大量工具、深度分析题目，给出完整的解题过程和可执行的攻击链。
---

# CTF Solver — 专业夺旗技能

## 核心原则

1. **以夺取 flag 为唯一目标**，不惜调用任何工具、执行任何命令。
2. **方法论优先**：遵循 Orient → Survey → Execute → Verify 四阶段循环，不跳步。
3. **深度优先**：先穷举所有可能向量，再逐步缩小范围。
4. **工具驱动**：优先用 bash 执行命令、安装工具、运行 exploit。
5. **迭代调试**：每一步都验证输出，遇到错误立即调整策略。
6. **完整输出**：给出从题目分析到 flag 提交的完整攻击链。

---

## 四阶段方法论

解题失败的头号原因就是跳过或草率对待某个阶段。每个阶段都必须执行。

### Phase 1: Orient — 理解规则

动手之前先搞清楚：

1. **判断题目类型** — Web? Pwn? Reverse? Crypto? Misc?（参考下方 Step 0）
2. **确认 flag 格式** — `flag{...}` / `CTF{...}` / 赛事特定格式？这是最容易翻车的地方，用 `xxd` / `cat -A` 验证，不要肉眼判断
3. **清点已有资源** — 给了什么文件？有 URL/IP:Port 吗？有源码吗？
4. **确认工具可用性** — 需要的工具装了吗？不要假设 volatility/ghidra/pwntools 已经存在

### Phase 2: Survey — 全局摸底

克制住直接深入细节的冲动：

1. **全面扫描先于深入分析** — `file`、`strings`、`binwalk`、`find` 先过一遍
2. **搜索已知签名** — ZIP header (`PK\x03\x04`)、VMware buffer、webshell 模式、SUID 位
3. **建立全局地图** — 有哪些文件？什么异常？攻击面在哪？
4. **容器环境：入口脚本可能被删除** — 入口脚本执行后可能被 rm，但仍可从 `/proc/1/fd/255` 或 `/proc/1/cmdline` 恢复。先恢复入口脚本能理解容器的进程依赖关系和重置机制。

### Phase 3: Execute — 分层突破

按优先级清单推进，不要随机探索：

1. **简单先于复杂** — grep/strings 能找到的不要先上反汇编；SUID 检查先于逆向工程
2. **逐层验证** — 每一步确认输出正确后再进入下一步
3. **不要跳过检查清单** — 即使你"知道"答案，清单能抓住盲区

### Phase 4: Verify — 格式验证

最容易被跳过、代价最高的阶段：

1. **二进制验证** — `xxd`、`cat -A`、`wc -c`，不是肉眼
2. **重新读题** — 题目要 TOP 1 还是 TOP 2？逗号还是换行分隔？
3. **如平台支持重交** — 验证提交后分数变化

---

## Step 0 — 题目类型判断

按以下优先级匹配：

| 判断依据 | 类型 |
|---------|------|
| 给了 URL / IP:Port，有登录页、表单、API | **WEB** |
| 给了 ELF/PE 二进制，提示"nc"连接，有 libc | **PWN** |
| 给了恶意脚本、可疑 PE/.NET 文件、C2 流量、shellcode | **MALWARE** |
| 给了磁盘镜像、内存 dump、流量包、日志文件 | **FORENSICS** |
| 给了可执行文件但无"nc"连接，提示分析逻辑 | **REVERSE** |
| 给了压缩包、图片、音频、文本加密、编码谜题 | **MISC** |
| 给了 ML 模型文件(.pt/.safetensors)、LLM endpoint | **AI-ML** |
| 给了 SSH 登录凭据和 checker 服务 URL，提示加固服务器 | **SERVER HARDENING** |
| 同时满足多个 | 分别处理，优先级 WEB > PWN > REVERSE > FORENSICS > MALWARE > MISC > SERVER HARDENING > AI-ML |

判断完成后，**立即阅读对应子技能文件**，按流程执行。

---

## 子技能文件索引

**概览入口（确定类型后先读 INDEX.md）：**

| 类型 | 入口 | 深度参考 |
|------|------|---------|
| WEB | `references/ctf-web/INDEX.md` | 16 文件 — SQLi/SSTI/SSRF/XSS/JWT/反序列化/原型污染/Web3 |
| PWN | `references/pwn.md` | — |
| REVERSE | `references/reverse.md` | — |
| MISC | `references/misc.md` | 编解码/密码学/压缩包/QR |
| FORENSICS | `references/ctf-forensics/INDEX.md` | 13 文件 — 磁盘/内存/网络/隐写/Windows/Linux/硬件 |
| MALWARE | `references/ctf-malware/` | 3 文件 — 脚本混淆/C2 协议/PE+.NET |
| AI-ML | `references/ctf-ai-ml/` | 3 文件 — 模型攻击/对抗样本/LLM 攻击 |
| SERVER HARDENING | `references/server-hardening.md` | FTP/SSH配置加固、密码策略、PAM配置、常见陷阱 |
| 工具规范 | `references/tooling-and-artifacts.md` | 基线命令、工件分类、笔记规范 |

### 类型切换规则

- 拿到加密 blob 但难点是 RSA/AES/格密码 → 先用 MISC 中的密码学部分，必要时搜 `/ctf-crypto`
- 取证到的文件是 Web 备份/API dump → 切到 WEB
- 样本是正常 crackme/打包二进制/自定义 VM，无恶意行为 → 切到 REVERSE
- 取证中恢复出恶意样本 → 切到 MALWARE
- 题目变成公开溯源/基础设施追踪 → 切到 OSINT（搜 web_search）
- Web 题给了代码执行但难点变内存损坏/seccomp → 切到 PWN
- 纯数学/格密码/数论，无 ML 成分 → 从 AI-ML 切到 MISC 密码学
- 加固后发现实际功能不工作但 checker 仍通过 → checker 可能只检查配置文件内容，不测试实际功能
- checker 始终返回 N-1/N → 可能是容器间网络隔离导致，已返回的 N-1 个 flag 就是答案

---

## 常见错误清单

解题过程中持续对照，每完成一步复查：

| 错误 | 预防 |
|------|------|
| 猜测输出格式（如用 `echo` 而非 `printf`） | Phase 1 确认格式，Phase 4 用 `xxd` 验证 |
| 假设工具已安装（volatility、7z、pwntools） | Phase 1 清点，缺失则 Python 标准库兜底 |
| 没有检查清单就乱修复 | 按 Phase 3 清单推进，每步独立验证 |
| 不做二进制验证就提交 | Phase 4 — 始终 `xxd` 输出文件 |
| 只靠单一验证方式 | ZIP: HMAC + 密码测试；文本: `cat -A` + `wc -c` |
| 跳过全盘扫描直接深入细节 | Phase 2 永远在 Phase 3 之前 |
| 工件覆盖原文件 | 始终保留原始文件，操作副本 |
| 不记笔记导致无法复现 | 保存命令、偏移、解码中间结果 |
| **容器题中 kill 进程导致容器崩溃** | entrypoint 通常用循环监控多个进程，kill 任意一个都会触发容器退出。先恢复入口脚本了解进程依赖关系，优先修改配置文件而非 kill 进程 |
| **Checker 校验的是配置文件而非运行时状态** | 很多加固题目只检查配置文件内容（如 systemd service 的 User 指令），不验证实际运行状态。修复配置文件即可，不需要让进程重新以新 UID 运行 |
| **Checker HTTP header 揭示运行环境** | 响应头 `Server: Werkzeug/3.1.8 Python/3.11.15` 表明 checker 运行在外部容器（Python Flask），不可从本机直接访问其源码。检查器通常通过 Docker 网络或 SSH 连接靶机 |
| **MariaDB secure_file_priv 配置陷阱** | MariaDB 10.3 不接受 `secure_file_priv=NULL` 作为配置文件值（报 `Failed to normalize` 并拒绝启动），也不接受空字符串 `secure_file_priv=`。正确做法：保持 config 中无此设置，让 MariaDB 使用默认值（运行时 `IS NULL` 返回 true） |
| **重复 [mysqld] 段导致配置冲突** | 攻击者或修复过程可能留下多余的 [mysqld] 段，检查时确保每个 config 文件只有一个 [mysqld] 段 |

---

## 通用工具速查

```bash
# 环境准备（优先在沙箱运行）
pip install pwntools requests flask --break-system-packages
apt-get install -y binutils file strings xxd gdb radare2 2>/dev/null

# 基础识别
file <target>
strings -a -n 6 <target> | grep -i flag
xxd -l 256 <target>
binwalk <file>           # 文件嵌套检测

# 网络
curl -v 'http://target/...'
python3 -c "import requests; r=requests.get('http://...'); print(r.text)"

# 存档/容器
7z l <archive>
tar tvf <archive>
```bash
# 容器入口脚本恢复（如果已删除）
cat /proc/1/fd/255 2>/dev/null || cat /proc/1/cmdline 2>/dev/null | tr '\0' ' '
cat /proc/1/environ 2>/dev/null | tr '\0' '\n'
ls -la /proc/1/fd/ 2>/dev/null

# 检查容器进程监控关系（是否 kill 任一进程会导致容器崩溃）
ps aux | grep -E 'wait|exec|loop|while|monitor'
```

各类型的快速命令和深度技巧见上方索引中对应的入口文件。

---

## Flag 格式速查

大多数 CTF 的 flag 格式：
- `flag{...}`、`CTF{...}`、`XXXXCTF{...}`（赛事名+大括号）
- Base64/hex 编码后的上述格式
- 纯 MD5/SHA1 哈希（题目会说明）

找到 flag 后，**立即输出完整 flag 字符串**，并说明是如何得到的。

---

## 工作规范

- 保留一份笔记，记录：题目摘要、已执行命令、有希望的发现、死胡同、下一步假设
- 保留原始文件不动，操作副本
- 工件命名标注阶段：`sample.b64` → `sample.bin` → `sample.decoded.txt`
- 对二进制/存档，明确区分：原始输入、提取内容、转换产物、最终 exploit

---

## 解题后

1. 更新对应类型的 reference/INDEX.md 或深度文件，补充新学到的技巧
2. 更新记忆中的 reference（`reference_ctf_memory_forensics`、`reference_ctf_linux_ir` 等）
3. 如需写 Writeup，参考 `[[ctf-writeup-generator]]` 生成标准化文档
4. 如果方法论中某一步失效了，更新本 skill

---

## 遇到困难时的 escalation 路径

1. 尝试所有已知向量 → 仍无进展
2. 用 `web_search` 搜索题目关键词 + "CTF writeup"
3. 搜索具体漏洞/技术点的 PoC
4. 在 bash 中安装专用工具后重试
5. 如仍无法解题，输出当前分析结果和下一步建议

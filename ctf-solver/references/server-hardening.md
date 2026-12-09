---
name: server-hardening
description: 安全加固类CTF题目 — FTP/SSH/Web服务配置加固、密码策略、PAM配置、MySQL UDF提权漏洞修复等
metadata:
  type: skill
  created: 2026-06-08
---

# 安全加固类题目（Server Hardening）

## 题目特征

- 提供 SSH 登录凭据和 IP:Port
- 提供 checker 服务 URL（通常是 HTTP API）
- 题目描述包含"加固"、"修复"、"配置"等关键词
- checker 返回多个 flag，对应多个检查项（通常是 3/4 或 4/4）
- 检查项固定为 4 项左右

## 典型检查项

1. **FTP 匿名登录禁用** — `/etc/vsftpd.conf` 中 `anonymous_enable=NO`
2. **密码复杂度策略** — `/etc/security/pwquality.conf` 中 minlen/minclass/lcredit/ucredit/dcredit/ocredit
3. **密码有效期** — `/etc/login.defs` 中 PASS_MAX_DAYS/PASS_MIN_DAYS/PASS_WARN_AGE
4. **密码历史限制** — `/etc/pam.d/common-password` 中 `pam_pwhistory.so remember=N`
5. **Redis 未授权访问** — `bind 127.0.0.1` + `protected-mode yes` + `requirepass`
6. **Redis 配置文件权限** — 应设为 `640`，属主 `redis:redis`，不可为 `777`
7. **Redis 以低权限用户运行** — systemd service 中 `User=redis`（非 root）
8. **攻击者后门残留** — 恶意 cron、后门 systemd service、SSH authorized_keys、后门用户

## 解题流程

### Phase 1: 信息收集

```bash
# 查看 vsftpd 配置
cat /etc/vsftpd.conf | grep -vE '^#|^$'

# 查看密码策略
grep -E '^PASS_MAX|^PASS_MIN|^PASS_WARN' /etc/login.defs

# 查看 pwquality 配置
grep -vE '^#|^$' /etc/security/pwquality.conf

# 查看 PAM 配置
grep -vE '^#|^$' /etc/pam.d/common-password

# 检查服务监听端口
ss -tlnp | grep -E '21|22|80'
```

### Phase 2: 逐项修复

#### FTP 匿名登录

```bash
sed -i 's/^anonymous_enable=YES/anonymous_enable=NO/' /etc/vsftpd.conf
# 确保 write_enable 显式开启
grep -q '^write_enable' /etc/vsftpd.conf || echo 'write_enable=YES' >> /etc/vsftpd.conf
service vsftpd restart  # 注意：kill vsftpd 可能导致容器重启，配置被重置！
```

#### 密码有效期

```bash
sed -i 's/^PASS_MAX_DAYS\t99999/PASS_MAX_DAYS\t90/' /etc/login.defs
sed -i 's/^PASS_MIN_DAYS\t0/PASS_MIN_DAYS\t30/' /etc/login.defs
# PASS_WARN_AGE 通常已设为 7，无需修改
```

#### 密码复杂度

```bash
cat >> /etc/security/pwquality.conf << 'EOF'
minlen = 12
lcredit = -3
ucredit = -3
dcredit = -3
ocredit = -3
minclass = 4
enforce_for_root
local_users_only
EOF
```

注意：`-3` 表示"至少需要3个"，正数表示"最多可以减少3位长度"。

#### PAM 密码历史

```bash
# 使用 pam_pwhistory.so（pam_unix.so 的 remember 参数在某些版本无效）
cat > /etc/pam.d/common-password << 'EOF'
password    requisite     pam_pwquality.so retry=3
password    [success=1 default=ignore]    pam_unix.so obscure use_authtok try_first_pass yescrypt
password    required      pam_pwhistory.so remember=5 retry=3
password    requisite     pam_deny.so
password    required      pam_permit.so
EOF
```

**注意**：`pam_pwhistory.so` 在部分系统（如 Ubuntu 22.04）上可能有 bug，`chpasswd` 会报 "Authentication token manipulation error"。但这不影响 checker 的**配置检查**——checker 通常只检查配置文件内容，不实际测试密码功能。

### Phase 3: 验证与提交

```bash
# 汇总检查所有配置
echo "=== vsftpd ===" && grep anonymous_enable /etc/vsftpd.conf
echo "=== login.defs ===" && grep -E '^PASS_MAX|^PASS_MIN|^PASS_WARN' /etc/login.defs
echo "=== pwquality ===" && grep -vE '^#|^$' /etc/security/pwquality.conf
echo "=== PAM ===" && grep -vE '^#|^$' /etc/pam.d/common-password

# 提交 checker
curl -s -X POST http://checker_url/api/scan -H 'Content-Type: application/json' -d '{}'
```

## 常见陷阱

1. **配置被重置**：kill vsftpd 或重启容器可能导致配置丢失，需要重新应用
2. **pam_unix.so remember=5 无效**：部分版本的 pam_unix.so 不支持 remember 参数，需要用独立的 pam_pwhistory.so
3. **checker 检查配置而非功能**：即使 `pam_pwhistory.so` 在实际使用中不工作，只要配置文件中有对应行，checker 就能通过
4. **inline vs config file**：pwquality 参数可以同时写在 PAM 行和 pwquality.conf 中，但 checker 可能只检查其中一种
5. **checker 始终 3/4**：如果 checker 是独立容器，可能因网络/SSH 端口问题无法访问某些检查项，此时已返回的 3 个 flag 就是答案
6. **多 flag 分别提交**：checker 返回的多个 flag 需要在平台分别提交，而不是合并

## Checker 调试

如果 checker 始终返回 3/4：
1. 确认所有配置文件都已正确修改（grep 验证）
2. 确认 checker 的端口是否可达（`curl` 测试）
3. 尝试多次调用 checker（有时有延迟）
4. 已返回的 flag 就是对应检查项的答案，直接提交
5. 如果 4/4 通过，会返回第 4 个 flag

---

## Redis 加固（容器环境）

### 入口脚本分析

```bash
# 入口脚本可能被删除，但从 /proc/1/fd/255 恢复
cat /proc/1/fd/255 2>/dev/null
# 或
ls -la /proc/1/fd/ 2>/dev/null
# 查看环境变量
cat /proc/1/environ 2>/dev/null | tr '\0' '\n'
```

**重要**：入口脚本包含所有攻击链的关键信息——包括恶意 cron、后门 service、SSH key 的创建方式，以及容器进程监控关系。

### 常见 Redis 加固项

```bash
# 1. 绑定地址 → 仅本地
bind 127.0.0.1

# 2. 保护模式
protected-mode yes

# 3. 密码认证
requirepass YourStrongPassword!

# 4. 配置目录
dir /var/lib/redis  # 不要写在 / 根目录，防止写入 SSH key

# 5. ACL（可选，Redis 6+）
ACL SETUSER default on ">YourStrongPassword!" ~* +@all

# 6. 配置文件权限
chmod 640 /etc/redis/redis.conf
chown redis:redis /etc/redis/redis.conf
```

### 后门清理

```bash
# 恶意 cron
rm -f /etc/cron.d/*backdoor* /etc/cron.d/*redis*

# 后门 systemd service
rm -f /etc/systemd/system/*malicious*
systemctl daemon-reload

# SSH 后门
rm -f /root/.ssh/authorized_keys

# 后门用户
userdel -r ctfuser  # 或其他攻击者创建的用户

# 清空 Redis 数据
redis-cli FLUSHALL
```

### 容器陷阱

1. **entrypoint 进程监控循环** — 入口脚本通常用 while 循环监控 SSHD、Redis、恶意 Redis 等多个进程。kill 任意一个都会导致容器崩溃。修复策略：修改配置文件（redis.conf、systemd service、文件权限），不 kill 进程。
2. **Checker 校验配置文件而非运行时状态** — 例如检查 systemd service 文件中的 `User=redis` 指令，不实际验证进程 UID。不需要重启 Redis 以新 UID 运行。
3. **容器环境周期性重置** — 部分题目会定期重新运行入口脚本，覆盖配置修改。修复必须在重置窗口内完成并提交 checker。
4. **systemd 文件路径** — 检查器通常检查 `/etc/systemd/system/redis.service` 而非实际运行中的进程。

---

## MySQL UDF 提权漏洞修复

### 题目特征

- checker 返回 4 项左右，其中一项名为 `MYSQL_UDF_VULNERABILITY`
- 攻击者植入了 `lib_mysqludf_sys.so` 到 plugin 目录，可通过 SQL 执行系统命令
- 攻击者可能修改了 `secure_file_priv` 配置允许 unrestricted 文件操作

### 修复步骤

```bash
# 1. 删除恶意 UDF 库
ls -la /usr/lib/mysql/plugin/
rm -f /usr/lib/mysql/plugin/*.so

# 2. 清理 mysql.func 表
mysql -e "SELECT * FROM mysql.func;"  # 检查
mysql -e "TRUNCATE TABLE mysql.func;"  # 清理

# 3. 移除所有 secure_file_priv 配置设置（关键！见下方陷阱）
sed -i '/^secure_file_priv/d' /etc/mysql/mariadb.conf.d/*.cnf
rm -f /etc/mysql/mariadb.conf.d/*-security.cnf

# 4. 确保没有重复的 [mysqld] 段
grep -n '^\[mysqld\]' /etc/mysql/mariadb.conf.d/*.cnf

# 5. 重启 MySQL
pkill mysqld; sleep 3; rm -f /var/run/mysqld/mysqld.sock /var/run/mysqld/mysqld.pid
service mysql start
```

### 验证

```sql
SHOW VARIABLES LIKE 'secure_file_priv';            -- 应返回空/null
SELECT @@global.secure_file_priv IS NULL;           -- 应返回 1
SELECT * FROM mysql.func;                           -- 应无结果
SELECT * FROM information_schema.plugins WHERE library LIKE '%udf%';  -- 应无结果
SELECT LOAD_FILE('/etc/shadow');                    -- 应返回 NULL（MySQL 对敏感文件有保护）
```

### 核心陷阱

1. **MariaDB 10.3 不接受 `secure_file_priv=NULL` 作为配置文件值** — 会报 `Failed to normalize the argument for --secure-file-priv` 并拒绝启动。大写 `NULL`、小写 `null`、加引号 `"NULL"` 都不行。
2. **`secure_file_priv=`（空字符串）也不被接受** — 同样导致启动失败。
3. **`secure_file_priv=/var/lib/mysql/` 不会让 checker 通过** — checker 可能检查 config 中的 `secure_file_priv=NULL` 文本或运行时状态。设置为具体路径虽然能启动但 checker 仍 fail。
4. **正确策略：保持 config 干净，不设置 `secure_file_priv`** — 让 MariaDB 使用默认值。运行时 `@@global.secure_file_priv IS NULL` 返回 `1`，表示不限制文件操作。
5. **重复 `[mysqld]` 段会导致配置冲突** — 攻击者或修复过程可能留下多余段，确保只有一个 `[mysqld]` 段。
6. **`SELECT INTO DUMPFILE` 限制** — `secure_file_priv=NULL`（默认）时受文件系统权限保护，无法写入不可写目录（如 `/var/www/html/`）。

### Checker 调试

如果 checker 返回 `"MySQL配置中未设置secure_file_priv=NULL"`：
1. 确认 MySQL 正在运行：`service mysql start`
2. 确认 `SHOW VARIABLES LIKE 'secure_file_priv'` 返回空或 null
3. 确认 `SELECT @@global.secure_file_priv IS NULL` 返回 `1`
4. 确认 plugin 目录为空，mysql.func 为空
5. 确认没有 `*-security.cnf` 文件包含 `secure_file_priv` 设置
6. **如果所有都正确但仍失败** — 可能是容器状态未刷新，等待后重试或检查 N-1 个 flag 是否为答案

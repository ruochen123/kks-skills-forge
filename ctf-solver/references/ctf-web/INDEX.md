# Web Exploitation — Quick Index

## 快速路由

看到以下信号时，先读对应的深度文件：

| 信号 | 查阅 |
|------|------|
| SQL 错误、过滤异常、状态依赖 DB 行为 | `database_query_patterns.md` |
| 模板注入、文件读取、SSRF、命令执行、XML | `core_input_processing.md` → `dynamic_module_processing.md` |
| XSS、CSP 绕过、admin bot、DOM tricks | `client-side.md` → `client-side-advanced.md` |
| 会话伪造、隐藏路由、JWT、OAuth、SAML | `auth-and-access.md` → `auth-jwt.md` → `auth-infra.md` |
| Node.js、原型污染、VM 沙箱 | `node-and-prototype.md` |
| Java/Python/PHP 反序列化 | `object_mapper_logic.md` |
| 高级 SSRF、路径穿越、压缩包攻击 | `server-side-advanced.md` → `server-side-exec-2.md` |
| Docker API、Castor/XML、rogue MySQL | `service_interaction_patterns.md` |
| Web3 / Solidity | `web3.md` |
| CVE 速查 | `cves.md` |
| 完整 exploit 目录 | `field-notes.md` |

## 第一轮快速检查

```bash
# 信息收集
curl -sI https://target.com
curl -s https://target.com/robots.txt
ffuf -u https://target.com/FUZZ -w wordlist.txt

# JWT 解码
echo '<token>' | cut -d. -f2 | base64 -d 2>/dev/null | jq .

# Flask cookie
flask-unsign --decode --cookie '<cookie>'

# SSTI 探测
curl "https://target.com/page?name={{7*7}}"
curl "https://target.com/page?name={{config}}"

# SQLi 快速测试
sqlmap -u "https://target.com/page?id=1" --batch --dbs
```

## 常见攻击链

- 信息收集 → 隐藏路由 → 认证绕过 → 内部文件读取 → flag
- XSS/HTML 注入 → admin bot → 越权操作 → 密钥泄露
- 路径穿越/上传 → 配置/源码泄露 → 密钥恢复 → 会话伪造
- SSRF → 元数据/内部 API → 凭据泄露 → 代码执行
- SQLi/NoSQL → 凭据绕过 → 第二阶段模板/上传利用

## 常见 Flag 位置

- 文件: `/flag.txt`, `/flag`, `/app/flag.txt`, `/home/*/flag*`
- 环境变量: `/proc/self/environ`, 进程命令行, debug config
- 数据库: `flag`/`flags`/`secret` 表
- HTTP: 自定义 header, 归档响应, 隐藏路由, admin export
- 浏览器: 隐藏 DOM 节点, `data-*` 属性, source maps

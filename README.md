<div align=center>
  <a href="https://blog.csdn.net/qq_38232598">
    <img src="https://img.shields.io/badge/csdn-Antrn-brightgreen" alt="CSDN">
  </a>
  <img src="https://img.shields.io/badge/language-python-blue" alt="Python">
  <img src="https://img.shields.io/github/languages/top/JevenM/HTTP_SERVER?color=yellow" alt="languages-top">
  <img src="https://img.shields.io/github/last-commit/JevenM/HTTP_SERVER?color=brightgreen" alt="last-commit">
  <a href="https://github.com/JevenM/HTTP_SERVER">
    <img src="https://img.shields.io/badge/Author-JevenM-orange" alt="Author">
  </a>
  <img src="https://img.shields.io/github/license/JevenM/HTTP_SERVER" alt="license">
</div>
<div align=center>
<img src="https://img.shields.io/github/followers/jevenm.svg?style=social" />
  <img src="https://img.shields.io/github/forks/jevenm/HTTP_SERVER.svg?style=social" />
  <img src="https://img.shields.io/github/stars/jevenm/HTTP_SERVER.svg?style=social" />
  <img src="https://img.shields.io/github/watchers/JevenM/HTTP_SERVER.svg?style=social" />
<img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white">
	<img src="https://img.shields.io/badge/HTML-239120?style=for-the-badge&logo=html5&logoColor=white">
	<img src="https://img.shields.io/badge/CSS-239120?&style=for-the-badge&logo=css3&logoColor=white">
	<img src="https://img.shields.io/badge/.NET-5C2D91?style=for-the-badge&logo=.net&logoColor=white">
	<img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=JavaScript&logoColor=white">
</div>

# HTTP_SERVER

[项目主页](https://jevenm.github.io/HTTP_SERVER/) · 当前版本 `0.10.0`

基于 Python 标准库实现的轻量 HTTP 文件共享服务器：浏览器打开即可浏览、下载、上传文件/文件夹，并可删除远程文件或目录，同时实时生成 `dirtree.txt` 目录树与文件清单。**无需安装任何第三方依赖**。

## 目录结构

```text
HTTP_SERVER.py          # 命令行入口，保留旧版公共符号
config.json             # 服务配置（可编辑，命令行参数优先级更高）
http_server/
  __init__.py           # 包导出与兼容接口
  version.py            # 版本号与作者
  config.py             # 配置加载与校验
  utils.py              # 路径安全、文件名解码、大小格式化
  dirtree.py            # 目录树与文件清单生成/原子写入
  multipart.py          # multipart/form-data 流式解析
  web_ui.py             # 目录列表页与上传结果页渲染
  handler.py            # MyHTTPRequestHandler 请求处理
  server.py             # 参数解析、信号处理、启动逻辑
tests/
  test_http_server.py   # 标准库 unittest 回归测试
_config.yml             # GitHub Pages 主题配置（Jekyll）
Hello/、测试目录/        # 示例共享目录
```

## 环境要求与安装

- Python **3.7 或以上**（仅使用标准库；Python 2 已停止支持）
- 支持 Windows、Linux、macOS

```shell
git clone https://github.com/JevenM/HTTP_SERVER.git
cd HTTP_SERVER
```

也可以直接下载仓库压缩包，无需 `pip install`。

## 启动

服务默认共享 `config.json` 中 `directory` 指定的目录（未找到配置文件时为**当前工作目录**），默认端口 `1234`，并监听所有网卡：

```shell
python HTTP_SERVER.py
```

指定端口（兼容旧版位置参数）：

```shell
python HTTP_SERVER.py 8000
```

指定共享目录（推荐用于局域网共享其他文件夹）：

```shell
python HTTP_SERVER.py --directory D:/share 8000
```

仅允许本机访问（不开放给局域网其他电脑）：

```shell
python HTTP_SERVER.py --host 127.0.0.1 8000
```

> 若未指定 `--directory`，且自动加载了项目根目录的 `config.json`，其中的 `"directory": "."` 会按配置文件所在目录解析，即共享仓库目录；要让其他电脑访问别的文件夹，请使用 `--directory <绝对路径>`，或在目标目录放置 `config.json` / 用 `--config <路径>` 指定。

查看版本与全部参数：

```shell
python HTTP_SERVER.py --version
python HTTP_SERVER.py --help
```

Linux/macOS 后台运行（日志写入 `HTTP_SERVER.log`）：

```shell
nohup python3 HTTP_SERVER.py 8000 >> HTTP_SERVER.log 2>&1 &
```

启动后终端会打印**共享目录**、**本机访问**与**局域网访问**地址：

```text
共享目录: D:\share
Serving HTTP on: 0.0.0.0, port: 1234 ...
本机访问: http://127.0.0.1:1234/
局域网访问（其他电脑请打开以下地址）:
  http://10.130.167.187:1234/
按 Ctrl+C 停止服务。
```

终端输出中的 `共享目录` 即为实际对外暴露的根目录；其他电脑请使用「局域网访问」中的地址（详见下一节）。

> 若端口被占用或端口超出 1~65535，程序会输出明确错误并以非零状态退出，不会抛出未捕获异常。

## 局域网共享：让其他电脑访问同一个文件夹

默认配置即监听所有网卡（`host: ""`），不需要额外部署，只要在同一局域网内，其他电脑用浏览器就能访问服务器电脑上的同一个共享目录，并实时看到彼此的上传、下载与删除结果。

### 1. 网络前提

- 服务器电脑与其他电脑处于**同一局域网 / 同一网段**（例如同为 `192.168.1.x` 或 `10.130.x.x`），能互相 ping 通。
- 公司或酒店网络若开启了「AP 隔离 / 访客网络 / 客户端隔离」，设备之间无法互访，需关闭隔离或改用普通内网。
- 服务器电脑保持开机、服务保持运行，且启动账户对共享目录有读写权限。
- **不要**设置 `--host 127.0.0.1` 或在 `config.json` 中把 `host` 设为 `127.0.0.1`，否则只允许本机访问。

### 2. 启动并公布地址

```shell
# 共享 D:/share，端口 1234；默认监听所有网卡，允许局域网访问
python HTTP_SERVER.py --directory D:/share 1234
```

启动横幅会自动探测并按优先级列出可用局域网 IP（默认路由出口 IP 优先，排除回环与 `169.254.x.x` 链路本地地址）。把其中与其他电脑同网段的地址发给对方即可，例如 `http://10.130.167.187:1234/`。

如需固定配置，可编辑 `config.json`（`--config` 可指定其他路径）：

```json
{
  "host": "",
  "advertise_host": "",
  "port": 1234,
  "directory": "D:/share"
}
```

- `directory` 建议写绝对路径；相对路径按配置文件所在目录解析。
- `advertise_host` 默认留空自动探测；当电脑同时有 VPN、VMware/Hyper-V 虚拟网卡，导致自动选错 IP 时，手动填入实际局域网 IP（如 `"10.130.167.187"`），它会同时写入启动提示与 `dirtree.txt` 首行。命令行可用 `--advertise-host 10.130.167.187` 临时覆盖。

### 3. 查询本机局域网 IP（备用）

| 系统 | 命令 / 位置 | 说明 |
| --- | --- | --- |
| Windows | `ipconfig` | 查看「以太网适配器」或「无线局域网适配器 WLAN」的 `IPv4 地址`；忽略 `127.0.0.1`、`169.254.x.x` 以及 VMware / VirtualBox / vEthernet 虚拟网卡地址 |
| Linux | `ip -4 addr` 或 `hostname -I` | 取连接路由器/交换机的那块网卡地址 |
| macOS | `ipconfig getifaddr en0` 或「系统设置 → 网络」 | Wi-Fi 常为 `en0` / `en1` |

### 4. 放行防火墙（通常只需首次）

**Windows**：首次启动若弹出「Windows 安全中心」网络访问提示，勾选**专用网络**并点击**允许访问**。若已误点「拒绝」，以管理员身份打开 PowerShell 执行：

```powershell
New-NetFirewallRule -DisplayName "HTTP_SERVER 1234" -Direction Inbound -LocalPort 1234 -Protocol TCP -Action Allow
```

或管理员 CMD：

```cmd
netsh advfirewall firewall add rule name="HTTP_SERVER 1234" dir=in action=allow protocol=TCP localport=1234
```

> Windows 当前网络若被识别为「公用网络」，建议切换为「专用网络」，或确认入站规则已覆盖公用网络配置文件。端口不是 `1234` 时替换命令中的端口号。

**Linux（ufw）**：`sudo ufw allow 1234/tcp`
**Linux（firewalld）**：`sudo firewall-cmd --permanent --add-port=1234/tcp && sudo firewall-cmd --reload`
**macOS**：「系统设置 → 网络 → 防火墙」中允许 Python 入站连接；或先临时关闭防火墙验证连通性。

### 5. 在其他电脑上访问与协同使用

1. 浏览器打开 `http://<服务器局域网IP>:<端口>/`，例如 `http://10.130.167.187:1234/`；命令行测试连通性可用 `curl -I http://10.130.167.187:1234/`。
2. 页面底部「当前访问」会显示实际连接的 `IP:端口`，方便核对是否连到了正确的服务。
3. 所有电脑读写的是**同一个共享目录**：
   - 浏览、排序、筛选、进入子目录；点「下载」保存文件，点「打包下载」获取目录 ZIP；
   - 在任意子目录上传文件/文件夹，文件会写入服务器对应子目录；
   - 删除立即生效且不可恢复，多人协作前建议先约定规则。
4. 服务采用**多线程**处理请求，多人同时上传或下载不会互相阻塞；`dirtree.txt` 首行与页面「下载目录树」也会使用探测到的局域网地址（或 `advertise_host`）。

### 6. 常见问题排查

| 现象 | 可能原因 | 排查与处理 |
| --- | --- | --- |
| 其他电脑打不开页面 | 防火墙未放行 / 只监听了 `127.0.0.1` / 端口写错 | 按上节放行端口；确认启动横幅为 `Serving HTTP on: 0.0.0.0`；核对 `IP:端口` |
| 能 ping 通 IP 但连不上端口 | 防火墙拦截、公司网络 AP 隔离 | Windows：`netstat -ano \| findstr :1234`；Linux：`ss -ltnp \| grep 1234`；仍不通则联系网管 |
| 启动报「地址已被占用」 | 端口冲突 | 换一个端口，例如 `python HTTP_SERVER.py 8000` |
| `dirtree.txt` 首行地址不对 | 多网卡 / VPN 导致自动选错 | 加 `--advertise-host <实际局域网IP>`，或写入 `config.json` 的 `advertise_host` |
| 本机 IP 为 `169.254.x.x` | 未从 DHCP 拿到地址 | 重连 Wi-Fi / 检查网线，确认已接入局域网 |
| 上传被拒绝 | 含 `..`、隐藏项或受保护名称；超过 `max_upload_bytes` | 按结果页提示修改文件名或配置上限 |
| 页面能打开但写入失败 | 运行账户对共享目录无写权限 | 换用有读写权限的账户或共享目录启动 |
| 目录 ZIP 下载等待较久 | 目录较大需要实时压缩 | 可先进入子目录分批打包；ZIP 自动跳过隐藏项与符号链接 |

## 配置项

优先顺序：**命令行参数 > 当前目录的 `config.json` > 项目根目录的 `config.json` > 内置默认值**。可用 `--config <路径>` 显式指定配置文件。

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `host` | `""` | 监听地址，`""` 表示监听所有网卡（局域网可访问）；仅本机访问可设为 `127.0.0.1` |
| `advertise_host` | `""` | 对外公布的 IPv4/主机名，写入 `dirtree.txt` 首行与启动提示；留空时自动探测局域网 IP，多网卡不准时手动指定（命令行 `--advertise-host`） |
| `port` | `1234` | 监听端口（1~65535），命令行位置参数可覆盖 |
| `directory` | `"."` | 共享根目录，相对路径按配置文件所在目录解析；`--directory` 可覆盖 |
| `tree_file` | `"dirtree.txt"` | 目录树文件名，必须是纯文件名且不以 `.` 开头 |
| `hidden_names` | `["HTTP_SERVER.py", "_config.yml", "config.json", "http_server"]` | 页面与目录树中不展示的名称 |
| `protected_names` | `["HTTP_SERVER.py", "_config.yml", "config.json", "http_server"]` | 禁止上传覆盖或删除的名称 |
| `show_hidden` | `false` | 设为 `true` 时显示以 `.` 开头的隐藏文件和目录 |
| `max_upload_bytes` | `0` | 单次上传请求体大小上限（字节），`0` 表示不限制 |

`_config.yml` 仅用于 GitHub Pages 主题设置，与服务器运行配置无关。

## 主要功能与日常操作

### 浏览与下载

- 访问根目录或任意子目录，页面采用**左右分栏**：左侧为上传区（长列表滚动时保持吸顶可见），右侧为文件列表，减少上下反复跳转；窗口宽度小于 980px 时自动回退为上下堆叠。
- 文件列表展示 `path / type / size / modify time / operation` 五列信息，支持点击表头排序、按名称筛选、面包屑导航、返回上级与刷新；界面随系统自动适配浅色/深色主题。
- **显式下载**：每行操作列提供「下载」按钮（`GET /download/<相对路径>`，强制浏览器以附件保存，含中文文件名），目录提供「打包下载」按钮，将整个目录压缩为 ZIP 下载；进入子目录后顶部另有「打包下载本目录」。
- 点击文件名称仍保持原有行为（浏览器预览或下载）；ZIP 打包自动跳过隐藏项与符号链接。
- 若目录内存在 `index.html` 或 `index.htm`，优先显示该文件而非目录列表。
- 以 `.` 开头的文件/目录以及 `hidden_names` 中的名称不会展示。

### 上传文件与文件夹

1. 进入目标目录后，在「上传」区域选择模式：
   - **上传文件**：可一次多选任意类型文件；
   - **上传文件夹（含子目录）**：选择整个文件夹，自动保留内部相对目录结构。
2. 支持直接拖拽文件或文件夹到虚线框；已选文件会列出清单与总大小，点击「开始上传」提交。
3. 文件会保存到**当前所在目录**（页面显式标注「上传至 /xxx/」），结果页显示每个文件的成功/失败明细，点击 `back` 返回原目录。
4. 同名文件不会被覆盖，会自动在文件名末尾追加 `_`（例如 `a.txt` → `a.txt_`）。

> 上传接口保持旧版约定：`POST` 到当前目录 URL + `multipart/form-data`，文件字段名为 `file`，支持一次提交多个分段；兼容分段头中额外携带 `Content-Length` / `Content-Type`（如 okhttp 客户端）以及 `Transfer-Encoding: chunked`。

### 删除

- 点击列表中的「删除」按钮会弹出二次确认，确认后删除文件或目录并自动跳转回根目录。
- 接口为 `GET /delete/<相对路径>`，成功返回 `302 Location: /`。
- 只允许删除共享根目录内的目标；`protected_names`、隐藏项以及越界路径（如 `..`、盘符绝对路径）会被拒绝并返回 403/404。

### 目录树与文件清单

- 每次访问根目录 `/` 或完成上传后，服务会自动重写 `dirtree.txt`（原子替换，避免读到半截内容）。
- 页面顶部「下载目录树」或访问 `/dirtree.txt` 可查看/下载，内容包含两部分：
  1. 以 `|____` / `|    ` 缩进表示的目录树（含文件大小）；
  2. `File Path / File Size / File Modify Time` 制表符分隔的文件清单。
- 首行地址为探测到的局域网 IP（或 `advertise_host`）与实际监听端口，不再硬编码 `8000`。

## 命令行 / 自动化脚本接口（Linux / macOS / Windows）

无需额外安装客户端，直接用 `curl` 即可完成上传、下载、列举与删除。下例中 `BASE=http://192.168.1.10:1234` 替换成实际服务器地址。

### 上传

```shell
# 1) multipart 上传（兼容浏览器同一接口，可一次传多个文件；目标目录需已存在）
curl -f -F "file=@/path/to/report.txt" "$BASE/"
curl -f -F "file=@a.txt" -F "file=@b.png" "$BASE/logs/"

# 2) PUT 单文件直传（curl -T，最适合自动化脚本；父目录不存在会自动创建）
curl -f -T ./report.txt "$BASE/logs/report.txt"

# 3) 标准输入 / 管道上传（chunked，无需 Content-Length）
cat ./report.txt | curl -f -T - "$BASE/logs/report.txt"
gzip -c big.log | curl -f -T - "$BASE/logs/big.log.gz"

# 4) 覆盖同名文件（默认不覆盖，自动追加 "_"；加 ?overwrite=1 或 -H "X-Overwrite: 1" 才会替换）
curl -f -T ./report.txt "$BASE/logs/report.txt?overwrite=1"
curl -f -F "file=@a.txt" "$BASE/logs/?overwrite=1"
```

### 下载

```shell
# 原样下载文件（保持原文件名）
curl -f -O "$BASE/logs/report.txt"
# 指定本地文件名 / 强制以附件形式下载
curl -f -o ./report.txt "$BASE/download/logs/report.txt"
# 整个目录打包为 ZIP
curl -f -o logs.zip "$BASE/download/logs"
# 下载目录树与文件清单
curl -f -o dirtree.txt "$BASE/dirtree.txt"
```

### 列举与删除

```shell
# JSON 目录清单（含文件名、大小、修改时间、下载链接）
curl -fsS "$BASE/api/list"
curl -fsS "$BASE/api/list?path=logs"

# 删除文件 / 目录（REST DELETE 或旧版 GET /delete/）
curl -fsS -X DELETE "$BASE/logs/report.txt"
curl -fsS "$BASE/delete/logs/report.txt?format=json"
```

### 脚本友好 JSON 响应

上传请求加上 `Accept: application/json` 或 `?format=json` 时，返回 JSON 而非 HTML 页面，便于脚本解析：

```shell
curl -fsS -H "Accept: application/json" -F "file=@a.txt" "$BASE/logs/"
# {"success": true, "status": 200, "messages": [...], "files": [{"filename": "a.txt", "saved_as": "logs/a.txt", "size": 11}]}

curl -fsS -T ./report.txt "$BASE/logs/report.txt?overwrite=1"
# {"success": true, "path": "logs/report.txt", "saved_as": "logs/report.txt", "size": 11, "overwritten": true}
```

> 建议脚本使用 `curl -f`（失败时返回非零退出码），并解析 JSON 中的 `success` / `saved_as` 字段；`PUT` 新建成功返回 `201`，覆盖返回 `200`。multipart 上传要求目标目录已存在（与浏览器一致），`PUT` 会自动创建父目录。路径校验、隐藏项与 `protected_names` 保护规则对命令行接口同样生效。

## 安全说明

本服务**没有用户认证与传输加密**，请仅在可信局域网或受控环境中使用，不要直接暴露到公网。局域网内任何能访问该端口的设备都可以上传、下载和删除共享目录中的文件。

- 默认监听所有网卡以便局域网访问；仅本机使用时建议 `--host 127.0.0.1`。
- 如需跨网段使用，应由网络管理员配置受控的端口映射或 VPN，不要直接把端口暴露到公网。
- 删除操作不可恢复；服务器自身代码与配置文件已加入 `protected_names`，避免误删。
- 上传/下载路径均限制在共享根目录内，拒绝 `..`、盘符与绝对路径；`dirtree.txt` 已从版本控制中排除（见 `.gitignore`）。

## 兼容性与行为变更

- 保留 `python HTTP_SERVER.py [port]` 启动方式，以及 `MyHTTPRequestHandler`、`translate_path`、`bytes_conversion`、`isWondows`、`signal_handler`、`main` 等公共符号和旧版方法名。
- 上传、删除、目录树文本与 HTTP 状态码沿用旧版约定；主要差异见 [CHANGELOG.md](CHANGELOG.md)。
- 旧版 `0.6.0` 实际已使用 Python 3 专属语法，本次正式移除 Python 2 兼容分支。
- `server_version` 响应头随版本更新为 `simple_http_server/0.10.0`。

## 测试

```shell
python -m unittest discover -s tests -v
```

测试覆盖：公共符号兼容、路径安全、配置校验、GET/HEAD/301/404、中文与二进制文件上传、当前目录上传、嵌套目录上传、分段 Content-Length（okhttp 形态）、chunked 上传、重名与覆盖处理、文件与目录 ZIP 下载、PUT/DELETE/JSON 与 `/api/list` 命令行接口、异常与越界输入、删除与保护名单、前端关键元素与左右布局、`dirtree.txt` 格式与不累积、局域网 IP 探测与 `advertise_host`、启动横幅、并发请求与局域网 Referer。

## 参考资料

- <https://github.com/freelamb/simple_http_server>
- <https://blog.csdn.net/qq_38232598/article/details/121520894>
- <https://blog.csdn.net/qq_35038500/article/details/87943004>

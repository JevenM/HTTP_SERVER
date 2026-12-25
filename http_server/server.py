# -*- coding: utf-8 -*-
"""命令行入口与服务器启动逻辑。"""

import argparse
import signal
import sys
from http.server import ThreadingHTTPServer

from .config import ConfigError, load_config, with_overrides
from .handler import MyHTTPRequestHandler
from .utils import access_urls, local_ip
from .version import __version__


def signal_handler(signum, frame):
    """响应 SIGINT/SIGTERM，优雅退出。"""
    print("You choose to stop me.")
    sys.exit(0)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="HTTP_SERVER.py",
        description="简易 HTTP 文件共享服务器：支持局域网浏览、下载、上传文件/文件夹与删除。",
    )
    parser.add_argument("port", nargs="?", type=int, help="监听端口（覆盖配置文件，默认 1234）")
    parser.add_argument("--host", help="监听地址（默认 '' 表示所有网卡，允许局域网其他电脑访问）")
    parser.add_argument("--advertise-host",
                        help="对外公布的 IP/主机名（写入 dirtree.txt 首行与启动提示；多网卡时可手动指定）")
    parser.add_argument("--directory", help="共享根目录（默认当前工作目录）")
    parser.add_argument("--config", help="配置文件路径（默认自动查找 config.json）")
    parser.add_argument("--version", action="version", version="simple_http_server/" + __version__)
    return parser


def create_server(config, handler_cls=MyHTTPRequestHandler):
    """按配置创建多线程 HTTP 服务并挂载运行配置。"""
    httpd = ThreadingHTTPServer((config.host, config.port), handler_cls)
    httpd.daemon_threads = True
    httpd.server_config = config
    httpd.advertise_ip = config.advertise_host or local_ip()
    return httpd


def print_startup_info(config, port, config_path=None):
    """打印启动信息、本机与局域网访问地址及必要的排障提示。"""
    print("server_version: " + MyHTTPRequestHandler.server_version +
          ", python_version: " + MyHTTPRequestHandler.sys_version, flush=True)
    print("共享目录: %s" % config.directory, flush=True)
    if config_path:
        print("配置文件: %s" % config_path, flush=True)
    print("Serving HTTP on: %s, port: %s ..." % (config.host or "0.0.0.0", port), flush=True)
    local_url, lan_urls = access_urls(port, config.advertise_host)
    print("本机访问: %s" % local_url, flush=True)
    if config.host in ("127.0.0.1", "::1", "localhost"):
        print("提示: 当前只监听 %s，局域网其他电脑无法访问；"
              "如需共享请去掉 --host 127.0.0.1（默认监听所有网卡）。" % config.host, flush=True)
    elif lan_urls:
        print("局域网访问（其他电脑请打开以下地址）:", flush=True)
        for url in lan_urls:
            print("  %s" % url, flush=True)
        if config.advertise_host:
            print("对外地址已手动指定为 %s（dirtree.txt 首行使用此地址）。" % config.advertise_host,
                  flush=True)
        else:
            print("多网卡环境下若地址不对，可用 --advertise-host 手动指定。", flush=True)
    else:
        print("未探测到局域网 IP；如其他电脑无法访问，请检查网络连接，"
              "或用 --advertise-host 指定本机局域网 IP。", flush=True)
    print("按 Ctrl+C 停止服务。", flush=True)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config, config_path = load_config(args.config)
        config = with_overrides(config, host=args.host, advertise_host=args.advertise_host,
                                port=args.port, directory=args.directory)
    except ConfigError as exc:
        parser.error(str(exc))

    try:
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    except ValueError:
        # 非主线程调用时忽略信号注册（例如嵌入式测试场景）
        pass

    try:
        httpd = create_server(config)
    except OSError as exc:
        print("启动服务失败（地址 %s:%s）：%s" % (config.host or "0.0.0.0", config.port, exc),
              file=sys.stderr)
        return 1

    host, port = httpd.socket.getsockname()[:2]
    print_startup_info(config, port, config_path)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("You choose to stop me.")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

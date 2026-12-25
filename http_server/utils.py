# -*- coding: utf-8 -*-
"""路径处理、文件名解码与通用工具函数。"""

import ipaddress
import os
import platform
import posixpath
import re
import socket
import time
from functools import lru_cache
from urllib.parse import unquote

_HEX_ESCAPE_RE = re.compile(r"((?:\\x[0-9a-fA-F]{2})+)")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

_SIZE_SYMBOLS = ("K", "M", "G", "T", "P", "E", "Z", "Y")
_SIZE_PREFIX = {symbol: 1 << (index + 1) * 10 for index, symbol in enumerate(_SIZE_SYMBOLS)}


def is_windows():
    """判断当前运行平台是否为 Windows。"""
    return platform.system() == "Windows"


def isWondows():
    """兼容旧版命名的平台判断函数。"""
    return is_windows()


# TEST-NET-1 及公共 DNS 仅用于 UDP connect 触发路由选择，不会真正发送数据包
_ROUTE_PROBE_TARGETS = ("192.0.2.1", "8.8.8.8", "1.1.1.1")


def _is_usable_ipv4(text):
    try:
        addr = ipaddress.IPv4Address(text)
    except (ipaddress.AddressValueError, ValueError):
        return False
    return not (addr.is_loopback or addr.is_link_local or addr.is_unspecified
                or addr.is_multicast or addr.is_reserved)


def _default_route_ip():
    """通过 UDP 连接探测默认路由对应的本机出口 IP，不产生实际流量。"""
    for target in _ROUTE_PROBE_TARGETS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect((target, 80))
            ip = sock.getsockname()[0]
        except OSError:
            continue
        finally:
            sock.close()
        if _is_usable_ipv4(ip):
            return ip
    return None


def _score_ip(ip, route_ip):
    """给候选 IP 打分：默认路由与私有网段优先，虚拟网卡常见的 .1/.254 降权。"""
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return -100
    score = 100 if ip == route_ip else 0
    if addr.is_private:
        score += 40
        if ip.startswith("192.168."):
            score += 6
        elif ip.startswith("10."):
            score += 4
        elif ip.startswith("172."):
            score += 2
    else:
        score -= 20
    if addr in ipaddress.ip_network("100.64.0.0/10"):
        score -= 15
    if addr.packed[-1] in (1, 254):
        score -= 8
    return score


@lru_cache(maxsize=1)
def detect_lan_ips():
    """探测可用于局域网访问的 IPv4 地址，按推荐优先级排序（进程内缓存）。"""
    route_ip = _default_route_ip()
    candidates = set()
    if route_ip:
        candidates.add(route_ip)
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        infos = []
    for info in infos:
        try:
            ip = info[4][0]
        except (IndexError, TypeError):
            continue
        if _is_usable_ipv4(ip):
            candidates.add(ip)
    if not candidates:
        return ()
    return tuple(sorted(candidates, key=lambda ip: (-_score_ip(ip, route_ip), ip)))


def lan_ips():
    """返回按推荐顺序排列的局域网 IPv4 地址列表（排除回环与链路本地地址）。"""
    return list(detect_lan_ips())


def local_ip():
    """获取最可能用于局域网访问的 IPv4，探测失败时安全回退到 127.0.0.1。"""
    ips = lan_ips()
    return ips[0] if ips else "127.0.0.1"


def access_urls(port, advertise_host=""):
    """返回 ``(本机访问 URL, 局域网访问 URL 列表)``。"""
    local = "http://127.0.0.1:%s/" % port
    if advertise_host:
        return local, ["http://%s:%s/" % (advertise_host, port)]
    urls = []
    for ip in lan_ips():
        url = "http://%s:%s/" % (ip, port)
        if url not in urls:
            urls.append(url)
    return local, urls


def decode_escaped_hex(var):
    """把 ``\\xe4\\xb8\\xad`` 形式的十六进制转义还原为 UTF-8 文本。

    旧版用 ``str(bytes)`` 解析 multipart 头部，中文文件名会变成 ``\\xNN`` 文本；
    本函数保留该解码能力，并修复转义数量不足时的死循环/未定义变量问题。
    """
    if not isinstance(var, str) or "\\x" not in var:
        return var

    def _replace(match):
        try:
            return bytes.fromhex(match.group(0).replace("\\x", "")).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return match.group(0)

    return _HEX_ESCAPE_RE.sub(_replace, var)


def safe_relative_path(raw, allow_absolute=False):
    """把用户提供的路径规范化为安全的相对 POSIX 路径。

    返回 ``None`` 表示路径非法（绝对路径、盘符、``..`` 越界、NUL/控制字符等）。
    """
    if not isinstance(raw, str) or not raw:
        return None
    if "\x00" in raw or _CONTROL_CHARS_RE.search(raw):
        return None

    normalized = raw.replace("\\", "/")
    if not allow_absolute and normalized.startswith("/"):
        return None
    if os.path.splitdrive(normalized)[0]:
        return None

    parts = []
    for part in normalized.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            return None
        parts.append(part)
    return "/".join(parts) if parts else None


def translate_path(path, root=None):
    """将 URL 的 ``/`` 分隔路径转换为本地文件路径，且限制在 root 内。

    兼容旧版 ``translate_path(path)`` 单参数签名（默认 root 为当前工作目录）。
    """
    base = os.path.abspath(str(root) if root is not None else os.getcwd())
    clean = unquote(path.split("?", 1)[0].split("#", 1)[0]).replace("\\", "/")
    clean = posixpath.normpath(clean)
    result = base
    for word in filter(None, clean.split("/")):
        _, word = os.path.splitdrive(word)
        _, word = os.path.split(word)
        if word in (os.curdir, os.pardir, ""):
            continue
        candidate = os.path.join(result, word)
        # 防御性检查：规范化后仍不得跳出共享根目录
        if os.path.commonpath([base, os.path.abspath(candidate)]) != base:
            continue
        result = candidate
    return result


def bytes_conversion(file_path, total_size=-1):
    """计算文件大小并动态转换为 K/M/G 等单位，格式与旧版一致。"""
    if total_size == -1:
        try:
            number = os.path.getsize(file_path)
        except OSError:
            number = 0
    else:
        number = total_size
    for symbol in reversed(_SIZE_SYMBOLS):
        if int(number) >= _SIZE_PREFIX[symbol]:
            return "%.2f%s" % (float(number) / _SIZE_PREFIX[symbol], symbol)
    return "%sB" % number


def format_mtime(timestamp):
    """格式化文件修改时间。"""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))


def has_hidden_component(relative_path):
    """判断相对路径中是否包含以 '.' 开头的隐藏项。"""
    return any(part.startswith(".") for part in relative_path.replace("\\", "/").split("/") if part)


def relative_to_root(full_path, root):
    """返回相对共享根目录的 POSIX 路径；越界时返回 None。"""
    try:
        rel = os.path.relpath(full_path, root)
    except ValueError:
        return None
    if rel == "." or rel.startswith(".." + os.sep) or rel == ".." or os.path.isabs(rel):
        return None
    return rel.replace("\\", "/")

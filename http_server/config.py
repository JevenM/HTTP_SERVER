# -*- coding: utf-8 -*-
"""服务配置加载与校验。

配置优先级：命令行参数 > 当前目录 config.json > 项目根目录 config.json > 内置默认值。
"""

import ipaddress
import json
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

# 目录中不展示的服务器自身文件/目录（避免误删除导致服务不可用）
DEFAULT_HIDDEN_NAMES = frozenset({
    "HTTP_SERVER.py",
    "_config.yml",
    "config.json",
    "http_server",
})

# 禁止通过 /delete/ 删除的服务器自身文件/目录
DEFAULT_PROTECTED_NAMES = frozenset({
    "HTTP_SERVER.py",
    "_config.yml",
    "config.json",
    "http_server",
})

CONFIG_FILENAME = "config.json"
_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


def _is_ipv4(text):
    try:
        ipaddress.IPv4Address(text)
        return True
    except ValueError:
        return False


class ConfigError(ValueError):
    """配置内容或取值不合法。"""


@dataclass(frozen=True)
class ServerConfig:
    """服务运行配置。"""

    host: str = ""
    advertise_host: str = ""
    port: int = 1234
    directory: Path = field(default_factory=Path.cwd)
    tree_file: str = "dirtree.txt"
    hidden_names: frozenset = field(default_factory=lambda: DEFAULT_HIDDEN_NAMES)
    protected_names: frozenset = field(default_factory=lambda: DEFAULT_PROTECTED_NAMES)
    show_hidden: bool = False
    max_upload_bytes: int = 0  # 0 表示不限制

    def __post_init__(self):
        if not isinstance(self.port, int) or isinstance(self.port, bool) or not (1 <= self.port <= 65535):
            raise ConfigError("port 必须是 1~65535 之间的整数，当前值：%r" % (self.port,))
        if not isinstance(self.host, str):
            raise ConfigError("host 必须是字符串")
        if not isinstance(self.advertise_host, str):
            raise ConfigError("advertise_host 必须是字符串")
        adv = self.advertise_host.strip()
        if adv and not (_HOSTNAME_RE.match(adv) or _is_ipv4(adv)):
            raise ConfigError("advertise_host 必须是 IPv4 地址或主机名，不能包含协议、端口或路径：%r"
                              % self.advertise_host)
        object.__setattr__(self, "advertise_host", adv)
        if not isinstance(self.tree_file, str) or not self.tree_file:
            raise ConfigError("tree_file 不能为空")
        if os.path.basename(self.tree_file) != self.tree_file or self.tree_file in (".", ".."):
            raise ConfigError("tree_file 必须是纯文件名，不能包含路径分隔符：%r" % (self.tree_file,))
        if self.tree_file.startswith("."):
            raise ConfigError("tree_file 不能以 '.' 开头（默认隐藏文件不展示）")
        if (not isinstance(self.max_upload_bytes, int) or isinstance(self.max_upload_bytes, bool)
                or self.max_upload_bytes < 0):
            raise ConfigError("max_upload_bytes 必须是非负整数")
        directory = Path(self.directory)
        if not directory.is_dir():
            raise ConfigError("共享目录不存在或不是目录：%s" % directory)
        object.__setattr__(self, "directory", directory.resolve())
        object.__setattr__(self, "hidden_names", frozenset(self.hidden_names))
        object.__setattr__(self, "protected_names", frozenset(self.protected_names))

    @property
    def tree_path(self):
        return self.directory / self.tree_file

    def is_hidden(self, name):
        if not self.show_hidden and name.startswith("."):
            return True
        return name in self.hidden_names

    def is_protected(self, rel_path):
        parts = Path(rel_path.replace("\\", "/")).parts
        return any(part in self.protected_names for part in parts)


def default_config_path():
    """按优先级查找默认配置文件，不存在时返回 None。"""
    candidates = (
        Path.cwd() / CONFIG_FILENAME,
        Path(__file__).resolve().parent.parent / CONFIG_FILENAME,
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def load_config(path=None):
    """加载配置文件；path 为 None 时自动查找默认位置。

    返回 ``(ServerConfig, config_path_or_none)``。
    """
    config_path = Path(path) if path else default_config_path()
    if config_path is None:
        return ServerConfig(), None

    try:
        with config_path.open("r", encoding="utf-8") as fp:
            raw = json.load(fp)
    except OSError as exc:
        raise ConfigError("读取配置文件失败 %s：%s" % (config_path, exc))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ConfigError("配置文件不是合法 JSON（%s）：%s" % (config_path, exc))

    if not isinstance(raw, dict):
        raise ConfigError("配置文件顶层必须是 JSON 对象：%s" % config_path)

    unknown = set(raw) - set(ServerConfig.__dataclass_fields__)
    if unknown:
        raise ConfigError("配置文件包含未知项：%s" % ", ".join(sorted(unknown)))

    values = dict(raw)
    if "directory" in values:
        values["directory"] = (config_path.parent / str(values["directory"]))
    for key in ("hidden_names", "protected_names"):
        if key in values:
            value = values[key]
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise ConfigError("%s 必须是字符串数组" % key)
            values[key] = frozenset(value)

    return ServerConfig(**values), config_path


def with_overrides(config, *, host=None, advertise_host=None, port=None, directory=None):
    """将命令行覆盖项应用到配置上。"""
    overrides = {}
    if host is not None:
        overrides["host"] = host
    if advertise_host is not None:
        overrides["advertise_host"] = advertise_host
    if port is not None:
        overrides["port"] = port
    if directory is not None:
        overrides["directory"] = Path(directory)
    return replace(config, **overrides) if overrides else config

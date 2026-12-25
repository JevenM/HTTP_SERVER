# -*- coding: utf-8 -*-
"""HTTP 文件共享服务器。

对外保持与旧版 ``HTTP_SERVER.py`` 兼容的公共符号与接口。
"""
from http.server import HTTPServer

from .config import DEFAULT_HIDDEN_NAMES, DEFAULT_PROTECTED_NAMES, ServerConfig, load_config
from .handler import MyHTTPRequestHandler
from .server import main, signal_handler
from .utils import bytes_conversion, isWondows, is_windows, translate_path
from .version import __author__, __version__

__all__ = ["MyHTTPRequestHandler"]

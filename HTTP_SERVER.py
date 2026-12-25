#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTTP 文件共享服务器入口。

用法：
    python HTTP_SERVER.py [port]
    python HTTP_SERVER.py --directory /path/to/share [port]
    python HTTP_SERVER.py --advertise-host 192.168.1.10 --directory D:/share 1234

实现已拆分到 http_server/ 包，本文件保留原有入口与公共符号以维持兼容。
"""

import os
import sys

_PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
if _PACKAGE_DIR not in sys.path:
    sys.path.insert(0, _PACKAGE_DIR)

from http_server import (  # noqa: E402
    HTTPServer,
    MyHTTPRequestHandler,
    __author__,
    __version__,
    bytes_conversion,
    isWondows,
    is_windows,
    main,
    signal_handler,
    translate_path,
)

__all__ = ["MyHTTPRequestHandler"]


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""支持 ``python -m http_server`` 启动。"""

import sys

from .server import main

if __name__ == "__main__":
    sys.exit(main())

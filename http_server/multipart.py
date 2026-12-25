# -*- coding: utf-8 -*-
"""multipart/form-data 流式解析（仅依赖标准库）。"""

import email
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass

_FILENAME_RE = re.compile(r'filename="([^"]*)"', re.IGNORECASE)


class MultipartError(ValueError):
    """请求体不是合法的 multipart/form-data 数据。"""


@dataclass
class UploadPart:
    """解析出的单个上传文件。"""

    filename: str
    data: object


def parse_boundary(content_type):
    """从 Content-Type 中提取 boundary。"""
    if not content_type:
        raise MultipartError("缺少 Content-Type 请求头")
    msg = email.message.Message()
    msg["content-type"] = content_type
    if msg.get_content_type() != "multipart/form-data":
        raise MultipartError("Content-Type 必须是 multipart/form-data")
    boundary = msg.get_param("boundary")
    if not boundary or len(boundary) > 200:
        raise MultipartError("缺少合法的 boundary 参数")
    return boundary.encode("ascii", "ignore")


def _parse_disposition(header_lines):
    """解析 Content-Disposition，返回 (name, filename)。"""
    raw = "".join(header_lines)
    try:
        msg = email.message_from_string(raw + "\n")
    except Exception:
        msg = None
    if msg is None:
        return None, None
    name = msg.get_param("name", header="content-disposition")
    filename = msg.get_param("filename", header="content-disposition")
    if filename is None:
        match = _FILENAME_RE.search(msg.get("content-disposition", ""))
        if match:
            filename = match.group(1)
    return name, filename


def _decode_header_line(line):
    try:
        return line.decode("utf-8")
    except UnicodeDecodeError:
        return line.decode("latin-1")


@contextmanager
def parse_multipart(rfile, content_type, content_length, max_bytes=0):
    """流式解析 multipart/form-data，产出 ``UploadPart`` 列表。

    文件内容超过 1 MiB 时自动落盘，避免大文件占满内存。
    ``max_bytes > 0`` 时限制整个请求体大小。
    """
    boundary = parse_boundary(content_type)
    try:
        remaining = int(content_length)
    except (TypeError, ValueError):
        raise MultipartError("缺少合法的 Content-Length 请求头")
    if remaining <= 0:
        raise MultipartError("上传内容为空")
    if max_bytes and remaining > max_bytes:
        raise MultipartError("上传内容超过大小限制（%d 字节）" % max_bytes)

    delimiter = b"--" + boundary
    parts = []

    def _read_line():
        nonlocal remaining
        if remaining <= 0:
            return b""
        # limit 设为 remaining，确保请求体末尾无换行时也能立即返回而不是阻塞等待
        line = rfile.readline(remaining)
        remaining -= len(line)
        return line

    try:
        # 跳过可选的 preamble，找到第一个 boundary
        line = _read_line()
        while line and not line.startswith(delimiter):
            line = _read_line()
        if not line:
            raise MultipartError("未找到 multipart boundary")

        while True:
            tail = line.rstrip(b"\r\n")
            if tail == delimiter + b"--":
                break
            if tail != delimiter:
                raise MultipartError("multipart boundary 格式错误")

            header_lines = []
            while True:
                header = _read_line()
                if not header or header in (b"\r\n", b"\n"):
                    break
                header_lines.append(_decode_header_line(header))
            if not header_lines:
                raise MultipartError("缺少 multipart 分段头")

            name, filename = _parse_disposition(header_lines)
            stream = tempfile.SpooledTemporaryFile(max_size=1024 * 1024) if (name == "file" and filename) else None
            if stream is not None:
                parts.append(UploadPart(filename, stream))

            while True:
                line = _read_line()
                if not line:
                    raise MultipartError("上传数据不完整，未找到结束 boundary")
                if line.startswith(delimiter) and line.rstrip(b"\r\n") in (delimiter, delimiter + b"--"):
                    if stream is not None:
                        # 分隔边界前的 CRLF 属于 multipart 分隔符，不属于文件内容
                        size = stream.tell()
                        if size >= 2:
                            stream.seek(size - 2)
                            if stream.read(2) == b"\r\n":
                                stream.truncate(size - 2)
                            stream.seek(0)
                        else:
                            stream.seek(0)
                    break
                if stream is not None:
                    stream.write(line)

        yield parts
    finally:
        for part in parts:
            part.data.close()

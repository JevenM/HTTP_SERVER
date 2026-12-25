# -*- coding: utf-8 -*-
"""multipart/form-data 与请求体流式解析（仅依赖标准库）。

兼容 RFC 7578 与常见 HTTP 客户端（如 okhttp）在 multipart 分段头中额外携带
``Content-Length`` / ``Content-Type`` 的写法，并支持 ``Transfer-Encoding: chunked``。
"""

import email
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass

_FILENAME_RE = re.compile(r'filename="([^"]*)"', re.IGNORECASE)
_CHUNK_SIZE = 64 * 1024


class MultipartError(ValueError):
    """请求体不是合法的 multipart/form-data 数据。"""


@dataclass
class UploadPart:
    """解析出的单个上传文件。"""

    filename: str
    data: object


class LimitedReader:
    """按 Content-Length 限制读取字节数的只读包装。"""

    def __init__(self, rfile, length):
        self.rfile = rfile
        self.remaining = length

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def readline(self, size=-1):
        if self.remaining <= 0:
            return b""
        if size is None or size < 0 or size > self.remaining:
            size = self.remaining
        line = self.rfile.readline(size)
        self.remaining -= len(line)
        return line

    def read(self, size=-1):
        if self.remaining <= 0:
            return b""
        if size is None or size < 0 or size > self.remaining:
            size = self.remaining
        data = self.rfile.read(size)
        self.remaining -= len(data)
        return data


def _decode_chunked_body(rfile, max_bytes=0):
    """解码 Transfer-Encoding: chunked 请求体，返回 (可读流, 总字节数)。"""
    tmp = tempfile.SpooledTemporaryFile(max_size=1024 * 1024)
    total = 0
    try:
        while True:
            line = rfile.readline(256)
            if not line:
                raise MultipartError("chunked 请求体不完整")
            size_text = line.split(b";", 1)[0].strip()
            try:
                size = int(size_text, 16)
            except ValueError:
                raise MultipartError("chunked 长度头非法")
            if size < 0:
                raise MultipartError("chunked 长度头非法")
            if size == 0:
                while True:
                    trailer = rfile.readline(8192)
                    if not trailer or trailer in (b"\r\n", b"\n"):
                        break
                break
            if max_bytes and total + size > max_bytes:
                raise MultipartError("上传内容超过大小限制（%d 字节）" % max_bytes)
            left = size
            while left > 0:
                chunk = rfile.read(min(left, _CHUNK_SIZE))
                if not chunk:
                    raise MultipartError("chunked 请求体被截断")
                tmp.write(chunk)
                left -= len(chunk)
                total += len(chunk)
            crlf = rfile.readline(4)
            if crlf not in (b"\r\n", b"\n"):
                raise MultipartError("chunked 分块缺少结尾 CRLF")
        tmp.seek(0)
        return tmp, total
    except Exception:
        tmp.close()
        raise


def read_request_body(rfile, headers, max_bytes=0):
    """读取请求体，返回 ``(可读流, 字节数)``，同时兼容 chunked 与 Content-Length。"""
    transfer_encoding = (headers.get("Transfer-Encoding") or "").lower()
    if "chunked" in transfer_encoding:
        return _decode_chunked_body(rfile, max_bytes)
    raw_length = headers.get("Content-Length")
    if raw_length is None:
        return LimitedReader(rfile, 0), 0
    try:
        length = int(str(raw_length).strip())
    except ValueError:
        raise MultipartError("缺少合法的 Content-Length 请求头")
    if length < 0:
        raise MultipartError("Content-Length 不能为负数")
    if max_bytes and length > max_bytes:
        raise MultipartError("上传内容超过大小限制（%d 字节）" % max_bytes)
    return LimitedReader(rfile, length), length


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


def _decode_header_line(line):
    try:
        return line.decode("utf-8")
    except UnicodeDecodeError:
        return line.decode("latin-1")


def _parse_part_headers(header_lines):
    """解析单个 multipart 分段的全部头部（允许 Content-Length / Content-Type 等）。"""
    raw = "".join(header_lines)
    try:
        return email.message_from_string(raw + "\n")
    except Exception:
        return None


def _parse_disposition(header_lines):
    """解析 Content-Disposition，返回 (name, filename)（兼容旧版调用）。"""
    msg = _parse_part_headers(header_lines)
    if msg is None:
        return None, None
    name = msg.get_param("name", header="content-disposition")
    filename = msg.get_param("filename", header="content-disposition")
    if filename is None:
        match = _FILENAME_RE.search(msg.get("content-disposition", ""))
        if match:
            filename = match.group(1)
    return name, filename


@contextmanager
def parse_multipart(rfile, content_type, content_length, max_bytes=0):
    """流式解析 multipart/form-data，产出 ``UploadPart`` 列表。

    文件内容超过 1 MiB 时自动落盘，避免大文件占满内存。
    若分段头声明了 ``Content-Length``，则按声明长度精确读取（兼容 okhttp 等客户端）；
    否则按 boundary 分隔读取。``max_bytes > 0`` 时限制整个请求体大小。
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

    def _read_exact(size, stream):
        nonlocal remaining
        if remaining < size:
            raise MultipartError("上传数据不完整，未找到结束 boundary")
        left = size
        while left > 0:
            chunk = rfile.read(min(left, _CHUNK_SIZE))
            if not chunk:
                raise MultipartError("上传数据不完整，未找到结束 boundary")
            if stream is not None:
                stream.write(chunk)
            left -= len(chunk)
            remaining -= len(chunk)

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

            msg = _parse_part_headers(header_lines)
            if msg is None:
                raise MultipartError("multipart 分段头格式错误")
            name = msg.get_param("name", header="content-disposition")
            filename = msg.get_param("filename", header="content-disposition")
            if filename is None:
                match = _FILENAME_RE.search(msg.get("content-disposition", ""))
                filename = match.group(1) if match else None

            part_length = None
            raw_part_length = msg.get("Content-Length")
            if raw_part_length is not None:
                try:
                    part_length = int(str(raw_part_length).strip())
                except ValueError:
                    raise MultipartError("multipart 分段 Content-Length 非法")
                if part_length < 0:
                    raise MultipartError("multipart 分段 Content-Length 不能为负数")

            stream = tempfile.SpooledTemporaryFile(max_size=1024 * 1024) if (name == "file" and filename) else None
            if stream is not None:
                parts.append(UploadPart(filename, stream))

            if part_length is not None:
                _read_exact(part_length, stream)
                if stream is not None:
                    stream.seek(0)
                sep = _read_line()
                if sep.rstrip(b"\r\n"):
                    raise MultipartError("multipart 分段 Content-Length 与实际内容不符")
                line = sep if sep.startswith(delimiter) else _read_line()
                if not (line.startswith(delimiter) and
                        line.rstrip(b"\r\n") in (delimiter, delimiter + b"--")):
                    raise MultipartError("multipart 分段 Content-Length 与实际内容不符")
                continue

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

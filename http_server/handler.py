# -*- coding: utf-8 -*-
"""HTTP 请求处理：GET/HEAD/POST、目录列表、上传、删除。"""

import mimetypes
import os
import posixpath
import shutil
import tempfile
import zipfile
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from urllib.parse import quote, unquote, urlsplit

from .config import ServerConfig
from .dirtree import build_tree, calculate_dir_size, get_all_files_list, write_dirtree
from .multipart import MultipartError, parse_multipart
from .utils import (
    bytes_conversion,
    decode_escaped_hex,
    format_mtime,
    has_hidden_component,
    local_ip,
    relative_to_root,
    safe_relative_path,
    translate_path,
)
from .version import __version__
from .web_ui import render_directory_listing, render_upload_result


class MyHTTPRequestHandler(BaseHTTPRequestHandler):
    """支持文件浏览/下载、多文件上传（含文件夹）与删除的请求处理器。"""

    server_version = "simple_http_server/" + __version__
    IPAddress = local_ip()
    treefile = "dirtree.txt"

    if not mimetypes.inited:
        mimetypes.init()
    extensions_map = mimetypes.types_map.copy()
    extensions_map.update({
        "": "application/octet-stream",
        ".py": "text/plain",
        ".c": "text/plain",
        ".h": "text/plain",
        ".txt": "text/plain",
    })

    def __init__(self, request, client_address, server):
        # 实例级状态，避免旧版类级列表在并发/多次请求间累积
        self.mylist = []
        self.myspace = ""
        self._last_upload_status = 200
        super().__init__(request, client_address, server)

    @property
    def config(self):
        return getattr(self.server, "server_config", None) or ServerConfig()

    @property
    def root(self):
        return str(self.config.directory)

    @property
    def tree_file(self):
        config = getattr(self.server, "server_config", None)
        return config.tree_file if config else self.treefile

    @property
    def port(self):
        try:
            return self.server.server_address[1]
        except (AttributeError, TypeError, IndexError):
            return self.config.port

    @property
    def advertise_ip(self):
        """对外公布的 IP/主机名：优先配置文件，其次服务端探测结果。"""
        server_ip = getattr(self.server, "advertise_ip", None)
        return server_ip or self.config.advertise_host or local_ip()

    @property
    def current_dir(self):
        """当前请求 URL 对应的本地目录（上传目标目录）。"""
        return translate_path(self.path, self.root)

    def _refresh_dirtree(self):
        try:
            write_dirtree(
                self.root,
                self.tree_file,
                self.advertise_ip,
                self.port,
                self.config.show_hidden,
            )
        except OSError as exc:
            print("warning: cannot write %s: %s" % (self.tree_file, exc))

    # ------------------------------------------------------------------
    # 兼容旧版的公共方法
    # ------------------------------------------------------------------

    def buildTree(self, url):
        """构建目录树并追加到 self.mylist（兼容旧版接口）。"""
        self.mylist.extend(build_tree(url, self.config.show_hidden))
        self.myspace = ""

    def getAllFilesList(self):
        """获取文件清单行列表（兼容旧版接口）。"""
        return get_all_files_list(translate_path(self.path, self.root), self.config.show_hidden)

    def calculate_dir_size(self, pathvar):
        """统计目录大小（兼容旧版接口）。"""
        return calculate_dir_size(pathvar, self.config.show_hidden)

    def writeList(self, url):
        """将目录树与文件清单写入指定文件（兼容旧版接口）。"""
        content = "".join([
            "http://%s:%s/ \n" % (self.advertise_ip, self.port),
            "directory tree\n",
            "".join(self.mylist),
            "\nFile Path\tFile Size\tFile Modify Time\n",
            "".join(self.getAllFilesList()),
        ])
        write_dirtree(self.root, url, self.advertise_ip, self.port,
                      self.config.show_hidden, content=content)
        self.mylist = []
        self.myspace = ""

    def str_to_chinese(self, var):
        """将 ``\\xNN`` 十六进制转义还原为中文（兼容旧版接口）。"""
        return decode_escaped_hex(var)

    def guess_type(self, path):
        """猜测文件的 MIME 类型（基于 extensions_map，兼容旧版行为）。"""
        _, ext = posixpath.splitext(path)
        return self.extensions_map.get(
            ext, self.extensions_map.get(ext.lower(), self.extensions_map[""])
        )

    # ------------------------------------------------------------------
    # 请求分发
    # ------------------------------------------------------------------

    def do_GET(self):
        """Serve a GET request."""
        path = unquote(self.path.split("?", 1)[0].split("#", 1)[0])
        if path.startswith("/delete/"):
            self._handle_delete(path[len("/delete/"):])
            return
        if path.startswith("/download/"):
            self._handle_download(path[len("/download/"):])
            return

        if path == "/":
            # 先刷新目录树再返回页面，避免客户端立即点击「下载目录树」时文件尚未生成
            self._refresh_dirtree()
        fd = self.send_head()
        if fd:
            try:
                shutil.copyfileobj(fd, self.wfile)
            finally:
                fd.close()

    def do_HEAD(self):
        """Serve a HEAD request."""
        fd = self.send_head()
        if fd:
            fd.close()

    def do_POST(self):
        """Serve a POST request."""
        self._last_upload_status = 200
        success, messages = self.deal_post_data()
        fallback = self.path.split("?", 1)[0]
        body = render_upload_result(success, messages, self.headers.get("Referer") or fallback)
        self.send_response(self._last_upload_status)
        self.send_header("Content-type", "text/html;charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle_delete(self, raw_target):
        """处理 GET /delete/<relative-path>。"""
        rel = safe_relative_path(raw_target, allow_absolute=True)
        if rel is None:
            self.send_error(403, "Invalid delete path")
            return
        if self.config.is_protected(rel) or has_hidden_component(rel):
            self.send_error(403, "Protected file or directory")
            return

        target = translate_path("/" + rel, self.root)
        if not (os.path.exists(target) or os.path.islink(target)):
            self.send_error(404, "File not found")
            return
        try:
            if os.path.islink(target) or os.path.isfile(target):
                os.remove(target)
            elif os.path.isdir(target):
                shutil.rmtree(target)
            else:
                self.send_error(400, "Unsupported file type")
                return
        except OSError as exc:
            self.send_error(403, "Cannot delete: %s" % exc)
            return

        self._refresh_dirtree()
        self.send_response(302)
        self.send_header("Location", "/")
        self.end_headers()

    @staticmethod
    def _content_disposition(filename):
        """生成兼容中文文件名的 RFC 5987 Content-Disposition 头。"""
        stem, ext = os.path.splitext(filename)
        ascii_stem = "".join(
            ch for ch in stem if 32 <= ord(ch) < 127 and ch not in '"\\/;'
        ).strip(" .")
        ascii_name = (ascii_stem or "download")
        if all(32 <= ord(ch) < 127 and ch not in '"\\/;' for ch in ext):
            ascii_name += ext
        return "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (
            ascii_name, quote(filename, safe="")
        )

    def _send_attachment(self, stream, filename, content_type, length, mtime=None):
        self.send_response(200)
        self.send_header("Content-type", content_type)
        self.send_header("Content-Disposition", self._content_disposition(filename))
        self.send_header("Content-Length", str(length))
        if mtime is not None:
            self.send_header("Last-Modified", self.date_time_string(mtime))
        self.end_headers()
        try:
            shutil.copyfileobj(stream, self.wfile)
        finally:
            stream.close()

    def _make_zip(self, directory):
        """将目录打包为 ZIP（跳过隐藏项与符号链接，超过 8 MiB 自动落盘）。"""
        tmp = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024)
        config = self.config
        root_name = os.path.basename(directory)
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for current, dirs, files in os.walk(directory):
                dirs[:] = sorted(
                    name for name in dirs
                    if not config.is_hidden(name)
                    and not os.path.islink(os.path.join(current, name))
                )
                for name in dirs:
                    inner = relative_to_root(os.path.join(current, name), directory)
                    if inner:
                        archive.writestr(root_name + "/" + inner + "/", b"")
                for name in sorted(files):
                    if config.is_hidden(name):
                        continue
                    full = os.path.join(current, name)
                    if os.path.islink(full):
                        continue
                    inner = relative_to_root(full, directory)
                    if inner is None:
                        continue
                    try:
                        archive.write(full, root_name + "/" + inner)
                    except OSError:
                        continue
        size = tmp.tell()
        tmp.seek(0)
        return tmp, size

    def _handle_download(self, raw_target):
        """处理 GET /download/<relative-path>：文件附件下载或目录 ZIP 下载。"""
        rel = safe_relative_path(raw_target, allow_absolute=True)
        candidate = os.path.join(self.root, *rel.split("/")) if rel else ""
        if rel is None or relative_to_root(candidate, self.root) is None:
            self.send_error(403, "Invalid download path")
            return
        target = translate_path("/" + rel, self.root)
        if not (os.path.exists(target) or os.path.islink(target)):
            self.send_error(404, "File not found")
            return

        name = os.path.basename(target)
        try:
            if os.path.isdir(target) and not os.path.islink(target):
                archive, size = self._make_zip(target)
                self._send_attachment(
                    archive, name + ".zip", "application/zip",
                    size, os.path.getmtime(target),
                )
            elif os.path.isfile(target) or os.path.islink(target):
                st = os.stat(target)
                fp = open(target, "rb")
                self._send_attachment(
                    fp, name, "application/octet-stream", st.st_size, st.st_mtime,
                )
            else:
                self.send_error(400, "Unsupported file type")
        except OSError as exc:
            self.send_error(404 if isinstance(exc, FileNotFoundError) else 500,
                            "Cannot download: %s" % exc)

    def deal_post_data(self):
        """解析并保存上传文件到当前目录，返回 ``(success, messages)``。"""
        messages = []
        all_ok = True
        config = self.config
        upload_dir = self.current_dir
        try:
            inside_root = os.path.commonpath([os.path.abspath(self.root), os.path.abspath(upload_dir)]) == os.path.abspath(self.root)
        except ValueError:
            inside_root = False
        if not os.path.isdir(upload_dir) or not inside_root:
            self._last_upload_status = 404
            return False, ["目标目录不存在或超出共享根目录：%s" % unquote(self.path)]
        try:
            with parse_multipart(
                self.rfile,
                self.headers.get("Content-Type"),
                self.headers.get("Content-Length"),
                max_bytes=config.max_upload_bytes,
            ) as parts:
                if not parts:
                    return False, ["未接收到上传文件"]
                for part in parts:
                    ok, message = self._save_upload_part(part, upload_dir)
                    messages.append(message)
                    if not ok:
                        all_ok = False
                        print("upload failed:", message, "by:", self.client_address)
        except MultipartError as exc:
            self._last_upload_status = 400
            return False, ["上传请求格式错误：%s" % exc]

        self._refresh_dirtree()
        return all_ok, messages

    def _save_upload_part(self, part, upload_dir):
        """校验并保存单个上传文件到指定目录。"""
        rel = safe_relative_path(part.filename)
        if rel is None:
            return False, "非法文件名：%r" % (part.filename,)
        if self.config.is_protected(rel) or has_hidden_component(rel):
            return False, "禁止上传受保护或隐藏路径：%s" % rel

        target = os.path.join(upload_dir, *rel.split("/"))
        root_rel = relative_to_root(target, self.root)
        if root_rel is None or self.config.is_protected(root_rel) or has_hidden_component(root_rel):
            return False, "禁止上传越界或受保护路径：%s" % rel
        while os.path.exists(target) or os.path.islink(target):
            target += "_"
        dirname = os.path.dirname(target)
        try:
            os.makedirs(dirname, exist_ok=True)
            with open(target, "wb") as out:
                shutil.copyfileobj(part.data, out)
        except OSError as exc:
            return False, "无法写入文件 '%s'：%s" % (rel, exc)
        return True, "File '%s' upload success!" % target

    def send_head(self):
        """Common code for GET and HEAD commands."""
        path = translate_path(self.path, self.root)
        if os.path.isdir(path):
            if not self.path.split("?", 1)[0].endswith("/"):
                split = urlsplit(self.path)
                location = quote(unquote(split.path), safe="/") + "/"
                if split.query:
                    location += "?" + split.query
                self.send_response(301)
                self.send_header("Location", location)
                self.end_headers()
                return None
            for index in ("index.html", "index.htm"):
                candidate = os.path.join(path, index)
                if os.path.isfile(candidate):
                    path = candidate
                    break
            else:
                return self.list_directory(path)

        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None

        content_type = self.guess_type(path)
        # 仅对文本类型附加 charset，避免污染图片/压缩包等二进制响应
        if content_type.startswith("text/") or content_type in (
            "application/json", "application/javascript", "application/xml", "image/svg+xml"
        ):
            content_type += ";charset=utf-8"
        fs = os.fstat(f.fileno())
        self.send_response(200)
        self.send_header("Content-type", content_type)
        self.send_header("Content-Length", str(fs[6]))
        self.send_header("Last-Modified", self.date_time_string(fs.st_mtime))
        self.end_headers()
        return f

    def list_directory(self, path):
        """生成目录列表页面，返回可读文件对象或 None。"""
        try:
            names = sorted(os.listdir(path), key=lambda name: name.lower())
        except OSError:
            self.send_error(404, "No permission to list directory")
            return None

        config = self.config
        entries = []
        for name in names:
            if config.is_hidden(name):
                continue
            fullname = os.path.join(path, name)
            rel = relative_to_root(fullname, self.root)
            if rel is None:
                continue
            is_link = os.path.islink(fullname)
            is_dir = os.path.isdir(fullname) and not is_link
            try:
                st = os.stat(fullname)
            except OSError:
                continue
            size = (bytes_conversion(fullname, calculate_dir_size(fullname, config.show_hidden))
                    if is_dir else bytes_conversion(fullname, st.st_size))
            entries.append({
                "name": name,
                "relative_path": rel,
                "entry_type": "dir" if is_dir else ("link" if is_link else "file"),
                "is_dir": is_dir,
                "size": size,
                "mtime": format_mtime(st.st_mtime),
            })

        display_path = unquote(self.path.split("?", 1)[0])
        body = render_directory_listing(display_path, entries, self.tree_file)
        self.send_response(200)
        self.send_header("Content-type", "text/html;charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return BytesIO(body)

# -*- coding: utf-8 -*-
"""HTTP_SERVER 回归测试（仅使用 Python 标准库）。

运行：python -m unittest discover -s tests -v
"""

import http.client
import io
import ipaddress
import json
import os
import socket
import zipfile
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import HTTP_SERVER  # noqa: E402
from http_server.config import ConfigError, ServerConfig, load_config, with_overrides  # noqa: E402
from http_server.dirtree import build_tree, format_dirtree, get_all_files_list  # noqa: E402
from http_server.server import create_server  # noqa: E402
from http_server.utils import (  # noqa: E402
    access_urls, bytes_conversion, decode_escaped_hex, lan_ips, local_ip,
    safe_relative_path, translate_path,
)

BOUNDARY = "----HttpServerTestBoundary12345"


def chunked_encode(data):
    """将数据编码为 HTTP chunked 传输格式。"""
    out = []
    for offset in range(0, len(data), 1024):
        piece = data[offset:offset + 1024]
        out.append(("%x\r\n" % len(piece)).encode() + piece + b"\r\n")
    out.append(b"0\r\n\r\n")
    return b"".join(out)


def make_multipart(files, extra_fields=()):
    """构造 multipart/form-data 请求体。"""
    chunks = []
    for name, content in extra_fields:
        if isinstance(content, str):
            content = content.encode("utf-8")
        chunks.append(
            ("--%s\r\n"
             'Content-Disposition: form-data; name="%s"\r\n\r\n').encode("utf-8") % (BOUNDARY.encode(), name.encode())
            + content + b"\r\n"
        )
    for filename, content in files:
        chunks.append(
            ("--%s\r\n"
             'Content-Disposition: form-data; name="file"; filename="%s"\r\n'
             "Content-Type: application/octet-stream\r\n\r\n").encode("utf-8")
            % (BOUNDARY.encode(), filename.encode("utf-8"))
            + content + b"\r\n"
        )
    chunks.append(("--%s--\r\n" % BOUNDARY).encode("ascii"))
    return b"".join(chunks)


class ServerFixture(unittest.TestCase):
    """在临时目录中启动真实 HTTP 服务。"""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="http_server_test_"))
        (self.root / "Hello").mkdir()
        (self.root / "Hello" / "测试.txt").write_bytes(b"hello\n")
        (self.root / "sample.txt").write_bytes(b"sample content\n")
        (self.root / ".hidden").write_text("secret", encoding="utf-8")
        (self.root / "HTTP_SERVER.py").write_text("protected", encoding="utf-8")
        (self.root / "config.json").write_text("{}", encoding="utf-8")

        self.httpd = HTTP_SERVER.HTTPServer(("127.0.0.1", 0), HTTP_SERVER.MyHTTPRequestHandler)
        self.port = self.httpd.server_address[1]
        self.httpd.server_config = ServerConfig(directory=self.root, port=self.port)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        shutil.rmtree(self.root, ignore_errors=True)

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data
        finally:
            conn.close()

    def post(self, path, body, referer=None):
        headers = {
            "Content-Type": "multipart/form-data; boundary=%s" % BOUNDARY,
            "Content-Length": str(len(body)),
        }
        if referer is not None:
            headers["Referer"] = referer
        return self.request("POST", path, body=body, headers=headers)


class TestCompatibility(unittest.TestCase):
    """验证旧版入口、公共符号与工具函数行为。"""

    def test_legacy_exports(self):
        self.assertEqual(HTTP_SERVER.__all__, ["MyHTTPRequestHandler"])
        for name in ("MyHTTPRequestHandler", "HTTPServer", "translate_path", "bytes_conversion",
                     "isWondows", "signal_handler", "main", "__version__", "__author__"):
            self.assertTrue(hasattr(HTTP_SERVER, name), name)
        handler = HTTP_SERVER.MyHTTPRequestHandler
        for name in ("server_version", "IPAddress", "treefile", "extensions_map",
                     "buildTree", "getAllFilesList", "calculate_dir_size", "writeList",
                     "str_to_chinese", "deal_post_data", "send_head", "list_directory", "guess_type"):
            self.assertTrue(hasattr(handler, name), name)
        self.assertTrue(handler.server_version.startswith("simple_http_server/"))

    def test_translate_path_safety(self):
        root = tempfile.gettempdir()
        self.assertEqual(translate_path("/Hello/../sample.txt?x=1", root),
                         os.path.join(root, "sample.txt"))
        self.assertEqual(translate_path("/..\\..\\secret", root), os.path.join(root, "secret"))
        self.assertEqual(translate_path("/%2e%2e/secret", root), os.path.join(root, "secret"))
        self.assertEqual(translate_path("/Hello/%E6%B5%8B%E8%AF%95.txt", root),
                         os.path.join(root, "Hello", "测试.txt"))

    def test_bytes_conversion(self):
        self.assertEqual(bytes_conversion("", 0), "0B")
        self.assertEqual(bytes_conversion("", 1023), "1023B")
        self.assertEqual(bytes_conversion("", 1024), "1.00K")
        self.assertEqual(bytes_conversion("", 1024 * 1024), "1.00M")

    def test_decode_escaped_hex(self):
        self.assertEqual(decode_escaped_hex(r"\xe4\xb8\xad\xe6\x96\x87"), "中文")
        self.assertEqual(decode_escaped_hex("plain.txt"), "plain.txt")
        self.assertEqual(decode_escaped_hex("a\\x41"), "aA")
        self.assertEqual(decode_escaped_hex("a\\xZZ"), "a\\xZZ")

    def test_safe_relative_path(self):
        self.assertEqual(safe_relative_path("a/b.txt"), "a/b.txt")
        self.assertEqual(safe_relative_path("a\\b.txt"), "a/b.txt")
        self.assertIsNone(safe_relative_path("../escape.txt"))
        self.assertIsNone(safe_relative_path("/etc/passwd"))
        self.assertIsNone(safe_relative_path("C:\\Windows\\win.ini"))
        self.assertIsNone(safe_relative_path("a\x00b.txt"))
        self.assertEqual(safe_relative_path("/delete//Hello", allow_absolute=True), "delete/Hello")

    def test_cli_version_and_invalid_port(self):
        proc = subprocess.run([sys.executable, str(REPO_ROOT / "HTTP_SERVER.py"), "--version"],
                              capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0)
        self.assertIn("simple_http_server/", proc.stdout)
        proc = subprocess.run([sys.executable, str(REPO_ROOT / "HTTP_SERVER.py"), "99999"],
                              capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("port", proc.stderr)


class TestConfig(unittest.TestCase):
    def test_load_json_and_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({
                "host": "127.0.0.1", "port": 8000, "directory": ".",
                "tree_file": "my_tree.txt", "max_upload_bytes": 1048576,
                "hidden_names": ["HTTP_SERVER.py"], "protected_names": ["HTTP_SERVER.py"],
            }), encoding="utf-8")
            config, _ = load_config(path)
            self.assertEqual(config.port, 8000)
            self.assertEqual(config.tree_file, "my_tree.txt")
            self.assertEqual(config.directory, Path(tmp).resolve())
            self.assertTrue(config.is_hidden("HTTP_SERVER.py"))
            self.assertTrue(config.is_protected("sub/HTTP_SERVER.py"))

    def test_invalid_config_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for payload in ('{"port": 0}', '{"port": "80"}', '{"tree_file": "../x.txt"}',
                            '{"unknown_key": 1}', '{bad json'):
                path.write_text(payload, encoding="utf-8")
                with self.assertRaises(ConfigError, msg=payload):
                    load_config(path)


class TestServerBehavior(ServerFixture):
    """端到端 HTTP 行为验证（与 0.6.0 基线对照）。"""

    def test_get_and_head_root(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html;charset=utf-8", headers["content-type"])
        text = body.decode("utf-8")
        self.assertIn("Directory listing for /", text)
        self.assertIn('name="file"', text)
        self.assertIn('enctype="multipart/form-data"', text)
        for col in ("path", "type", "size", "modify time", "operation"):
            self.assertIn("<th>%s</th>" % col, text)
        self.assertNotIn("HTTP_SERVER.py", text)
        self.assertNotIn("_config.yml", text)
        self.assertNotIn(".hidden", text)
        self.assertNotIn(str(self.root), text)  # 不再暴露绝对路径
        self.assertIn('href="/delete/Hello"', text)

        status, _, body = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")

    def test_directory_redirect_and_index(self):
        status, headers, _ = self.request("GET", "/Hello")
        self.assertEqual(status, 301)
        self.assertEqual(headers["location"], "/Hello/")
        (self.root / "Hello" / "index.html").write_text("<h1>index</h1>", encoding="utf-8")
        status, _, body = self.request("GET", "/Hello/")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"<h1>index</h1>")

    def test_download_file_and_404(self):
        status, headers, body = self.request("GET", "/Hello/" + quote("测试.txt"))
        self.assertEqual(status, 200)
        self.assertEqual(body, b"hello\n")
        self.assertIn("text/plain;charset=utf-8", headers["content-type"])
        status, _, _ = self.request("GET", "/missing.txt")
        self.assertEqual(status, 404)

    def test_dirtree_format_and_no_accumulation(self):
        # 首次 GET / 会生成 dirtree.txt，再访问一次后目录树内容达到稳定状态
        self.request("GET", "/")
        self.request("GET", "/")
        status, headers, body = self.request("GET", "/dirtree.txt")
        self.assertEqual(status, 200)
        self.assertIn("text/plain;charset=utf-8", headers["content-type"])
        text = body.decode("utf-8")
        self.assertIn("http://", text)
        self.assertIn(":%d/ " % self.port, text)
        self.assertIn("directory tree\n", text)
        self.assertIn("File Path\tFile Size\tFile Modify Time\n", text)
        self.assertIn("Hello/测试.txt\t6B\t", text)
        self.assertNotIn(".hidden", text)
        for _ in range(3):
            self.request("GET", "/")
        _, _, body2 = self.request("GET", "/dirtree.txt")
        # dirtree.txt 会记录自身大小，数值会变化；这里只验证条目不累积、清单不重复
        def normalize(raw):
            lines = []
            for line in raw.decode("utf-8").splitlines():
                if "|____dirtree.txt" in line:
                    line = line.split(" ", 1)[0]
                elif line.startswith("dirtree.txt\t"):
                    parts = line.split("\t")
                    parts[1] = "<size>"
                    line = "\t".join(parts)
                lines.append(line)
            return "\n".join(lines)
        self.assertEqual(normalize(body), normalize(body2))
        self.assertEqual(body2.decode("utf-8").count("Hello/测试.txt\t"), 1)

    def test_upload_files_chinese_binary_and_nested(self):
        payload = b"binary\x00\xff\xfe content\r\nline2\r\n"
        body = make_multipart([
            ("中文 文件.txt", "中文内容\n".encode("utf-8")),
            ("folder/sub/data.bin", payload),
            ("sample.txt", b"duplicate\n"),
        ])
        status, _, page = self.post("/", body, referer="http://127.0.0.1:%d/Hello/" % self.port)
        self.assertEqual(status, 200)
        html = page.decode("utf-8")
        self.assertIn("Upload Result Page", html)
        self.assertIn("<strong>Success:</strong>", html)
        self.assertEqual((self.root / "中文 文件.txt").read_bytes(), "中文内容\n".encode("utf-8"))
        self.assertEqual((self.root / "folder" / "sub" / "data.bin").read_bytes(), payload)
        self.assertEqual((self.root / "sample.txt").read_bytes(), b"sample content\n")
        self.assertEqual((self.root / "sample.txt_").read_bytes(), b"duplicate\n")
        self.assertIn('href="http://127.0.0.1:%d/Hello/"' % self.port, html)
        self.assertIn("folder/sub/data.bin", self.request("GET", "/dirtree.txt")[2].decode("utf-8"))

    def test_upload_without_referer_and_extra_fields(self):
        body = make_multipart([("ok.txt", b"ok")], extra_fields=[("token", "abc")])
        status, _, page = self.post("/", body)
        self.assertEqual(status, 200)
        self.assertIn('href="/"', page.decode("utf-8"))
        self.assertEqual((self.root / "ok.txt").read_bytes(), b"ok")

    def test_upload_rejects_invalid_paths_and_protected_names(self):
        body = make_multipart([
            ("../escape.txt", b"bad"),
            ("/absolute.txt", b"bad"),
            ("HTTP_SERVER.py", b"bad"),
            ("config.json", b"bad"),
            (".hidden_dir/a.txt", b"bad"),
        ])
        status, _, page = self.post("/", body)
        self.assertEqual(status, 200)
        self.assertIn("<strong>Failed:</strong>", page.decode("utf-8"))
        self.assertFalse((self.root.parent / "escape.txt").exists())
        self.assertFalse((self.root / "absolute.txt").exists())
        self.assertEqual((self.root / "HTTP_SERVER.py").read_text(encoding="utf-8"), "protected")
        self.assertEqual((self.root / "config.json").read_text(encoding="utf-8"), "{}")
        self.assertFalse((self.root / ".hidden_dir").exists())

    def test_upload_malformed_requests(self):
        status, _, page = self.request("POST", "/", body=b"garbage", headers={"Content-Type": "text/plain"})
        self.assertEqual(status, 400)
        self.assertIn("上传请求格式错误", page.decode("utf-8"))
        status, _, page = self.request("POST", "/", body=b"", headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY, "Content-Length": "0"})
        self.assertEqual(status, 400)
        truncated = make_multipart([("big.txt", b"x" * 10000)])[:-40]
        status, _, _ = self.post("/", truncated)
        self.assertEqual(status, 400)

    def test_delete_file_directory_and_protection(self):
        outside = self.root.parent / ("outside_%d.txt" % self.port)
        outside.write_text("keep", encoding="utf-8")
        status, headers, _ = self.request("GET", "/delete/Hello/" + quote("测试.txt"))
        self.assertEqual(status, 302)
        self.assertEqual(headers["location"], "/")
        self.assertFalse((self.root / "Hello" / "测试.txt").exists())

        status, _, _ = self.request("GET", "/delete/Hello")
        self.assertEqual(status, 302)
        self.assertFalse((self.root / "Hello").exists())

        self.assertEqual(self.request("GET", "/delete/HTTP_SERVER.py")[0], 403)
        self.assertEqual(self.request("GET", "/delete/config.json")[0], 403)
        self.assertEqual(self.request("GET", "/delete/.hidden")[0], 403)
        self.assertEqual(self.request("GET", "/delete/not_exist.txt")[0], 404)
        self.assertIn(self.request("GET", "/delete/../" + quote(outside.name))[0], (400, 403, 404))
        self.assertEqual(outside.read_text(encoding="utf-8"), "keep")
        outside.unlink()

    def test_upload_into_current_directory(self):
        """在子目录页面上传时，文件必须落在该子目录而非根目录。"""
        body = make_multipart([
            ("新文件.txt", b"in hello\n"),
            ("nested/deep.txt", b"deep\n"),
        ])
        status, _, page = self.post("/Hello/", body, referer="http://127.0.0.1:%d/Hello/" % self.port)
        self.assertEqual(status, 200)
        self.assertIn("<strong>Success:</strong>", page.decode("utf-8"))
        self.assertEqual((self.root / "Hello" / "新文件.txt").read_bytes(), b"in hello\n")
        self.assertEqual((self.root / "Hello" / "nested" / "deep.txt").read_bytes(), b"deep\n")
        self.assertFalse((self.root / "新文件.txt").exists())
        self.assertFalse((self.root / "nested").exists())

    def test_upload_to_missing_directory(self):
        body = make_multipart([("a.txt", b"a")])
        status, _, page = self.post("/not_exist/", body)
        self.assertEqual(status, 404)
        self.assertIn("目标目录不存在", page.decode("utf-8"))
        self.assertFalse((self.root / "not_exist").exists())

    def test_download_file_attachment(self):
        status, headers, body = self.request("GET", "/download/Hello/" + quote("测试.txt"))
        self.assertEqual(status, 200)
        self.assertEqual(body, b"hello\n")
        self.assertEqual(headers["content-type"], "application/octet-stream")
        self.assertIn("attachment", headers["content-disposition"])
        self.assertIn("filename*=UTF-8''", headers["content-disposition"])
        self.assertEqual(int(headers["content-length"]), len(body))

    def test_download_directory_zip(self):
        (self.root / "Hello" / ".secret").write_text("hidden", encoding="utf-8")
        status, headers, body = self.request("GET", "/download/Hello")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/zip")
        self.assertIn("Hello.zip", headers["content-disposition"])
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            names = zf.namelist()
            self.assertIn("Hello/测试.txt", names)
            self.assertEqual(zf.read("Hello/测试.txt"), b"hello\n")
            self.assertFalse(any(".secret" in n for n in names))

    def test_download_invalid_paths(self):
        self.assertEqual(self.request("GET", "/download/../outside.txt")[0], 403)
        self.assertEqual(self.request("GET", "/download/nothing.txt")[0], 404)

    def test_ui_has_explicit_download_and_upload_location(self):
        status, _, body = self.request("GET", "/Hello/")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("上传至 /Hello/", text)
        self.assertIn('href="/download/Hello/' + quote("测试.txt") + '"', text)
        self.assertIn("打包下载", text)
        self.assertIn('id="dropzone"', text)
        self.assertIn('id="confirm-modal"', text)
        self.assertIn('name="upload_mode"', text)
        self.assertIn('id="access-host"', text)
        self.assertIn("location.host", text)
        self.assertIn('class="workspace"', text)
        self.assertIn('class="card upload-panel"', text)
        self.assertIn('class="card list-panel"', text)
        self.assertIn("grid-template-columns:340px minmax(0,1fr)", text)
        self.assertIn("@media (max-width:980px)", text)

    def test_upload_with_part_content_length_and_extra_headers(self):
        """兼容 okhttp 等在 multipart 分段头中携带 Content-Length 的请求（issue #6）。"""
        boundary = "24c46758-60e4-4bdf-bc5b-bc010440ddda"
        # 二进制内容刻意包含完整的 boundary 行，验证按分段 Content-Length 精确读取
        binary = (b"\x89PNG\r\n\x1a\n" + b"ABC" * 40 +
                  b"\r\n--" + boundary.encode() + b"\r\n" + b"\x00\xff" * 30)
        chunks = [
            ("--%s\r\n" % boundary).encode(),
            b'Content-Disposition: form-data; name="token"\r\n',
            b"Content-Length: 3\r\n\r\n",
            b"abc\r\n",
            ("--%s\r\n" % boundary).encode(),
            b'Content-Disposition: form-data; name="file"; filename="WX20230810-135650@2x.png"\r\n',
            b"Content-Type: image/png\r\n",
            ("Content-Length: %d\r\n\r\n" % len(binary)).encode(),
            binary + b"\r\n",
            ("--%s--\r\n" % boundary).encode(),
        ]
        payload = b"".join(chunks)
        status, _, page = self.request("POST", "/", body=payload, headers={
            "Content-Type": "multipart/form-data; boundary=" + boundary,
            "Content-Length": str(len(payload)),
            "User-Agent": "okhttp/4.10.0",
        })
        self.assertEqual(status, 200)
        self.assertIn("<strong>Success:</strong>", page.decode("utf-8"))
        self.assertEqual((self.root / "WX20230810-135650@2x.png").read_bytes(), binary)

    def test_upload_chunked_multipart(self):
        """支持 Transfer-Encoding: chunked（Linux 管道上传场景）。"""
        payload = make_multipart([("chunked.txt", b"chunked content\n")])
        body = chunked_encode(payload)
        status, _, page = self.request("POST", "/", body=body, headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY,
            "Transfer-Encoding": "chunked",
        })
        self.assertEqual(status, 200)
        self.assertIn("<strong>Success:</strong>", page.decode("utf-8"))
        self.assertEqual((self.root / "chunked.txt").read_bytes(), b"chunked content\n")

    def test_dirtree_helpers(self):
        tree = build_tree(str(self.root))
        files = get_all_files_list(str(self.root))
        content = format_dirtree(str(self.root), "dirtree.txt", "127.0.0.1", 8080)
        self.assertTrue(any("|____Hello" in line for line in tree))
        self.assertTrue(any("Hello/测试.txt\t" in line for line in files))
        self.assertIn("http://127.0.0.1:8080/", content)
        self.assertNotIn(".hidden", content)


def free_port():
    """获取一个当前可用的本机端口。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class TestLanSharing(ServerFixture):
    """局域网跨电脑访问能力验证。"""

    def test_lan_ip_detection(self):
        ips = lan_ips()
        self.assertIsInstance(ips, list)
        for ip in ips:
            addr = ipaddress.IPv4Address(ip)
            self.assertFalse(addr.is_loopback)
            self.assertFalse(addr.is_link_local)
            self.assertFalse(addr.is_unspecified)
        self.assertIsInstance(ipaddress.IPv4Address(local_ip()), ipaddress.IPv4Address)
        local, urls = access_urls(1234)
        self.assertEqual(local, "http://127.0.0.1:1234/")
        self.assertEqual(len(urls), len(ips))
        self.assertTrue(all(url.startswith("http://") and url.endswith(":1234/") for url in urls))
        _, forced = access_urls(1234, "192.168.50.20")
        self.assertEqual(forced, ["http://192.168.50.20:1234/"])

    def test_advertise_host_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"advertise_host": "192.168.50.20"}), encoding="utf-8")
            config, _ = load_config(path)
            self.assertEqual(config.advertise_host, "192.168.50.20")
            self.assertEqual(with_overrides(config, advertise_host="nas.local").advertise_host,
                             "nas.local")
            for bad in ("http://192.168.1.1", "192.168.1.1:1234", "a/b", "bad host"):
                path.write_text(json.dumps({"advertise_host": bad}), encoding="utf-8")
                with self.assertRaises(ConfigError, msg=bad):
                    load_config(path)

    def test_startup_banner_and_dirtree_use_advertised_ip(self):
        port = free_port()
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.Popen(
                [sys.executable, str(REPO_ROOT / "HTTP_SERVER.py"),
                 "--directory", tmp, "--advertise-host", "192.168.50.20", str(port)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
            )
            try:
                deadline = time.monotonic() + 8
                banner = ""
                while time.monotonic() < deadline:
                    try:
                        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                        conn.request("GET", "/")
                        resp = conn.getresponse()
                        resp.read()
                        conn.close()
                        break
                    except OSError:
                        time.sleep(0.1)
                else:
                    self.fail("服务未能启动")
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request("GET", "/dirtree.txt")
                resp = conn.getresponse()
                dirtree = resp.read().decode("utf-8")
                conn.close()
                self.assertEqual(dirtree.splitlines()[0], "http://192.168.50.20:%d/ " % port)
            finally:
                proc.terminate()
                out, err = proc.communicate(timeout=5)
            self.assertIn("本机访问: http://127.0.0.1:%d/" % port, out)
            self.assertIn("局域网访问（其他电脑请打开以下地址）:", out)
            self.assertIn("http://192.168.50.20:%d/" % port, out)
            self.assertNotIn("Traceback", err)
            self.assertNotIn("warning:", out)

    def test_loopback_only_banner_warning(self):
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, str(REPO_ROOT / "HTTP_SERVER.py"),
             "--host", "127.0.0.1", str(port)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )
        try:
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                try:
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                    conn.request("HEAD", "/")
                    conn.getresponse().read()
                    conn.close()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                self.fail("服务未能启动")
        finally:
            proc.terminate()
            out, _ = proc.communicate(timeout=5)
        self.assertIn("局域网其他电脑无法访问", out)

    def test_threading_server_handles_concurrent_clients(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "big.bin").write_bytes(b"x" * (6 * 1024 * 1024))
            config = ServerConfig(directory=tmp, port=free_port())
            httpd = create_server(config)
            self.assertIsInstance(httpd, ThreadingHTTPServer)
            self.assertTrue(httpd.daemon_threads)
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            slow = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                # 占用一个连接但不读完大文件，单线程服务会阻塞后续请求
                slow.request("GET", "/big.bin")
                slow_resp = slow.getresponse()
                self.assertEqual(slow_resp.status, 200)
                slow_resp.read(64)
                fast = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                try:
                    fast.request("GET", "/")
                    self.assertEqual(fast.getresponse().status, 200)
                finally:
                    fast.close()
                # 读完慢连接，确保服务端释放 big.bin 句柄（Windows 下否则无法清理临时目录）
                slow_resp.read()
            finally:
                slow.close()
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=5)

    def test_lan_referer_kept_in_upload_result(self):
        body = make_multipart([("from_lan.txt", b"ok")])
        referer = "http://192.168.50.20:1234/Hello/"
        status, _, page = self.post("/Hello/", body, referer=referer)
        self.assertEqual(status, 200)
        self.assertIn('href="%s"' % referer, page.decode("utf-8"))
        self.assertEqual((self.root / "Hello" / "from_lan.txt").read_bytes(), b"ok")


class TestCommandLineApi(ServerFixture):
    """Linux 命令行 / 自动化脚本接口验证（issue #5）。"""

    def test_put_upload_and_overwrite(self):
        status, headers, body = self.request("PUT", "/logs/report.txt", body=b"v1")
        self.assertEqual(status, 201)
        self.assertIn("application/json", headers["content-type"])
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["saved_as"], "logs/report.txt")
        self.assertEqual((self.root / "logs" / "report.txt").read_bytes(), b"v1")

        status, _, body = self.request("PUT", "/logs/report.txt", body=b"v2")
        self.assertEqual(status, 201)
        self.assertEqual(json.loads(body.decode("utf-8"))["saved_as"], "logs/report.txt_")
        self.assertEqual((self.root / "logs" / "report.txt_").read_bytes(), b"v2")

        status, _, body = self.request("PUT", "/logs/report.txt?overwrite=1", body=b"v3")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["overwritten"])
        self.assertEqual((self.root / "logs" / "report.txt").read_bytes(), b"v3")

        self.assertEqual(self.request("PUT", "/HTTP_SERVER.py", body=b"bad")[0], 403)
        status, _, _ = self.request("PUT", "/missing_dir/a.txt", body=b"created")
        self.assertEqual(status, 201)
        self.assertEqual((self.root / "missing_dir" / "a.txt").read_bytes(), b"created")

    def test_put_chunked_stdin_style(self):
        status, _, body = self.request("PUT", "/stdin.txt", body=chunked_encode(b"from stdin"), headers={
            "Transfer-Encoding": "chunked",
        })
        self.assertEqual(status, 201)
        self.assertTrue(json.loads(body.decode("utf-8"))["success"])
        self.assertEqual((self.root / "stdin.txt").read_bytes(), b"from stdin")

    def test_json_upload_response(self):
        payload = make_multipart([("api.txt", b"api content")])
        status, headers, body = self.request("POST", "/", body=payload, headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY,
            "Content-Length": str(len(payload)),
        })
        self.assertEqual(status, 200)
        # 默认仍是 HTML，保证旧版兼容
        self.assertIn("text/html", headers["content-type"])

        status, headers, body = self.request("POST", "/?format=json", body=payload, headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY,
            "Content-Length": str(len(payload)),
        })
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["files"][0]["saved_as"], "api.txt_")
        self.assertEqual(data["files"][0]["size"], 11)

        status, _, body = self.request("POST", "/?format=json&overwrite=1", body=payload, headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY,
            "Content-Length": str(len(payload)),
        })
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["files"][0]["saved_as"], "api.txt")
        self.assertEqual((self.root / "api.txt").read_bytes(), b"api content")

        status, headers, _ = self.request("POST", "/", body=payload, headers={
            "Content-Type": "multipart/form-data; boundary=" + BOUNDARY,
            "Content-Length": str(len(payload)),
            "Accept": "application/json",
        })
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])

    def test_delete_method_and_json_query(self):
        status, headers, body = self.request("DELETE", "/sample.txt")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        self.assertTrue(json.loads(body.decode("utf-8"))["success"])
        self.assertFalse((self.root / "sample.txt").exists())

        status, _, body = self.request("GET", "/delete/Hello?format=json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body.decode("utf-8"))["deleted"], "Hello")
        self.assertFalse((self.root / "Hello").exists())

        status, _, body = self.request("DELETE", "/config.json")
        self.assertEqual(status, 403)
        self.assertFalse(json.loads(body.decode("utf-8"))["success"])
        self.assertEqual(self.request("DELETE", "/none.txt")[0], 404)

    def test_api_list_json(self):
        status, headers, body = self.request("GET", "/api/list")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["path"], "/")
        names = {item["name"] for item in data["entries"]}
        self.assertIn("Hello", names)
        self.assertIn("sample.txt", names)
        self.assertNotIn(".hidden", names)
        self.assertNotIn("config.json", names)
        sample = next(item for item in data["entries"] if item["name"] == "sample.txt")
        self.assertEqual(sample["download_url"], "/download/sample.txt")

        status, _, body = self.request("GET", "/api/list?path=Hello")
        self.assertEqual(status, 200)
        names = {item["name"] for item in json.loads(body.decode("utf-8"))["entries"]}
        self.assertIn("测试.txt", names)
        self.assertEqual(self.request("GET", "/api/list?path=..")[0], 403)
        self.assertEqual(self.request("GET", "/api/list?path=missing")[0], 404)


if __name__ == "__main__":
    unittest.main()

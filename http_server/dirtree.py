# -*- coding: utf-8 -*-
"""目录树与文件清单的生成、写入（无共享可变状态）。"""

import os
import threading

from .utils import bytes_conversion, format_mtime, has_hidden_component, relative_to_root

_WRITE_LOCK = threading.Lock()


def _should_skip(name, show_hidden):
    return not show_hidden and name.startswith(".")


def calculate_dir_size(path, show_hidden=False):
    """递归统计目录大小（字节），跳过符号链接与无法访问项。"""
    total = 0
    try:
        entries = os.listdir(path)
    except OSError:
        return 0
    for name in entries:
        if _should_skip(name, show_hidden):
            continue
        full = os.path.join(path, name)
        try:
            if os.path.islink(full):
                continue
            if os.path.isdir(full):
                total += calculate_dir_size(full, show_hidden)
            elif os.path.isfile(full):
                total += os.path.getsize(full)
        except OSError:
            continue
    return total


def build_tree(root, show_hidden=False):
    """构建目录树行列表，格式与旧版 ``buildTree`` 一致。"""
    lines = []

    def _walk(dir_path, prefix):
        try:
            names = sorted(os.listdir(dir_path))
        except OSError:
            return
        for name in names:
            if _should_skip(name, show_hidden):
                continue
            full = os.path.join(dir_path, name)
            try:
                if os.path.islink(full):
                    lines.append("%s|____%s %s\n" % (prefix, name, bytes_conversion(full)))
                elif os.path.isfile(full):
                    lines.append("%s|____%s %s\n" % (prefix, name, bytes_conversion(full)))
                elif os.path.isdir(full):
                    lines.append("%s|____%s\n" % (prefix, name))
                    _walk(full, prefix + "|    ")
            except OSError:
                continue

    _walk(root, "")
    return lines


def get_all_files_list(root, show_hidden=False):
    """获取文件清单行列表，格式与旧版 ``getAllFilesList`` 一致。"""
    lines = []
    root = os.path.abspath(str(root))
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if not _should_skip(name, show_hidden))
        for name in sorted(files):
            if _should_skip(name, show_hidden):
                continue
            full = os.path.join(current, name)
            relative_path = relative_to_root(full, root)
            if relative_path is None or (not show_hidden and has_hidden_component(relative_path)):
                continue
            try:
                st = os.stat(full)
            except OSError:
                continue
            lines.append(relative_path + "\t")
            lines.append(bytes_conversion(full, st.st_size) + "\t")
            lines.append(format_mtime(st.st_mtime) + "\t\n")
    return lines


def format_dirtree(root, tree_file, host_ip, port, show_hidden=False):
    """生成 dirtree.txt 的完整文本内容（与旧版数据格式保持兼容）。"""
    chunks = [
        "http://%s:%s/ \n" % (host_ip, port),
        "directory tree\n",
    ]
    chunks.extend(build_tree(root, show_hidden))
    chunks.append("\nFile Path\tFile Size\tFile Modify Time\n")
    chunks.extend(get_all_files_list(root, show_hidden))
    return "".join(chunks)


def write_dirtree(root, tree_file, host_ip, port, show_hidden=False, content=None):
    """原子写入目录树文件，避免并发读取时出现半截内容。"""
    root = os.path.abspath(str(root))
    target = os.path.join(root, tree_file)
    text = format_dirtree(root, tree_file, host_ip, port, show_hidden) if content is None else content
    with _WRITE_LOCK:
        tmp_path = "%s.tmp.%d" % (target, os.getpid())
        try:
            with open(tmp_path, "w", encoding="utf-8", newline="\n") as fp:
                fp.write(text)
            try:
                os.replace(tmp_path, target)
            except OSError:
                # Windows 上目标文件被其他进程打开时退化为直接写入
                with open(target, "w", encoding="utf-8", newline="\n") as fp:
                    fp.write(text)
                os.remove(tmp_path)
        except OSError:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

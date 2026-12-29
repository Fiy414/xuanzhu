# -*- coding: utf-8 -*-
"""
很玄很灵的小挂件（画窗 xuanzhu）— 桌面悬浮画廊
桌面角落的小悬浮窗：自动轮播名画 / 风景 / 本地图片，单击图片即可设为桌面壁纸。

创作者：Fiy（详见根目录 LICENSE）

版本号规则：V主版本.次版本；小改动（1–3 处）升次版本 V1.1 / V1.2，大改动（4–5 处以上或大量增删）升主版本 V2.0 / V4.0。
"""
import copy
import ctypes
import functools
import hashlib
import io
import json
import math
import os
import queue
import random
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import winreg
from collections import deque
from pathlib import Path
from urllib.parse import quote, urlencode, urljoin, urlparse

import requests
import urllib3
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, font as tkfont
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

APP_NAME = "很玄很灵的小挂件"
APP_TITLE = "很玄很灵的小挂件"
CREATOR = "Fiy"                      # 创作者署名，仅在设置页底部简要展示
FEEDBACK_QQ = "10624736"
FEEDBACK_LINE = f"更多反馈联系QQ {FEEDBACK_QQ}"
CREDIT_LINE = f"创作者：{CREATOR} · {FEEDBACK_LINE}"
VERSION = "1.0"
VERSION_TAG = f"V{VERSION}"
APP_TITLE_FULL = f"{APP_TITLE} {VERSION_TAG}"

# 壁纸连续三击的上香仪式时长（秒）：双手持香 → 两拜 → 插炉 → 停顿 → 三支香错峰烧完 → 香炉余烟慢慢淡出
INCENSE_RITUAL_TOTAL = 7.0

# 上香仪式可选香型（设置 → 特效与挂件）：素雅细香 / 红金线香（默认）/ 白檀细香 / 沉香木香 / 紫檀贡香 / 龙纹大香 / 鎏金檀香
INCENSE_STYLES = [
    {"id": "suya", "name": "素雅细香", "desc": "常见线香 · 细而朴素、烟轻雅致", "w": 2.2, "gap": 5.2, "len": 0.94},
    {"id": "hongjin", "name": "红金线香", "desc": "传统红底描金 · 喜庆庄重", "w": 3.6, "gap": 7.2, "len": 1.00},
    {"id": "baitan", "name": "白檀细香", "desc": "清雅白檀 · 奶白香身配淡金纹", "w": 3.0, "gap": 6.4, "len": 0.98},
    {"id": "chenxiang", "name": "沉香木香", "desc": "品质上乘 · 沉香色润、细金箍", "w": 4.3, "gap": 8.2, "len": 1.02},
    {"id": "zitan", "name": "紫檀贡香", "desc": "名贵紫檀 · 深紫香身描金纹", "w": 4.8, "gap": 9.0, "len": 1.04},
    {"id": "longwen", "name": "龙纹大香", "desc": "夸张粗壮 · 朱红盘金龙纹", "w": 7.2, "gap": 13.0, "len": 1.08},
    {"id": "liujin", "name": "鎏金檀香", "desc": "华丽鎏金 · 檀香配翠玉珠", "w": 5.0, "gap": 9.6, "len": 1.04},
]
INCENSE_STYLE_IDS = [s["id"] for s in INCENSE_STYLES]


def normalize_incense_type(v):
    v = str(v or "").strip().lower()
    return v if v in INCENSE_STYLE_IDS else "hongjin"


def get_incense_style(v):
    key = normalize_incense_type(v)
    for s in INCENSE_STYLES:
        if s["id"] == key:
            return s
    return INCENSE_STYLES[1]


# 上香结束后的随机祝福语（良性、积极、每次随机）
INCENSE_BLESSINGS = [
    "上香祈福 · 关公护佑，平安顺遂",
    "三炷清香 · 所求皆如愿，所行化坦途",
    "诚心上香 · 财源广进，事业顺遂",
    "清香敬圣 · 阖家安康，福气常伴",
    "香火兴旺 · 好运连连，诸事吉祥",
    "心诚则灵 · 烦恼随风散，喜事自会来",
    "上香礼敬 · 正气护身，万事顺心",
    "三炷清香 · 前程似锦，步步高升",
    "关帝赐福 · 出入平安，贵人相助",
    "一炷清香 · 身心康泰，笑口常开",
    "香烟达天 · 霉运远离，福星高照",
    "上香祈愿 · 家和业兴，财喜双全",
    "诚心拜圣 · 所盼皆成真，所愿皆成",
    "清香一炷 · 平安喜乐，顺风顺水",
    "关公在上 · 忠义护佑，日子越过越红火",
    "上香祈福 · 心怀善念，好运自来",
    "三炷清香 · 身体康健，家人平安",
    "诚心敬香 · 财路通达，生意兴隆",
    "清香祈福 · 事事顺意，天天开心",
    "上香拜圣 · 远离烦忧，喜乐长安",
    "一炷诚香 · 所念皆安，所愿皆成",
    "香火长明 · 家宅安宁，福禄自来",
    "敬香一礼 · 身心康健，气运常新",
    "青烟袅袅 · 好运常伴，喜事连连",
    "诚敬上香 · 事业稳进，财喜盈门",
    "清香达愿 · 家人和睦，岁月安暖",
    "上香礼圣 · 正气长存，百事无忧",
    "心香一瓣 · 前路光明，所求顺遂",
    "香绕金炉 · 平安顺意，福泽绵长",
    "三炷敬香 · 灾厄远离，吉庆常随",
]


def _smoothstep(a, b, x):
    try:
        if b <= a:
            return 1.0 if x >= b else 0.0
        t = max(0.0, min(1.0, (x - a) / float(b - a)))
        return t * t * (3.0 - 2.0 * t)
    except Exception:
        return 0.0

# GitHub Releases 在线更新：默认使用本项目仓库，设置页「关于 → 更新仓库」可改成自己的仓库
UPDATE_REPO = "Fiy414/xuanzhu"
# Release 附件使用 ASCII 文件名，避免 GitHub 把中文附件名规范化成 default.md
UPDATE_ASSET_NAME = f"xuanzhu-V{VERSION}-win64.exe"
UPDATE_MANIFEST_NAME = "update.json"

# 数据目录统一改名为 xuanzhu；首次启动时如发现旧目录 ArtFloat，自动整体搬到新目录
DEFAULT_DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "xuanzhu"
LEGACY_DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "ArtFloat"
try:
    if (not DEFAULT_DATA_DIR.exists()) and LEGACY_DATA_DIR.exists():
        shutil.move(str(LEGACY_DATA_DIR), str(DEFAULT_DATA_DIR))
except Exception:
    pass
# 自定义数据位置：只在固定默认目录保留一个小指针文件，数据本体全部放在用户选的位置
DATA_LOCATION_FILE = DEFAULT_DATA_DIR / "location.txt"


def resolve_data_dir():
    """读取自定义数据位置（location.txt）；没设置或路径失效时回落到默认目录。"""
    try:
        if DATA_LOCATION_FILE.is_file():
            raw = DATA_LOCATION_FILE.read_text(encoding="utf-8").strip()
            if raw:
                p = Path(raw).expanduser()
                if p.is_absolute() and p.is_dir():
                    return p
    except Exception:
        pass
    return DEFAULT_DATA_DIR


DATA_DIR = resolve_data_dir()
CACHE_DIR = DATA_DIR / "cache"
WALL_DIR = DATA_DIR / "wallpapers"
FAV_DIR = DATA_DIR / "favorites"
CONFIG_PATH = DATA_DIR / "config.json"


def virtual_screen_rect(root=None):
    """整个虚拟桌面（支持第二/第三块屏及左侧/上方坐标为负的副屏）：返回 (x, y, w, h)。"""
    try:
        u = ctypes.windll.user32
        vx = int(u.GetSystemMetrics(76))   # SM_XVIRTUALSCREEN
        vy = int(u.GetSystemMetrics(77))   # SM_YVIRTUALSCREEN
        vw = int(u.GetSystemMetrics(78))   # SM_CXVIRTUALSCREEN
        vh = int(u.GetSystemMetrics(79))   # SM_CYVIRTUALSCREEN
        if vw > 0 and vh > 0:
            return vx, vy, vw, vh
    except Exception:
        pass
    try:
        return 0, 0, int(root.winfo_screenwidth()), int(root.winfo_screenheight())
    except Exception:
        return 0, 0, 1920, 1080


def monitor_work_rects():
    """返回所有物理显示器的可用工作区矩形 [(left, top, right, bottom), ...]（不含任务栏）。
    注意：多屏排列成不规则形状时，虚拟桌面外接矩形里会有「没有显示器」的空洞，不能只用外接矩形判断窗口是否可见。"""
    rects = []
    if sys.platform == "win32":
        try:
            from ctypes import wintypes
            u = ctypes.windll.user32

            class _MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

            proc_type = ctypes.WINFUNCTYPE(
                wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

            @proc_type
            def _cb(hmon, hdc, lprect, lparam):
                try:
                    mi = _MONITORINFO()
                    mi.cbSize = ctypes.sizeof(_MONITORINFO)
                    if u.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                        r = mi.rcWork
                        if r.right > r.left and r.bottom > r.top:
                            rects.append((int(r.left), int(r.top), int(r.right), int(r.bottom)))
                except Exception:
                    pass
                return True

            u.EnumDisplayMonitors(0, 0, _cb, 0)
        except Exception:
            rects = []
    if not rects:
        try:
            m = monitor_rect_near_window(None)
            if m[2] > m[0] and m[3] > m[1]:
                rects = [m]
        except Exception:
            rects = []
    return rects


def default_window_position(w, h, rects=None):
    """主显示器右下角的默认悬浮窗位置。"""
    if rects is None:
        rects = monitor_work_rects()
    if not rects:
        vx, vy, vw, vh = virtual_screen_rect()
        rects = [(vx, vy, vx + vw, vy + vh)]
    primary = None
    for (l, t, r, b) in rects:
        if l <= 0 < r and t <= 0 < b:
            primary = (l, t, r, b)
            break
    if primary is None:
        primary = rects[0]
    l, t, r, b = primary
    return max(l, r - int(w) - 36), max(t, b - int(h) - 96)


def clamp_window_to_visible(x, y, w, h, rects=None):
    """把窗口左上角约束到实际显示器可见区域内；保存的位置落在多屏空洞/已拔掉的屏幕上时回到主屏右下角默认位置。"""
    try:
        w, h = int(w), int(h)
    except Exception:
        w, h = 440, 310
    if rects is None:
        rects = monitor_work_rects()
    if not rects:
        vx, vy, vw, vh = virtual_screen_rect()
        rects = [(vx, vy, vx + vw, vy + vh)]
    # 先找与窗口相交面积最大的一块实际显示器
    best = None
    best_area = 0
    for (l, t, r, b) in rects:
        ix1, iy1 = max(x, l), max(y, t)
        ix2, iy2 = min(x + w, r), min(y + h, b)
        if ix2 > ix1 and iy2 > iy1:
            area = (ix2 - ix1) * (iy2 - iy1)
            if area > best_area:
                best_area = area
                best = (l, t, r, b)
    # 至少要有足够可抓取/可看到的一块露在显示器上，否则视为丢失
    need_area = max(1, min(w, 120)) * max(1, min(h, 80))
    if best is not None and best_area >= need_area * 0.5:
        l, t, r, b = best
        cx = max(l, min(max(l, r - w), int(x)))
        cy = max(t, min(max(t, b - h), int(y)))
        return cx, cy
    # 位置不可见：回到主显示器右下角默认位置
    return default_window_position(w, h, rects)


def place_toplevel_exact(win, w, h, x, y):
    """给无边框透明小窗定位：Tk geometry + Win32 SetWindowPos 双保险，窗口刚缩放/移动时也不会丢位置。"""
    w, h, x, y = int(w), int(h), int(x), int(y)
    try:
        win.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            u = ctypes.windll.user32
            uid = win.winfo_id()
            hwnd = u.GetAncestor(uid, 2) or u.GetParent(uid) or uid
            # SWP_NOZORDER | SWP_NOACTIVATE：不改层级、不抢焦点，只精确摆位置
            u.SetWindowPos(hwnd, 0, x, y, w, h, 0x0004 | 0x0010)
        except Exception:
            pass


def monitor_rect_near_window(hwnd=None):
    """窗口所在的物理显示器矩形（left, top, right, bottom）；窗口在哪块屏，大屏特效就铺在哪块屏。"""
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        hmon = u.MonitorFromWindow(hwnd, 2) if hwnd else None   # MONITOR_DEFAULTTONEAREST
        if not hmon:
            pt = wintypes.POINT(int(u.GetSystemMetrics(0) // 2), int(u.GetSystemMetrics(1) // 2))
            hmon = u.MonitorFromPoint(pt, 2)

        class _MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if hmon and u.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcMonitor
            if r.right > r.left and r.bottom > r.top:
                return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:
        pass
    vx, vy, vw, vh = virtual_screen_rect()
    return vx, vy, vx + vw, vy + vh


# ---------------------------------------------------------------- 低占用节能（CPU / 内存 / 磁盘）
def set_eco_priority():
    """把本进程降到「低于正常」优先级并关闭优先级提升：前台软件、游戏、直播更优先拿到 CPU。"""
    try:
        k32 = ctypes.windll.kernel32
        h = k32.GetCurrentProcess()
        k32.SetPriorityClass(h, 0x00004000)        # BELOW_NORMAL_PRIORITY_CLASS
        k32.SetProcessPriorityBoost(h, True)       # 不再临时抢占前台时间片
    except Exception:
        pass


def trim_working_set():
    """让系统回收本进程暂时用不到的物理内存页（隐藏到托盘 / 特效播完 / 保存设置后调用）。"""
    try:
        h = ctypes.windll.kernel32.GetCurrentProcess()
        try:
            ctypes.windll.psapi.EmptyWorkingSet(h)
        except Exception:
            ctypes.windll.kernel32.SetProcessWorkingSetSize(h, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
    except Exception:
        pass


def dbg(msg):
    """设置环境变量 ART_FLOAT_DEBUG=1 时把窗口定位过程写入 debug.log，便于排查坐标问题。"""
    if not os.environ.get("ART_FLOAT_DEBUG"):
        return
    try:
        with open(DATA_DIR / "debug.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except Exception:
        pass


def asset_file(name: str):
    """在源码运行 / 打包 exe / 用户移动后的目录里查找 assets 文件。"""
    cands = []
    try:
        base = getattr(sys, "_MEIPASS", None)
        if base:
            cands.append(Path(base) / "assets" / name)
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
        else:
            exe_dir = Path(__file__).resolve().parent
        src_dir = Path(__file__).resolve().parent if "__file__" in globals() else exe_dir
        for d in (exe_dir, src_dir, exe_dir / "xuanzhu", src_dir / "xuanzhu", exe_dir / "ArtFloat", src_dir / "ArtFloat", exe_dir.parent):
            cands.append(d / "assets" / name)
    except Exception:
        pass
    for c in cands:
        try:
            if c.exists():
                return c
        except Exception:
            pass
    return None


def tray_icon_image():
    """任务栏托盘小图标：优先用程序图标，找不到就用 PIL 画一个金框小画兜底。"""
    try:
        p = asset_file("icon.png")
        if p:
            with Image.open(p) as im:
                im.load()
                return im.convert("RGBA").resize((64, 64), Image.LANCZOS)
        p = asset_file("icon.ico")
        if p:
            with Image.open(p) as im:
                im.load()
                return im.convert("RGBA")
    except Exception:
        pass
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2, 2, 61, 61], radius=10, fill=(31, 58, 95, 255))
    d.rectangle([10, 13, 53, 50], fill=(178, 214, 232, 255))
    d.polygon([(10, 46), (24, 29), (36, 42), (44, 33), (53, 46), (53, 50), (10, 50)], fill=(58, 120, 92, 255))
    d.rounded_rectangle([4, 4, 59, 59], radius=9, outline=(232, 196, 106, 255), width=4)
    return im


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36 XuanFuGuaJian/1.0"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}

PRESET_META = [
    ("met_european", "大都会艺术博物馆 · 欧洲名画", "纽约大都会开放版权馆藏，欧洲绘画 2600+ 幅"),
    ("cleveland_landscape", "克利夫兰艺术博物馆 · 风景油画", "CC0 公有领域风景油画"),
    ("cleveland_paintings", "克利夫兰艺术博物馆 · 经典油画", "CC0 公有领域经典绘画 3900+ 幅"),
    ("cleveland_impressionism", "克利夫兰艺术博物馆 · 印象派", "CC0 公有领域印象派油画"),
    ("bing", "Bing 每日风景", "必应每日壁纸，自然风光摄影"),
    ("picsum", "随机摄影 · Unsplash", "Lorem Picsum 提供的 Unsplash 摄影师作品"),
    ("guanyu", "本地精选 · 霸气关公（10 张 · 10 款专属大屏特效）", "金龙破云 / 青龙惊雷 / 烈火金甲 / 赤兔落日 / 青龙雷斩 / 烈焰赤兔 / 金龙神威 / 月夜斩蛟 / 残阳破军 / 神火天威，每张配不同大屏特效"),
]
PRESET_KEYS = [k for k, _, _ in PRESET_META]
PRESET_NAMES = {k: n for k, n, _ in PRESET_META}

FRAME_META = [
    ("minimal", "极简细边"),
    ("painting", "名画画框 · 鎏金浮雕"),
    ("classical", "古典 · 胡桃木鎏金"),
    ("antique", "古老 · 做旧铜木"),
    ("tech", "科技 · 霓虹"),
    ("chinese", "中式 · 朱漆回纹"),
    # ---- 以下为新增：中国风 / 工艺 / 艺术流派 / 现代风格 等 24 种 ----
    ("scroll", "中国画卷 · 绫裱卷轴"),
    ("ink", "国风水墨 · 宣纸留白"),
    ("celadon", "青瓷 · 冰裂纹"),
    ("cloisonne", "景泰蓝 · 掐丝珐琅"),
    ("rosewood", "红木 · 雕花镶铜"),
    ("jade", "玉璧 · 金镶玉"),
    ("bamboo", "竹韵 · 竹节边框"),
    ("baroque", "巴洛克 · 金色雕花"),
    ("rococo", "洛可可 · 粉金贝壳"),
    ("artdeco", "装饰艺术 · 几何金线"),
    ("artnouveau", "新艺术 · 藤蔓曲线"),
    ("gothic", "哥特 · 彩窗尖拱"),
    ("renaissance", "文艺复兴 · 石雕框"),
    ("museum", "美术馆 · 白卡纸衬边"),
    ("film", "胶片 · 暗房"),
    ("hologram", "全息 · 幻彩琉璃"),
    ("cyber", "赛博朋克 · 电路板"),
    ("pixel", "像素 · 8-Bit 游戏框"),
    ("vaporwave", "蒸汽波 · 粉蓝落日"),
    ("steampunk", "蒸汽朋克 · 齿轮铜管"),
    ("glass", "玻璃 · 磨砂亚克力"),
    ("origami", "和纸 · 折纸边"),
    ("starry", "星空 · 银河光边"),
    ("vintage", "复古相片 · 老照片边"),
    # ---- 专属特效边框（V1.0 新增）----
    ("guanyu", "关公 · 青龙耀金（霸气专属特效）"),
]
FRAME_KEYS = [k for k, _ in FRAME_META]
FRAME_NAMES = dict(FRAME_META)
FRAME_KEY_BY_NAME = {n: k for k, n in FRAME_META}

# 边框是否绘制发光 / 光效（全局开关，设置里可切换）
FRAME_GLOW = True


def set_frame_glow(enabled: bool):
    global FRAME_GLOW
    FRAME_GLOW = bool(enabled)

# 鼠标悬停时显示 5 个快捷按钮（悬浮在画框外上方居中）；其余功能统一在鼠标右键菜单
TOOLBAR_ACTIONS = [
    ("prev", "上一张", "◀ 上一张"),
    ("pause", "暂停 / 继续轮播", "暂停"),
    ("next", "下一张", "下一张 ▶"),
    ("topmost", "置顶 / 取消置顶（小钉：金色=压在一切窗口前，灰色=只贴桌面）", "置顶"),
    ("hide", "关闭（最小化到任务栏托盘图标）", "关闭"),
]
TOOLBAR_ACTION_KEYS = [k for k, _, _ in TOOLBAR_ACTIONS]
TOOLBAR_ACTION_NAMES = {k: n for k, n, _ in TOOLBAR_ACTIONS}
DEFAULT_ACTIONS = ["prev", "pause", "next", "topmost", "hide"]

# ---- 自定义快捷键：每个动作可任选一个按键（只在点击过悬浮窗、画窗有焦点时生效）
SHORTCUT_ACTIONS = [
    ("prev", "上一张"),
    ("next", "下一张"),
    ("source_prev", "上一个图源 / 文件夹"),
    ("source_next", "下一个图源 / 文件夹"),
    ("pause", "暂停 / 继续轮播"),
    ("pin", "定格 / 恢复轮播"),
    ("wallpaper", "设为壁纸"),
    ("lock", "固定 / 取消固定位置"),
    ("hide", "关闭到任务栏"),
    ("settings", "打开设置"),
    ("text", "悬停文字 开 / 关"),
]
SHORTCUT_KEY_NONE = "（不设置）"
SHORTCUT_KEYS = [SHORTCUT_KEY_NONE, "Left", "Right", "Up", "Down", "Space"] + [chr(c) for c in range(65, 91)]
DEFAULT_SHORTCUTS = {
    "prev": "Left",
    "next": "Right",
    "source_prev": "Up",
    "source_next": "Down",
    "pause": "Space",
    "pin": "P",
    "wallpaper": "S",
    "lock": "L",
    "hide": "H",
    "settings": "O",
    "text": "T",
}

BUNDLED_GUANYU_DIR_NAME = "霸气关公那10张"


def bundled_guanyu_dir():
    """默认本地图片文件夹：首次运行把内置的 10 张金线霸气关公图释放到这里，并自动加入图源。"""
    return Path(DATA_DIR) / BUNDLED_GUANYU_DIR_NAME


def _default_guan_path() -> str:
    """默认给「图片1 · 关公」找一张现成的霸气关公图（优先内置的「霸气关公那10张」里 02 青龙惊雷）。"""
    try:
        bundled = bundled_guanyu_dir()
        p02 = bundled / "霸气关公_02_青龙惊雷.jpg"
        if p02.is_file() or asset_file("guanyu_wall_02.jpg") is not None:
            return str(p02)
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
        else:
            exe_dir = Path(__file__).resolve().parent
        for base in (exe_dir, exe_dir.parent, Path(__file__).resolve().parent.parent):
            for folder in (BUNDLED_GUANYU_DIR_NAME, "霸气关公", "霸气关公_候选"):
                d = base / folder
                if d.is_dir():
                    imgs = sorted([p for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS])
                    for p in imgs:
                        if "02" in p.name or "青龙" in p.name:
                            return str(p)
                    if imgs:
                        return str(imgs[0])
    except Exception:
        pass
    return ""


# 4 张现代霸气关公 → 4 套不同大屏特效（每套用自己那张图抠出来的透明人物 + 专属动画/配色/音效）
GUANYU_SHOWS = [
    {
        "idx": 1, "style": "jinlong", "title": "金龙破云", "sub": "金龙咆哮 · 万道金光",
        "image": "霸气关公_01_金龙破云.jpg",
        "cutout": "guanyu_01_jinlong.png",
        "sfx": "sfx_guanyu_01_jinlong.wav",
        "slash": "右上起刀，金色刀光斜斩到左下",
    },
    {
        "idx": 2, "style": "qinglong", "title": "青龙惊雷", "sub": "青龙惊雷 · 雷霆电弧",
        "image": "霸气关公_02_青龙惊雷.jpg",
        "cutout": "guanyu_02_qinglong.png",
        "sfx": "sfx_guanyu_02_qinglong.wav",
        "slash": "举刀蓄雷，青白刀光自上劈落",
    },
    {
        "idx": 3, "style": "liehuo", "title": "烈火金甲", "sub": "烈火金甲 · 怒目焚天",
        "image": "霸气关公_03_烈火金甲.jpg",
        "cutout": "guanyu_03_liehuo.png",
        "sfx": "sfx_guanyu_03_liehuo.wav",
        "slash": "近景横刀，烈焰刀光横扫全屏",
    },
    {
        "idx": 4, "style": "chitu", "title": "赤兔落日", "sub": "赤兔落日 · 残阳疾风",
        "image": "霸气关公_04_赤兔落日.jpg",
        "cutout": "guanyu_04_chitu.png",
        "sfx": "sfx_guanyu_04_chitu.wav",
        "slash": "横刀策马，残阳刀光自左向右掠过",
    },
    {
        "idx": 5, "style": "leizhan", "title": "青龙雷斩", "sub": "青龙雷斩 · 霹雳刀光",
        "image": "霸气关公_05_青龙雷斩.jpg",
        "cutout": "guanyu_05_leizhan.png",
        "sfx": "sfx_guanyu_05_leizhan.wav",
        "slash": "举刀劈落，青白雷光自上斩下",
    },
    {
        "idx": 6, "style": "chiyan", "title": "烈焰赤兔", "sub": "烈焰赤兔 · 火马冲锋",
        "image": "霸气关公_06_烈焰赤兔.jpg",
        "cutout": "guanyu_06_chiyan.png",
        "sfx": "sfx_guanyu_06_chiyan.wav",
        "slash": "策马冲锋，赤焰刀光自左向右横扫",
    },
    {
        "idx": 7, "style": "jinwei", "title": "金龙神威", "sub": "金龙神威 · 金环镇岳",
        "image": "霸气关公_07_金龙神威.jpg",
        "cutout": "guanyu_07_jinwei.png",
        "sfx": "sfx_guanyu_07_jinwei.wav",
        "slash": "拄刀镇岳，金色刀光自上而下重压",
    },
    {
        "idx": 8, "style": "yuezhan", "title": "月夜斩蛟", "sub": "月夜斩蛟 · 寒月断浪",
        "image": "霸气关公_08_月夜斩蛟.jpg",
        "cutout": "guanyu_08_yuezhan.png",
        "sfx": "sfx_guanyu_08_yuezhan.wav",
        "slash": "挥刀上挑，寒蓝刀光自下而上斜斩",
    },
    {
        "idx": 9, "style": "pojun", "title": "残阳破军", "sub": "残阳破军 · 破阵千军",
        "image": "霸气关公_09_残阳破军.jpg",
        "cutout": "guanyu_09_pojun.png",
        "sfx": "sfx_guanyu_09_pojun.wav",
        "slash": "横刀策马，残阳刀光自右向左横扫",
    },
    {
        "idx": 10, "style": "shenwei", "title": "神火天威", "sub": "神火天威 · 金雷焚天",
        "image": "霸气关公_10_神火天威.jpg",
        "cutout": "guanyu_10_shenwei.png",
        "sfx": "sfx_guanyu_10_shenwei.wav",
        "slash": "近景举刀，金雷刀光自下而上劈天",
    },
]
GUANYU_STYLE_KEYS = ("jinlong", "qinglong", "liehuo", "chitu",
                     "leizhan", "chiyan", "jinwei", "yuezhan", "pojun", "shenwei")


def guanyu_show_by_style(style):
    for it in GUANYU_SHOWS:
        if it["style"] == style:
            return it
    return None


def guanyu_show_by_idx(idx_1based):
    try:
        i = int(idx_1based) - 1
        if 0 <= i < len(GUANYU_SHOWS):
            return GUANYU_SHOWS[i]
    except Exception:
        pass
    return None


def guanyu_style_for(item=None, slot=None, path="", name="", title=""):
    """按当前图片/槽位判断它属于 4 款关公大屏特效中的哪一款；认不出就返回 classic。"""
    if isinstance(slot, dict) and slot.get("guanyu_style") in GUANYU_STYLE_KEYS:
        return slot["guanyu_style"]
    parts = []
    if item is not None:
        parts += [str(getattr(item, "title", "") or ""), str(getattr(item, "full", "") or ""),
                  str(getattr(item, "preview", "") or "")]
    parts += [str(path or ""), str(name or ""), str(title or "")]
    txt = " ".join(parts)
    # 先按编号精确匹配（避免“青龙雷斩”被泛词“青龙”误判成 02）
    for i, key in enumerate(GUANYU_STYLE_KEYS, 1):
        tag = "%02d_" % i
        if tag in txt or ("guanyu_%02d" % i) in txt:
            return key
    # 再按标题专有词匹配（长词在前，避免“青龙/金龙/赤兔”泛词抢匹配）
    for k, key in (
        ("青龙雷斩", "leizhan"), ("雷斩", "leizhan"),
        ("烈焰赤兔", "chiyan"), ("火马", "chiyan"),
        ("金龙神威", "jinwei"), ("金环", "jinwei"),
        ("月夜斩蛟", "yuezhan"), ("斩蛟", "yuezhan"), ("断浪", "yuezhan"),
        ("残阳破军", "pojun"), ("破军", "pojun"), ("破阵", "pojun"),
        ("神火天威", "shenwei"), ("神火", "shenwei"), ("焚天", "shenwei"),
        ("金龙破云", "jinlong"), ("破云", "jinlong"),
        ("青龙惊雷", "qinglong"), ("惊雷", "qinglong"),
        ("烈火金甲", "liehuo"), ("金甲", "liehuo"), ("怒目", "liehuo"),
        ("赤兔落日", "chitu"), ("落日", "chitu"),
    ):
        if k in txt:
            return key
    return "classic"


def default_custom_slots():
    """右键菜单里的 1–5 自定义图片：默认第 1 张命名为「关公」并填入候选图（若存在）。"""
    slots = []
    for i in range(5):
        slots.append({"name": ("关公" if i == 0 else ""), "path": (_default_guan_path() if i == 0 else ""),
                      "sfx": True})
    return slots


def normalize_custom_slots(raw):
    """把 custom_slots 规整成固定 5 项：[{name, path, sfx}]。"""
    out = default_custom_slots()
    if isinstance(raw, list):
        for i in range(5):
            if i < len(raw) and isinstance(raw[i], dict):
                it = raw[i]
                out[i]["name"] = str(it.get("name") or "").strip()[:24]
                out[i]["path"] = str(it.get("path") or "").strip()
                out[i]["sfx"] = bool(it.get("sfx", True))
    # 旧版「霸气关公_候选」文件夹已整理成「霸气关公」：旧路径自动改到新位置
    for s in out:
        p = s.get("path") or ""
        if p and not os.path.isfile(p):
            try:
                bn = os.path.basename(p)
                r = bundled_guanyu_dir()
                if (r / bn).is_file():
                    s["path"] = str(r / bn)
                    continue
                r = guanyu_root()
                if r is not None and (r / bn).is_file():
                    s["path"] = str(r / bn)
            except Exception:
                pass
    return out


MIN_WIN_W, MIN_WIN_H = 120, 90   # 允许手动缩到很小；许愿符等挂件会跟着等比缩小

DEFAULT_CONFIG = {
    "cfg_version": 15,
    "update_repo": UPDATE_REPO,     # GitHub 更新仓库（默认已填 Fiy414/xuanzhu，可改成自己的仓库）
    "skin": "auto",                 # 设置界面皮肤：auto 跟随系统 / day 白天版 / night 黑夜版
    "charm_enabled": True,          # 左侧「许愿符」好运挂件（可在设置或右键关闭隐藏）
    "charm_attached_show": True,    # 已贴到画框下方的 3 张符是否持续显示（关掉＝隐藏已贴上的符）
    "charm_fade_start_h": 4.0,      # 贴上的符贴满多少小时后开始慢慢变透明（小时）
    "charm_fade_total_h": 12.0,     # 贴满多少小时后完全透明消失（小时）
    "charm_attached": [],           # 已贴上符的持久化记录 [{"text": "...", "ts": 贴上的时间戳}]
    "charm_base_w": 0,              # 基准窗口尺寸：此尺寸下许愿符为 V5 原始大小，缩小/放大窗口时按比例缩放
    "charm_base_h": 0,
    "paused": False,                # 轮播暂停状态持久化（手动选壁纸/暂停后重启也保持，不自动轮播）
    "manual_current": None,         # 手动选中的固定壁纸（如自定义图片 1）：重启后仍显示这张、不轮播
    "interval": 20,
    "width": 440,
    "height": 310,
    "opacity": 0.97,
    "fit": "cover",
    "frame": "painting",
    "frame_glow": True,
    # 图源专属特效：播放「霸气关公」图源时自动套用「关公 · 青龙耀金」边框 + 悬浮火星流光
    "theme_fx": True,
    "frame_fixed": 0,  # 0=边框厚度随窗口比例自动；>0=固定像素厚度（手动拖拽缩放后锁定为开始时的宽度）
    "click_to_wallpaper": False,
    "show_label": False,
    "hover_show_label": False,
    "hover_toolbar": True,
    "auto_ratio": True,
    "locked": False,
    "toolbar_actions": list(DEFAULT_ACTIONS),
    # 右键 1–5 自定义图片 + 换图全屏特效开关
    "custom_slots": default_custom_slots(),
    "slot_fx": True,
    "slot_fx_opacity": 0.92,
    "incense_type": "hongjin",      # 三击上香仪式的香型（见 INCENSE_STYLES）
    "shortcuts": dict(DEFAULT_SHORTCUTS),
    "active_source": "all",
    "topmost": False,
    "autostart": False,
    "geometry": "",
    "preset_sources": {
        # 默认只展示本地「霸气关公那10张」：内置在线图源全部关闭，避免新用户一打开就连网加载别的图
        "guanyu": False,
        "met_european": False,
        "cleveland_landscape": False,
        "cleveland_paintings": False,
        "cleveland_impressionism": False,
        "bing": False,
        "picsum": False,
    },
    "folder_sources": [{"path": str(bundled_guanyu_dir()), "enabled": True}],
    "custom_sources": [],
}

# ---------------------------------------------------------------- Windows API
user32 = ctypes.windll.user32 if sys.platform == "win32" else None
gdi32 = ctypes.windll.gdi32 if sys.platform == "win32" else None
if user32:
    user32.SystemParametersInfoW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
    user32.SystemParametersInfoW.restype = ctypes.c_int


def apply_wallpaper(path: str):
    if not user32:
        raise RuntimeError("仅支持 Windows")
    ok = user32.SystemParametersInfoW(20, 0, str(path), 3)  # SPI_SETDESKWALLPAPER
    if not ok:
        raise RuntimeError("系统未能设置壁纸")


def set_autostart(enable: bool):
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        if enable:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}"'
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                exe = pyw if pyw.exists() else Path(sys.executable)
                cmd = f'"{exe}" "{Path(__file__).resolve()}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            for old_name in ("悬浮挂件", "ArtFloat"):  # 旧名字自启动项一并清掉，避免重复
                try:
                    winreg.DeleteValue(key, old_name)
                except FileNotFoundError:
                    pass
        else:
            for vname in (APP_NAME, "悬浮挂件", "ArtFloat"):
                try:
                    winreg.DeleteValue(key, vname)
                except FileNotFoundError:
                    pass
        winreg.CloseKey(key)
    except Exception:
        pass


# ---------------------------------------------------------------- utilities
def ensure_dirs():
    for d in (DATA_DIR, CACHE_DIR, WALL_DIR, FAV_DIR):
        d.mkdir(parents=True, exist_ok=True)
    try:
        ensure_bundled_guanyu_folder()
    except Exception:
        pass


def _paths_same(a, b):
    try:
        return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))
    except Exception:
        return str(a) == str(b)


def _merge_move_tree(src, dst):
    """把 src 移动并合并到 dst（同名文件以当前数据为准覆盖），用于换数据文件夹时完整迁移旧数据。"""
    src, dst = Path(src), Path(dst)
    if src.is_dir():
        if dst.exists() and not dst.is_dir():
            dst.unlink()
        dst.mkdir(parents=True, exist_ok=True)
        for child in list(src.iterdir()):
            _merge_move_tree(child, dst / child.name)
        try:
            src.rmdir()
        except OSError:
            pass
    else:
        if dst.exists():
            if dst.is_dir():
                shutil.rmtree(dst, ignore_errors=True)
            else:
                try:
                    dst.unlink()
                except Exception:
                    pass
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))


def _refresh_wallpaper_after_move(old_dir, new_dir):
    """如果 Windows 当前桌面壁纸指向旧数据目录里的壁纸文件，迁移后重新指向新路径。"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_READ) as k:
            cur, _typ = winreg.QueryValueEx(k, "WallPaper")
        if cur:
            try:
                rel = Path(cur).resolve().relative_to(Path(old_dir).resolve())
            except Exception:
                rel = None
            if rel is not None:
                np = Path(new_dir) / rel
                if np.is_file():
                    apply_wallpaper(str(np))
    except Exception:
        pass


def migrate_data_dir(new_dir):
    """把当前数据文件夹（配置、收藏、缓存、壁纸等）整体迁移到 new_dir，并记住新位置。

    返回 (ok: bool, message: str)。
    """
    global DATA_DIR, CACHE_DIR, WALL_DIR, FAV_DIR, CONFIG_PATH
    old_dir = Path(DATA_DIR)
    try:
        new_dir = Path(new_dir).expanduser().resolve()
    except Exception as e:
        return False, f"路径无效：{e}"
    if _paths_same(old_dir, new_dir):
        return False, "已经在使用这个位置，不需要迁移"
    try:
        if new_dir == old_dir or old_dir in new_dir.parents:
            return False, "新位置不能设在旧数据文件夹里面，请换一个文件夹"
    except Exception:
        pass
    try:
        new_dir.mkdir(parents=True, exist_ok=True)
        # 先把旧目录里的所有内容搬过去（location.txt 是固定目录里的指针，不搬）
        if old_dir.is_dir():
            for entry in list(old_dir.iterdir()):
                if entry.name == "location.txt" and _paths_same(old_dir, DEFAULT_DATA_DIR):
                    continue
                try:
                    _merge_move_tree(entry, new_dir / entry.name)
                except Exception as e:
                    return False, f"迁移「{entry.name}」失败：{short_err(e)}"
        # 写入/移除自定义位置指针
        if _paths_same(new_dir, DEFAULT_DATA_DIR):
            try:
                DATA_LOCATION_FILE.unlink()
            except FileNotFoundError:
                pass
            except Exception:
                pass
        else:
            DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
            DATA_LOCATION_FILE.write_text(str(new_dir), encoding="utf-8")
        DATA_DIR = new_dir
        CACHE_DIR = DATA_DIR / "cache"
        WALL_DIR = DATA_DIR / "wallpapers"
        FAV_DIR = DATA_DIR / "favorites"
        CONFIG_PATH = DATA_DIR / "config.json"
        ensure_dirs()
        try:
            if not _paths_same(old_dir, new_dir):
                old_dir.rmdir()  # 只有彻底空了才删除旧目录
        except OSError:
            pass
        try:
            _refresh_wallpaper_after_move(old_dir, new_dir)
        except Exception:
            pass
        return True, f"数据已迁移到：{new_dir}"
    except Exception as e:
        return False, f"迁移失败：{short_err(e)}"


def restart_application():
    """启动一个新的悬浮挂件进程（迁移数据位置后让新进程读取新位置）。"""
    try:
        if getattr(sys, "frozen", False):
            args = [sys.executable]
            cwd = str(Path(sys.executable).resolve().parent)
        else:
            args = [sys.executable, os.path.abspath(__file__)]
            cwd = str(Path(__file__).resolve().parent)
        flags = 0
        if os.name == "nt":
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen(args, cwd=cwd, close_fds=True, creationflags=flags)
        return True
    except Exception:
        return False


def normalize_folder_sources(lst):
    """统一成 [{'path':..., 'enabled':bool}]，兼容旧版纯路径列表。"""
    out = []
    for it in (lst if isinstance(lst, list) else []):
        try:
            if isinstance(it, str) and it.strip():
                out.append({"path": os.path.normpath(it), "enabled": True})
            elif isinstance(it, dict) and it.get("path"):
                out.append({"path": os.path.normpath(str(it["path"])), "enabled": bool(it.get("enabled", True))})
        except Exception:
            pass
    seen, res = set(), []
    for f in out:
        k = f["path"].lower()
        if k not in seen:
            seen.add(k)
            res.append(f)
    return res


def normalize_shortcuts(d):
    res = dict(DEFAULT_SHORTCUTS)
    if isinstance(d, dict):
        for k, _ in SHORTCUT_ACTIONS:
            if k in d:
                v = str(d[k] or "").strip()
                if v in ("", SHORTCUT_KEY_NONE) or v not in SHORTCUT_KEYS:
                    res[k] = ""
                else:
                    res[k] = v
    # 同一个按键只留给排在前面的动作，避免一个键触发两个动作
    used = set()
    for k, _ in SHORTCUT_ACTIONS:
        v = res.get(k) or ""
        if v:
            if v in used:
                res[k] = ""
            else:
                used.add(v)
        else:
            res[k] = ""
    return res


_CONFIG_NEEDS_SAVE = False


def load_config() -> dict:
    global _CONFIG_NEEDS_SAVE
    _CONFIG_NEEDS_SAVE = False
    try:
        ensure_bundled_guanyu_folder()
    except Exception:
        pass
    is_new_config = not CONFIG_PATH.exists()
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    raw_version = 14 if is_new_config else 1
    if is_new_config:
        _CONFIG_NEEDS_SAVE = True
    try:
        if not is_new_config:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                try:
                    raw_version = int(raw.get("cfg_version", 1))
                except Exception:
                    raw_version = 1
                for k in ("cfg_version", "interval", "width", "height", "opacity", "fit", "frame", "frame_glow",
                          "frame_fixed", "theme_fx", "click_to_wallpaper", "show_label", "hover_show_label", "hover_toolbar",
                          "auto_ratio", "locked", "toolbar_actions", "custom_slots", "slot_fx", "slot_fx_opacity", "incense_type", "shortcuts", "active_source",
                          "skin", "charm_enabled", "charm_attached_show", "charm_fade_start_h", "charm_fade_total_h", "charm_attached",
                          "charm_base_w", "charm_base_h", "paused", "manual_current", "update_repo",
                          "topmost", "autostart", "geometry", "folder_sources", "custom_sources"):
                    if k in raw:
                        cfg[k] = raw[k]
                if isinstance(raw.get("preset_sources"), dict):
                    for k in PRESET_KEYS:
                        if k in raw["preset_sources"]:
                            cfg["preset_sources"][k] = bool(raw["preset_sources"][k])
    except Exception:
        pass
    # 老配置迁移：旧版默认“始终置顶”，新版默认只贴在桌面（其他窗口可以遮住）
    if raw_version < 2:
        cfg["topmost"] = False
        # 老配置里还没有「图源」快捷按钮：自动补上，方便在悬浮窗上直接切文件夹 / 图源
        acts = cfg.get("toolbar_actions")
        if isinstance(acts, list) and "source" not in acts:
            if "next" in acts:
                acts.insert(acts.index("next") + 1, "source")
            else:
                acts.append("source")
        cfg["cfg_version"] = 2
    # v3 迁移：悬浮窗快捷按钮栏新增「置顶」小钉按钮，老配置自动补上
    if raw_version < 3:
        acts = cfg.get("toolbar_actions")
        if isinstance(acts, list) and "topmost" not in acts:
            if "source" in acts:
                acts.insert(acts.index("source") + 1, "topmost")
            elif "next" in acts:
                acts.insert(acts.index("next") + 1, "topmost")
            else:
                acts.append("topmost")
        cfg["cfg_version"] = 3
    # v4 迁移（悬浮挂件 V1.0）：悬停按钮栏只保留 上一张 / 暂停 / 下一张 / 置顶 这 4 个，
    # 其余功能（图源、定格、设为壁纸、固定、消失、文字、设置、退出等）全部放进鼠标右键菜单
    if raw_version < 4:
        cfg["toolbar_actions"] = list(DEFAULT_ACTIONS)
        cfg["cfg_version"] = 4
    # v5 迁移（悬浮挂件 V1.0 关公霸气特效）：新增图源专属特效开关，默认开启
    if raw_version < 5:
        cfg["theme_fx"] = True
        cfg["cfg_version"] = 5
    # v6 迁移（V2.0：悬停 5 按钮 + 右键 1–5 自定义图片 + 换图全屏特效）
    if raw_version < 6:
        cfg["toolbar_actions"] = list(DEFAULT_ACTIONS)
        cfg["slot_fx"] = True
        cfg["slot_fx_opacity"] = 0.92
        cfg["custom_slots"] = normalize_custom_slots(cfg.get("custom_slots"))
        cfg["cfg_version"] = 6
    # v7 迁移（V3.0）：删除「辟邪画像」内置图源与古画，换成「霸气关公」4 张现代插画 + 4 款专属大屏特效
    if raw_version < 7:
        try:
            cfg.setdefault("preset_sources", {}).pop("ward", None)
            cfg["preset_sources"]["guanyu"] = True
        except Exception:
            pass
        act = str(cfg.get("active_source") or "all")
        if act in ("preset:ward",) or act.startswith("ward:"):
            cfg["active_source"] = "preset:guanyu"
        cfg["cfg_version"] = 7
    # v8 迁移（V5.0）：设置界面皮肤（白天/黑夜/跟随系统）+ 左侧「贴符」好运挂件，默认都开启
    if raw_version < 8:
        if cfg.get("skin") not in ("auto", "day", "night"):
            cfg["skin"] = "auto"
        if "charm_enabled" not in cfg:
            cfg["charm_enabled"] = True
        cfg["cfg_version"] = 8
    # v9 迁移（V5.1）：已贴到画框下方的许愿符默认持续显示，可在设置里单独关闭
    if raw_version < 9:
        if "charm_attached_show" not in cfg:
            cfg["charm_attached_show"] = True
        cfg["cfg_version"] = 9
    # v10 迁移（V5.2）：许愿符贴上后限时淡出消失（默认 4 小时后开始变透明，12 小时后完全消失）
    if raw_version < 10:
        if "charm_fade_start_h" not in cfg:
            cfg["charm_fade_start_h"] = 4.0
        if "charm_fade_total_h" not in cfg:
            cfg["charm_fade_total_h"] = 12.0
        if "charm_attached" not in cfg:
            cfg["charm_attached"] = []
        cfg["cfg_version"] = 10
    # v11 迁移（V5.4）：许愿符缩放基准尺寸、暂停状态持久化、手动固定壁纸（自定义图片 / 关公）
    if raw_version < 11:
        cfg["paused"] = bool(cfg.get("paused", False))
        if not isinstance(cfg.get("manual_current"), dict):
            cfg["manual_current"] = None
        try:
            if int(cfg.get("charm_base_w") or 0) <= 0 or int(cfg.get("charm_base_h") or 0) <= 0:
                cfg["charm_base_w"] = int(cfg.get("width", 440))
                cfg["charm_base_h"] = int(cfg.get("height", 310))
        except Exception:
            cfg["charm_base_w"], cfg["charm_base_h"] = 440, 310
        cfg["cfg_version"] = 11
        _CONFIG_NEEDS_SAVE = True
    # v12 迁移（V5.4 更新检查）：新增 GitHub 更新仓库配置
    if raw_version < 12:
        cfg["update_repo"] = normalize_update_repo(cfg.get("update_repo", "")) or UPDATE_REPO
        cfg["cfg_version"] = 12
        _CONFIG_NEEDS_SAVE = True
    # v13 迁移（V5.5 默认更新仓库）：旧版没填更新仓库的，自动预填项目仓库，点「检查更新」即可
    if raw_version < 13:
        if not normalize_update_repo(cfg.get("update_repo", "")):
            cfg["update_repo"] = UPDATE_REPO
        cfg["cfg_version"] = 13
        _CONFIG_NEEDS_SAVE = True
    # v14 迁移（V5.7 默认本地图源 + 5 个自定义槽位模板）：只补版本号，不强行改老用户已经选好的图源
    if raw_version < 14:
        cfg["cfg_version"] = 14
        _CONFIG_NEEDS_SAVE = True
    # v15 迁移（V5.8 上香仪式）：新增上香香型选择，默认红金线香
    if raw_version < 15:
        if "incense_type" not in cfg:
            cfg["incense_type"] = "hongjin"
        cfg["cfg_version"] = 15
        _CONFIG_NEEDS_SAVE = True
    # sanitize
    try:
        cfg["interval"] = max(3, min(3600, int(cfg["interval"])))
    except Exception:
        cfg["interval"] = 20
    try:
        cfg["width"] = max(MIN_WIN_W, min(1600, int(cfg["width"])))
        cfg["height"] = max(MIN_WIN_H, min(1200, int(cfg["height"])))
    except Exception:
        cfg["width"], cfg["height"] = 440, 310
    try:
        cfg["opacity"] = max(0.4, min(1.0, float(cfg["opacity"])))
    except Exception:
        cfg["opacity"] = 0.97
    if cfg.get("fit") not in ("cover", "contain"):
        cfg["fit"] = "cover"
    if cfg.get("frame") not in FRAME_NAMES:
        cfg["frame"] = "painting"
    cfg["click_to_wallpaper"] = bool(cfg.get("click_to_wallpaper", False))
    cfg["show_label"] = bool(cfg.get("show_label", False))
    cfg["hover_show_label"] = bool(cfg.get("hover_show_label", False))
    cfg["hover_toolbar"] = bool(cfg.get("hover_toolbar", True))
    cfg["auto_ratio"] = bool(cfg.get("auto_ratio", True))
    cfg["locked"] = bool(cfg.get("locked", False))
    if not isinstance(cfg.get("toolbar_actions"), list):
        cfg["toolbar_actions"] = list(DEFAULT_ACTIONS)
    else:
        seen = set()
        acts = []
        for k in cfg["toolbar_actions"]:
            if k in TOOLBAR_ACTION_NAMES and k not in seen:
                acts.append(k)
                seen.add(k)
        cfg["toolbar_actions"] = acts
    if not isinstance(cfg.get("folder_sources"), list):
        cfg["folder_sources"] = []
    cfg["folder_sources"] = normalize_folder_sources(cfg.get("folder_sources"))
    if not isinstance(cfg.get("custom_sources"), list):
        cfg["custom_sources"] = []
    cfg["frame_glow"] = bool(cfg.get("frame_glow", True))
    cfg["theme_fx"] = bool(cfg.get("theme_fx", True))
    cfg["slot_fx"] = bool(cfg.get("slot_fx", True))
    cfg["incense_type"] = normalize_incense_type(cfg.get("incense_type", "hongjin"))
    if cfg.get("skin") not in ("auto", "day", "night"):
        cfg["skin"] = "auto"
    cfg["charm_enabled"] = bool(cfg.get("charm_enabled", True))
    cfg["charm_attached_show"] = bool(cfg.get("charm_attached_show", True))
    cfg["paused"] = bool(cfg.get("paused", False))
    cfg["update_repo"] = normalize_update_repo(cfg.get("update_repo", "")) or UPDATE_REPO
    if str(cfg.get("update_repo") or "").strip().lower() == "fiy414/artfloat":
        cfg["update_repo"] = UPDATE_REPO
        _CONFIG_NEEDS_SAVE = True
    mc = cfg.get("manual_current")
    if isinstance(mc, dict) and str(mc.get("path") or "").strip():
        try:
            mc_idx = int(mc.get("index", 0) or 0)
        except Exception:
            mc_idx = 0
        cfg["manual_current"] = {
            "kind": "guanyu" if str(mc.get("kind") or "") == "guanyu" else "custom",
            "index": mc_idx,
            "path": str(mc.get("path") or "").strip(),
            "name": str(mc.get("name") or "").strip()[:60],
        }
    else:
        cfg["manual_current"] = None
    # 许愿符缩放基准：老配置第一次升级时以当前窗口尺寸为基准（该尺寸下符为 V5 原始大小）
    try:
        bw = int(cfg.get("charm_base_w") or 0)
        bh = int(cfg.get("charm_base_h") or 0)
    except Exception:
        bw, bh = 0, 0
    if bw <= 0 or bh <= 0:
        bw, bh = int(cfg["width"]), int(cfg["height"])
        _CONFIG_NEEDS_SAVE = True
    cfg["charm_base_w"] = max(MIN_WIN_W, min(1600, bw))
    cfg["charm_base_h"] = max(MIN_WIN_H, min(1200, bh))
    try:
        total_h = float(cfg.get("charm_fade_total_h", 12.0))
    except Exception:
        total_h = 12.0
    try:
        start_h = float(cfg.get("charm_fade_start_h", 4.0))
    except Exception:
        start_h = 4.0
    total_h = max(1.0, min(72.0, total_h))
    start_h = max(0.25, min(71.5, start_h))
    if start_h >= total_h:
        start_h = round(total_h / 2.0, 2)
    cfg["charm_fade_total_h"] = round(total_h, 2)
    cfg["charm_fade_start_h"] = round(start_h, 2)
    # 已贴符的持久化记录：最多 3 张，只保留字段完整的
    att_saved = cfg.get("charm_attached")
    clean_att = []
    if isinstance(att_saved, list):
        for it in att_saved:
            if isinstance(it, dict) and it.get("text"):
                try:
                    ts = float(it.get("ts", 0.0))
                except Exception:
                    ts = 0.0
                if ts > 0:
                    clean_att.append({"text": str(it["text"])[:4], "ts": ts})
    cfg["charm_attached"] = clean_att[:CHARM_MAX]
    try:
        cfg["slot_fx_opacity"] = round(max(0.15, min(1.0, float(cfg.get("slot_fx_opacity", 0.92)))), 2)
    except Exception:
        cfg["slot_fx_opacity"] = 0.92
    cfg["custom_slots"] = normalize_custom_slots(cfg.get("custom_slots"))
    try:
        cfg["frame_fixed"] = max(0, min(60, int(cfg.get("frame_fixed", 0) or 0)))
    except Exception:
        cfg["frame_fixed"] = 0
    cfg["topmost"] = bool(cfg.get("topmost", False))
    cfg["shortcuts"] = normalize_shortcuts(cfg.get("shortcuts"))
    cfg["active_source"] = str(cfg.get("active_source") or "all")
    if cfg["active_source"] != "all" and not cfg["active_source"].startswith(("folder:", "preset:", "custom:")):
        cfg["active_source"] = "all"
        cfg["active_source"] = str(cfg.get("active_source") or "all")
    if cfg["active_source"] in ("preset:ward",) or cfg["active_source"].startswith("ward:"):
        cfg["active_source"] = "all"
    return cfg


def save_config(cfg: dict):
    try:
        ensure_dirs()
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


_HTTP_POOL = None
_HTTP_POOL_LOCK = threading.Lock()


def _get_http_pool():
    """低占用：全局共享一个 urllib3 连接池 + 一个 SSLContext。
    原来 requests 每遇到一个新域名都会重新加载一遍根证书，在部分 Windows 上单次就要 1.4 秒 CPU；
    共享 SSLContext 后，首次请求只要约 0.1 秒，后续请求几乎 0 CPU。"""
    global _HTTP_POOL
    if _HTTP_POOL is None:
        with _HTTP_POOL_LOCK:
            if _HTTP_POOL is None:
                ctx = ssl.create_default_context()   # 使用 Windows 系统证书库，加载很快
                _HTTP_POOL = urllib3.PoolManager(
                    ssl_context=ctx, num_pools=12, maxsize=8, block=False)
    return _HTTP_POOL


class _HttpResponse:
    """让 urllib3 的响应兼容原来少量 requests.Response 用法（json/content/text/iter_content）。"""

    def __init__(self, raw, status, headers, stream=False):
        self._raw = raw
        self.status_code = int(status)
        self.headers = headers
        self._stream = stream

    @property
    def content(self):
        return self._raw.data or b""

    @property
    def text(self):
        enc = None
        try:
            enc = self._raw.headers.get_content_charset()
        except Exception:
            enc = None
        return self.content.decode(enc or "utf-8", errors="replace")

    def json(self):
        return json.loads(self.content.decode("utf-8-sig", errors="replace"))

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"服务器返回错误 {self.status_code}", response=self)

    def iter_content(self, chunk_size=65536):
        if not self._stream:
            data = self.content
            for i in range(0, len(data), chunk_size):
                yield data[i:i + chunk_size]
            return
        try:
            while True:
                chunk = self._raw.read(chunk_size)
                if not chunk:
                    break
                yield chunk
        finally:
            try:
                self._raw.close()
            except Exception:
                pass

    def close(self):
        try:
            self._raw.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def http_get(url, timeout=20, **kw):
    params = kw.pop("params", None)
    stream = bool(kw.pop("stream", False))
    headers = dict(HEADERS)
    extra_h = kw.pop("headers", None)
    if extra_h:
        headers.update(extra_h)
    if params:
        url = url + ("&" if "?" in url else "?") + urlencode(params, doseq=True)
    raw = _get_http_pool().request(
        "GET", url, headers=headers, timeout=timeout,
        preload_content=not stream, redirect=True,
        retries=urllib3.Retry(total=3, redirect=5, connect=3, read=2, backoff_factor=0.25,
                              raise_on_status=False))
    return _HttpResponse(raw, raw.status, raw.headers, stream=stream)


def short_err(e) -> str:
    s = str(e)
    low = s.lower()
    if "timed out" in low or "timeout" in low:
        return "网络超时"
    if isinstance(e, requests.exceptions.ConnectionError) or "connection" in low or "reset" in low or "10054" in low:
        return "网络连接失败"
    if isinstance(e, requests.exceptions.HTTPError):
        return f"服务器返回错误 {getattr(e.response, 'status_code', '')}".strip()
    return (s[:70] or e.__class__.__name__)


def download_bytes(url: str, timeout=45, tries=3, max_mb=80) -> bytes:
    last = None
    for i in range(tries):
        try:
            with http_get(url, timeout=timeout, stream=True) as r:
                r.raise_for_status()
                buf = io.BytesIO()
                n = 0
                for chunk in r.iter_content(65536):
                    if chunk:
                        n += len(chunk)
                        if n > max_mb * 1024 * 1024:
                            raise RuntimeError("图片文件过大")
                        buf.write(chunk)
                return buf.getvalue()
        except Exception as e:
            last = e
            time.sleep(0.7 * (i + 1))
    raise last


# ---------------------------------------------------------------- GitHub Releases 在线更新
def normalize_update_repo(value) -> str:
    """把 GitHub 仓库输入规整为 owner/repo；支持直接粘贴仓库网址。格式不对返回空字符串。"""
    s = str(value or "").strip()
    if not s:
        return ""
    m = re.match(r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", s, re.I)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    m = re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$", s)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    return ""


def parse_version_tuple(value):
    """从 V5.4 / 5.4.1 这类版本号里取出数字元组，便于比较版本高低。"""
    nums = re.findall(r"\d+", str(value or ""))
    if not nums:
        return ()
    return tuple(int(x) for x in nums[:4])


def is_newer_version(remote_version, current_version=None) -> bool:
    """remote_version 是否比当前版本新（按数字逐段比较，5.10 > 5.4）。"""
    rv = parse_version_tuple(remote_version)
    cv = parse_version_tuple(VERSION if current_version is None else current_version)
    if not rv or not cv:
        return False
    n = max(len(rv), len(cv))
    rv = rv + (0,) * (n - len(rv))
    cv = cv + (0,) * (n - len(cv))
    return rv > cv


def update_manifest_url(repo: str) -> str:
    return f"https://github.com/{repo}/releases/latest/download/{UPDATE_MANIFEST_NAME}"


def resolve_update_asset_url(repo: str, manifest: dict) -> str:
    """优先使用 GitHub API 返回的 Release 资产地址（api.github.com 在部分网络下比 github.com 稳定）；
    没有则使用 update.json 里的 url，最后按仓库 + 资产名拼 GitHub 最新 Release 下载地址。"""
    manifest = manifest or {}
    asset = str(manifest.get("asset") or UPDATE_ASSET_NAME).strip() or UPDATE_ASSET_NAME
    assets = manifest.get("_release_assets") or []
    if isinstance(assets, list):
        for a in assets:
            if isinstance(a, dict) and str(a.get("name") or "").lower() == asset.lower():
                au = str(a.get("url") or "").strip()
                if au.lower().startswith("https://"):
                    return au
    u = str(manifest.get("url") or "").strip()
    if u.lower().startswith(("https://", "http://")):
        return u
    return f"https://github.com/{repo}/releases/latest/download/{quote(asset)}"


def _fetch_latest_release(repo: str, timeout=10) -> dict:
    """通过 GitHub API 读取最新 Release（api.github.com 通常比 github.com 网页/下载入口更稳定）。"""
    r = http_get(
        f"https://api.github.com/repos/{repo}/releases/latest",
        timeout=timeout,
        headers={"Accept": "application/vnd.github+json", "Cache-Control": "no-cache"},
    )
    try:
        r.raise_for_status()
        data = r.json()
    finally:
        try:
            r.close()
        except Exception:
            pass
    if not isinstance(data, dict):
        raise ValueError("更新信息格式不正确")
    return data


def fetch_update_manifest(repo: str, timeout=10) -> dict:
    """读取 GitHub 最新 Release 里的 update.json。

    优先走 api.github.com：先拿最新 Release 的资产列表，再以 octet-stream 下载 update.json；
    这样即使 github.com 直连很慢或超时，也能正常检查更新。API 不可用时再回退到直连下载地址。
    """
    api_err = None
    try:
        release = _fetch_latest_release(repo, timeout=timeout)
    except Exception as e:
        api_err = e
        release = None
    if release is not None:
        assets = release.get("assets") if isinstance(release.get("assets"), list) else []
        upd = next(
            (a for a in assets
             if isinstance(a, dict) and str(a.get("name") or "").lower() == UPDATE_MANIFEST_NAME.lower()),
            None,
        )
        if upd is None:
            raise ValueError("最新 Release 里找不到 update.json 更新清单")
        asset_url = str(upd.get("url") or "").strip()
        browser_url = str(upd.get("browser_download_url") or "").strip()
        urls = [u for u in (asset_url, browser_url) if u.lower().startswith("https://")]
        last_err = None
        for u in urls:
            headers = {"Cache-Control": "no-cache"}
            if "/releases/assets/" in u:
                headers["Accept"] = "application/octet-stream"
            try:
                r = http_get(u, timeout=timeout, headers=headers)
                try:
                    r.raise_for_status()
                    data = r.json()
                finally:
                    try:
                        r.close()
                    except Exception:
                        pass
                if not isinstance(data, dict):
                    raise ValueError("更新信息格式不正确")
                data["_release_assets"] = [
                    {
                        "name": str(a.get("name") or ""),
                        "url": str(a.get("url") or ""),
                        "size": int(a.get("size") or 0),
                    }
                    for a in assets if isinstance(a, dict)
                ]
                return data
            except Exception as e:
                last_err = e
        if last_err is not None:
            raise last_err
        raise ValueError("最新 Release 里找不到 update.json 更新清单")
    # 回退：老式直连最新 Release 下载地址（GitHub 网络通畅时可用）
    try:
        r = http_get(update_manifest_url(repo), timeout=timeout, headers={"Cache-Control": "no-cache"})
        try:
            r.raise_for_status()
            data = r.json()
        finally:
            try:
                r.close()
            except Exception:
                pass
    except Exception:
        if api_err is not None:
            raise api_err
        raise
    if not isinstance(data, dict):
        raise ValueError("更新信息格式不正确")
    return data


def file_sha256(path, chunk_size=1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest().lower()


def download_update_file(url: str, dest, expected_sha256="", progress_cb=None, timeout=30, max_mb=400) -> dict:
    """流式下载更新包到 dest；下载完校验 SHA256，不一致就删除文件并报错。"""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    expected = str(expected_sha256 or "").strip().lower()
    h = hashlib.sha256()
    headers = None
    # GitHub API 的 Release 资产地址必须带 Accept: application/octet-stream，才会 302 到真实安装包
    if "api.github.com/" in url and "/releases/assets/" in url:
        headers = {"Accept": "application/octet-stream", "Cache-Control": "no-cache"}
    try:
        with http_get(url, timeout=timeout, stream=True, headers=headers) as r:
            r.raise_for_status()
            try:
                clen = int(r.headers.get("Content-Length") or 0)
            except Exception:
                clen = 0
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(256 * 1024):
                    if not chunk:
                        continue
                    f.write(chunk)
                    h.update(chunk)
                    if progress_cb:
                        try:
                            progress_cb(f.tell(), clen)
                        except Exception:
                            pass
                    if f.tell() > max_mb * 1024 * 1024:
                        raise RuntimeError("更新包过大，已停止下载")
        got = h.hexdigest().lower()
        if expected and got != expected:
            raise RuntimeError("SHA256 校验失败：更新包可能损坏或被替换")
        os.replace(tmp, dest)
        return {"path": str(dest), "sha256": got, "size": dest.stat().st_size}
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except Exception:
            pass
        raise


def write_update_installer(target_exe, new_exe) -> str:
    """生成一个独立 PowerShell 更新脚本：等当前程序退出后，用新 exe 覆盖旧 exe 并重新启动。"""
    target = str(Path(target_exe).resolve())
    newp = str(Path(new_exe).resolve())
    def psq(p):
        return p.replace("'", "''")
    script_path = Path(tempfile.gettempdir()) / "xuanzhuUpdate" / f"install_update_{os.getpid()}.ps1"
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script = f"""$ErrorActionPreference = 'SilentlyContinue'
$target = '{psq(target)}'
$new = '{psq(newp)}'
Start-Sleep -Milliseconds 1200
$moved = $false
for ($i = 0; $i -lt 90; $i++) {{
    try {{
        Move-Item -LiteralPath $new -Destination $target -Force -ErrorAction Stop
        $moved = $true
        break
    }} catch {{
        Start-Sleep -Milliseconds 500
    }}
}}
Start-Sleep -Milliseconds 300
if (Test-Path -LiteralPath $target) {{
    Start-Process -FilePath $target
}}
Remove-Item -LiteralPath $PSCommandPath -Force
"""
    script_path.write_text(script, encoding="utf-8-sig")
    return str(script_path)


def schedule_update_install(target_exe, new_exe):
    """启动独立更新脚本并返回脚本路径；调用方随后应退出当前程序。"""
    script = write_update_installer(target_exe, new_exe)
    flags = 0
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script],
        creationflags=flags, close_fds=True)
    return script


def to_rgb(im: Image.Image) -> Image.Image:
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    if im.mode == "RGB":
        return im.copy()
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (18, 18, 18))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    try:
        return im.convert("RGB")
    except Exception:
        return im.convert("L").convert("RGB")


def download_preview(url: str, dest: Path):
    raw = download_bytes(url, timeout=30, tries=3)
    with Image.open(io.BytesIO(raw)) as im:
        # 低占用：JPEG 先用 draft 按 1/2~1/8 尺寸解码，再缩到 1400px，避免大图整张解码吃 CPU/内存
        if im.format == "JPEG":
            try:
                im.draft("RGB", (1400, 1400))
            except Exception:
                pass
        im.load()
        img = to_rgb(im)
    img.thumbnail((1400, 1400), Image.LANCZOS)
    tmp = dest.with_suffix(".part")
    img.save(tmp, "JPEG", quality=90)
    os.replace(tmp, dest)


@functools.lru_cache(maxsize=64)
def get_font(size: int, bold: bool = False):
    name = "msyhbd.ttc" if bold else "msyh.ttc"
    candidates = [
        str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / name),
        str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "msyh.ttc"),
        str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "simhei.ttf"),
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def truncate_text(draw, text, font, max_w) -> str:
    text = " ".join(str(text).split())
    if not text:
        return ""
    try:
        if draw.textlength(text, font=font) <= max_w:
            return text
    except Exception:
        return text
    out = text
    while out and draw.textlength(out + "…", font=font) > max_w:
        out = out[:-1]
    return (out.strip() + "…") if out.strip() else "…"


def wrap_text(draw, text, font, max_w, max_lines=2):
    """把过长的标题按宽度折成最多 max_lines 行（最后一行仍放不下才加省略号）。"""
    text = " ".join(str(text).split())
    if not text:
        return []
    try:
        if draw.textlength(text, font=font) <= max_w:
            return [text]
    except Exception:
        return [text]
    lines, cur, i, n = [], "", 0, len(text)
    while i < n:
        ch = text[i]
        try:
            w = draw.textlength(cur + ch, font=font)
        except Exception:
            w = 0
        if w <= max_w or not cur:
            cur += ch
            i += 1
        else:
            lines.append(cur)
            cur = ""
            if len(lines) >= max_lines - 1:
                lines.append(truncate_text(draw, text[i:], font, max_w))
                return lines
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def sanitize_filename(s: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", s or "").strip()
    return s[:40] or "未命名"


# ---------------------------------------------------------------- frame styles
def _clamp8(v):
    return max(0, min(255, int(round(v))))


def _mix(c1, c2, t):
    return tuple(_clamp8(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _grad_at(stops, t):
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            if t1 == t0:
                return c1
            return _mix(c0, c1, max(0.0, min(1.0, (t - t0) / (t1 - t0))))
    return stops[-1][1]


_PAINT_STOPS = [
    (0.00, (62, 42, 18)), (0.06, (236, 212, 146)), (0.11, (186, 138, 60)), (0.18, (110, 76, 30)),
    (0.23, (214, 172, 92)), (0.30, (198, 152, 72)), (0.42, (172, 126, 56)), (0.55, (205, 162, 82)),
    (0.61, (246, 222, 158)), (0.68, (152, 108, 46)), (0.76, (232, 194, 116)), (0.84, (102, 70, 30)),
    (0.92, (248, 226, 168)), (1.00, (42, 28, 12)),
]
_CLASSIC_STOPS = [
    (0.00, (24, 14, 9)), (0.07, (108, 66, 36)), (0.15, (70, 38, 20)), (0.60, (88, 50, 26)),
    (0.64, (40, 22, 12)), (0.69, (216, 176, 96)), (0.75, (176, 134, 62)), (0.79, (58, 36, 16)),
    (0.87, (54, 30, 16)), (0.93, (120, 76, 42)), (1.00, (22, 14, 8)),
]
_ANTIQUE_STOPS = [
    (0.00, (28, 22, 16)), (0.06, (122, 106, 78)), (0.13, (58, 46, 32)), (0.26, (78, 64, 44)),
    (0.42, (70, 72, 52)), (0.58, (88, 72, 46)), (0.70, (152, 130, 90)), (0.80, (42, 34, 24)),
    (0.90, (96, 78, 52)), (1.00, (26, 18, 10)),
]
_TECH_STOPS = [
    (0.00, (16, 24, 34)), (0.16, (34, 52, 68)), (0.32, (10, 16, 24)), (0.46, (24, 42, 56)),
    (0.54, (0, 229, 255)), (0.60, (8, 16, 22)), (0.78, (14, 26, 36)), (0.90, (44, 74, 92)),
    (1.00, (6, 10, 14)),
]
_CHINESE_STOPS = [
    (0.00, (34, 14, 10)), (0.08, (152, 72, 46)), (0.14, (94, 30, 22)), (0.20, (132, 42, 30)),
    (0.44, (108, 32, 24)), (0.68, (84, 26, 20)), (0.72, (214, 176, 98)), (0.76, (54, 20, 14)),
    (0.88, (96, 32, 22)), (0.94, (206, 166, 90)), (1.00, (40, 14, 10)),
]
_FRAME_STOPS = {
    "painting": _PAINT_STOPS,
    "classical": _CLASSIC_STOPS,
    "antique": _ANTIQUE_STOPS,
    "tech": _TECH_STOPS,
    "chinese": _CHINESE_STOPS,
    "scroll": [(0.0, (30, 60, 56)), (0.30, (62, 100, 90)), (0.62, (74, 112, 100)), (0.88, (52, 88, 80)), (1.0, (26, 52, 48))],
    "ink": [(0.0, (246, 242, 232)), (0.5, (236, 230, 214)), (1.0, (214, 206, 188))],
    "celadon": [(0.0, (142, 184, 172)), (0.3, (194, 222, 210)), (0.62, (158, 196, 184)), (1.0, (106, 148, 138))],
    "cloisonne": [(0.0, (18, 34, 86)), (0.3, (30, 58, 128)), (0.6, (22, 44, 104)), (1.0, (12, 24, 66))],
    "rosewood": [(0.0, (44, 18, 12)), (0.25, (104, 38, 26)), (0.55, (84, 28, 20)), (0.82, (118, 46, 30)), (1.0, (38, 14, 10))],
    "jade": [(0.0, (74, 132, 106)), (0.3, (122, 174, 144)), (0.58, (96, 154, 126)), (0.85, (132, 180, 150)), (1.0, (62, 116, 94))],
    "bamboo": [(0.0, (48, 78, 42)), (0.3, (96, 128, 70)), (0.6, (76, 108, 56)), (1.0, (36, 62, 32))],
    "baroque": [(0.0, (92, 62, 22)), (0.3, (190, 146, 70)), (0.55, (230, 192, 112)), (0.8, (160, 118, 52)), (1.0, (76, 50, 18))],
    "rococo": [(0.0, (226, 204, 192)), (0.35, (250, 236, 228)), (0.65, (236, 208, 196)), (1.0, (206, 178, 166))],
    "artdeco": [(0.0, (12, 12, 14)), (0.5, (26, 26, 30)), (1.0, (8, 8, 10))],
    "artnouveau": [(0.0, (48, 56, 36)), (0.3, (92, 100, 62)), (0.6, (112, 112, 66)), (1.0, (52, 58, 34))],
    "gothic": [(0.0, (64, 66, 72)), (0.3, (112, 114, 120)), (0.6, (88, 90, 96)), (1.0, (54, 56, 62))],
    "renaissance": [(0.0, (128, 112, 90)), (0.3, (196, 180, 152)), (0.6, (176, 158, 128)), (1.0, (118, 102, 82))],
    "museum": [(0.0, (250, 248, 242)), (0.5, (240, 236, 226)), (1.0, (232, 228, 216))],
    "film": [(0.0, (10, 10, 10)), (0.5, (24, 24, 22)), (1.0, (8, 8, 8))],
    "hologram": [(0.0, (180, 220, 255)), (0.5, (240, 220, 255)), (1.0, (200, 240, 250))],
    "cyber": [(0.0, (10, 14, 20)), (0.4, (22, 34, 40)), (0.7, (16, 26, 30)), (1.0, (8, 12, 16))],
    "pixel": [(0.0, (70, 46, 26)), (0.5, (120, 84, 46)), (1.0, (60, 40, 22))],
    "vaporwave": [(0.0, (90, 50, 190)), (0.35, (230, 80, 190)), (0.65, (120, 180, 250)), (1.0, (60, 40, 150))],
    "steampunk": [(0.0, (74, 48, 22)), (0.3, (178, 132, 68)), (0.55, (222, 182, 104)), (0.8, (140, 100, 48)), (1.0, (58, 38, 18))],
    "glass": [(0.0, (176, 196, 216)), (0.4, (230, 240, 250)), (0.7, (198, 214, 232)), (1.0, (160, 180, 202))],
    "origami": [(0.0, (236, 226, 206)), (0.5, (246, 240, 226)), (1.0, (220, 206, 182))],
    "starry": [(0.0, (14, 20, 52)), (0.35, (32, 40, 92)), (0.65, (44, 34, 98)), (1.0, (10, 14, 40))],
    "vintage": [(0.0, (212, 192, 158)), (0.35, (238, 224, 196)), (0.7, (226, 206, 172)), (1.0, (188, 162, 122))],
    # 关公 · 青龙耀金：暗黑甲片 → 熔金 → 青玉 → 赤焰
    "guanyu": [(0.00, (10, 8, 6)), (0.07, (252, 214, 122)), (0.13, (128, 88, 26)), (0.21, (24, 96, 86)),
               (0.28, (236, 184, 68)), (0.40, (92, 62, 20)), (0.55, (214, 162, 62)), (0.62, (22, 106, 94)),
               (0.72, (250, 218, 132)), (0.83, (120, 84, 30)), (0.92, (255, 228, 146)), (1.00, (8, 8, 8))],
}

_FRAME_FACTORS = {
    "painting": 0.062, "classical": 0.060, "antique": 0.064, "tech": 0.045, "chinese": 0.056,
    "scroll": 0.072, "ink": 0.062, "celadon": 0.058, "cloisonne": 0.060, "rosewood": 0.060,
    "jade": 0.058, "bamboo": 0.062, "baroque": 0.066, "rococo": 0.062, "artdeco": 0.054,
    "artnouveau": 0.056, "gothic": 0.064, "renaissance": 0.066, "museum": 0.084, "film": 0.078,
    "hologram": 0.050, "cyber": 0.052, "pixel": 0.060, "vaporwave": 0.056, "steampunk": 0.066,
    "glass": 0.052, "origami": 0.058, "starry": 0.052, "vintage": 0.072, "guanyu": 0.070,
}


def _border_mask(W, H, b):
    """只保留边框区域的蒙版（L 模式）。"""
    m = Image.new("L", (W, H), 255)
    md = ImageDraw.Draw(m)
    if W - 2 * b > 0 and H - 2 * b > 0:
        md.rectangle([b, b, W - 1 - b, H - 1 - b], fill=0)
    return m


def _paste_overlay(card, overlay, mask=None):
    base = card.convert("RGBA")
    if mask is not None:
        clear = Image.new("RGBA", card.size, (0, 0, 0, 0))
        overlay = Image.composite(overlay, clear, mask)
    return Image.alpha_composite(base, overlay).convert("RGB")


def _glow_ring(card, b, color, spread=5):
    """沿画框内缘向画面内侧晕开一圈柔光（受全局光效开关控制）。"""
    W, H = card.size
    r, g, bl, a = color
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for i in range(spread):
        al = int(a * (1 - i / max(1, spread)) ** 1.7)
        if al <= 0:
            continue
        box = [b - 1 + i, b - 1 + i, W - b - i, H - b - i]
        if box[2] - box[0] > 10 and box[3] - box[1] > 10:
            od.rectangle(box, outline=(r, g, bl, al), width=1)
    return Image.alpha_composite(card.convert("RGBA"), ov).convert("RGB")


def frame_width(style: str, W: int, H: int) -> int:
    m = min(W, H)
    if style == "minimal":
        return 2
    fac = _FRAME_FACTORS.get(style, 0.056)
    b = int(m * fac)
    b = max(8, min(34, b))
    b = min(b, max(3, (m - 120) // 2))
    return max(2, b)


def frame_width_fixed(style: str, W: int, H: int, fixed) -> int:
    """边框厚度：fixed>0 时固定用这个像素数（不随窗口大小/画面变化），否则按窗口比例自动算。"""
    try:
        f = int(fixed or 0)
    except Exception:
        f = 0
    if f > 0:
        b = max(2, min(60, f))
        b = min(b, max(3, (min(W, H) - 120) // 2))
        return max(2, b)
    return frame_width(style, W, H)


def draw_frame(card: Image.Image, style: str, b: int) -> Image.Image:
    """在已贴好画面的 card 上绘制边框，返回新图。"""
    W, H = card.size
    if style == "minimal":
        d = ImageDraw.Draw(card)
        d.rectangle([0, 0, W - 1, H - 1], outline=(84, 84, 84))
        d.rectangle([1, 1, W - 2, H - 2], outline=(24, 24, 24))
        return card

    stops = _FRAME_STOPS.get(style, _PAINT_STOPS)
    d = ImageDraw.Draw(card)
    denom = max(1, b - 1)
    for dd in range(b):
        col = _grad_at(stops, dd / denom)
        d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=col)

    if style == "painting":
        # 四角圆形浮雕金花
        r = max(3, int(b * 0.30))
        cx = int(b * 0.52)
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(104, 72, 30), outline=(52, 34, 12))
            r2 = max(2, int(r * 0.74))
            d.ellipse([ox - r2, oy - r2, ox + r2, oy + r2], fill=(238, 208, 142))
            r3 = max(1, int(r * 0.38))
            d.ellipse([ox - r3, oy - r3, ox + r3, oy + r3], fill=(118, 82, 34))
            d.point((ox, oy), fill=(255, 240, 196))
        # 内圈珠点
        dc = max(2, int(b * 0.78))
        step = max(5, int(b * 0.34))
        col = (252, 232, 176)
        for x in range(b + step // 2, W - b, step):
            d.line([(x, dc), (x, dc + 1)], fill=col)
            d.line([(x, H - 1 - dc - 1), (x, H - 1 - dc)], fill=col)
        for y in range(b + step // 2, H - b, step):
            d.line([(dc, y), (dc + 1, y)], fill=col)
            d.line([(W - 1 - dc - 1, y), (W - 1 - dc, y)], fill=col)

    elif style == "classical":
        # 胡桃木纹（左右带竖纹、上下带横纹）
        a = int(b * 0.16)
        c = int(b * 0.60)
        for y in range(b, H - b):
            sh = int(9 * math.sin(y * 0.53) + 5 * math.sin(y * 0.19 + 1.3))
            col = (88 + sh, 50 + sh // 2, 26 + sh // 3)
            d.line([(a, y), (c, y)], fill=col)
            d.line([(W - 1 - c, y), (W - 1 - a, y)], fill=col)
        for x in range(b, W - b):
            sh = int(9 * math.sin(x * 0.47 + 0.7) + 5 * math.sin(x * 0.21))
            col = (88 + sh, 50 + sh // 2, 26 + sh // 3)
            d.line([(x, a), (x, c)], fill=col)
            d.line([(x, H - 1 - c), (x, H - 1 - a)], fill=col)
        # 四角金钉
        s = max(3, int(b * 0.16))
        p = max(2, int(b * 0.12))
        for x0, y0 in ((p, p), (W - p - s, p), (p, H - p - s), (W - p - s, H - p - s)):
            d.rectangle([x0, y0, x0 + s, y0 + s], fill=(196, 154, 82), outline=(74, 44, 20))
            d.line([(x0 + 1, y0 + 1), (x0 + s - 1, y0 + 1)], fill=(244, 214, 150))

    elif style == "antique":
        # 做旧斑点、划痕、铜钉
        rnd = random.Random(20241 + W * 7 + H * 13)
        n = int((W * H) / 420)
        for _ in range(n):
            x = rnd.randrange(W)
            y = rnd.randrange(H)
            if min(x, y, W - 1 - x, H - 1 - y) >= b:
                continue
            if rnd.random() < 0.55:
                col = (rnd.randint(30, 58), rnd.randint(26, 48), rnd.randint(20, 36))
            else:
                col = (rnd.randint(126, 172), rnd.randint(108, 148), rnd.randint(74, 104))
            d.point((x, y), fill=col)
            if rnd.random() < 0.3 and x + 1 < W:
                d.point((x + 1, y), fill=col)
        for _ in range(12):
            col = (rnd.randint(112, 156), rnd.randint(96, 132), rnd.randint(68, 96))
            if rnd.random() < 0.5:
                x = rnd.randint(2, max(2, b - 4))
                if rnd.random() < 0.5:
                    x = W - 1 - x
                y = rnd.randint(0, max(0, H - 24))
                d.line([(x, y), (x + rnd.randint(-3, 3), min(H - 1, y + rnd.randint(8, 22)))], fill=col)
            else:
                y = rnd.randint(2, max(2, b - 4))
                if rnd.random() < 0.5:
                    y = H - 1 - y
                x = rnd.randint(0, max(0, W - 24))
                d.line([(x, y), (min(W - 1, x + rnd.randint(8, 22)), y + rnd.randint(-3, 3))], fill=col)
        r = max(2, int(b * 0.17))
        c0 = int(b * 0.48)
        for ox, oy in ((c0, c0), (W - 1 - c0, c0), (c0, H - 1 - c0), (W - 1 - c0, H - 1 - c0)):
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(34, 26, 18))
            r2 = max(1, r - 2)
            d.ellipse([ox - r2, oy - r2, ox + r2, oy + r2], fill=(142, 118, 80))
            d.point((ox - r2 // 2, oy - r2 // 2), fill=(212, 190, 148))

    elif style == "tech":
        # 霓虹辉光（关闭光效时只保留干净的青色线条）
        if FRAME_GLOW:
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            dc = int(b * 0.54)
            od.rectangle([dc - 2, dc - 2, W - 1 - dc + 2, H - 1 - dc + 2], outline=(0, 229, 255, 55), width=4)
            od.rectangle([dc, dc, W - 1 - dc, H - 1 - dc], outline=(0, 229, 255, 110), width=1)
            card = Image.alpha_composite(card.convert("RGBA"), ov).convert("RGB")
            d = ImageDraw.Draw(card)
        L = max(6, int(b * 0.85))
        t = max(2, int(b * 0.14))
        cyan = (0, 229, 255)
        for x0, y0, dx, dy in ((2, 2, 1, 1), (W - 3, 2, -1, 1), (2, H - 3, 1, -1), (W - 3, H - 3, -1, -1)):
            d.line([(x0 + dx * L, y0), (x0, y0), (x0, y0 + dy * L)], fill=cyan, width=t)
        # 两处品红点缀
        mg = max(2, int(b * 0.18))
        d.rectangle([W - 3 - int(b * 0.9) - mg, 3, W - 3 - int(b * 0.9), 3 + mg], fill=(255, 64, 170))
        d.rectangle([3, H - 3 - int(b * 0.9) - mg, 3 + mg, H - 3 - int(b * 0.9)], fill=(255, 64, 170))
        # 刻度线
        step = max(10, int(b * 1.1))
        dmid = max(2, int(b * 0.80))
        for x in range(b * 2, W - b * 2, step):
            d.line([(x, dmid), (x, dmid + 3)], fill=cyan)
            d.line([(x, H - 1 - dmid), (x, H - 1 - dmid - 3)], fill=cyan)
        for y in range(b * 2, H - b * 2, step):
            d.line([(dmid, y), (dmid + 3, y)], fill=cyan)
            d.line([(W - 1 - dmid, y), (W - 1 - dmid - 3, y)], fill=cyan)

    elif style == "chinese":
        # 朱漆底上的金色回纹
        s = max(6, int(b * 0.42))
        step = s + max(4, int(b * 0.30))
        col = (224, 188, 112)
        col_dim = (188, 148, 82)
        dc = int(b * 0.42)

        def hui(cx, cy):
            h = s // 2
            d.rectangle([cx - h, cy - h, cx + h, cy + h], outline=col)
            h2 = max(1, h // 2)
            d.rectangle([cx - h2, cy - h2, cx + h2, cy + h2], outline=col_dim)
            d.line([(cx, cy + h2), (cx, cy + h)], fill=col)

        x = b + step // 2
        while x < W - b - s // 2:
            hui(x, dc)
            hui(x, H - 1 - dc)
            x += step
        y = b + step + s // 2
        while y < H - b - s:
            hui(dc, y)
            hui(W - 1 - dc, y)
            y += step
        # 四角金印
        cs = max(4, int(b * 0.32))
        p = max(2, int(b * 0.18))
        for x0, y0 in ((p, p), (W - p - cs, p), (p, H - p - cs), (W - p - cs, H - p - cs)):
            d.rectangle([x0, y0, x0 + cs, y0 + cs], fill=(206, 166, 90), outline=(70, 24, 16))
            d.rectangle([x0 + cs // 3, y0 + cs // 3, x0 + cs - cs // 3, y0 + cs - cs // 3], fill=(110, 32, 24))

    elif style == "scroll":
        # 中国画卷 · 绫裱：绫绢暗纹 + 金线 + 上下木轴
        step = max(9, int(b * 0.50))
        dc = max(3, int(b * 0.42))
        for x in range(dc, W - dc, step):
            for yy in (dc, H - 1 - dc):
                d.ellipse([x - 2, yy - 2, x + 2, yy + 2], outline=(198, 176, 128))
                d.point((x, yy), fill=(222, 202, 154))
        for y in range(dc + step, H - dc, step):
            for xx in (dc, W - 1 - dc):
                d.ellipse([xx - 2, y - 2, xx + 2, y + 2], outline=(198, 176, 128))
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=(214, 188, 130))
        bar = max(4, int(b * 0.20))
        for y0 in (0, H - bar):
            for i in range(bar):
                col = _mix((86, 50, 24), (168, 112, 60), i / max(1, bar - 1))
                d.line([(0, y0 + i), (W - 1, y0 + i)], fill=col)
            d.line([(0, y0), (W - 1, y0)], fill=(38, 22, 10))
        kn = max(4, int(b * 0.32))
        for y0 in (bar // 2, H - 1 - bar // 2):
            for xx in (1, W - 1 - kn - 1):
                d.rounded_rectangle([xx, y0 - kn, xx + kn, y0 + kn], radius=3, fill=(56, 34, 16), outline=(198, 158, 94))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (255, 236, 190, 40), spread=4)
            d = ImageDraw.Draw(card)

    elif style == "ink":
        # 国风水墨 · 宣纸留白：纸纤维 + 淡墨晕染 + 墨线 + 朱印
        rnd = random.Random(7001 + W + H * 3)
        for _ in range(int(W * H / 800)):
            x = rnd.randrange(W); y = rnd.randrange(H)
            if min(x, y, W - 1 - x, H - 1 - y) < b:
                d.point((x, y), fill=(204, 196, 178))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for cx, cy, r in ((b * 0.50, H * 0.26, b * 0.40), (W - b * 0.45, H * 0.74, b * 0.34),
                          (b * 0.42, H * 0.72, b * 0.30), (W - b * 0.50, H * 0.24, b * 0.28)):
            for k in range(3):
                rr = max(2, r * (1 - k * 0.26))
                od.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(38, 42, 46, 30 - k * 8))
        card = _paste_overlay(card, ov, _border_mask(W, H, b))
        d = ImageDraw.Draw(card)
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=(52, 48, 42))
        s = max(7, int(b * 0.52)); px = max(3, int(b * 0.14)); py = max(3, int(b * 0.14))
        d.rectangle([px, py, px + s, py + s], fill=(170, 46, 34))
        d.rectangle([px + 2, py + 2, px + s - 2, py + s - 2], outline=(242, 224, 204))
        d.line([(px + s // 2, py + 2), (px + s // 2, py + s - 2)], fill=(242, 224, 204))

    elif style == "celadon":
        # 青瓷 · 冰裂纹
        rnd = random.Random(8803 + W * 5 + H)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)

        def band_pt():
            if rnd.random() < 0.5:
                side = rnd.choice([0, 1])
                x = rnd.randint(0, max(1, b - 1)); x = x if side == 0 else W - 1 - x
                return x, rnd.randint(0, H - 1)
            side = rnd.choice([0, 1])
            y = rnd.randint(0, max(1, b - 1)); y = y if side == 0 else H - 1 - y
            return rnd.randint(0, W - 1), y

        for _ in range(max(12, (W + H) // 20)):
            x, y = band_pt()
            for _s in range(3):
                nx = max(0, min(W - 1, x + rnd.randint(-14, 14)))
                ny = max(0, min(H - 1, y + rnd.randint(-14, 14)))
                if not (nx < b or nx > W - 1 - b or ny < b or ny > H - 1 - b):
                    nx, ny = x, y
                od.line([(x, y), (nx, ny)], fill=(88, 126, 116, 105), width=1)
                x, y = nx, ny
        card = _paste_overlay(card, ov, _border_mask(W, H, b))
        d = ImageDraw.Draw(card)
        d.rectangle([2, 2, W - 3, H - 3], outline=(236, 248, 240))
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=(88, 128, 116))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (220, 248, 238, 62)); d = ImageDraw.Draw(card)

    elif style == "cloisonne":
        # 景泰蓝 · 掐丝珐琅：深蓝珐琅底 + 金丝 + 彩釉点
        gold = (232, 202, 122); gold_d = (170, 132, 62)
        d.rectangle([2, 2, W - 3, H - 3], outline=gold_d)
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=gold)
        cols = [(214, 72, 58), (70, 164, 150), (238, 200, 92), (108, 128, 214), (242, 236, 220)]
        i = 0; dc = max(3, int(b * 0.5)); step = max(9, int(b * 0.60))
        for x in range(dc, W - dc, step):
            for y in (dc, H - 1 - dc):
                c = cols[i % len(cols)]; i += 1
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=c, outline=gold_d)
        for y in range(dc + step, H - dc, step):
            for x in (dc, W - 1 - dc):
                c = cols[i % len(cols)]; i += 1
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=c, outline=gold_d)
        for x in range(dc + step, W - dc, step * 2):
            for y in (dc, dc + 1, H - 1 - dc):
                d.arc([x - step // 2, y - max(2, b // 5), x + step // 2, y + max(2, b // 5)], 200, 340, fill=gold)
        if FRAME_GLOW:
            card = _glow_ring(card, b, (150, 190, 255, 48), spread=4); d = ImageDraw.Draw(card)

    elif style == "rosewood":
        # 红木 · 雕花镶铜
        for y in range(b, H - b):
            sh = int(6 * math.sin(y * 0.6) + 4 * math.sin(y * 0.23 + 0.6))
            d.line([(1, y), (b - 1, y)], fill=(98 + sh, 34 + sh // 2, 24 + sh // 3))
            d.line([(W - b, y), (W - 2, y)], fill=(98 + sh, 34 + sh // 2, 24 + sh // 3))
        for x in range(b, W - b):
            sh = int(6 * math.sin(x * 0.5 + 1.1))
            d.line([(x, 1), (x, b - 1)], fill=(98 + sh, 34 + sh // 2, 24 + sh // 3))
            d.line([(x, H - b), (x, H - 2)], fill=(98 + sh, 34 + sh // 2, 24 + sh // 3))
        step = max(10, int(b * 0.7)); s = max(4, int(b * 0.28)); dc = max(3, int(b * 0.5))
        for x in range(b + step // 2, W - b, step):
            for y in (dc, H - 1 - dc):
                d.rectangle([x - s // 2, y - s // 2, x + s // 2, y + s // 2], outline=(206, 158, 88))
        for y in range(b + step // 2, H - b, step):
            for x in (dc, W - 1 - dc):
                d.rectangle([x - s // 2, y - s // 2, x + s // 2, y + s // 2], outline=(206, 158, 88))
        cs = max(5, int(b * 0.42)); p = 1
        for x0, y0 in ((p, p), (W - p - cs, p), (p, H - p - cs), (W - p - cs, H - p - cs)):
            d.rectangle([x0, y0, x0 + cs, y0 + cs], fill=(188, 144, 76), outline=(78, 46, 20))
            d.line([(x0 + 1, y0 + 1), (x0 + cs - 1, y0 + 1)], fill=(240, 210, 144))

    elif style == "jade":
        # 玉璧 · 金镶玉
        rnd = random.Random(1130 + W * 11 + H * 3)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for _ in range(26):
            x = rnd.randint(0, W); y = rnd.randint(0, H); r = rnd.randint(max(6, b // 2), max(10, b))
            od.ellipse([x - r, y - r, x + r, y + r], fill=(230, 246, 236, rnd.randint(14, 34)))
        card = _paste_overlay(card, ov, _border_mask(W, H, b)); d = ImageDraw.Draw(card)
        d.rectangle([2, 2, W - 3, H - 3], outline=(228, 196, 118))
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=(238, 212, 146))
        r = max(4, int(b * 0.34)); cx = max(4, int(b * 0.5))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(232, 204, 132), outline=(120, 88, 40))
            d.ellipse([ox - r + 2, oy - r + 2, ox + r - 2, oy + r - 2], fill=(70, 148, 118))
            ir = max(1, r - max(3, r // 2))
            d.ellipse([ox - ir, oy - ir, ox + ir, oy + ir], fill=(232, 204, 132))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (200, 246, 226, 60)); d = ImageDraw.Draw(card)

    elif style == "bamboo":
        # 竹韵 · 竹节边框
        seg = max(16, int(b * 1.6))
        for side in (0, 1):
            cx = max(2, b // 2) if side == 0 else W - 1 - max(2, b // 2)
            d.line([(cx, b), (cx, H - b)], fill=(156, 182, 110))
            d.line([(cx - max(1, b // 4), b), (cx - max(1, b // 4), H - b)], fill=(56, 86, 46))
        for top in (0, 1):
            cy = max(2, b // 2) if top == 0 else H - 1 - max(2, b // 2)
            d.line([(b, cy), (W - b, cy)], fill=(156, 182, 110))
        for y in range(b, H - b, seg):
            d.line([(0, y), (b - 1, y)], fill=(42, 70, 36), width=2)
            d.line([(0, y + 2), (b - 1, y + 2)], fill=(178, 198, 128))
            d.line([(W - b, y), (W - 1, y)], fill=(42, 70, 36), width=2)
            d.line([(W - b, y + 2), (W - 1, y + 2)], fill=(178, 198, 128))
        for x in range(b, W - b, seg):
            d.line([(x, 0), (x, b - 1)], fill=(42, 70, 36), width=2)
            d.line([(x + 2, 0), (x + 2, b - 1)], fill=(178, 198, 128))
            d.line([(x, H - b), (x, H - 1)], fill=(42, 70, 36), width=2)
            d.line([(x + 2, H - b), (x + 2, H - 1)], fill=(178, 198, 128))
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(44, 72, 38))

    elif style == "baroque":
        # 巴洛克 · 金色雕花：鎏金高光 + 卷草弧线 + 扇贝角花
        for dd in range(b):
            t = 1 - abs((dd / max(1, b - 1)) * 2 - 1)
            d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=_mix((116, 82, 32), (252, 234, 178), t))
        step = max(14, int(b * 1.1)); dc = max(3, int(b * 0.5))
        for x in range(b + step, W - b, step):
            h3 = max(2, b // 3)
            d.arc([x - step // 2, dc - h3, x + step // 2, dc + h3], 180, 360, fill=(122, 88, 36))
            d.arc([x - step // 2, H - 1 - dc - h3, x + step // 2, H - 1 - dc + h3], 0, 180, fill=(122, 88, 36))
        r = max(4, int(b * 0.60)); cx = max(4, int(b * 0.56))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(248, 218, 144), outline=(110, 78, 30))
            for a in range(0, 360, 45):
                dx = math.cos(math.radians(a)) * r * 0.62; dy = math.sin(math.radians(a)) * r * 0.62
                d.point((ox + dx, oy + dy), fill=(120, 86, 36))
            rr = max(1, int(r * 0.28))
            d.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], fill=(190, 144, 62))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (255, 236, 180, 55), spread=4); d = ImageDraw.Draw(card)

    elif style == "rococo":
        # 洛可可 · 粉金贝壳：奶油粉底 + 玫瑰金线 + 珍珠 + 贝壳
        for dd in range(b):
            col = (250, 238, 230) if dd % 3 else (232, 206, 200)
            d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=col)
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(206, 162, 130))
        step = max(8, int(b * 0.5)); dc = max(3, int(b * 0.28)); i = 0
        for x in range(dc, W - dc, step):
            for y in (dc, H - 1 - dc):
                col = (255, 252, 248) if i % 2 else (250, 226, 224); i += 1
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=col, outline=(206, 176, 164))
        r = max(4, int(b * 0.44)); cx = max(4, int(b * 0.52))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            d.arc([ox - r, oy - r, ox + r, oy + r], 0, 270, fill=(198, 140, 116), width=2)
            r2 = max(2, int(r * 0.6))
            d.arc([ox - r2, oy - r2, ox + r2, oy + r2], 90, 360, fill=(224, 178, 152), width=2)

    elif style == "artdeco":
        # 装饰艺术 · 几何金线：黑底金线 + 阶梯扇形角
        d.rectangle([2, 2, W - 3, H - 3], outline=(198, 162, 84))
        off = max(4, int(b * 0.42))
        d.rectangle([off, off, W - 1 - off, H - 1 - off], outline=(232, 198, 112))
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(198, 162, 84))
        r = int(b * 0.85); cx = max(4, int(b * 0.5))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            if ox < W // 2 and oy < H // 2:
                s0, e0 = 0, 90
            elif ox >= W // 2 and oy < H // 2:
                s0, e0 = 90, 180
            elif ox < W // 2:
                s0, e0 = 270, 360
            else:
                s0, e0 = 180, 270
            for k in range(4):
                rr = int(r * (1 - k * 0.22))
                if rr > 2:
                    d.arc([ox - rr, oy - rr, ox + rr, oy + rr], s0, e0, fill=(232, 198, 112), width=2)

    elif style == "artnouveau":
        # 新艺术 · 藤蔓曲线：橄榄绿底 + 金色波状藤蔓 + 花蕾
        col = (200, 174, 96); col2 = (154, 134, 70)
        mid = b // 2
        for x in range(b, W - b, 3):
            y1 = mid + int(math.sin(x * 0.075) * b * 0.28)
            y2 = H - 1 - mid - int(math.sin(x * 0.075 + 1.2) * b * 0.28)
            d.ellipse([x - 2, y1 - 2, x + 2, y1 + 2], fill=col)
            d.ellipse([x - 2, y2 - 2, x + 2, y2 + 2], fill=col)
        for y in range(b, H - b, 3):
            x1 = mid + int(math.sin(y * 0.075 + 0.6) * b * 0.28)
            x2 = W - 1 - mid - int(math.sin(y * 0.075 + 1.8) * b * 0.28)
            d.ellipse([x1 - 2, y - 2, x1 + 2, y + 2], fill=col2)
            d.ellipse([x2 - 2, y - 2, x2 + 2, y + 2], fill=col2)
        r = max(3, int(b * 0.18))
        for x in range(b * 2, W - b, max(24, b * 2)):
            d.ellipse([x - r, mid - r, x + r, mid + r], fill=(226, 192, 120), outline=(86, 72, 34))

    elif style == "gothic":
        # 哥特 · 彩窗尖拱：石框 + 彩色玻璃小窗
        rnd = random.Random(1203 + W + H)
        cols = [(178, 56, 60), (52, 92, 164), (66, 142, 88), (222, 178, 70), (120, 70, 150)]
        step = max(12, int(b * 0.82)); hs = max(2, int(b * 0.26)); i = 0
        for x in range(step // 2, W - step // 2, step):
            for yc in (int(b * 0.5), H - 1 - int(b * 0.5)):
                c = cols[i % len(cols)]; i += 1
                d.rectangle([x - hs, yc - hs, x + hs, yc + hs], fill=c, outline=(30, 30, 34))
                d.line([(x - hs, yc), (x + hs, yc)], fill=(30, 30, 34))
                d.line([(x, yc - hs), (x, yc + hs)], fill=(30, 30, 34))
        for y in range(step // 2, H - step // 2, step):
            for xc in (int(b * 0.5), W - 1 - int(b * 0.5)):
                c = cols[i % len(cols)]; i += 1
                d.rectangle([xc - hs, y - hs, xc + hs, y + hs], fill=c, outline=(30, 30, 34))
                d.line([(xc - hs, y), (xc + hs, y)], fill=(30, 30, 34))
                d.line([(xc, y - hs), (xc, y + hs)], fill=(30, 30, 34))
        st = max(18, int(b * 2))
        for x in range(0, W, st):
            d.line([(x, 0), (x, b - 1)], fill=(92, 94, 98))
            d.line([(x, H - b), (x, H - 1)], fill=(92, 94, 98))
        for y in range(0, H, st):
            d.line([(0, y), (b - 1, y)], fill=(92, 94, 98))
            d.line([(W - b, y), (W - 1, y)], fill=(92, 94, 98))

    elif style == "renaissance":
        # 文艺复兴 · 石雕框：暖石 + 卵镖线脚 + 角花
        dc = max(3, int(b * 0.35)); ln = max(3, b // 4)
        st = max(10, b // 2)
        for x in range(b, W - b, st):
            d.line([(x, dc), (x, dc + ln)], fill=(120, 102, 80))
            d.line([(x, H - 1 - dc), (x, H - 1 - dc - ln)], fill=(120, 102, 80))
        for y in range(b, H - b, st):
            d.line([(dc, y), (dc + ln, y)], fill=(120, 102, 80))
            d.line([(W - 1 - dc, y), (W - 1 - dc - ln, y)], fill=(120, 102, 80))
        d.rectangle([max(1, b - 3), max(1, b - 3), W - 1 - max(1, b - 3), H - 1 - max(1, b - 3)], outline=(86, 70, 52))
        d.rectangle([2, 2, W - 3, H - 3], outline=(240, 228, 206))
        s = max(6, int(b * 0.5)); p = max(2, int(b * 0.2))
        for x0, y0 in ((p, p), (W - p - s, p), (p, H - p - s), (W - p - s, H - p - s)):
            d.rectangle([x0, y0, x0 + s, y0 + s], fill=(214, 194, 162), outline=(86, 70, 52))
            d.ellipse([x0 + s * 0.25, y0 + s * 0.25, x0 + s * 0.75, y0 + s * 0.75], outline=(120, 96, 68))

    elif style == "museum":
        # 美术馆 · 白卡纸衬边
        for dd in range(b):
            col = _mix((252, 250, 244), (236, 232, 222), dd / max(1, b - 1))
            d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=col)
        d.rectangle([0, 0, W - 1, H - 1], outline=(34, 34, 34))
        d.rectangle([1, 1, W - 2, H - 2], outline=(66, 66, 66))
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(168, 164, 154))
        d.rectangle([max(1, b - 1), max(1, b - 1), W - 1 - max(1, b - 1), H - 1 - max(1, b - 1)], outline=(252, 252, 250))
        rnd = random.Random(909 + W + H)
        for _ in range(int(W * H / 1500)):
            x = rnd.randrange(W); y = rnd.randrange(H)
            if min(x, y, W - 1 - x, H - 1 - y) < b:
                d.point((x, y), fill=(230, 226, 216))

    elif style == "film":
        # 胶片 · 暗房：上下齿孔 + 橙色帧记
        hole_h = max(4, int(b * 0.20)); hole_w = max(6, int(b * 0.40)); gap = max(4, int(b * 0.26))
        hy1 = max(3, int(b * 0.20)); hy2 = H - hy1 - hole_h
        x = gap
        while x + hole_w < W - gap:
            for yy in (hy1, hy2):
                d.rounded_rectangle([x, yy, x + hole_w, yy + hole_h], radius=2, fill=(238, 234, 222), outline=(18, 18, 18))
            x += hole_w + gap
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(54, 52, 48))
        d.line([(b - 1, b - 1), (W - b, b - 1)], fill=(255, 176, 64))
        cy = H // 2; s = max(4, b // 3)
        for xx, dx in ((b // 2, 1), (W - 1 - b // 2, -1)):
            d.polygon([(xx - dx * s // 2, cy - s), (xx + dx * s, cy), (xx - dx * s // 2, cy + s)], fill=(255, 176, 64))

    elif style == "hologram":
        # 全息 · 幻彩琉璃
        import colorsys
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for dd in range(b):
            for x in range(dd, W - dd, 6):
                h = ((x / max(1, W)) * 0.85 + dd * 0.012) % 1.0
                r, g, bl = [int(c * 255) for c in colorsys.hsv_to_rgb(h, 0.50, 1.0)]
                od.line([(x, dd), (min(W - dd - 1, x + 6), dd)], fill=(r, g, bl, 255))
                od.line([(x, H - 1 - dd), (min(W - dd - 1, x + 6), H - 1 - dd)], fill=(r, g, bl, 255))
        for yy in range(b, H - b):
            for side in (0, 1):
                h = ((yy / max(1, H)) * 0.85 + 0.3) % 1.0
                r, g, bl = [int(c * 255) for c in colorsys.hsv_to_rgb(h, 0.50, 1.0)]
                if side == 0:
                    od.line([(0, yy), (b - 1, yy)], fill=(r, g, bl, 255))
                else:
                    od.line([(W - b, yy), (W - 1, yy)], fill=(r, g, bl, 255))
        card = _paste_overlay(card, ov, _border_mask(W, H, b)); d = ImageDraw.Draw(card)
        if FRAME_GLOW:
            ov2 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od2 = ImageDraw.Draw(ov2)
            for k in range(-H, W + H, max(30, b * 3)):
                od2.polygon([(k, 0), (k + max(5, b // 2), 0), (k + max(5, b // 2) + H, H), (k + H, H)], fill=(255, 255, 255, 50))
            card = _paste_overlay(card, ov2, _border_mask(W, H, b)); d = ImageDraw.Draw(card)
            card = _glow_ring(card, b, (200, 220, 255, 80), spread=6); d = ImageDraw.Draw(card)
        d.rectangle([0, 0, W - 1, H - 1], outline=(255, 255, 255))

    elif style == "cyber":
        # 赛博朋克 · 电路板：深色底 + 黄/青电路走线 + 节点
        yel = (255, 214, 64); cy = (0, 224, 255); mg = (255, 60, 160)
        mid = max(3, b // 2); step = max(20, int(b * 1.8))
        for k, x in enumerate(range(b, W - b - step, step)):
            col = yel if k % 2 == 0 else cy
            for base_y, sgn in ((mid, -1), (H - 1 - mid, 1)):
                ja, jb = max(0, base_y + sgn * max(2, b // 4)), base_y
                pts = [(x, base_y), (x + step // 4, base_y), (x + step // 4, ja), (x + step * 2 // 3, ja), (x + step * 2 // 3, base_y), (x + step, base_y)]
                d.line(pts, fill=col, width=2)
                d.ellipse([x - 2, base_y - 2, x + 2, base_y + 2], fill=mg)
        for k, y in enumerate(range(b, H - b - step, step)):
            col = cy if k % 2 == 0 else yel
            for base_x, sgn in ((mid, -1), (W - 1 - mid, 1)):
                jx = max(0, base_x + sgn * max(2, b // 4))
                pts = [(base_x, y), (base_x, y + step // 4), (jx, y + step // 4), (jx, y + step * 2 // 3), (base_x, y + step * 2 // 3), (base_x, y + step)]
                d.line(pts, fill=col, width=2)
                d.ellipse([base_x - 2, y - 2, base_x + 2, y + 2], fill=mg)
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(0, 200, 230))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (0, 224, 255, 70), spread=5); d = ImageDraw.Draw(card)

    elif style == "pixel":
        # 像素 · 8-Bit 游戏框：色块拼边
        pal = [(58, 38, 24), (120, 84, 44), (224, 190, 120), (250, 236, 196), (92, 60, 32)]
        ps = max(6, int(b * 0.36))
        nx = max(1, int(round(W / ps))); ny = max(1, int(round(H / ps)))
        for j in range(ny):
            for i in range(nx):
                x0, y0 = int(i * W / nx), int(j * H / ny)
                x1, y1 = int((i + 1) * W / nx) - 1, int((j + 1) * H / ny) - 1
                cxm, cym = (x0 + x1) // 2, (y0 + y1) // 2
                dist = min(cxm, cym, W - 1 - cxm, H - 1 - cym)
                if dist >= b + ps // 2:
                    continue
                rnd = random.Random(i * 73 + j * 131 + 17)
                if dist < b * 0.28:
                    idx = 0
                elif dist < b * 0.55:
                    idx = 1
                elif dist < b * 0.78:
                    idx = 2
                else:
                    idx = 3
                if rnd.random() < 0.12:
                    idx = min(4, idx + 1)
                col = pal[idx]
                d.rectangle([x0, y0, x1, y1], fill=col)
                d.line([(x0, y0), (x1, y0)], fill=_mix(col, (255, 255, 255), 0.28))
        d.rectangle([max(1, b - 1), max(1, b - 1), W - 1 - max(1, b - 1), H - 1 - max(1, b - 1)], outline=(24, 18, 12))

    elif style == "vaporwave":
        # 蒸汽波 · 粉蓝落日：粉紫青渐变 + 小落日 + 霓虹网格
        for dd in range(b):
            t = dd / max(1, b - 1)
            if dd % 2 == 0:
                col = _mix((255, 94, 190), (80, 210, 255), t)
            else:
                col = _mix((110, 70, 220), (255, 140, 210), t)
            d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=col)
        r = max(5, int(b * 0.42)); cx = max(5, int(b * 0.55))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx)):
            d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(255, 196, 92))
            for k in range(1, 3):
                yy = oy + int(r * 0.16 * k)
                d.line([(ox - r, yy), (ox + r, yy)], fill=(255, 110, 180), width=1)
        step = max(8, int(b * 0.5))
        for x in range(b, W - b, step):
            d.line([(x, H - b), (x, H - 1)], fill=(120, 240, 255))
        for y in range(H - b, H - 1, max(4, b // 5)):
            d.line([(b, y), (W - b, y)], fill=(120, 240, 255))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (255, 120, 220, 62), spread=5); d = ImageDraw.Draw(card)

    elif style == "steampunk":
        # 蒸汽朋克 · 齿轮铜管：黄铜铆钉 + 铜管 + 四角齿轮
        brass = (206, 160, 84); dark = (62, 40, 20); hi = (250, 226, 160)
        step = max(12, int(b * 0.9)); dc = max(3, int(b * 0.22))
        for x in range(dc, W - dc, step):
            for y in (dc, H - 1 - dc):
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hi, outline=dark)
        for y in range(dc + step, H - dc, step):
            for x in (dc, W - 1 - dc):
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hi, outline=dark)
        p = max(2, b // 8)
        d.rectangle([p, p, W - 1 - p, H - 1 - p], outline=brass, width=p)
        d.rectangle([max(1, b - p - 1), max(1, b - p - 1), W - 1 - max(1, b - p - 1), H - 1 - max(1, b - p - 1)], outline=dark, width=1)

        def gear(cx, cy, r):
            pts = []
            for k in range(24):
                ang = math.pi * 2 * k / 24
                rr = r if k % 3 else r * 0.76
                pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
            d.polygon(pts, fill=(186, 138, 68), outline=(58, 36, 16))
            ri = max(1, int(r * 0.34))
            d.ellipse([cx - ri, cy - ri, cx + ri, cy + ri], fill=(70, 46, 22), outline=hi)

        r = max(5, int(b * 0.46)); cx = max(5, int(b * 0.52))
        for ox, oy in ((cx, cx), (W - 1 - cx, cx), (cx, H - 1 - cx), (W - 1 - cx, H - 1 - cx)):
            gear(ox, oy, r)

    elif style == "glass":
        # 玻璃 · 磨砂亚克力：冰蓝白渐变 + 斜向高光 + 亮边
        for dd in range(b):
            t = 1 - abs(dd / max(1, b - 1) * 2 - 1)
            d.rectangle([dd, dd, W - 1 - dd, H - 1 - dd], outline=_mix((184, 204, 222), (246, 250, 255), t))
        d.rectangle([0, 0, W - 1, H - 1], outline=(238, 244, 252))
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(250, 252, 255))
        d.rectangle([max(1, b - 1), max(1, b - 1), W - 1 - max(1, b - 1), H - 1 - max(1, b - 1)], outline=(150, 170, 192))
        if FRAME_GLOW:
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
            for k in range(-H, W + H, max(36, b * 4)):
                od.polygon([(k, 0), (k + b, 0), (k + b + H, H), (k + H, H)], fill=(255, 255, 255, 46))
            card = _paste_overlay(card, ov, _border_mask(W, H, b)); d = ImageDraw.Draw(card)
            card = _glow_ring(card, b, (230, 244, 255, 70), spread=6); d = ImageDraw.Draw(card)

    elif style == "origami":
        # 和纸 · 折纸边：三角折面
        step = max(18, int(b * 1.3))
        base_cols = [(246, 238, 222), (232, 220, 198), (214, 198, 170), (250, 244, 232)]
        x = 0; k = 0
        while x < W:
            x2 = min(W, x + step)
            d.polygon([(x, 0), (x2, 0), ((x + x2) // 2, b - 1)], fill=base_cols[k % 4])
            d.polygon([(x, H - 1), (x2, H - 1), ((x + x2) // 2, H - b)], fill=base_cols[(k + 2) % 4])
            x += step; k += 1
        y = 0
        while y < H:
            y2 = min(H, y + step)
            d.polygon([(0, y), (0, y2), (b - 1, (y + y2) // 2)], fill=base_cols[(k + 1) % 4])
            d.polygon([(W - 1, y), (W - 1, y2), (W - b, (y + y2) // 2)], fill=base_cols[(k + 3) % 4])
            y += step; k += 1
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(150, 132, 104))

    elif style == "starry":
        # 星空 · 银河光边
        rnd = random.Random(1999 + W * 3 + H)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for _ in range(10):
            x = rnd.randint(0, W); y = rnd.randint(0, H); r = rnd.randint(max(10, b), max(20, b * 2))
            col = rnd.choice([(110, 80, 210, 26), (50, 140, 220, 26), (220, 90, 180, 22)])
            od.ellipse([x - r, y - r, x + r, y + r], fill=col)
        for _ in range(max(40, int((W + H) * 0.5))):
            x = rnd.randint(0, W - 1); y = rnd.randint(0, H - 1)
            if min(x, y, W - 1 - x, H - 1 - y) >= b:
                continue
            r = rnd.choice([1, 1, 1, 2]); al = rnd.randint(130, 255)
            col = rnd.choice([(255, 255, 255), (190, 220, 255), (255, 236, 190)])
            od.ellipse([x - r, y - r, x + r, y + r], fill=col + (al,))
        card = _paste_overlay(card, ov, _border_mask(W, H, b)); d = ImageDraw.Draw(card)
        if FRAME_GLOW:
            card = _glow_ring(card, b, (170, 200, 255, 72), spread=6); d = ImageDraw.Draw(card)

    elif style == "vintage":
        # 复古相片 · 老照片边：泛黄纸边 + 相角
        rnd = random.Random(1962 + W + H * 5)
        for _ in range(int(W * H / 600)):
            x = rnd.randrange(W); y = rnd.randrange(H)
            if min(x, y, W - 1 - x, H - 1 - y) < b:
                d.point((x, y), fill=(rnd.randint(160, 205), rnd.randint(140, 180), rnd.randint(100, 135)))
        d.rectangle([0, 0, W - 1, H - 1], outline=(72, 54, 36))
        d.rectangle([2, 2, W - 3, H - 3], outline=(238, 226, 200))
        d.rectangle([max(1, b - 2), max(1, b - 2), W - 1 - max(1, b - 2), H - 1 - max(1, b - 2)], outline=(110, 84, 52))
        cs = max(8, int(b * 0.62)); p = max(2, int(b * 0.18))
        for x0, y0, sx, sy in ((p, p, 1, 1), (W - 1 - p, p, -1, 1), (p, H - 1 - p, 1, -1), (W - 1 - p, H - 1 - p, -1, -1)):
            d.polygon([(x0, y0), (x0 + sx * cs, y0), (x0, y0 + sy * cs)], fill=(70, 52, 34))

    elif style == "guanyu":
        # 关公 · 青龙耀金：金甲龙鳞 + 兽面吞肩四角 + 龙珠 + 青玉流光
        gold_hi = (255, 226, 138); gold = (222, 168, 62); gold_dk = (104, 68, 22)
        jade = (44, 186, 160); jade_hi = (148, 250, 228)
        # 四条边的半圆龙鳞
        r = max(2, int(b * 0.22)); st = max(5, r * 2)
        if b >= 8:
            yt = max(2, int(b * 0.50)); yb = H - 1 - yt
            xl = max(2, int(b * 0.50)); xr = W - 1 - xl
            for x in range(b + st // 2, W - b - st // 2, st):
                d.arc([x - st // 2, yt - r, x + st // 2, yt + r], 15, 165, fill=gold_dk, width=1)
                d.arc([x - st // 2, yt - r - 1, x + st // 2, yt + r - 1], 20, 160, fill=gold_hi, width=1)
                d.arc([x - st // 2, yb - r, x + st // 2, yb + r], 195, 345, fill=gold_dk, width=1)
                d.arc([x - st // 2, yb - r + 1, x + st // 2, yb + r + 1], 200, 340, fill=gold_hi, width=1)
            for y in range(b + st // 2, H - b - st // 2, st):
                d.arc([xl - r, y - st // 2, xl + r, y + st // 2], 105, 255, fill=gold_dk, width=1)
                d.arc([xl - r - 1, y - st // 2, xl + r - 1, y + st // 2], 110, 250, fill=gold_hi, width=1)
                d.arc([xr - r, y - st // 2, xr + r, y + st // 2], 285, 435, fill=gold_dk, width=1)
                d.arc([xr - r + 1, y - st // 2, xr + r + 1, y + st // 2], 290, 430, fill=gold_hi, width=1)
        # 外鎏金边 + 内青玉边
        d.rectangle([0, 0, W - 1, H - 1], outline=(255, 240, 176))
        d.rectangle([1, 1, W - 2, H - 2], outline=(118, 78, 24))
        if b >= 6:
            d.rectangle([b - 2, b - 2, W - 1 - b + 2, H - 1 - b + 2], outline=(20, 14, 10))
        if b >= 3:
            d.rectangle([b - 1, b - 1, W - b, H - b], outline=jade)
            d.rectangle([b, b, W - 1 - b, H - 1 - b], outline=jade_hi)
        # 金甲铆钉
        step = max(26, b * 3); sr = max(2, int(b * 0.13))
        for x in range(b + step // 2, W - b, step):
            for yy in (int(b * 0.50), H - 1 - int(b * 0.50)):
                d.ellipse([x - sr, yy - sr, x + sr, yy + sr], fill=gold_hi, outline=(86, 54, 16))
                d.point((x - max(1, sr // 3), yy - max(1, sr // 3)), fill=(255, 255, 240))
        for y in range(b + step // 2, H - b, step):
            for xx in (int(b * 0.50), W - 1 - int(b * 0.50)):
                d.ellipse([xx - sr, y - sr, xx + sr, y + sr], fill=gold_hi, outline=(86, 54, 16))
                d.point((xx - max(1, sr // 3), y - max(1, sr // 3)), fill=(255, 255, 240))
        # 上下居中「龙珠」
        if W > 200 and b >= 12:
            pr = max(4, int(b * 0.42))
            for cy in (int(b * 0.50), H - 1 - int(b * 0.50)):
                cx = W // 2
                d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], fill=(255, 236, 170), outline=(196, 132, 40))
                d.ellipse([cx - pr * 0.62, cy - pr * 0.62, cx + pr * 0.62, cy + pr * 0.62], fill=(255, 250, 220))
                d.ellipse([cx - pr * 0.22, cy - pr * 0.22, cx + pr * 0.22, cy + pr * 0.22], fill=(96, 236, 208))
        # 四角兽面吞肩
        r_em = max(4, int(b * 0.92))
        cx0 = max(3, int(b * 0.55))
        for ox, oy in ((cx0, cx0), (W - 1 - cx0, cx0), (cx0, H - 1 - cx0), (W - 1 - cx0, H - 1 - cx0)):
            d.ellipse([ox - r_em, oy - r_em, ox + r_em, oy + r_em], fill=(22, 14, 8), outline=gold_hi, width=max(1, r_em // 5))
            d.ellipse([ox - int(r_em * 0.74), oy - int(r_em * 0.74), ox + int(r_em * 0.74), oy + int(r_em * 0.74)],
                      fill=(110, 60, 18), outline=gold)
            if r_em >= 8:
                er = max(2, int(r_em * 0.26))
                for s in (-1, 1):
                    ex = ox + s * r_em * 0.36; ey = oy - r_em * 0.12
                    d.ellipse([ex - er, ey - er * 0.72, ex + er, ey + er * 0.72], fill=(255, 212, 96), outline=(64, 32, 8))
                    d.ellipse([ex - er * 0.35, ey - er * 0.28, ex + er * 0.35, ey + er * 0.28], fill=(60, 16, 6))
                d.polygon([(ox - r_em * 0.30, oy + r_em * 0.08), (ox + r_em * 0.30, oy + r_em * 0.08), (ox, oy + r_em * 0.46)], fill=gold_hi)
                d.polygon([(ox - r_em * 0.62, oy + r_em * 0.42), (ox - r_em * 0.40, oy + r_em * 0.30), (ox - r_em * 0.40, oy + r_em * 0.74)], fill=(255, 246, 214))
                d.polygon([(ox + r_em * 0.62, oy + r_em * 0.42), (ox + r_em * 0.40, oy + r_em * 0.30), (ox + r_em * 0.40, oy + r_em * 0.74)], fill=(255, 246, 214))
                d.ellipse([ox - 2, oy - 2, ox + 2, oy + 2], fill=(255, 255, 240))
        if FRAME_GLOW:
            card = _glow_ring(card, b, (255, 168, 58, 92), spread=8); d = ImageDraw.Draw(card)
            card = _glow_ring(card, b, (60, 228, 196, 42), spread=3); d = ImageDraw.Draw(card)

    # 画面内侧柔和阴影，增强立体感
    bx0, by0, bx1, by1 = b, b, W - 1 - b, H - 1 - b
    ov2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od2 = ImageDraw.Draw(ov2)
    for i, al in enumerate((90, 54, 28, 12)):
        if bx0 + i < bx1 - i and by0 + i < by1 - i:
            od2.rectangle([bx0 + i, by0 + i, bx1 - i, by1 - i], outline=(0, 0, 0, al))
    card = Image.alpha_composite(card.convert("RGBA"), ov2).convert("RGB")
    # 全局“光效”开关：开启时所有边框内缘都会有一圈柔光
    if FRAME_GLOW and style != "minimal":
        card = _glow_ring(card, b, (255, 242, 206, 34), spread=4)
    return card


def compose_picture(base: Image.Image, item, W: int, H: int, fit="cover",
                    show_label=True, hint="悬停点「设为壁纸」") -> Image.Image:
    """把原图裁剪/缩放为 W×H 的画面，并在画面内绘制来源、标题、操作提示。"""
    W, H = max(40, W), max(40, H)
    pic = Image.new("RGB", (W, H), (16, 16, 16))
    try:
        if fit == "contain":
            fitted = ImageOps.contain(base, (max(1, W - 2), max(1, H - 2)), Image.LANCZOS)
        else:
            fitted = ImageOps.fit(base, (max(1, W - 2), max(1, H - 2)), Image.LANCZOS, centering=(0.5, 0.42))
    except Exception:
        fitted = base.resize((max(1, W - 2), max(1, H - 2)), Image.BILINEAR)
    ox, oy = (W - fitted.width) // 2, (H - fitted.height) // 2
    pic.paste(fitted, (ox, oy))

    if show_label and item is not None:
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        m = min(W, H)
        pad = 8 if m < 280 else 10
        max_w = max(40, W - pad * 2)

        # ---- 左上角来源标签：字号自适应，优先缩小字号把整段显示全，实在放不下才省略
        badge_txt = " ".join(str(item.source or "").split())
        if badge_txt:
            bs = max(7, min(12, int(m * 0.040)))
            bf = get_font(bs, False)
            max_badge_w = max(40, W - pad * 2 - 14)
            while bs > 6 and od.textlength(badge_txt, font=bf) > max_badge_w:
                bs -= 1
                bf = get_font(bs, False)
            badge = truncate_text(od, badge_txt, bf, max_badge_w)
            bw = int(od.textlength(badge, font=bf)) + 14
            bh = int(getattr(bf, "size", 11) * 1.6)
            od.rounded_rectangle([pad, pad, pad + bw, pad + bh], radius=max(5, bh // 3), fill=(12, 12, 14, 140))
            od.text((pad + 7, pad + bh / 2 - 1), badge, font=bf, fill=(255, 255, 255, 234), anchor="lm")

        # ---- 底部：标题 + 作者（去掉不必要的提示语；字号先自动缩小，标题再允许折 2 行，尽量全部展示）
        title_txt = " ".join(str(item.title or "无题").split())
        artist_txt = " ".join(str(item.artist or "").split())
        hint_txt = " ".join(str(hint or "").split())
        # 窗口够宽够高时才显示右下角提示；否则省略，把空间全留给标题和作者
        hint_hf = None
        hint_w = 0
        if hint_txt and W >= 360 and H >= 230:
            hint_hf = get_font(max(8, min(10, int(m * 0.030))), False)
            hint_w = int(od.textlength(hint_txt, font=hint_hf)) + 12
            if max_w - hint_w < 110:   # 会把作者挤没，就不显示提示
                hint_hf, hint_w = None, 0

        # 标题字号：从大往小缩（最小 9px），仍然超宽就折 2 行
        tsz = max(10, min(20, int(m * 0.062)))
        tf = get_font(tsz, True)
        tw = int(od.textlength(title_txt, font=tf))
        while tsz > 9 and tw > max_w:
            tsz -= 1
            tf = get_font(tsz, True)
            tw = int(od.textlength(title_txt, font=tf))
        title_lines = wrap_text(od, title_txt, tf, max_w, max_lines=2) if tw > max_w else [title_txt]

        # 作者/年代字号：从大往小缩（最小 8px）
        asz = max(8, min(13, int(m * 0.038)))
        sf = get_font(asz, False)
        artist_max_w = max(40, max_w - (hint_w if hint_hf else 0))
        while asz > 7 and od.textlength(artist_txt, font=sf) > artist_max_w:
            asz -= 1
            sf = get_font(asz, False)
        artist_show = truncate_text(od, artist_txt, sf, artist_max_w) if artist_txt else ""

        tlh = max(10, int(tsz * 1.30))
        alh = max(10, int(asz * 1.55)) if artist_show else 0
        block_h = len(title_lines) * tlh + alh
        gh = int(max(44, min(H, block_h + pad + 18)))
        for i in range(gh):
            a = int(215 * (i / max(1, gh)) ** 1.6)
            od.line([(0, H - gh + i), (W, H - gh + i)], fill=(0, 0, 0, a))

        y_artist = H - pad
        if artist_show:
            od.text((pad, y_artist), artist_show, font=sf, fill=(226, 216, 198, 232), anchor="ls")
        if hint_hf is not None:
            od.text((W - pad, y_artist), hint_txt, font=hint_hf, fill=(255, 255, 255, 165), anchor="rs")
        y_title_last = H - pad - alh
        for k, line in enumerate(title_lines):
            yb = y_title_last - (len(title_lines) - 1 - k) * tlh
            od.text((pad, yb), line, font=tf, fill=(255, 255, 255, 248), anchor="ls")
        pic = Image.alpha_composite(pic.convert("RGBA"), overlay).convert("RGB")

    d = ImageDraw.Draw(pic)
    d.rectangle([0, 0, W - 1, H - 1], outline=(26, 26, 26))
    return pic


# ---------------------------------------------------------------- 图源专属特效
THEME_GUANYU = "guanyu"


def item_theme(item):
    """识别图片属于哪个专属特效主题：标题 / 来源里带「霸气关公」的归为关公霸气主题。"""
    if item is None:
        return None
    try:
        txt = str(getattr(item, "source", "") or "") + " " + str(getattr(item, "title", "") or "")
    except Exception:
        return None
    if "霸气关公" in txt:
        return THEME_GUANYU
    # 右键自定义图片：名称/来源里带「关公 / 关羽 / 武圣」的也套用关公青龙耀金主题
    if str(getattr(item, "source", "") or "") == "自定义图片" and any(k in txt for k in ("关公", "关羽", "武圣", "关云长")):
        return THEME_GUANYU
    return None


# ---------------------------------------------------------------- providers
class EmptySource(Exception):
    pass


class Item:
    __slots__ = ("source", "title", "artist", "preview", "full", "is_local")

    def __init__(self, source, title="", artist="", preview="", full="", is_local=False):
        self.source = source
        self.title = title
        self.artist = artist
        self.preview = preview
        self.full = full or preview
        self.is_local = is_local


class FolderProvider:
    def __init__(self, name: str, path: str):
        self.name = name
        self.path = path
        self.files = []
        self.idx = 0

    def _scan(self):
        files = []
        try:
            for root, dirs, fs in os.walk(self.path):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in fs:
                    if os.path.splitext(f)[1].lower() in IMAGE_EXTS:
                        files.append(os.path.join(root, f))
        except Exception:
            pass
        random.shuffle(files)
        return files

    def candidate(self):
        if self.idx >= len(self.files) or not self.files:
            self.files = self._scan()
            self.idx = 0
        if not self.files:
            raise EmptySource("文件夹里没有图片")
        p = self.files[self.idx]
        self.idx += 1
        title = os.path.splitext(os.path.basename(p))[0]
        return Item(source=self.name, title=title, artist="本地图片", preview=p, full=p, is_local=True)


class MetProvider:
    """纽约大都会艺术博物馆 Open Access（departmentIds=11 欧洲绘画）"""

    BASE = "https://collectionapi.metmuseum.org/public/collection/v1"

    def __init__(self, name: str, dept: str = "11"):
        self.name = name
        self.dept = dept
        self.ids = []
        self.pos = 0

    def _load(self):
        url = f"{self.BASE}/objects?hasImages=true&isPublicDomain=true&departmentIds={self.dept}"
        r = http_get(url, timeout=30)
        r.raise_for_status()
        ids = r.json().get("objectIDs") or []
        random.shuffle(ids)
        self.ids = [int(i) for i in ids]
        self.pos = 0

    def candidate(self):
        last = None
        for _ in range(10):
            if self.pos >= len(self.ids) or not self.ids:
                self._load()
            if not self.ids:
                raise EmptySource("大都会图源暂时没有返回作品")
            oid = self.ids[self.pos]
            self.pos += 1
            try:
                r = http_get(f"{self.BASE}/objects/{oid}", timeout=20)
                r.raise_for_status()
                o = r.json()
            except Exception as e:
                last = e
                continue
            small = o.get("primaryImageSmall") or ""
            if not small:
                continue
            if o.get("isPublicDomain") is False:
                continue
            title = o.get("title") or "无题"
            artist = o.get("artistDisplayName") or o.get("culture") or ""
            date = o.get("objectDate") or ""
            if artist and date:
                artist = f"{artist} · {date}"
            elif date:
                artist = date
            return Item(source=self.name, title=title, artist=artist,
                        preview=small, full=o.get("primaryImage") or small)
        if last:
            raise last
        raise EmptySource("大都会图源没有可用的公有领域作品")


class ClevelandProvider:
    """克利夫兰艺术博物馆 Open Access CC0 油画"""

    API = "https://openaccess-api.clevelandart.org/api/artworks/"

    def __init__(self, name: str, query: str = "landscape"):
        self.name = name
        self.query = query
        self.buffer = []

    def _load(self):
        total = 0
        try:
            r = http_get(self.API, timeout=20, params={
                "has_image": 1, "cc0": 1, "type": "Painting", "q": self.query, "limit": 1,
            })
            r.raise_for_status()
            total = int(r.json().get("info", {}).get("total") or 0)
        except Exception:
            total = 0
        skip = 0
        if total > 40:
            skip = random.randrange(0, total - 30)
        r = http_get(self.API, timeout=30, params={
            "has_image": 1, "cc0": 1, "type": "Painting", "q": self.query, "limit": 40, "skip": skip,
        })
        r.raise_for_status()
        data = r.json().get("data") or []
        if not data and skip:
            r = http_get(self.API, timeout=30, params={
                "has_image": 1, "cc0": 1, "type": "Painting", "q": self.query, "limit": 40,
            })
            data = r.json().get("data") or []
        random.shuffle(data)
        self.buffer = data

    def candidate(self):
        for _ in range(5):
            if not self.buffer:
                self._load()
            if not self.buffer:
                raise EmptySource("克利夫兰图源暂时没有返回作品")
            a = self.buffer.pop()
            images = a.get("images") or {}
            web = (images.get("web") or {}).get("url") or ""
            full = (images.get("print") or {}).get("url") or web
            if not web:
                continue
            creators = a.get("creators") or []
            artist = ", ".join(
                c.get("description", "") for c in creators[:2] if c.get("description")
            )
            return Item(source=self.name, title=a.get("title") or "无题",
                        artist=artist, preview=web, full=full or web)
        raise EmptySource("克利夫兰图源没有可用图片")


class BingProvider:
    """Bing 每日壁纸（最近 8 天）"""

    def __init__(self, name: str):
        self.name = name
        self.buffer = []

    def _load(self):
        r = http_get("https://www.bing.com/HPImageArchive.aspx",
                     timeout=20, params={"format": "js", "idx": 0, "n": 8, "mkt": "zh-CN"})
        r.raise_for_status()
        imgs = r.json().get("images") or []
        random.shuffle(imgs)
        self.buffer = imgs

    def candidate(self):
        if not self.buffer:
            self._load()
        if not self.buffer:
            raise EmptySource("Bing 暂时没有返回壁纸")
        im = self.buffer.pop()
        path = im.get("url") or ""
        if not path:
            raise EmptySource("Bing 壁纸地址为空")
        url = urljoin("https://www.bing.com/", path)
        title = im.get("title") or "Bing 每日壁纸"
        artist = im.get("copyright") or ""
        return Item(source=self.name, title=title, artist=artist, preview=url, full=url)


class PicsumProvider:
    """Lorem Picsum（Unsplash 摄影作品）"""

    def __init__(self, name: str):
        self.name = name
        self.buffer = []

    def _load(self):
        page = random.randint(1, 30)
        r = http_get(f"https://picsum.photos/v2/list?page={page}&limit=30", timeout=20)
        r.raise_for_status()
        arr = [a for a in (r.json() or []) if a.get("width", 0) > a.get("height", 0)]
        random.shuffle(arr)
        self.buffer = arr

    def candidate(self):
        for _ in range(3):
            if not self.buffer:
                self._load()
            if not self.buffer:
                raise EmptySource("Picsum 暂时没有返回图片")
            a = self.buffer.pop()
            pid = a.get("id")
            if not pid:
                continue
            author = a.get("author") or "匿名摄影师"
            return Item(
                source=self.name,
                title=f"摄影作品 · {author}",
                artist="Unsplash · via Lorem Picsum",
                preview=f"https://picsum.photos/id/{pid}/960/600",
                full=f"https://picsum.photos/id/{pid}/1920/1080",
            )
        raise EmptySource("Picsum 没有可用图片")


class CustomProvider:
    """自定义网址：支持图片直链、图片列表 JSON、或含 <img>/og:image 的网页"""

    def __init__(self, name: str, url: str):
        self.name = name
        self.url = url
        self.buffer = []
        self.loaded_at = 0.0

    @staticmethod
    def _from_json(obj):
        urls = []

        def add(v):
            if isinstance(v, str) and v.strip():
                urls.append(v.strip())

        def walk(o):
            if isinstance(o, list):
                for x in o:
                    walk(x)
            elif isinstance(o, dict):
                for k in ("url", "image", "img", "src", "preview", "full", "large",
                          "download_url", "image_url", "original"):
                    if isinstance(o.get(k), str):
                        add(o[k])
                for k, v in o.items():
                    if k not in ("url", "image", "img", "src") and isinstance(v, (list, dict)):
                        walk(v)
            elif isinstance(o, str):
                add(o)

        walk(obj)
        return urls

    @staticmethod
    def _from_html(text: str):
        urls = []
        for m in re.finditer(r"<meta\b[^>]*>", text, re.I):
            tag = m.group(0)
            if re.search(r'(?:property|name)\s*=\s*["\']og:image(?::secure_url)?["\']', tag, re.I):
                c = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if c:
                    urls.append(c.group(1))
        for m in re.finditer(r"<img\b[^>]*>", text, re.I):
            tag = m.group(0)
            c = re.search(r'(?:data-src|data-original|data-lazy-src|src)\s*=\s*["\']([^"\']+)["\']', tag, re.I)
            if c:
                urls.append(c.group(1))
        return urls

    def _load(self):
        r = http_get(self.url, timeout=25)
        r.raise_for_status()
        ct = (r.headers.get("content-type") or "").lower()
        path_ext = os.path.splitext(urlparse(self.url).path)[1].lower()
        urls = []
        if "image/" in ct or path_ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"):
            urls = [self.url]
        else:
            parsed = None
            try:
                parsed = json.loads(r.text)
            except Exception:
                parsed = None
            if parsed is not None:
                urls = self._from_json(parsed)
            else:
                text = r.text
                urls = self._from_html(text)
        out, seen = [], set()
        for u in urls:
            u = urljoin(self.url, u.strip())
            if not u.lower().startswith(("http://", "https://")):
                continue
            if u not in seen:
                seen.add(u)
                out.append(u)
        random.shuffle(out)
        self.buffer = out[:80]
        self.loaded_at = time.time()
        if not self.buffer:
            raise EmptySource("该网址没有解析出图片")

    def candidate(self):
        if not self.buffer or time.time() - self.loaded_at > 1800:
            self._load()
        if not self.buffer:
            raise EmptySource("自定义图源没有可用图片")
        u = self.buffer.pop()
        base = os.path.basename(urlparse(u).path)
        title = os.path.splitext(base)[0] or "自定义图片"
        title = title.replace("_", " ").replace("-", " ")[:48]
        return Item(source=self.name, title=title, artist="自定义网站图源", preview=u, full=u)


def scan_folder_images(path: str, limit: int = 400):
    """列出文件夹（含子文件夹）里的图片路径，按文件名排序；用于设置里的缩略预览。"""
    files = []
    try:
        for root, dirs, fs in os.walk(path):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(fs):
                if os.path.splitext(f)[1].lower() in IMAGE_EXTS:
                    files.append(os.path.join(root, f))
                    if len(files) >= limit:
                        return files
    except Exception:
        pass
    return files


def folder_display_name(path: str) -> str:
    p = os.path.normpath(str(path))
    return os.path.basename(p) or p


GUANYU_FOLDER = "霸气关公"


def ensure_bundled_guanyu_folder():
    """首次运行把内置的 10 张霸气关公图释放到本地文件夹「霸气关公那10张」；不覆盖用户已替换过的图。"""
    try:
        d = bundled_guanyu_dir()
        d.mkdir(parents=True, exist_ok=True)
        for idx, meta in enumerate(GUANYU_SHOWS, start=1):
            target_name = str(meta.get("image") or f"霸气关公_{idx:02d}.jpg")
            target = d / target_name
            if target.is_file() and target.stat().st_size > 0:
                continue
            src = asset_file(f"guanyu_wall_{idx:02d}.jpg")
            if src is None or not src.is_file():
                continue
            try:
                shutil.copy2(str(src), str(target))
            except Exception:
                pass
        return d
    except Exception:
        return None


def guanyu_root():
    """内置「霸气关公」4 张现代插画文件夹：优先找 exe / 源码旁边的 霸气关公 文件夹。"""
    cands = []
    try:
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
        else:
            exe_dir = Path(__file__).resolve().parent
        src_dir = Path(__file__).resolve().parent if "__file__" in globals() else exe_dir
        for d in (exe_dir, src_dir, exe_dir.parent, src_dir.parent, DATA_DIR):
            for fn in (GUANYU_FOLDER, "霸气关公_候选"):
                p = d / fn
                if p not in cands:
                    cands.append(p)
    except Exception:
        pass
    for p in cands:
        try:
            if p.is_dir() and scan_folder_images(str(p), limit=1):
                return p
        except Exception:
            pass
    return None


class GuanyuProvider(FolderProvider):
    """霸气关公 4 张：按 01→04 固定顺序循环，读取 _catalog.json 里的标题与专属特效信息。"""

    def __init__(self, name, path):
        super().__init__(name, path)
        self._cat = None

    def _scan(self):
        return scan_folder_images(self.path, limit=200) or []

    def _load_cat(self):
        self._cat = {}
        try:
            p = os.path.join(self.path, "_catalog.json")
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._cat = data
        except Exception:
            self._cat = {}

    def candidate(self):
        if not self.files or self.idx >= len(self.files):
            self.files = self._scan()
            self.idx = 0
        if not self.files:
            raise EmptySource("「霸气关公」文件夹里没有图片")
        p = self.files[self.idx]
        self.idx = (self.idx + 1) % len(self.files)
        if self._cat is None:
            self._load_cat()
        meta = self._cat.get(os.path.basename(p)) or {}
        title = meta.get("title") or os.path.splitext(os.path.basename(p))[0]
        artist = meta.get("artist") or "霸气关公"
        return Item(source="霸气关公", title=title, artist=artist, preview=p, full=p, is_local=True)


def list_sources(cfg: dict):
    """可选的播放图源（只列已启用的）：[(key, label)]。
    key 取值：'all'、'folder:<路径>'、'custom:<序号>'、'preset:<预设key>'，与 cfg['active_source'] 一致。"""
    out = [("all", "全部已启用图源（混合轮播）")]
    presets = cfg.get("preset_sources", {})
    if presets.get("guanyu") and guanyu_root() is not None:
        out.append(("preset:guanyu", f"霸气关公 · {len(GUANYU_SHOWS)} 张（{len(GUANYU_SHOWS)} 款专属大屏特效）"))
    for f in normalize_folder_sources(cfg.get("folder_sources", [])):
        if f["enabled"]:
            out.append(("folder:" + f["path"], "本地文件夹 · " + folder_display_name(f["path"])))
    customs = cfg.get("custom_sources", [])
    if isinstance(customs, list):
        for idx, c in enumerate(customs):
            if isinstance(c, dict) and c.get("url"):
                out.append(("custom:%d" % idx, "网站图源 · " + str(c.get("name") or "自定义图源")))
    for key, name, _ in PRESET_META:
        if key == "guanyu":
            continue
        if presets.get(key):
            out.append(("preset:" + key, "在线 · " + name))
    return out


def _source_signature(cfg: dict):
    """用于判断“播放哪些图源”是否变化（设置实时预览里决定要不要重建图片流水线）。"""
    c = cfg or {}
    return (
        tuple((str(f["path"]), bool(f["enabled"])) for f in normalize_folder_sources(c.get("folder_sources", []))),
        tuple((str(x.get("name", "")), str(x.get("url", ""))) for x in (c.get("custom_sources") or []) if isinstance(x, dict)),
        tuple(sorted((k, bool(v)) for k, v in (c.get("preset_sources") or {}).items())),
        str(c.get("active_source") or "all"),
    )


def build_providers(cfg: dict, active_source: str = None):
    built = []  # (source_key, provider)
    # 顺序即轮播起点：本地文件夹/自定义源优先（秒开），其次响应快的在线源，最后是大都会（接口偶发慢）
    for f in normalize_folder_sources(cfg.get("folder_sources", [])):
        if f["enabled"] and os.path.isdir(f["path"]):
            built.append(("folder:" + f["path"],
                          FolderProvider("本地 · " + folder_display_name(f["path"]), f["path"])))
    customs = cfg.get("custom_sources", [])
    if isinstance(customs, list):
        for idx, c in enumerate(customs):
            if isinstance(c, dict) and c.get("url"):
                built.append(("custom:%d" % idx,
                              CustomProvider(c.get("name") or "自定义图源", c["url"])))
    presets = cfg.get("preset_sources", {})
    if presets.get("guanyu"):
        root = guanyu_root()
        if root is not None:
            built.append(("preset:guanyu", GuanyuProvider("霸气关公", str(root))))
    if presets.get("bing"):
        built.append(("preset:bing", BingProvider("Bing 每日风景")))
    if presets.get("cleveland_landscape"):
        built.append(("preset:cleveland_landscape", ClevelandProvider("克利夫兰 · 风景油画", "landscape")))
    if presets.get("cleveland_paintings"):
        built.append(("preset:cleveland_paintings", ClevelandProvider("克利夫兰 · 经典油画", "painting")))
    if presets.get("cleveland_impressionism"):
        built.append(("preset:cleveland_impressionism", ClevelandProvider("克利夫兰 · 印象派", "impressionism")))
    if presets.get("met_european"):
        built.append(("preset:met_european", MetProvider("大都会 · 欧洲名画", "11")))
    if presets.get("picsum"):
        built.append(("preset:picsum", PicsumProvider("随机摄影 · Unsplash")))
    active = (cfg.get("active_source") or "all") if active_source is None else active_source
    if active and active != "all":
        chosen = [p for k, p in built if k == active]
        if chosen:
            return chosen
    return [p for _, p in built]


class Engine:
    """后台图片流水线：多个图源轮流取图、下载预览、预取 4 张"""

    def __init__(self, cfg: dict):
        self.cfg = copy.deepcopy(cfg)
        self.providers = build_providers(self.cfg)
        self.ready = deque()
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.rr = 0
        self.last_error = ""
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.wake.set()

    PREFETCH = 2   # 低占用：后台最多预取 2 张（原来 4 张，会连续发起多次 HTTPS 请求占用 CPU）

    def pop(self):
        with self.lock:
            if self.ready:
                item = self.ready.popleft()
                self.wake.set()   # 被取走一张后唤醒后台补一张
                return item
        return None

    def _run(self):
        while not self.stop_event.is_set():
            with self.lock:
                need = len(self.ready) < self.PREFETCH
            if not need:
                self.wake.wait(1.2)
                self.wake.clear()
                continue
            item = self._fetch_one()
            if item is not None:
                with self.lock:
                    self.ready.append(item)
            else:
                self.stop_event.wait(1.2)

    def _prepare(self, item: Item) -> Item:
        if item.is_local:
            return item
        key = hashlib.sha1(item.preview.encode("utf-8", "ignore")).hexdigest()[:20]
        dest = CACHE_DIR / f"{key}.jpg"
        if not (dest.exists() and dest.stat().st_size > 512):
            download_preview(item.preview, dest)
        item.preview = str(dest)
        return item

    def _fetch_one(self):
        provs = self.providers
        if not provs:
            self.last_error = "没有启用的图源，右键或点“设置”添加"
            return None
        last = ""
        for _ in range(max(2, len(provs) * 2)):
            if self.stop_event.is_set():
                return None
            p = provs[self.rr % len(provs)]
            self.rr += 1
            try:
                raw = p.candidate()
                return self._prepare(raw)
            except EmptySource as e:
                last = str(e)
            except Exception as e:
                last = short_err(e)
        self.last_error = last or "图片加载失败"
        return None


# ---------------------------------------------------------------- UI helpers
class FlatButton(tk.Label):
    def __init__(self, master, text, command, font=None, fg="#eaeaea", bg="#161616", hover="#343434",
                 image=None, padx=4, pady=2):
        super().__init__(master, text=text, bg=bg, fg=fg, font=font or ("Microsoft YaHei UI", 8),
                         padx=padx, pady=pady, cursor="hand2", image=image, compound="left")
        self._bg = bg
        self._hover = hover
        self._cmd = command
        self._img = image
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", self._on_click)

    def set_look(self, fg=None, bg=None, hover=None, image=None, text=None):
        """更新按钮外观（用于置顶小钉等开关型按钮：开/关用不同颜色 + 图标区分）。"""
        if fg is not None:
            self.config(fg=fg)
        if bg is not None:
            self._bg = bg
            self.config(bg=bg)
        if hover is not None:
            self._hover = hover
        if image is not None:
            self._img = image
            self.config(image=image)
        if text is not None:
            self.config(text=text)

    def _on_click(self, e):
        try:
            self._cmd()
        except Exception:
            pass
        return "break"


def make_pin_icon(color):
    """画一个小图钉（置顶开关）图标，18×18 RGBA。"""
    s = 4
    size = 18 * s
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    def P(*xy):
        return tuple(int(v * s) for v in xy)
    # 钉帽
    d.ellipse([P(4.0, 1.0), P(14.0, 11.0)], fill=color)
    # 钉身（上宽下窄）
    d.polygon([P(5.6, 8.2), P(12.4, 8.2), P(10.6, 13.2), P(7.4, 13.2)], fill=color)
    # 钉尖
    d.line([P(9.0, 12.2), P(9.0, 17.2)], fill=color, width=int(1.7 * s))
    return im.resize((18, 18), Image.LANCZOS)


class AfCheck(tk.Frame):
    """自绘复选框：Tk clam 主题选中时像画了个叉，这里明确画成 ✓，并跟随白天/黑夜/跟随系统皮肤。"""

    def __init__(self, master, text="", variable=None, command=None, **kw):
        pal = SKIN_PALETTES["day"]
        bg = kw.pop("bg", pal["panel"])
        super().__init__(master, bg=bg, highlightthickness=0, bd=0, **kw)
        self.var = variable if variable is not None else tk.BooleanVar(value=False)
        self.command = command
        self._pal = pal
        self._hover = False
        self._af_bg_role = "panel"
        self.canvas = tk.Canvas(self, width=18, height=18, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack(side="left", padx=(0, 6))
        self.label = tk.Label(self, text=text, bg=bg, fg=pal["text"], font=("Microsoft YaHei UI", 9),
                              cursor="hand2", anchor="w", justify="left")
        self.label.pack(side="left")
        for w in (self, self.canvas, self.label):
            w.bind("<Button-1>", self._toggle)
        for w in (self.canvas, self.label):
            w.bind("<Enter>", lambda e: self._set_hover(True))
            w.bind("<Leave>", lambda e: self._set_hover(False))
        self._trace_id = self.var.trace_add("write", lambda *_a: self._draw())
        self._draw()

    def _set_hover(self, on):
        self._hover = bool(on)
        self._draw()

    def _toggle(self, _e=None):
        try:
            self.var.set(not bool(self.var.get()))
        except Exception:
            pass
        try:
            if self.command:
                self.command()
        except Exception:
            pass
        return "break"

    def apply_theme(self, pal):
        self._pal = pal
        try:
            self.configure(bg=pal["panel"])
            self.label.configure(bg=pal["panel"], fg=pal["text"])
            self.canvas.configure(bg=pal["panel"])
        except Exception:
            pass
        self._draw()

    def _draw(self):
        try:
            pal = self._pal
            c = self.canvas
            c.delete("all")
            checked = bool(self.var.get())
            fill = pal["accent"] if checked else pal["unselected_bg"]
            if checked:
                outline = pal["accent_hover"] if self._hover else pal["accent"]
            else:
                outline = pal["accent"] if self._hover else pal["border"]
            c.create_rectangle(2, 2, 16, 16, fill=fill, outline=outline, width=2)
            if checked:
                c.create_line(5, 9, 8, 12, 13, 5, fill=pal["accent_fg"], width=2,
                              capstyle="round", joinstyle="round")
            self.label.configure(fg=pal["accent"] if (self._hover and not checked) else pal["text"])
        except Exception:
            pass

    def destroy(self):
        try:
            self.var.trace_remove("write", self._trace_id)
        except Exception:
            pass
        super().destroy()


# ---------------------------------------------------------------- settings dialog
class SettingsDialog(tk.Toplevel):
    FIT_CHOICES = [("填充裁剪（铺满窗口）", "cover"), ("完整显示（保留全画）", "contain")]

    def __init__(self, app):
        super().__init__(app.root)
        # 先藏起来把界面和最终尺寸都建好，再一次性显示，避免先闪出一个小窗口再变大
        try:
            self.withdraw()
        except Exception:
            pass
        self.app = app
        self.app.modal_open = True
        self._update_checking = False
        self._update_downloading = False
        self.title(f"{APP_TITLE_FULL} · 设置")
        self.configure(bg="#f2f2f2")
        self.resizable(True, True)
        self.attributes("-topmost", True)
        # 去掉系统自带的老式标题栏（最小化/最大化/关闭），改用与面板一体的自绘标题栏，
        # 窗口控制按钮画在顶部渐变区右侧，颜色随白天/黑夜皮肤切换。
        try:
            self.overrideredirect(True)
        except Exception:
            pass
        self._is_max = False
        self._pre_max_geom = None
        self._drag_off = None
        self._resize_off = None
        self._was_minimized = False
        self.orig_cfg = copy.deepcopy(app.cfg)   # 打开设置时的原始配置，点“取消”时原样还原
        self._orig_paused = bool(getattr(app, "paused", False))
        self._orig_pinned = bool(getattr(app, "pinned", False))
        self.cfg = copy.deepcopy(app.cfg)
        self.folders = normalize_folder_sources(self.cfg.get("folder_sources", []))
        self.customs = [dict(c) for c in self.cfg.get("custom_sources", []) if isinstance(c, dict)]
        self._thumbs = []
        self._folder_sel = None
        self._active_source_key = str(self.cfg.get("active_source") or "all")
        self._preview_job = None
        self._closing = False
        cur_skin = self.cfg.get("skin", "auto")
        self.skin_var = tk.StringVar(value=cur_skin if cur_skin in ("auto", "day", "night") else "auto")
        self._skin_cards = {}
        self._skin_header_widgets = {}

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TButton", font=("Microsoft YaHei UI", 9), padding=(8, 4))
        style.configure("TCheckbutton", background="#f2f2f2", font=("Microsoft YaHei UI", 9))
        style.configure("TLabelframe", background="#f2f2f2")
        style.configure("TLabelframe.Label", background="#f2f2f2", font=("Microsoft YaHei UI", 9, "bold"))
        style.configure("TLabel", background="#f2f2f2", font=("Microsoft YaHei UI", 9))

        self._build()
        self._apply_skin_theme()
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = 1060 if sw >= 1140 else max(900, sw - 80)
        h = min(800, max(620, int(sh * 0.86)))
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 16)}")
        self.minsize(920, 600)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.update_idletasks()
        self.deiconify()
        self.lift()
        self.focus_set()
        self.grab_set()
        try:
            self.bind_all("<MouseWheel>", self._on_wheel)
        except Exception:
            pass
        try:
            self.bind("<Configure>", self._on_dlg_configure)
            self.bind("<Map>", self._on_dlg_map)
            self.after(90, lambda: apply_round_window(self, 14))
            self.after(260, lambda: apply_round_window(self, 14))
        except Exception:
            pass

    def _win_hwnd(self):
        try:
            u = ctypes.windll.user32
            uid = self.winfo_id()
            hwnd = u.GetAncestor(uid, 2)   # GA_ROOT
            if not hwnd:
                hwnd = u.GetParent(uid) or uid
            return hwnd
        except Exception:
            return None

    def _on_dlg_map(self, e=None):
        """从最小化恢复后重新拿回模态焦点。"""
        try:
            if self._closing:
                return
            if getattr(self, "_was_minimized", False):
                self._was_minimized = False
                self.after(80, self._regrab_modal)
        except Exception:
            pass

    def _regrab_modal(self):
        try:
            if self._closing or not self.winfo_exists():
                return
            self.deiconify()
            self.lift()
            self.focus_set()
            self.grab_set()
        except Exception:
            pass

    # ---- 自绘标题栏：拖动 / 最小化 / 最大化 / 关闭
    def _dlg_drag_start(self, e):
        try:
            if getattr(self, "_is_max", False):
                self._drag_off = None
                return
            self._drag_off = (int(e.x_root) - self.winfo_x(), int(e.y_root) - self.winfo_y())
        except Exception:
            self._drag_off = None

    def _dlg_drag_move(self, e):
        try:
            off = getattr(self, "_drag_off", None)
            if not off or getattr(self, "_is_max", False):
                return
            x = int(e.x_root) - off[0]
            y = int(e.y_root) - off[1]
            vx, vy, vw, vh = virtual_screen_rect(self)
            w, h = self.winfo_width(), self.winfo_height()
            x = max(vx - w + 140, min(x, vx + vw - 140))
            y = max(vy, min(y, vy + vh - 70))
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _dlg_drag_end(self, e=None):
        self._drag_off = None

    def _dlg_control(self, tag):
        try:
            if tag == "min":
                self._dlg_minimize()
            elif tag == "max":
                self._dlg_toggle_max()
            elif tag == "close":
                self._cancel()
        except Exception:
            pass
        return "break"

    def _dlg_minimize(self):
        try:
            self._drag_off = None
            self._was_minimized = True
            try:
                self.grab_release()
            except Exception:
                pass
            self.update_idletasks()
            hwnd = self._win_hwnd()
            if hwnd:
                u = ctypes.windll.user32
                GWL_EXSTYLE, WS_EX_APPWINDOW = -20, 0x00040000
                ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
                u.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_APPWINDOW)
                u.ShowWindow(hwnd, 6)   # SW_MINIMIZE
            else:
                self.iconify()
        except Exception:
            pass
        return "break"

    def _dlg_toggle_max(self):
        try:
            self._drag_off = None
            if getattr(self, "_is_max", False):
                if self._pre_max_geom:
                    self.geometry(self._pre_max_geom)
                self._is_max = False
            else:
                self._pre_max_geom = self.geometry()
                wl = wt = wr = wb = 0
                try:
                    from ctypes import wintypes
                    u = ctypes.windll.user32
                    class _MONITORINFO(ctypes.Structure):
                        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
                    mi = _MONITORINFO(); mi.cbSize = ctypes.sizeof(_MONITORINFO)
                    hmon = u.MonitorFromWindow(self._win_hwnd(), 2)
                    if hmon and u.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                        r = mi.rcWork
                        wl, wt, wr, wb = int(r.left), int(r.top), int(r.right), int(r.bottom)
                except Exception:
                    pass
                if wr > wl and wb > wt:
                    self.geometry(f"{wr - wl}x{wb - wt}+{wl}+{wt}")
                else:
                    sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
                    self.geometry(f"{sw}x{sh}+0+0")
                self._is_max = True
            self.update_idletasks()
            try:
                self._show_page(self._active_page)
            except Exception:
                pass
            self._draw_header()
            try:
                apply_round_window(self, 0 if self._is_max else 14)
            except Exception:
                pass
        except Exception:
            pass
        return "break"

    def _dlg_wc_hover(self, tag, on):
        try:
            cv = getattr(self, "_header", None)
            if cv is None:
                return "break"
            pal = skin_palette(self.skin_var.get())
            mid = self._header_ctrl_bg(pal)
            if on:
                bg = "#d94a4a" if tag == "close" else _hex_mix(mid, pal["accent"], 0.42)
                fg = "#ffffff" if tag == "close" else pal["text"]
            else:
                bg, fg = mid, (pal["subtext"] if tag != "close" else pal["subtext"])
            cv.itemconfigure(f"wc_{tag}_bg", fill=bg)
            cv.itemconfigure(f"wc_{tag}_fg", fill=fg)
            cv.configure(cursor="hand2")
        except Exception:
            pass
        return "break"

    def _header_ctrl_bg(self, pal):
        top = _hex_mix(pal["bg"], pal["accent_soft"], 0.85)
        return _hex_mix(top, pal["bg"], 0.33)

    # ---- 右下角拖拽缩放
    def _grip_press(self, e):
        try:
            self._resize_off = (int(e.x_root), int(e.y_root), self.winfo_width(), self.winfo_height())
        except Exception:
            self._resize_off = None
        return "break"

    def _grip_motion(self, e):
        try:
            off = getattr(self, "_resize_off", None)
            if not off:
                return "break"
            sx, sy, sw, sh = off
            nw = max(920, min(2600, sw + int(e.x_root) - sx))
            nh = max(600, min(1800, sh + int(e.y_root) - sy))
            self.geometry(f"{nw}x{nh}")
            self._is_max = False
        except Exception:
            pass
        return "break"

    def _grip_release(self, e=None):
        self._resize_off = None
        return "break"

    def _on_dlg_configure(self, e=None):
        """窗口尺寸变化后重新套用圆角（旧系统圆角区域需要跟随大小更新）。"""
        try:
            if self._closing:
                return
            if getattr(self, "_round_job", None):
                self.after_cancel(self._round_job)
            self._round_job = self.after(140, lambda: apply_round_window(self, 14))
        except Exception:
            pass

    def destroy(self):
        self._closing = True
        try:
            if self._preview_job:
                self.after_cancel(self._preview_job)
        except Exception:
            pass
        self._preview_job = None
        self._cancel_incense_hover_hide()
        self._hide_incense_hover_window()
        self.app.modal_open = False
        self.app._settings = None
        try:
            self.unbind_all("<MouseWheel>")
        except Exception:
            pass
        try:
            self.grab_release()
        except Exception:
            pass
        super().destroy()

    def _on_wheel(self, e):
        try:
            delta = int(getattr(e, "delta", 0) or 0)
            if delta:
                self.canvas.yview_scroll(int(-delta / 120), "units")
            return "break"
        except Exception:
            return None

    NAV_ITEMS = [
        ("general", "常规", "轮播、边框与窗口"),
        ("sources", "图源", "在线图源与本地文件夹"),
        ("appearance", "外观与交互", "皮肤、文字与悬停按钮"),
        ("effects", "特效与挂件", "大屏特效、关公与许愿符"),
        ("custom", "自定义图片", "1–5 号自定义图片"),
        ("shortcuts", "快捷键", "键盘操作"),
        ("about", "关于", "版本、数据与重置"),
    ]

    def _make_page(self, key, title, desc):
        """新建一个带固定页标题 + 独立滚动区的设置页（默认不显示，由 _show_page 切换）。"""
        host = self._pages_host
        page = tk.Frame(host, bg="#f2f2f2", highlightthickness=0, bd=0)
        page._af_bg_role = "bg"
        head = tk.Frame(page, bg="#f2f2f2", highlightthickness=0, bd=0)
        head._af_bg_role = "bg"
        head.pack(fill="x", padx=22, pady=(14, 6))
        t = tk.Label(head, text=title, bg="#f2f2f2", fg="#222222",
                     font=("Microsoft YaHei UI", 15, "bold"), anchor="w")
        t._af_bg_role = "bg"; t._af_fg_role = "text"
        t.pack(anchor="w")
        s = tk.Label(head, text=desc, bg="#f2f2f2", fg="#777777",
                     font=("Microsoft YaHei UI", 9), anchor="w")
        s._af_bg_role = "bg"; s._af_fg_role = "subtext"
        s.pack(anchor="w", pady=(2, 0))
        wrap = tk.Frame(page, bg="#f2f2f2", highlightthickness=0, bd=0)
        wrap._af_bg_role = "bg"
        wrap.pack(fill="both", expand=True)
        canvas = tk.Canvas(wrap, bg="#f2f2f2", highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg="#f2f2f2", highlightthickness=0, bd=0)
        inner._af_bg_role = "bg"
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
        canvas.bind("<Configure>", lambda e, c=canvas, w=win: c.itemconfigure(w, width=e.width))
        self._pages[key] = {"frame": page, "head": head, "wrap": wrap, "canvas": canvas, "inner": inner}
        self._legacy_outer += [page, head, wrap, canvas, inner]
        return inner

    def _make_card(self, parent, title, desc=None):
        lf = ttk.LabelFrame(parent, text=title)
        lf.pack(fill="x", padx=14, pady=(0, 10))
        if desc:
            d = tk.Label(lf, text=desc, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 8),
                         justify="left", anchor="w")
            d._af_bg_role = "panel"; d._af_fg_role = "subtext"
            d.pack(fill="x", padx=2, pady=(0, 6))
        return lf

    def _make_hint(self, parent, text, padx=2, pady=(4, 0)):
        h = tk.Label(parent, text=text, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 8),
                     justify="left", anchor="w")
        h._af_bg_role = "panel"; h._af_fg_role = "subtext"
        h.pack(anchor="w", padx=padx, pady=pady)
        return h

    def _show_page(self, key):
        if key not in self._pages:
            return
        self._active_page = key
        for k, pg in self._pages.items():
            if k == key:
                pg["frame"].pack(fill="both", expand=True)
            else:
                pg["frame"].pack_forget()
        pg = self._pages[key]
        self.canvas = pg["canvas"]
        self.inner = pg["inner"]
        meta = next((m for m in self.NAV_ITEMS if m[0] == key), ("", "", ""))
        self._header_subtitle = f"{APP_TITLE_FULL} · {meta[2]}"
        try:
            self._draw_header()
        except Exception:
            pass
        self._apply_nav_theme()
        try:
            self.update_idletasks()
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.yview_moveto(0)
        except Exception:
            pass

    def _apply_nav_theme(self):
        pal = skin_palette(self.skin_var.get())
        try:
            self._sidebar.configure(bg=pal["bg"])
            self._nav_hint.configure(bg=pal["bg"], fg=pal["subtext"])
            self._nav_ver.configure(bg=pal["bg"], fg=pal["subtext"])
            self._nav_sep.configure(bg=pal["border"])
        except Exception:
            pass
        active = getattr(self, "_active_page", "general")
        for k, it in getattr(self, "_nav_items", {}).items():
            sel = (k == active)
            bg = pal["selected_bg"] if sel else pal["bg"]
            fg = pal["accent"] if sel else pal["subtext"]
            try:
                it["frame"].configure(bg=bg)
                it["bar"].configure(bg=(pal["accent"] if sel else pal["bg"]))
                it["label"].configure(bg=bg, fg=fg,
                                      font=("Microsoft YaHei UI", 10, "bold" if sel else "normal"))
            except Exception:
                pass

    def _nav_hover(self, key, on):
        if key == getattr(self, "_active_page", "general"):
            return
        pal = skin_palette(self.skin_var.get())
        it = getattr(self, "_nav_items", {}).get(key)
        if not it:
            return
        bg = pal["panel_alt"] if on else pal["bg"]
        try:
            it["frame"].configure(bg=bg)
            it["bar"].configure(bg=bg)
            it["label"].configure(bg=bg, fg=(pal["text"] if on else pal["subtext"]))
        except Exception:
            pass

    def _build(self):
        # 底部操作栏（固定不滚动）
        bottom = tk.Frame(self, bg="#f2f2f2")
        self.bottom = bottom
        bottom.pack(side="bottom", fill="x", padx=18, pady=(8, 10))
        hint = tk.Label(bottom, text="改动实时预览 · 点「保存并应用」生效，「取消」还原",
                        bg="#f2f2f2", fg="#8a6d3b", font=("Microsoft YaHei UI", 8))
        hint.pack(side="left")
        tk.Label(bottom, text="   " + CREDIT_LINE, bg="#f2f2f2", fg="#9a9a9a",
                 font=("Microsoft YaHei UI", 8)).pack(side="left")
        # 右下角缩放抓手（自绘标题栏没有系统边框，这里拖动即可改窗口大小）
        self._grip = tk.Canvas(bottom, width=18, height=18, bg="#f2f2f2", highlightthickness=0, bd=0,
                               cursor="size_nw_se")
        self._grip.pack(side="right", padx=(4, 2))
        for off in (5, 9, 13):
            self._grip.create_line(4, 4 + off, 4 + off, 4, fill="#9a9a9a", width=1.4, tags=("grip",))
        self._grip.bind("<Button-1>", self._grip_press)
        self._grip.bind("<B1-Motion>", self._grip_motion)
        self._grip.bind("<ButtonRelease-1>", self._grip_release)
        ttk.Button(bottom, text="保存并应用", style="Accent.TButton", command=self._save).pack(side="right", padx=(0, 8))
        ttk.Button(bottom, text="取消", command=self._cancel).pack(side="right")

        # 顶部标题区（通透渐变 + 细竖条 + 胶囊标签，随皮肤重绘）
        self._header_subtitle = f"{APP_TITLE_FULL} · 设置"
        self._header = tk.Canvas(self, height=84, bg="#f2f2f2", highlightthickness=0, bd=0)
        self._header.pack(side="top", fill="x")
        self._header.bind("<Configure>", lambda e: self._draw_header())
        self._hd_title = None
        self._hd_sub = None
        self._hd_badge = None

        # 主体：左侧分类导航 + 右侧当前页
        body = tk.Frame(self, bg="#f2f2f2")
        body._af_bg_role = "bg"
        self.body = body
        body.pack(fill="both", expand=True)

        self._sidebar = tk.Frame(body, bg="#f2f2f2", width=194, highlightthickness=0, bd=0)
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)
        self._nav_hint = tk.Label(self._sidebar, text="设置分类", bg="#f2f2f2", fg="#777777",
                                  font=("Microsoft YaHei UI", 8, "bold"))
        self._nav_hint.pack(anchor="w", padx=20, pady=(14, 8))
        self._nav_items = {}
        for key, title, _desc in self.NAV_ITEMS:
            row = tk.Frame(self._sidebar, bg="#f2f2f2", cursor="hand2", highlightthickness=0, bd=0)
            row.pack(fill="x", padx=(10, 10), pady=2)
            bar = tk.Canvas(row, width=3, height=30, bg="#f2f2f2", highlightthickness=0, bd=0, cursor="hand2")
            bar.pack(side="left", fill="y")
            lab = tk.Label(row, text=title, bg="#f2f2f2", fg="#555555", font=("Microsoft YaHei UI", 10),
                           anchor="w", cursor="hand2")
            lab.pack(side="left", fill="x", expand=True, padx=(11, 6), pady=6)
            for w in (row, bar, lab):
                w.bind("<Button-1>", lambda e, k=key: self._show_page(k))
                w.bind("<Enter>", lambda e, k=key: self._nav_hover(k, True))
                w.bind("<Leave>", lambda e, k=key: self._nav_hover(k, False))
            self._nav_items[key] = {"frame": row, "bar": bar, "label": lab}
        self._nav_ver = tk.Label(self._sidebar, text=f"Version {VERSION}", bg="#f2f2f2", fg="#9a9a9a",
                                 font=("Microsoft YaHei UI", 8))
        self._nav_ver.pack(side="bottom", anchor="w", padx=22, pady=(8, 14))
        self._nav_sep = tk.Frame(body, width=1, bg="#e2e6ee", highlightthickness=0, bd=0)
        self._nav_sep.pack(side="left", fill="y")

        self._pages_host = tk.Frame(body, bg="#f2f2f2", highlightthickness=0, bd=0)
        self._pages_host._af_bg_role = "bg"
        self._pages_host.pack(side="left", fill="both", expand=True)
        self._pages = {}
        self._legacy_outer = [self, bottom, body, self._sidebar, self._pages_host]

        # ============================================================ 常规
        inner = self._make_page("general", "常规", "轮播节奏、画框外观与窗口行为，最常用的设置都在这里")

        lf = self._make_card(inner, "轮播与显示")
        g = tk.Frame(lf, bg="#f2f2f2")
        g.pack(fill="x", padx=6, pady=(2, 0))
        g.columnconfigure(1, weight=0)
        g.columnconfigure(3, weight=1)
        ttk.Label(g, text="轮播间隔（秒）").grid(row=0, column=0, sticky="w", pady=4)
        self.interval_var = tk.StringVar(value=str(self.cfg["interval"]))
        ttk.Spinbox(g, from_=3, to=3600, width=8, textvariable=self.interval_var).grid(
            row=0, column=1, sticky="w", padx=(10, 24), pady=4)
        ttk.Label(g, text="图片显示方式").grid(row=0, column=2, sticky="w", pady=4)
        self.fit_label_var = tk.StringVar(value=self._fit_label(self.cfg.get("fit", "cover")))
        cb_fit = ttk.Combobox(g, textvariable=self.fit_label_var, values=[a for a, _ in self.FIT_CHOICES],
                              state="readonly", width=22)
        cb_fit.grid(row=0, column=3, sticky="w", padx=(10, 0), pady=4)

        ttk.Label(g, text="窗口不透明度").grid(row=1, column=0, sticky="w", pady=4)
        op_wrap = tk.Frame(g, bg="#f2f2f2")
        op_wrap.grid(row=1, column=1, columnspan=3, sticky="w", padx=(10, 0), pady=4)
        self.opacity_var = tk.DoubleVar(value=float(self.cfg["opacity"]))
        self.opacity_lbl = ttk.Label(op_wrap, text=f"{int(round(self.cfg['opacity'] * 100))}%", width=5)
        self.opacity_lbl.pack(side="left", padx=(0, 8))
        sc = ttk.Scale(op_wrap, from_=0.5, to=1.0, variable=self.opacity_var, length=250,
                       command=self._on_opacity)
        sc.pack(side="left")

        ttk.Label(g, text="窗口基准尺寸").grid(row=2, column=0, sticky="w", pady=4)
        sz = tk.Frame(g, bg="#f2f2f2")
        sz.grid(row=2, column=1, columnspan=3, sticky="w", padx=(10, 0), pady=4)
        ttk.Label(sz, text="宽").pack(side="left")
        self.width_var = tk.StringVar(value=str(self.cfg["width"]))
        ttk.Spinbox(sz, from_=MIN_WIN_W, to=1600, width=7, textvariable=self.width_var).pack(side="left", padx=(6, 16))
        ttk.Label(sz, text="高（关闭自动比例时使用）").pack(side="left")
        self.height_var = tk.StringVar(value=str(self.cfg["height"]))
        ttk.Spinbox(sz, from_=MIN_WIN_H, to=1200, width=7, textvariable=self.height_var).pack(side="left", padx=(6, 0))

        self.auto_ratio_var = tk.BooleanVar(value=bool(self.cfg.get("auto_ratio", True)))
        AfCheck(g, text="按图片比例自动调整窗口形状（无黑边、无白边）",
                        variable=self.auto_ratio_var, command=self._schedule_preview).grid(
            row=3, column=0, columnspan=4, sticky="w", pady=(8, 2))
        self.autoplay_var = tk.BooleanVar(value=(not bool(self.cfg.get("paused", False))))
        AfCheck(g, text="自动轮播（取消勾选＝固定显示当前壁纸并暂停轮播，重启也保持）",
                        variable=self.autoplay_var, command=self._schedule_preview).grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(8, 2))
        self._make_hint(lf, "关闭「按图片比例自动调整」后才会使用上面的高度；拖动缩放手柄也会实时改尺寸。取消「自动轮播」后，只有重新勾选、点画框「继续」或右键「继续轮播」才会恢复轮播。")

        lf = self._make_card(inner, "边框与窗口")
        g2 = tk.Frame(lf, bg="#f2f2f2")
        g2.pack(fill="x", padx=6, pady=(2, 0))
        g2.columnconfigure(1, weight=1)
        ttk.Label(g2, text="边框风格").grid(row=0, column=0, sticky="w", pady=4)
        self.frame_label_var = tk.StringVar(value=self._frame_label(self.cfg.get("frame", "painting")))
        cb_frame = ttk.Combobox(g2, textvariable=self.frame_label_var, values=[n for _, n in FRAME_META],
                                state="readonly", width=26, height=16)
        cb_frame.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=4)
        self.glow_var = tk.BooleanVar(value=bool(self.cfg.get("frame_glow", True)))
        AfCheck(g2, text="边框允许发光 / 光效", variable=self.glow_var,
                        command=self._schedule_preview).grid(row=0, column=2, sticky="w", padx=(24, 0), pady=4)

        ttk.Label(g2, text="画框宽度（像素）").grid(row=1, column=0, sticky="w", pady=4)
        fw_wrap = tk.Frame(g2, bg="#f2f2f2")
        fw_wrap.grid(row=1, column=1, columnspan=2, sticky="w", padx=(10, 0), pady=4)
        try:
            fw0 = max(0, min(60, int(self.cfg.get("frame_fixed", 0) or 0)))
        except Exception:
            fw0 = 0
        self.frame_fixed_var = tk.IntVar(value=fw0)
        self._fw_syncing = False
        self.frame_fixed_scale = ttk.Scale(fw_wrap, from_=0, to=48, orient="horizontal", length=210,
                                           command=self._on_fw_scale)
        self.frame_fixed_scale.set(float(fw0))
        self.frame_fixed_scale.pack(side="left")
        self.frame_fixed_spin = ttk.Spinbox(fw_wrap, from_=0, to=60, width=4,
                                            textvariable=self.frame_fixed_var, command=self._on_fw_spin)
        self.frame_fixed_spin.pack(side="left", padx=(8, 4))
        self.frame_fixed_lbl = ttk.Label(fw_wrap, text="", width=18)
        self.frame_fixed_lbl.pack(side="left", padx=(2, 0))
        ttk.Label(fw_wrap, text="（0 = 按风格自动）", foreground="#777777",
                  font=("Microsoft YaHei UI", 8)).pack(side="left", padx=(4, 0))
        self._update_fw_label()
        self.frame_fixed_var.trace_add("write", lambda *_a: self._on_fw_var())

        chk = tk.Frame(g2, bg="#f2f2f2")
        chk.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.locked_var = tk.BooleanVar(value=bool(self.cfg.get("locked", False)))
        self.click_var = tk.BooleanVar(value=bool(self.cfg.get("click_to_wallpaper", False)))
        self.topmost_var = tk.BooleanVar(value=bool(self.cfg.get("topmost", False)))
        self.autostart_var = tk.BooleanVar(value=bool(self.cfg.get("autostart", False)))
        AfCheck(chk, text="始终置顶于所有窗口之前", variable=self.topmost_var,
                        command=self._schedule_preview).grid(row=0, column=0, sticky="w", padx=(0, 28), pady=2)
        AfCheck(chk, text="固定窗口位置（锁定后拖动也不会动）", variable=self.locked_var,
                        command=self._schedule_preview).grid(row=0, column=1, sticky="w", pady=2)
        AfCheck(chk, text="单击图片直接设为壁纸", variable=self.click_var,
                        command=self._schedule_preview).grid(row=1, column=0, sticky="w", padx=(0, 28), pady=2)
        AfCheck(chk, text="开机自动启动", variable=self.autostart_var).grid(
            row=1, column=1, sticky="w", pady=2)
        self._make_hint(lf, "不勾选「始终置顶」时，画框只贴在桌面上，其他软件窗口可以正常遮住它。")

        # ============================================================ 图源
        inner = self._make_page("sources", "图源", "管理在线图源、本地文件夹与自定义网址，并决定当前播放哪一个")

        lf = self._make_card(inner, "当前播放的图源")
        srow = tk.Frame(lf, bg="#f2f2f2")
        srow.pack(fill="x", padx=6, pady=4)
        ttk.Label(srow, text="现在播放").pack(side="left")
        self.source_var = tk.StringVar()
        self.cb_source = ttk.Combobox(srow, textvariable=self.source_var, state="readonly", width=58,
                                      font=("Microsoft YaHei UI", 9))
        self.cb_source.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.cb_source.bind("<<ComboboxSelected>>", self._on_source_combo)
        self._make_hint(lf, "下拉直接选某个文件夹或某个在线图源；鼠标右键菜单也能随时切换。")
        self._refresh_sources_combo()

        lf = self._make_card(inner, "在线图源", "勾选即启用，多个图源会轮流混合播放。")
        self.preset_vars = {}
        pgrid = tk.Frame(lf, bg="#f2f2f2")
        pgrid.pack(fill="x", padx=6, pady=2)
        for i, (key, name, desc) in enumerate(PRESET_META):
            var = tk.BooleanVar(value=bool(self.cfg.get("preset_sources", {}).get(key, False)))
            self.preset_vars[key] = var
            cb = AfCheck(pgrid, text=name, variable=var, command=self._on_preset_toggle)
            cb.grid(row=i // 2, column=(i % 2) * 2, sticky="w", padx=(0, 0), pady=3)
            tip = tk.Label(pgrid, text=desc, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 8),
                           wraplength=340, justify="left")
            tip._af_bg_role = "panel"; tip._af_fg_role = "subtext"
            tip.grid(row=i // 2, column=(i % 2) * 2 + 1, sticky="w", padx=(8, 16), pady=3)

        lf = self._make_card(inner, "本地图片文件夹",
                             "自动读取子文件夹里的 jpg / png / webp / bmp；单击列表可预览该文件夹里的图片，用下面按钮决定是否播放。")
        list_wrap = tk.Frame(lf, bg="#f2f2f2")
        list_wrap.pack(fill="x", padx=6, pady=(2, 4))
        self.lb_folders = tk.Listbox(list_wrap, height=5, font=("Microsoft YaHei UI", 9), activestyle="none",
                                     selectmode="extended", exportselection=False)
        self.lb_folders.pack(side="left", fill="x", expand=True)
        sb1 = ttk.Scrollbar(list_wrap, orient="vertical", command=self.lb_folders.yview)
        sb1.pack(side="right", fill="y")
        self.lb_folders.config(yscrollcommand=sb1.set)
        self.lb_folders.bind("<<ListboxSelect>>", self._on_folder_select)
        row = tk.Frame(lf, bg="#f2f2f2")
        row.pack(fill="x", padx=6, pady=(2, 4))
        ttk.Button(row, text="＋ 添加文件夹…", command=self._add_folder).pack(side="left")
        ttk.Button(row, text="移除选中", command=self._remove_folder).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="✓ 播放 / ✗ 不播放（切换选中）", command=self._toggle_folder_enabled).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="只播这个文件夹", command=self._use_selected_folder).pack(side="left", padx=(8, 0))
        self.thumb_box = tk.Frame(lf, bg="#ececec", height=118,
                                  highlightthickness=1, highlightbackground="#d5d5d5")
        self.thumb_box.pack(fill="x", padx=6, pady=(2, 6))
        self.thumb_box.pack_propagate(False)
        self._show_folder_preview(None)
        self._refresh_folders()

        lf = self._make_card(inner, "自定义网站图源", "支持图片直链 / 图片列表 JSON / 含 <img> 的网页地址。")
        self.lb_custom = tk.Listbox(lf, height=3, font=("Microsoft YaHei UI", 9), activestyle="none",
                                    selectmode="extended", exportselection=False)
        self.lb_custom.pack(fill="x", padx=6, pady=(2, 4))
        row2 = tk.Frame(lf, bg="#f2f2f2")
        row2.pack(fill="x", padx=6, pady=(2, 6))
        ttk.Button(row2, text="＋ 添加网址…", command=self._add_custom).pack(side="left")
        ttk.Button(row2, text="移除选中", command=self._remove_custom).pack(side="left", padx=(8, 0))
        self._refresh_custom()

        # ============================================================ 外观与交互
        inner = self._make_page("appearance", "外观与交互", "界面皮肤、文字显示与鼠标悬停时的快捷按钮")
        self.inner = inner
        self._build_skin_bar()

        lf = self._make_card(inner, "文字显示", "默认关闭：悬浮窗只是一幅画，没有任何文字。")
        trow = tk.Frame(lf, bg="#f2f2f2")
        trow.pack(fill="x", padx=6, pady=4)
        self.label_var = tk.BooleanVar(value=bool(self.cfg.get("show_label", False)))
        self.hover_label_var = tk.BooleanVar(value=bool(self.cfg.get("hover_show_label", False)))
        self.hover_toolbar_var = tk.BooleanVar(value=bool(self.cfg.get("hover_toolbar", True)))
        AfCheck(trow, text="始终显示作品标题与来源", variable=self.label_var,
                        command=self._schedule_preview).pack(side="left")
        AfCheck(trow, text="鼠标悬停时显示作品标题与来源", variable=self.hover_label_var,
                        command=self._schedule_preview).pack(side="left", padx=(24, 0))

        lf = self._make_card(inner, "鼠标悬停快捷按钮",
                             "鼠标悬停在悬浮窗上时，按钮栏会浮在画框外上方居中；不想要哪个按钮取消勾选即可，其他功能都在鼠标右键菜单。")
        hb = tk.Frame(lf, bg="#f2f2f2")
        hb.pack(fill="x", padx=6, pady=(0, 4))
        AfCheck(hb, text="显示快捷按钮栏", variable=self.hover_toolbar_var,
                        command=self._schedule_preview).pack(side="left")
        arow = tk.Frame(lf, bg="#f2f2f2")
        arow.pack(fill="x", padx=6, pady=(0, 2))
        cur_actions = set(self.cfg.get("toolbar_actions", DEFAULT_ACTIONS))
        self.action_vars = {}
        for i, (key, display_name, short) in enumerate(TOOLBAR_ACTIONS):
            var = tk.BooleanVar(value=key in cur_actions)
            self.action_vars[key] = var
            AfCheck(arow, text=short, variable=var,
                            command=self._schedule_preview).grid(
                row=i // 3, column=i % 3, sticky="w", padx=(0, 34), pady=2)
        self._make_hint(lf, "「关闭」按钮会把画框收进任务栏托盘图标，点小图标即可唤回（再次双击程序也可以）。")

        # ============================================================ 特效与挂件
        inner = self._make_page("effects", "特效与挂件", "霸气关公专属边框、全屏大屏特效、三击上香香型与左侧「许愿符」挂件")

        lf = self._make_card(inner, "图源专属特效", "播放「霸气关公」图源时，自动切换专属边框与悬浮火星流光。")
        self.theme_fx_var = tk.BooleanVar(value=bool(self.cfg.get("theme_fx", True)))
        AfCheck(lf, text="自动套用「关公 · 青龙耀金」边框 + 悬浮火星流光",
                        variable=self.theme_fx_var, command=self._schedule_preview).pack(
            anchor="w", padx=6, pady=2)

        lf = self._make_card(inner, "全屏大屏特效", "换图时在透明浮层播放全屏大屏特效（不压暗桌面，点一下可跳过）。")
        self.slot_fx_var = tk.BooleanVar(value=bool(self.cfg.get("slot_fx", True)))
        s_top = tk.Frame(lf, bg="#f2f2f2")
        s_top.pack(fill="x", padx=6, pady=(0, 2))
        AfCheck(s_top, text="换图时播放全屏大屏特效", variable=self.slot_fx_var,
                        command=self._schedule_preview).pack(side="left")
        ttk.Button(s_top, text="试放图片1", width=10,
                   command=lambda: self._test_slot_fx(0)).pack(side="right")
        op_row = tk.Frame(lf, bg="#f2f2f2")
        op_row.pack(fill="x", padx=6, pady=(4, 2))
        ttk.Label(op_row, text="大屏特效透明度").pack(side="left")
        try:
            op0 = max(0.15, min(1.0, float(self.cfg.get("slot_fx_opacity", 0.92))))
        except Exception:
            op0 = 0.92
        self.slot_fx_opacity_var = tk.DoubleVar(value=op0)
        self._slot_op_label = tk.Label(op_row, text=f"{int(round(op0 * 100))}%", bg="#f2f2f2",
                                       font=("Microsoft YaHei UI", 9, "bold"), width=5)
        self._slot_op_label._af_bg_role = "panel"; self._slot_op_label._af_fg_role = "text"
        self.slot_fx_opacity_scale = ttk.Scale(op_row, from_=0.15, to=1.0, variable=self.slot_fx_opacity_var,
                                               length=260, command=self._on_slot_opacity)
        self.slot_fx_opacity_scale.pack(side="left", padx=(10, 4))
        self._slot_op_label.pack(side="left")
        self._make_hint(lf, "15% 很淡 ～ 100% 最实；只影响大屏特效，不改悬浮窗本身的不透明度。")
        gy_h = tk.Frame(lf, bg="#f2f2f2")
        gy_h.pack(fill="x", padx=6, pady=(8, 2))
        ttk.Label(gy_h, text="霸气关公 · 10 款专属特效（点一下立刻在桌面试放）").pack(side="left")
        for gi_row, chunk in enumerate((GUANYU_SHOWS[0:5], GUANYU_SHOWS[5:10])):
            gy_btn_row = tk.Frame(lf, bg="#f2f2f2")
            gy_btn_row.pack(fill="x", padx=6, pady=(2, 2 if gi_row == 0 else 4))
            for g in chunk:
                ttk.Button(gy_btn_row, text=f"{g['idx']}·{g['title']}", width=11,
                           command=lambda gi=g["idx"]: self._test_guanyu_fx(gi)).pack(side="left", padx=(0, 4))
        self._make_hint(lf, "每款特效都用对应那张关公的完整抠像 + 专属连贯动作 / 刀光 / 配色 / 音效，约 2 秒完成并回落到原图姿势。")

        lf = self._make_card(inner, "三击上香 · 香型选择",
                             "连续点画框 3 次触发的上香仪式：双手持香敬拜两次 → 插入香炉 → 香快速烧完 → 香炉慢慢消失。")
        cur_inc = normalize_incense_type(self.cfg.get("incense_type", "hongjin"))
        self.incense_type_var = tk.StringVar(value=cur_inc)
        inc_row0 = tk.Frame(lf, bg="#f2f2f2")
        inc_row0.pack(fill="x", padx=6, pady=(2, 0))
        ttk.Label(inc_row0, text="选择香型（下一次三击上香生效）").pack(side="left")
        self._incense_preview_lbl = tk.Label(
            inc_row0, text="", bg="#f2f2f2",
            font=("Microsoft YaHei UI", 9, "bold"))
        self._incense_preview_lbl._af_bg_role = "panel"; self._incense_preview_lbl._af_fg_role = "accent"
        self._incense_preview_lbl.pack(side="right")
        inc_grid = tk.Frame(lf, bg="#f2f2f2")
        inc_grid.pack(fill="x", padx=6, pady=(4, 2))
        for ii, st in enumerate(INCENSE_STYLES):
            rb = ttk.Radiobutton(
                inc_grid, text=f"{st['name']}  ·  {st['desc']}",
                value=st["id"], variable=self.incense_type_var,
                command=self._on_incense_type_change)
            rb.grid(row=ii // 2, column=ii % 2, sticky="w", padx=(0, 22), pady=2)
            rb.bind("<Enter>", lambda e, sid=st["id"], w=rb: self._show_incense_hover(sid, w))
            rb.bind("<Leave>", self._incense_hover_leave)
        self._on_incense_type_change(schedule=False)
        self._make_hint(lf, "共 7 种香型，鼠标放到选项上会悬浮显示该香型的三支香预览图。素雅细香偏细朴素；红金线香为默认传统款；白檀细香清雅奶白；沉香木香品质感更强；紫檀贡香深紫描金；龙纹大香最粗最夸张；鎏金檀香最华丽。")

        lf = self._make_card(inner, "桌面挂件", "画框左侧挂着的小符挂件，点一下就能随机许 3 张好运符。")
        self.charm_var = tk.BooleanVar(value=bool(self.cfg.get("charm_enabled", True)))
        AfCheck(lf, text="鼠标移到悬浮窗上时，左侧显示「许愿符」好运挂件（点击许愿随机得 3 张符）",
                variable=self.charm_var, command=self._preview_charm_toggle).pack(anchor="w", padx=6, pady=2)
        self.charm_attached_var = tk.BooleanVar(value=bool(self.cfg.get("charm_attached_show", True)))
        AfCheck(lf, text="在悬浮窗下方一直显示已经贴上的许愿符（最多 3 张；不勾选＝隐藏已贴上的符）",
                variable=self.charm_attached_var, command=self._preview_charm_toggle).pack(anchor="w", padx=6, pady=2)
        fade_row = tk.Frame(lf, bg="#f2f2f2")
        fade_row.pack(fill="x", padx=6, pady=(6, 2))
        ttk.Label(fade_row, text="贴满").pack(side="left")
        try:
            fs0 = int(round(float(self.cfg.get("charm_fade_start_h", 4.0))))
        except Exception:
            fs0 = 4
        try:
            ft0 = int(round(float(self.cfg.get("charm_fade_total_h", 12.0))))
        except Exception:
            ft0 = 12
        self.charm_fade_start_var = tk.StringVar(value=str(fs0))
        self.charm_fade_start_cb = ttk.Combobox(fade_row, textvariable=self.charm_fade_start_var,
                                               values=("1", "2", "4", "6", "8"), width=4, state="readonly")
        self.charm_fade_start_cb.pack(side="left", padx=(6, 4))
        self.charm_fade_start_cb.bind("<<ComboboxSelected>>", self._preview_charm_fade)
        ttk.Label(fade_row, text="小时后开始慢慢变透明，贴满").pack(side="left")
        self.charm_fade_total_var = tk.StringVar(value=str(ft0))
        self.charm_fade_total_cb = ttk.Combobox(fade_row, textvariable=self.charm_fade_total_var,
                                               values=("6", "12", "18", "24"), width=4, state="readonly")
        self.charm_fade_total_cb.pack(side="left", padx=(6, 4))
        self.charm_fade_total_cb.bind("<<ComboboxSelected>>", self._preview_charm_fade)
        ttk.Label(fade_row, text="小时后完全消失").pack(side="left")
        self._make_hint(lf, "符纸平时隐藏，悬停画框才显示；贴上后到设定时间会慢慢变透明消失。想提前去掉：左键双击符纸即可撕掉（右键也行）。")

        # ============================================================ 自定义图片
        inner = self._make_page("custom", "自定义图片", "把常用的 5 张图固定下来，鼠标右键即可随时切换并播放专属大屏特效")
        lf = self._make_card(inner, "自定义图片 1–5",
                             "名称填「关公」等字样后，右键菜单会显示这个名字并自动套用对应特效；路径也可以直接粘贴。")
        s_grid = tk.Frame(lf, bg="#f2f2f2")
        s_grid.pack(fill="x", padx=6, pady=(2, 2))
        for c, htxt in enumerate(["序号", "名称（右键显示）", "本地图片路径", "文件", "音效", "试放"]):
            hl = tk.Label(s_grid, text=htxt, bg="#f2f2f2", fg="#666666",
                          font=("Microsoft YaHei UI", 8))
            hl._af_bg_role = "panel"; hl._af_fg_role = "subtext"
            hl.grid(row=0, column=c, sticky="w", padx=(0, 8), pady=(0, 4))
        self.slot_vars = []
        slots_cfg = normalize_custom_slots(self.cfg.get("custom_slots"))
        for i in range(5):
            s = slots_cfg[i]
            nm_v = tk.StringVar(value=s["name"])
            pt_v = tk.StringVar(value=s["path"])
            sf_v = tk.BooleanVar(value=bool(s["sfx"]))
            self.slot_vars.append({"name": nm_v, "path": pt_v, "sfx": sf_v})
            tk.Label(s_grid, text=f"图片{i+1}", bg="#f2f2f2", font=("Microsoft YaHei UI", 9),
                     width=6, anchor="w").grid(row=i + 1, column=0, sticky="w", pady=4)
            ttk.Entry(s_grid, textvariable=nm_v, width=12).grid(row=i + 1, column=1, padx=(0, 8), pady=4)
            ttk.Entry(s_grid, textvariable=pt_v, width=42).grid(row=i + 1, column=2, sticky="ew", padx=(0, 6), pady=4)
            sb = tk.Frame(s_grid, bg="#f2f2f2")
            sb.grid(row=i + 1, column=3, padx=(0, 6), pady=4)
            ttk.Button(sb, text="选择…", width=7, command=lambda idx=i: self._pick_slot_file(idx)).pack(side="left")
            ttk.Button(sb, text="清空", width=5, command=lambda idx=i: self._clear_slot_file(idx)).pack(side="left", padx=(4, 0))
            AfCheck(s_grid, text="开", variable=sf_v,
                            command=self._schedule_preview).grid(row=i + 1, column=4, sticky="w", padx=(0, 14), pady=4)
            ttk.Button(s_grid, text="▶ 试放", width=7,
                       command=lambda idx=i: self._test_slot_fx(idx)).grid(row=i + 1, column=5, sticky="w", pady=4)
        s_grid.columnconfigure(2, weight=1)
        self._make_hint(lf, "「试放」会用当前未保存的设置立刻预览该图片的大屏特效；总开关与透明度在「特效与挂件」页。")

        # ============================================================ 快捷键
        inner = self._make_page("shortcuts", "快捷键", "给常用操作分配键盘按键，双手不用离开键盘")
        lf = self._make_card(inner, "自定义快捷键",
                             "先在桌面点一下悬浮窗让它拿到焦点，再按键盘；同一个按键只分配给一个动作（按下面顺序优先），选「（不设置）」表示不启用。")
        kg = tk.Frame(lf, bg="#f2f2f2")
        kg.pack(fill="x", padx=6, pady=4)
        cur_sc = normalize_shortcuts(self.cfg.get("shortcuts"))
        self.shortcut_vars = {}
        for i, (act, act_name) in enumerate(SHORTCUT_ACTIONS):
            r, c = i // 3, (i % 3) * 3
            ttk.Label(kg, text=act_name).grid(row=r, column=c, sticky="w", padx=(0, 6), pady=4)
            var = tk.StringVar(value=cur_sc.get(act) or SHORTCUT_KEY_NONE)
            self.shortcut_vars[act] = var
            cb = ttk.Combobox(kg, textvariable=var, values=SHORTCUT_KEYS, state="readonly", width=10)
            cb.grid(row=r, column=c + 1, sticky="w", padx=(0, 22), pady=4)
            cb.bind("<<ComboboxSelected>>", lambda e: self._schedule_preview())

        # ============================================================ 关于
        inner = self._make_page("about", "关于", "版本信息、数据位置与使用小贴士")
        lf = self._make_card(inner, f"{APP_NAME}  V{VERSION}")
        tk.Label(lf, text="桌面悬浮画廊 · 让喜欢的画一直陪在桌面一角", bg="#f2f2f2", fg="#222222",
                 font=("Microsoft YaHei UI", 10, "bold"), anchor="w").pack(anchor="w", padx=6, pady=(2, 6))
        for line in (
            "播放引擎：纯本地 2D 绘制，不调用 GPU；空闲时自动降频，尽量少占 CPU、内存与磁盘。",
            "图源：在线图库 / 本地文件夹 / 自定义网址 / 自定义图片 1–5 / 内置 10 张霸气关公。",
        ):
            l = tk.Label(lf, text=line, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 9), anchor="w")
            l._af_bg_role = "panel"; l._af_fg_role = "subtext"
            l.pack(anchor="w", padx=6, pady=2)
        self.data_path_var = tk.StringVar(value=f"数据文件夹：{DATA_DIR}")
        dpath = tk.Label(lf, textvariable=self.data_path_var, bg="#f2f2f2", fg="#777777",
                         font=("Microsoft YaHei UI", 8), anchor="w", justify="left", wraplength=760)
        dpath._af_bg_role = "panel"; dpath._af_fg_role = "subtext"
        dpath.pack(anchor="w", padx=6, pady=(8, 4))
        brow = tk.Frame(lf, bg="#f2f2f2")
        brow.pack(anchor="w", padx=6, pady=(2, 4))
        ttk.Button(brow, text="打开数据文件夹", command=self._open_data).pack(side="left")
        ttk.Button(brow, text="更改存储位置…", command=self._choose_data_dir).pack(side="left", padx=(8, 0))
        ttk.Button(brow, text="恢复默认位置", command=self._restore_default_data_dir).pack(side="left", padx=(8, 0))
        ttk.Button(brow, text="恢复默认设置", command=self._reset).pack(side="left", padx=(8, 0))
        d_hint = tk.Label(lf, text="更改存储位置后，会把当前数据文件夹里的配置、收藏、缓存和壁纸一起搬到新位置，并自动重启生效。",
                          bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 8), anchor="w", justify="left",
                          wraplength=760)
        d_hint._af_bg_role = "panel"; d_hint._af_fg_role = "subtext"
        d_hint.pack(anchor="w", padx=6, pady=(2, 4))

        lf = self._make_card(inner, "检查更新")
        urow = tk.Frame(lf, bg="#f2f2f2")
        urow.pack(anchor="w", padx=6, pady=(4, 2))
        ulab = tk.Label(urow, text="GitHub 更新仓库", bg="#f2f2f2", fg="#333333", font=("Microsoft YaHei UI", 9))
        ulab._af_bg_role = "panel"
        ulab.pack(side="left")
        self.update_repo_var = tk.StringVar(value=str(self.cfg.get("update_repo") or UPDATE_REPO))
        ttk.Entry(urow, textvariable=self.update_repo_var, width=30).pack(side="left", padx=(10, 10))
        self.update_btn = ttk.Button(urow, text="检查更新", command=self._check_update)
        self.update_btn.pack(side="left")
        self.update_status_var = tk.StringVar(
            value=f"当前版本 V{VERSION}；已默认填好更新仓库，点「检查更新」即可检查最新版本。")
        ust = tk.Label(lf, textvariable=self.update_status_var, bg="#f2f2f2", fg="#777777",
                       font=("Microsoft YaHei UI", 9), anchor="w", justify="left", wraplength=760)
        ust._af_bg_role = "panel"; ust._af_fg_role = "subtext"
        ust.pack(anchor="w", padx=6, pady=(4, 2))
        u_hint = tk.Label(lf, text=f"默认仓库：{UPDATE_REPO}（一般不用改）。点「检查更新」发现新版本后确认一次，会自动下载、校验 SHA256、替换 exe 并重新打开，无需其他操作。",
                          bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 8), anchor="w", justify="left",
                          wraplength=760)
        u_hint._af_bg_role = "panel"; u_hint._af_fg_role = "subtext"
        u_hint.pack(anchor="w", padx=6, pady=(0, 4))

        lf = self._make_card(inner, "开源协议")
        lic_title = tk.Label(lf, text="Apache License 2.0", bg="#f2f2f2", fg="#222222",
                             font=("Microsoft YaHei UI", 10, "bold"), anchor="w")
        lic_title._af_bg_role = "panel"
        lic_title.pack(anchor="w", padx=6, pady=(2, 3))
        for line in (
            "本软件以 Apache License 2.0 协议开源：个人使用、学习、修改、分享以及商业使用均可。",
            "如果商用或再次分发，请保留本项目的版权声明、LICENSE 与 NOTICE 文件及开源许可声明，并注明是否对原项目做过修改。",
            "Copyright 2026 Fiy · 项目仓库：Fiy414/xuanzhu",
        ):
            l = tk.Label(lf, text=line, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 9),
                         justify="left", anchor="w", wraplength=760)
            l._af_bg_role = "panel"; l._af_fg_role = "subtext"
            l.pack(anchor="w", padx=6, pady=2)
        lrow = tk.Frame(lf, bg="#f2f2f2")
        lrow.pack(anchor="w", padx=6, pady=(5, 2))
        ttk.Button(lrow, text="查看完整开源协议", command=self._open_license).pack(side="left")

        lf = self._make_card(inner, "使用小贴士")
        for line in (
            "• 移动：按住画面中间拖动；缩放：鼠标移到任意边缘或四角，出现缩放箭头后拖动。",
            "• 切图：鼠标悬停会显示快捷按钮栏；也可以右键菜单或使用快捷键。",
            "• 大屏特效：右键菜单点「霸气关公」图片即可播放；也可以到「特效与挂件」页试放 10 款。",
            "• 许愿符：鼠标移到画框上，左侧才出现「许愿符」挂件；点一下浮出 3 张好运符，点中的符会飘到画框最下方一直贴住。",
            "• 关闭：点快捷按钮栏的「关闭」会把画框收进任务栏托盘，点托盘小图标即可唤回。",
        ):
            l = tk.Label(lf, text=line, bg="#f2f2f2", fg="#777777", font=("Microsoft YaHei UI", 9),
                         justify="left", anchor="w")
            l._af_bg_role = "panel"; l._af_fg_role = "subtext"
            l.pack(anchor="w", padx=6, pady=2)

        # 变量变化时实时预览（输入框 / 下拉框）
        for v in (self.interval_var, self.width_var, self.height_var,
                  self.fit_label_var, self.frame_label_var):
            try:
                v.trace_add("write", lambda *_a: self._schedule_preview())
            except Exception:
                pass

        # 默认打开「常规」页
        self._active_page = "general"
        self._show_page("general")

    # ---- helpers
    def _frame_label(self, value):
        return FRAME_NAMES.get(value, FRAME_NAMES["painting"])

    def _fit_label(self, value):
        for label, v in self.FIT_CHOICES:
            if v == value:
                return label
        return self.FIT_CHOICES[0][0]

    def _on_opacity(self, *_):
        try:
            self.opacity_lbl.config(text=f"{int(round(float(self.opacity_var.get()) * 100))}%")
        except Exception:
            pass
        self._schedule_preview()

    # ---- 画框宽度自定义（0=自动，>0=固定像素；实时预览）
    def _update_fw_label(self):
        try:
            v = int(self.frame_fixed_var.get())
        except Exception:
            v = 0
        try:
            self.frame_fixed_lbl.config(text=("自动（按边框风格）" if v <= 0 else "%d 像素（固定）" % v))
        except Exception:
            pass

    def _on_fw_scale(self, val):
        try:
            v = max(0, min(60, int(round(float(val)))))
        except Exception:
            return
        if self._fw_syncing:
            return
        self._fw_syncing = True
        try:
            if int(self.frame_fixed_var.get()) != v:
                self.frame_fixed_var.set(v)
        except Exception:
            pass
        finally:
            self._fw_syncing = False
        self._update_fw_label()
        self._schedule_preview()

    def _on_fw_spin(self):
        self._on_fw_var()

    def _on_fw_var(self):
        if self._fw_syncing:
            return
        try:
            v = max(0, min(60, int(self.frame_fixed_var.get())))
        except Exception:
            self._update_fw_label()
            return
        self._fw_syncing = True
        try:
            if v != int(self.frame_fixed_var.get()):
                self.frame_fixed_var.set(v)
            self.frame_fixed_scale.set(float(v))
        except Exception:
            pass
        finally:
            self._fw_syncing = False
        self._update_fw_label()
        self._schedule_preview()

    # ---- 界面皮肤（白天版 / 黑夜版 / 跟随系统版）
    def _draw_header(self):
        """顶部标题区：通透渐变（模拟毛玻璃漫反射）+ 细竖条 + 小胶囊，不用大色块和花哨图标。"""
        try:
            cv = getattr(self, "_header", None)
            if cv is None:
                return
            pal = skin_palette(self.skin_var.get())
            try:
                cv.configure(bg=pal["bg"], highlightthickness=0, bd=0)
            except Exception:
                pass
            w = max(720, int(cv.winfo_width() or 0), 860)
            h = 84
            top = _hex_mix(pal["bg"], pal["accent_soft"], 0.85)
            bot = pal["bg"]
            import PIL.Image as _I
            strip = _I.new("RGB", (1, h))
            for y in range(h):
                t = y / float(h - 1)
                # 平滑 S 曲线，顶部柔和、底部融进背景
                tt = t * t * (3 - 2 * t)
                col = _hex_mix(top, bot, tt).lstrip("#")
                strip.putpixel((0, y), (int(col[0:2], 16), int(col[2:4], 16), int(col[4:6], 16)))
            grad = strip.resize((w, h))
            ph = ImageTk.PhotoImage(grad)
            self._header_bg_photo = ph
            cv.delete("all")
            cv.create_image(0, 0, anchor="nw", image=ph)
            # 左侧细竖条（胶囊形）
            cv.create_line(26, 26, 26, 56, width=4, fill=pal["accent"], capstyle="round")
            cv.create_text(40, 29, text="设置", anchor="w", fill=pal["header_fg"],
                           font=("Microsoft YaHei UI", 16, "bold"))
            cv.create_text(41, 56, text=getattr(self, "_header_subtitle", f"{APP_TITLE_FULL} · 设置"), anchor="w",
                           fill=pal["header_sub"], font=("Microsoft YaHei UI", 9))
            # ---- 自绘窗口控制按钮（最小化 / 最大化 / 关闭）：与面板同色，不再是系统老式按钮
            cw, ch = 36, 30
            cy0 = 17
            cx0 = w - 12 - cw * 3
            mid = self._header_ctrl_bg(pal)
            for i, tag in enumerate(("min", "max", "close")):
                x = cx0 + i * cw
                cv.create_rectangle(x, cy0, x + cw, cy0 + ch, fill=mid, outline="",
                                    tags=(f"wc_{tag}_bg",))
            sub = pal["subtext"]
            # 最小化：一条短横线
            cv.create_line(cx0 + 12, cy0 + ch // 2, cx0 + cw - 12, cy0 + ch // 2,
                           fill=sub, width=1.6, tags=("wc_min_fg",))
            # 最大化 / 还原：方框（最大化时画成两个叠层方框）
            mx = cx0 + cw
            if getattr(self, "_is_max", False):
                cv.create_rectangle(mx + 12, cy0 + 12, mx + cw - 10, cy0 + ch - 10,
                                    outline=sub, width=1.3, tags=("wc_max_fg",))
                cv.create_line(mx + 10, cy0 + 12, mx + 10, cy0 + 10 - 0, mx + cw - 12, cy0 + 10,
                               fill=sub, width=1.3, tags=("wc_max_fg",))
                cv.create_line(mx + cw - 12, cy0 + 10, mx + cw - 12, cy0 + ch - 12,
                               fill=sub, width=1.3, tags=("wc_max_fg",))
            else:
                cv.create_rectangle(mx + 11, cy0 + 10, mx + cw - 11, cy0 + ch - 10,
                                    outline=sub, width=1.4, tags=("wc_max_fg",))
            # 关闭：×
            qx = cx0 + cw * 2
            cv.create_line(qx + 12, cy0 + 10, qx + cw - 12, cy0 + ch - 10,
                           fill=sub, width=1.6, tags=("wc_close_fg",))
            cv.create_line(qx + cw - 12, cy0 + 10, qx + 12, cy0 + ch - 10,
                           fill=sub, width=1.6, tags=("wc_close_fg",))
            for tag in ("min", "max", "close"):
                for suf in ("bg", "fg"):
                    cv.tag_bind(f"wc_{tag}_{suf}", "<Button-1>",
                                lambda e, t=tag: self._dlg_control(t))
                    cv.tag_bind(f"wc_{tag}_{suf}", "<Enter>",
                                lambda e, t=tag: self._dlg_wc_hover(t, True))
                    cv.tag_bind(f"wc_{tag}_{suf}", "<Leave>",
                                lambda e, t=tag: self._dlg_wc_hover(t, False))
                    cv.tag_bind(f"wc_{tag}_{suf}", "<Double-Button-1>",
                                lambda e, t=tag: "break")
            # 标题栏空白处可拖动窗口；双击切换最大化
            cv.bind("<Button-1>", self._dlg_drag_start)
            cv.bind("<B1-Motion>", self._dlg_drag_move)
            cv.bind("<ButtonRelease-1>", self._dlg_drag_end)
            cv.bind("<Double-Button-1>", lambda e: self._dlg_toggle_max())

            # 右侧胶囊状态标签（放在控制按钮左侧，同一水平中线）
            if self.skin_var.get() == "auto":
                badge = f"跟随系统 · {pal['name']}"
            else:
                badge = pal["name"]
            try:
                f = tkfont.Font(family="Microsoft YaHei UI", size=9)
                tw = f.measure(badge)
            except Exception:
                tw = len(badge) * 12
            bw, bh = max(84, tw + 30), 28
            bx = max(260, cx0 - bw - 14)
            by = max(4, (cy0 + ch) // 2 - bh // 2)
            r = bh / 2.0
            pts = [bx + r, by, bx + bw - r, by, bx + bw, by, bx + bw, by + r,
                   bx + bw, by + bh - r, bx + bw, by + bh, bx + bw - r, by + bh,
                   bx + r, by + bh, bx, by + bh, bx, by + bh - r, bx, by + r, bx, by]
            cv.create_polygon(pts, smooth=True, splinesteps=24, fill=pal["accent_soft"],
                              outline=pal["selected_border"])
            cv.create_text(bx + bw / 2.0, by + bh / 2.0, text=badge, fill=pal["accent"],
                           font=("Microsoft YaHei UI", 9))
            cv.create_line(0, h - 1, w, h - 1, fill=_hex_mix(pal["border"], pal["bg"], 0.35))
        except Exception:
            pass

    def _build_skin_bar(self):
        pal = skin_palette(self.skin_var.get())
        # 无边框的一体化面板：只靠底色差和留白分层，不再用粗描边卡片
        self._skinbar = tk.Frame(self.inner, bg=pal["panel"], highlightthickness=0)
        self._skinbar.pack(fill="x", padx=14, pady=(2, 10))
        self._skin_head = tk.Frame(self._skinbar, bg=pal["panel"])
        self._skin_head.pack(fill="x", padx=16, pady=(13, 7))
        self._skin_head_title = tk.Label(self._skin_head, text="外观皮肤", bg=pal["panel"], fg=pal["text"],
                                         font=("Microsoft YaHei UI", 10, "bold"))
        self._skin_head_title.pack(side="left")
        self._skin_hint = tk.Label(self._skin_head, text="即时切换 · 跟随系统随 Windows 自动明暗",
                                   bg=pal["panel"], fg=pal["subtext"], font=("Microsoft YaHei UI", 8))
        self._skin_hint.pack(side="left", padx=(10, 0))
        self._skin_desc_label = tk.Label(self._skin_head, text="", bg=pal["panel"], fg=pal["subtext"],
                                         font=("Microsoft YaHei UI", 8))
        self._skin_desc_label.pack(side="right")
        seg = tk.Frame(self._skinbar, bg=pal["panel_alt"], padx=3, pady=3, highlightthickness=0)
        seg.pack(anchor="w", padx=16, pady=(0, 15))
        self._skin_seg = seg
        self._skin_cards = {}
        for key, name, desc in SKIN_OPTIONS:
            f = tk.Frame(seg, bg=pal["panel_alt"], highlightthickness=1,
                         highlightbackground=pal["panel_alt"], padx=12, pady=6, cursor="hand2")
            f.pack(side="left", padx=(0, 2))
            dot = tk.Canvas(f, width=9, height=9, bg=pal["panel_alt"], highlightthickness=0, cursor="hand2")
            dot.pack(side="left", padx=(0, 7))
            dot.create_oval(0, 0, 8, 8, fill=pal["subtext"], outline="", tags="dot")
            nl = tk.Label(f, text=name, bg=pal["panel_alt"], fg=pal["subtext"],
                          font=("Microsoft YaHei UI", 9), cursor="hand2")
            nl.pack(side="left")
            self._skin_cards[key] = {"frame": f, "dot": dot, "name": nl, "desc": desc}
            for wd in (f, dot, nl):
                wd.bind("<Button-1>", lambda e, k=key: self._select_skin(k))

    def _refresh_skin_cards(self):
        pal = skin_palette(self.skin_var.get())
        cur = self.skin_var.get()
        seg_bg = pal["panel_alt"]
        key_dots = {"auto": _hex_mix(SKIN_PALETTES["day"]["accent"], SKIN_PALETTES["night"]["accent"], 0.5),
                    "day": SKIN_PALETTES["day"]["accent"], "night": SKIN_PALETTES["night"]["accent"]}
        try:
            self._skin_seg.configure(bg=seg_bg)
        except Exception:
            pass
        cur_desc = ""
        for key, card in getattr(self, "_skin_cards", {}).items():
            selected = (key == cur)
            bg = pal["panel"] if selected else seg_bg
            border = pal["selected_border"] if selected else seg_bg
            try:
                card["frame"].configure(bg=bg, highlightbackground=border)
                card["dot"].configure(bg=bg)
                card["dot"].itemconfigure("dot", fill=(pal["accent"] if selected else key_dots.get(key, pal["subtext"])))
                card["name"].configure(bg=bg, fg=(pal["accent"] if selected else pal["subtext"]),
                                       font=("Microsoft YaHei UI", 9, "bold" if selected else "normal"))
                if selected:
                    cur_desc = card["desc"]
            except Exception:
                pass
        try:
            self._skin_desc_label.configure(text=cur_desc)
        except Exception:
            pass

    def _apply_skin_theme(self):
        pal = skin_palette(self.skin_var.get())
        try:
            apply_settings_theme(self, pal)
        except Exception:
            pass
        try:
            self._draw_header()
        except Exception:
            pass
        try:
            self._skinbar.configure(bg=pal["panel"])
            self._skin_head.configure(bg=pal["panel"])
            self._skin_head_title.configure(bg=pal["panel"], fg=pal["text"])
            self._skin_hint.configure(bg=pal["panel"], fg=pal["subtext"])
            self._skin_desc_label.configure(bg=pal["panel"], fg=pal["subtext"])
            for ch in getattr(self, "bottom", []).winfo_children():
                if ch.winfo_class() == "Label":
                    txt = str(ch.cget("text") or "")
                    ch.configure(bg=pal["bg"], fg=(pal["accent"] if "改动实时预览" in txt else pal["subtext"]))
                elif ch.winfo_class() == "Canvas":
                    ch.configure(bg=pal["bg"])
                    ch.itemconfigure("grip", fill=pal["subtext"])
            self._refresh_skin_cards()
        except Exception:
            pass
        try:
            self._recolor_thumb_box()
        except Exception:
            pass
        try:
            for pg in getattr(self, "_pages", {}).values():
                pg["canvas"].configure(bg=pal["bg"], highlightthickness=0)
                pg["frame"].configure(bg=pal["bg"])
                pg["head"].configure(bg=pal["bg"])
            self._apply_nav_theme()
        except Exception:
            pass
        try:
            self.after(40, lambda: apply_round_window(self, 14))
        except Exception:
            pass

    def _select_skin(self, key):
        if key not in ("auto", "day", "night"):
            return
        self.skin_var.set(key)
        self._apply_skin_theme()
        try:
            self.update_idletasks()
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except Exception:
            pass

    def _charm_fade_values(self):
        """读取设置里的「开始淡出 / 完全消失」小时数，保证开始淡出早于完全消失。"""
        try:
            total_h = max(1.0, min(72.0, float(str(self.charm_fade_total_var.get()).strip() or 12)))
        except Exception:
            total_h = 12.0
        try:
            start_h = max(0.25, float(str(self.charm_fade_start_var.get()).strip() or 4))
        except Exception:
            start_h = 4.0
        if start_h >= total_h:
            starts = [float(v) for v in ("1", "2", "4", "6", "8") if float(v) < total_h]
            start_h = starts[-1] if starts else max(0.25, round(total_h / 2.0, 2))
        return round(start_h, 2), round(total_h, 2)

    def _preview_charm_fade(self, _e=None):
        try:
            start_h, total_h = self._charm_fade_values()
            self.charm_fade_start_var.set(str(int(start_h) if start_h == int(start_h) else start_h))
            self.charm_fade_total_var.set(str(int(total_h) if total_h == int(total_h) else total_h))
            self.app.cfg["charm_fade_start_h"] = start_h
            self.app.cfg["charm_fade_total_h"] = total_h
            if hasattr(self.app, "_charm_update_fade"):
                self.app._charm_update_fade()
        except Exception:
            pass
        self._schedule_preview()

    def _preview_charm_toggle(self):
        try:
            on = bool(self.charm_var.get())
            self.app.cfg["charm_enabled"] = on
            self.app.cfg["charm_attached_show"] = bool(self.charm_attached_var.get())
            if hasattr(self.app, "_charms_apply_enabled"):
                self.app._charms_apply_enabled()
        except Exception:
            pass
        self._schedule_preview()

    def _on_incense_type_change(self, schedule=True):
        """设置里切换上香香型：刷新说明文字并实时预览到配置（从下一次三击上香生效）。"""
        try:
            key = normalize_incense_type(self.incense_type_var.get())
        except Exception:
            key = "hongjin"
        st = get_incense_style(key)
        try:
            self.app.cfg["incense_type"] = key
        except Exception:
            pass
        try:
            if getattr(self, "_incense_preview_lbl", None) is not None:
                self._incense_preview_lbl.config(text=f"当前：{st['name']}")
        except Exception:
            pass
        if schedule:
            self._schedule_preview()

    def _incense_preview_photo(self, st):
        """生成某一种香型的三支香悬浮预览图（缓存复用，与三击上香用同一套香束绘制）。"""
        cache = getattr(self, "_incense_thumb_cache", None)
        if cache is None:
            cache = {}
            self._incense_thumb_cache = cache
        sid = st["id"]
        if sid in cache:
            return cache[sid]
        CW, CH = 236, 246
        im = Image.new("RGBA", (CW, CH), (20, 15, 12, 255))
        dr = ImageDraw.Draw(im, "RGBA")
        # 暖金色光晕底
        for r, a in ((112, 22), (84, 34), (58, 48), (36, 64)):
            dr.ellipse((CW / 2 - r, 124 - r * 1.06, CW / 2 + r, 124 + r * 1.06),
                       fill=(255, 168, 70, a))
        dr.rounded_rectangle((1, 1, CW - 2, CH - 2), radius=14, outline=(190, 146, 74, 210), width=2)
        length = 190.0
        gap = st["gap"] * 2.25
        wpx = st["w"] * 2.25
        bundle = self.app._incense_style_sprite(st, gap, wpx, length)
        bx = int(round((CW - bundle.width) / 2.0))
        by = 24
        im.alpha_composite(bundle, (bx, by))
        # 香头火光
        tip_y = by + 6
        for k in (-1, 0, 1):
            tx = CW / 2.0 + k * gap
            for rr, col, aa in ((10.0, (255, 116, 30), 48), (5.2, (255, 150, 46), 125),
                                (2.6, (255, 196, 78), 220), (1.4, (255, 248, 214), 250)):
                dr.ellipse((tx - rr, tip_y - rr, tx + rr, tip_y + rr), fill=(col[0], col[1], col[2], aa))
        # 底部柔和落影
        dr.ellipse((CW / 2 - 72, by + length + 4, CW / 2 + 72, by + length + 24), fill=(0, 0, 0, 120))
        photo = ImageTk.PhotoImage(im)
        cache[sid] = photo
        return photo

    def _cancel_incense_hover_hide(self):
        try:
            if getattr(self, "_incense_hover_after", None):
                self.after_cancel(self._incense_hover_after)
        except Exception:
            pass
        self._incense_hover_after = None

    def _hide_incense_hover_window(self):
        try:
            w = getattr(self, "_incense_hover_win", None)
            if w is not None:
                w.destroy()
        except Exception:
            pass
        self._incense_hover_win = None

    def _incense_hover_leave(self, _e=None):
        self._cancel_incense_hover_hide()
        try:
            self._incense_hover_after = self.after(220, self._hide_incense_hover_window)
        except Exception:
            self._incense_hover_after = None

    def _show_incense_hover(self, sid, widget):
        """鼠标移到某个香型选项上时，在选项旁边悬浮显示该香型的三支香预览图。"""
        if getattr(self, "_closing", False):
            return
        try:
            self._cancel_incense_hover_hide()
            self._hide_incense_hover_window()
            st = get_incense_style(sid)
            photo = self._incense_preview_photo(st)
            win = tk.Toplevel(self)
            win.overrideredirect(True)
            try:
                win.attributes("-topmost", True)
            except Exception:
                pass
            win.configure(bg="#17120f")
            wrap = tk.Frame(win, bg="#17120f", highlightthickness=1, highlightbackground="#8f6a2f")
            wrap.pack()
            tk.Label(wrap, image=photo, bg="#17120f", bd=0).pack()
            tk.Label(wrap, text=st["name"], bg="#17120f", fg="#ffdf9a",
                     font=("Microsoft YaHei UI", 10, "bold")).pack(pady=(2, 0))
            tk.Label(wrap, text=st["desc"], bg="#17120f", fg="#d8c9b0",
                     font=("Microsoft YaHei UI", 8), wraplength=214).pack(pady=(2, 8))
            win.update_idletasks()
            pw, ph = win.winfo_reqwidth(), win.winfo_reqheight()
            wx, wy = widget.winfo_rootx(), widget.winfo_rooty()
            ww, wh = max(1, widget.winfo_width()), max(1, widget.winfo_height())
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            x = wx + ww + 14
            if x + pw > sw - 10:
                x = wx - pw - 14
            x = max(8, min(x, sw - pw - 8))
            y = max(10, min(sh - ph - 46, wy + wh // 2 - ph // 2))
            win.geometry(f"+{int(x)}+{int(y)}")
            win.bind("<Enter>", lambda e: self._cancel_incense_hover_hide())
            win.bind("<Leave>", self._incense_hover_leave)
            self._incense_hover_win = win
        except Exception:
            pass

    # ---- 实时预览 & 配置收集
    def _schedule_preview(self, *_a):
        """界面改动后 150ms 防抖，实时把效果预览到悬浮窗（不写盘；取消会还原）。"""
        if getattr(self, "_closing", False) or not hasattr(self, "glow_var"):
            return
        try:
            if self._preview_job:
                self.after_cancel(self._preview_job)
        except Exception:
            pass
        try:
            self._preview_job = self.after(150, self._do_preview)
        except Exception:
            self._preview_job = None

    def _do_preview(self):
        self._preview_job = None
        if getattr(self, "_closing", False):
            return
        try:
            cfg = self._collect_cfg(strict=False)
        except Exception:
            return
        try:
            self.app.preview_config(cfg)
        except Exception:
            pass

    def _on_preset_toggle(self):
        self._refresh_sources_combo()
        self._schedule_preview()

    def _collect_cfg(self, strict=True):
        """把当前界面上的所有设置收集成配置字典；strict=True 时对不合法的数值弹窗报错。"""
        def read_int(var, name, lo, hi):
            try:
                v = int(float(var.get()))
            except Exception:
                if strict:
                    raise ValueError(f"{name}需要填数字。")
                return None
            if not (lo <= v <= hi):
                if strict:
                    raise ValueError(f"{name}需要在 {lo}–{hi} 之间。")
                return None
            return v

        interval = read_int(self.interval_var, "轮播间隔", 3, 3600)
        w = read_int(self.width_var, "窗口宽", MIN_WIN_W, 1600)
        h = read_int(self.height_var, "窗口高", MIN_WIN_H, 1200)
        cfg = copy.deepcopy(self.cfg)
        if interval is not None:
            cfg["interval"] = interval
        if w is not None:
            cfg["width"] = w
        if h is not None:
            cfg["height"] = h
        try:
            cfg["opacity"] = round(max(0.4, min(1.0, float(self.opacity_var.get()))), 2)
        except Exception:
            pass
        fit_label = self.fit_label_var.get()
        cfg["fit"] = dict(self.FIT_CHOICES).get(fit_label, cfg.get("fit", "cover"))
        cfg["frame"] = FRAME_KEY_BY_NAME.get(self.frame_label_var.get(), cfg.get("frame", "painting"))
        # 画框宽度：设置里自定义的数值优先（0=按风格自动）；拖拽缩放锁定后的数值也会回填到这里
        try:
            cfg["frame_fixed"] = max(0, min(60, int(self.frame_fixed_var.get())))
        except Exception:
            cfg["frame_fixed"] = 0
        cfg["frame_glow"] = bool(self.glow_var.get())
        cfg["theme_fx"] = bool(self.theme_fx_var.get())
        try:
            cfg["slot_fx"] = bool(self.slot_fx_var.get())
        except Exception:
            cfg["slot_fx"] = bool(cfg.get("slot_fx", True))
        try:
            cfg["slot_fx_opacity"] = round(max(0.15, min(1.0, float(self.slot_fx_opacity_var.get()))), 2)
        except Exception:
            cfg["slot_fx_opacity"] = 0.92
        try:
            cfg["incense_type"] = normalize_incense_type(self.incense_type_var.get())
        except Exception:
            cfg["incense_type"] = normalize_incense_type(cfg.get("incense_type", "hongjin"))
        try:
            cfg["custom_slots"] = normalize_custom_slots([
                {"name": sv["name"].get().strip()[:24], "path": sv["path"].get().strip(),
                 "sfx": bool(sv["sfx"].get())} for sv in self.slot_vars])
        except Exception:
            cfg["custom_slots"] = normalize_custom_slots(cfg.get("custom_slots"))
        cfg["click_to_wallpaper"] = bool(self.click_var.get())
        cfg["topmost"] = bool(self.topmost_var.get())
        cfg["show_label"] = bool(self.label_var.get())
        cfg["hover_show_label"] = bool(self.hover_label_var.get())
        cfg["hover_toolbar"] = bool(self.hover_toolbar_var.get())
        cfg["auto_ratio"] = bool(self.auto_ratio_var.get())
        try:
            cfg["paused"] = (not bool(self.autoplay_var.get()))
        except Exception:
            pass
        raw_repo = self.update_repo_var.get().strip() if hasattr(self, "update_repo_var") else ""
        repo_norm = normalize_update_repo(raw_repo)
        if strict and raw_repo and not repo_norm:
            raise ValueError("GitHub 更新仓库格式应为「用户名/仓库名」，例如 Fiy414/xuanzhu。")
        cfg["update_repo"] = repo_norm or UPDATE_REPO
        cfg["locked"] = bool(self.locked_var.get())
        cfg["toolbar_actions"] = [k for k in TOOLBAR_ACTION_KEYS if bool(self.action_vars[k].get())]
        cfg["autostart"] = bool(self.autostart_var.get())
        try:
            cfg["skin"] = self.skin_var.get() if self.skin_var.get() in ("auto", "day", "night") else "auto"
        except Exception:
            cfg["skin"] = cfg.get("skin", "auto")
        try:
            cfg["charm_enabled"] = bool(self.charm_var.get())
            cfg["charm_attached_show"] = bool(self.charm_attached_var.get())
            cfg["charm_fade_start_h"], cfg["charm_fade_total_h"] = self._charm_fade_values()
        except Exception:
            cfg["charm_enabled"] = bool(cfg.get("charm_enabled", True))
            cfg["charm_attached_show"] = bool(cfg.get("charm_attached_show", True))
            cfg["charm_fade_start_h"] = cfg.get("charm_fade_start_h", 4.0)
            cfg["charm_fade_total_h"] = cfg.get("charm_fade_total_h", 12.0)
        cfg["preset_sources"] = {k: bool(v.get()) for k, v in self.preset_vars.items()}
        cfg["folder_sources"] = [{"path": f["path"], "enabled": bool(f.get("enabled", True))} for f in self.folders]
        cfg["custom_sources"] = [dict(c) for c in self.customs]
        raw_sc = {}
        for act, var in self.shortcut_vars.items():
            v = var.get()
            raw_sc[act] = "" if v == SHORTCUT_KEY_NONE else v
        cfg["shortcuts"] = normalize_shortcuts(raw_sc)
        # 当前图源
        self._on_source_combo()
        valid_keys = [k for k, _ in list_sources(self._work_cfg())]
        cfg["active_source"] = self._active_source_key if self._active_source_key in valid_keys else "all"
        return cfg

    # ---- 文件夹列表 & 预览
    def _on_slot_opacity(self, _v=None):
        try:
            val = max(0.15, min(1.0, float(self.slot_fx_opacity_var.get())))
            self._slot_op_label.config(text=f"{int(round(val * 100))}%")
            self._schedule_preview()
        except Exception:
            pass

    def _pick_slot_file(self, i):
        try:
            path = filedialog.askopenfilename(
                title=f"选择自定义图片 {i+1}", parent=self,
                filetypes=[("图片", "*.jpg *.jpeg *.png *.webp *.bmp *.gif"), ("所有文件", "*.*")])
        except Exception:
            path = ""
        if not path:
            return
        try:
            sv = self.slot_vars[i]
            sv["path"].set(path)
            if not sv["name"].get().strip():
                sv["name"].set(os.path.splitext(os.path.basename(path))[0][:20])
            self._schedule_preview()
        except Exception:
            pass

    def _clear_slot_file(self, i):
        try:
            self.slot_vars[i]["path"].set("")
            self._schedule_preview()
        except Exception:
            pass

    def _test_slot_fx(self, i):
        """试放当前界面上（不必先保存）该自定义图片的全屏弹出特效。"""
        try:
            sv = self.slot_vars[i]
            p = sv["path"].get().strip()
            if not p or not os.path.isfile(p):
                messagebox.showinfo("试放特效", f"图片 {i+1} 还没有选择本地图片，请先点「选择…」。", parent=self)
                return
            name = sv["name"].get().strip() or f"图片{i+1}"
            item = Item(source="自定义图片", title=name, artist="自定义图片", preview=p, full=p, is_local=True)
            slot = {"name": name, "path": p, "sfx": bool(sv["sfx"].get())}
            try:
                op = max(0.15, min(1.0, float(self.slot_fx_opacity_var.get())))
            except Exception:
                op = 0.92
            self.app.play_slot_show(item, slot, opacity=op)
        except Exception as e:
            messagebox.showwarning("试放特效", "试放失败：" + short_err(e), parent=self)

    def _test_guanyu_fx(self, idx):
        """试放内置 4 张霸气关公里第 idx 张的专属大屏特效（用当前透明度滑条的实时值）。"""
        try:
            try:
                op = max(0.15, min(1.0, float(self.slot_fx_opacity_var.get())))
            except Exception:
                op = 0.92
            self.app.play_guanyu_show(idx, opacity=op, manual=False)
        except Exception as e:
            messagebox.showwarning("试放关公特效", "试放失败：" + short_err(e), parent=self)

    def _folder_text(self, f):
        mark = "✓ 播放" if f["enabled"] else "✗ 不播放"
        return f"[{mark}]  {folder_display_name(f['path'])}  —  {f['path']}"

    def _refresh_folders(self, keep_sel=None):
        if not hasattr(self, "lb_folders"):
            return
        self.lb_folders.delete(0, "end")
        for f in self.folders:
            self.lb_folders.insert("end", self._folder_text(f))
        if keep_sel is not None and 0 <= keep_sel < len(self.folders):
            self.lb_folders.selection_set(keep_sel)
            self.lb_folders.activate(keep_sel)
        self._refresh_sources_combo()

    def _on_folder_select(self, _e=None):
        sel = list(self.lb_folders.curselection())
        idx = sel[0] if sel else None
        self._folder_sel = idx
        self._show_folder_preview(idx)

    def _recolor_thumb_box(self):
        """缩略图预览区是运行中动态生成的（原本写死浅灰），换肤后同步重涂，避免黑夜版里出现亮块。"""
        try:
            box = getattr(self, "thumb_box", None)
            if box is None:
                return
            pal = skin_palette(self.skin_var.get())
            bg_map = {"#ececec": pal["panel_alt"], "#f2f2f2": pal["panel"], "#ffffff": pal["entry_bg"],
                      "#d6d6d6": pal["border"], "#d5d5d5": pal["border"]}
            fg_map = {"#8a8a8a": pal["subtext"], "#777777": pal["subtext"], "#555555": pal["subtext"],
                      "#262626": pal["text"], "#aa5555": pal["danger"]}
            def walk(w):
                try:
                    cls = w.winfo_class()
                    keys = w.keys()
                    if "bg" in keys:
                        role = getattr(w, "_af_dyn_bg", None)
                        if role is None:
                            cbg = str(w.cget("bg")).lower()
                            if cbg in bg_map:
                                role = {"#ececec": "panel_alt", "#f2f2f2": "panel", "#ffffff": "entry_bg",
                                        "#d6d6d6": "border", "#d5d5d5": "border"}[cbg]
                        if role in pal:
                            try:
                                w._af_dyn_bg = role
                            except Exception:
                                pass
                            w.configure(bg=pal[role])
                    if cls == "Label" and "fg" in keys:
                        fgrole = getattr(w, "_af_dyn_fg", None)
                        if fgrole is None:
                            cfg = str(w.cget("fg")).lower()
                            fr = {"#8a8a8a": "subtext", "#777777": "subtext", "#555555": "subtext",
                                  "#262626": "text", "#aa5555": "danger"}.get(cfg)
                            if fr is not None:
                                try:
                                    w._af_dyn_fg = fr
                                except Exception:
                                    pass
                                fgrole = fr
                        if fgrole in pal:
                            w.configure(fg=pal[fgrole])
                    for c in w.winfo_children():
                        walk(c)
                except Exception:
                    pass
            walk(box)
        except Exception:
            pass

    def _show_folder_preview(self, idx):
        try:
            self._show_folder_preview_raw(idx)
        finally:
            self._recolor_thumb_box()

    def _show_folder_preview_raw(self, idx):
        try:
            for w in self.thumb_box.winfo_children():
                w.destroy()
        except Exception:
            return
        self._thumbs = []
        if idx is None or idx < 0 or idx >= len(self.folders):
            tk.Label(self.thumb_box, text="单击上面的文件夹，这里会显示该文件夹里的图片预览（最多 8 张）",
                     bg="#ececec", fg="#8a8a8a", font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=10, pady=44)
            return
        f = self.folders[idx]
        path = f["path"]
        files = scan_folder_images(path, limit=400)
        head = tk.Frame(self.thumb_box, bg="#ececec")
        head.pack(fill="x", padx=8, pady=(4, 2))
        status = "✓ 正在播放" if f["enabled"] else "✗ 不播放"
        tk.Label(head, text=f"{folder_display_name(path)}   ·   共 {len(files)} 张图片   ·   {status}",
                 bg="#ececec", fg="#262626", font=("Microsoft YaHei UI", 9, "bold")).pack(side="left")
        row = tk.Frame(self.thumb_box, bg="#ececec")
        row.pack(fill="x", padx=8, pady=(0, 4))
        if not files:
            tk.Label(row, text="（这个文件夹里没有找到 jpg / png / webp / bmp 图片）",
                     bg="#ececec", fg="#aa5555", font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=12)
            return
        for fp in files[:8]:
            try:
                with Image.open(fp) as im:
                    im.load()
                    th = to_rgb(im)
                    th.thumbnail((90, 64), Image.LANCZOS)
                    ph = ImageTk.PhotoImage(th)
                self._thumbs.append(ph)
                cell = tk.Frame(row, bg="#d6d6d6", padx=2, pady=2)
                cell.pack(side="left", padx=(0, 6))
                tk.Label(cell, image=ph, bg="#d6d6d6").pack()
                nm = os.path.basename(fp)
                if len(nm) > 12:
                    nm = nm[:10] + "…"
                tk.Label(cell, text=nm, bg="#d6d6d6", fg="#555555", font=("Microsoft YaHei UI", 7)).pack()
            except Exception:
                continue
        if len(files) > 8:
            tk.Label(row, text=f"… 还有 {len(files) - 8} 张", bg="#ececec", fg="#777777",
                     font=("Microsoft YaHei UI", 8)).pack(side="left", padx=(4, 0))

    def _add_folder(self):
        d = filedialog.askdirectory(title="选择存放图片 / 名画的文件夹", parent=self)
        if not d:
            return
        d = os.path.normpath(d)
        for f in self.folders:
            if os.path.normcase(f["path"]) == os.path.normcase(d):
                messagebox.showinfo("提示", "这个文件夹已经添加过了。", parent=self)
                return
        self.folders.append({"path": d, "enabled": True})
        idx = len(self.folders) - 1
        self._refresh_folders(keep_sel=idx)
        self._folder_sel = idx
        self._show_folder_preview(idx)
        self._schedule_preview()

    def _remove_folder(self):
        sel = list(self.lb_folders.curselection())
        for i in reversed(sel):
            del self.folders[i]
        self._refresh_folders()
        self._folder_sel = None
        self._show_folder_preview(None)
        self._schedule_preview()

    def _toggle_folder_enabled(self):
        sel = list(self.lb_folders.curselection())
        if not sel:
            messagebox.showinfo("提示", "请先在上面的列表里选中要切换的文件夹（可以按住 Ctrl 多选）。", parent=self)
            return
        target = not bool(self.folders[sel[0]]["enabled"])
        for i in sel:
            if 0 <= i < len(self.folders):
                self.folders[i]["enabled"] = target
        keep = sel[0]
        self._refresh_folders(keep_sel=keep)
        self._folder_sel = keep
        self._show_folder_preview(keep)
        self._schedule_preview()

    def _use_selected_folder(self):
        sel = list(self.lb_folders.curselection())
        if not sel:
            messagebox.showinfo("提示", "请先选中一个文件夹。", parent=self)
            return
        idx = sel[0]
        self.folders[idx]["enabled"] = True
        self._active_source_key = "folder:" + self.folders[idx]["path"]
        self._refresh_folders(keep_sel=idx)
        self._folder_sel = idx
        self._show_folder_preview(idx)
        self._schedule_preview()

    # ---- 当前播放图源下拉
    def _work_cfg(self):
        c = dict(self.cfg)
        c["folder_sources"] = [dict(f) for f in self.folders]
        c["custom_sources"] = [dict(x) for x in self.customs]
        try:
            c["preset_sources"] = {k: bool(v.get()) for k, v in self.preset_vars.items()}
        except Exception:
            c["preset_sources"] = dict(self.cfg.get("preset_sources", {}))
        return c

    def _refresh_sources_combo(self, *_a):
        if not hasattr(self, "cb_source"):
            return
        try:
            srcs = list_sources(self._work_cfg())
            keys = [k for k, _ in srcs]
            if self._active_source_key not in keys:
                self._active_source_key = "all" if "all" in keys else (keys[0] if keys else "all")
            labels = [lab for _, lab in srcs]
            self._source_entries = srcs
            self.cb_source.config(values=labels)
            for k, lab in srcs:
                if k == self._active_source_key:
                    self.source_var.set(lab)
                    break
        except Exception:
            pass

    def _on_source_combo(self, _e=None):
        try:
            lab = self.source_var.get()
            for k, l in self._source_entries:
                if l == lab:
                    changed = (k != self._active_source_key)
                    self._active_source_key = k
                    if changed:
                        self._schedule_preview()
                    break
        except Exception:
            pass

    # ---- 自定义网址
    def _refresh_custom(self):
        self.lb_custom.delete(0, "end")
        for c in self.customs:
            self.lb_custom.insert("end", f"{c.get('name', '自定义图源')}  —  {c.get('url', '')}")
        self._refresh_sources_combo()

    def _add_custom(self):
        url = simpledialog.askstring(
            "添加网站图源",
            "请输入网址：\n\n· 图片直链（.jpg / .png / .webp 结尾）\n· 返回图片地址列表的 JSON\n· 含图片的网页地址（自动抓取页面内的 img）",
            parent=self,
        )
        if not url:
            return
        url = url.strip()
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning("网址无效", "网址需要以 http:// 或 https:// 开头。", parent=self)
            return
        default_name = urlparse(url).netloc or "自定义图源"
        name = simpledialog.askstring("图源名称", "给这个图源起个名字（留空则用网站域名）：",
                                      initialvalue=default_name, parent=self)
        if name is None:
            name = default_name
        name = (name.strip() or default_name)[:24]
        self.customs.append({"name": name, "url": url})
        self._refresh_custom()
        self._schedule_preview()

    def _remove_custom(self):
        sel = list(self.lb_custom.curselection())
        for i in reversed(sel):
            del self.customs[i]
        self._refresh_custom()
        self._schedule_preview()

    def _open_data(self):
        try:
            ensure_dirs()
            os.startfile(str(DATA_DIR))
        except Exception:
            pass

    def _open_license(self):
        """打开随程序附带的 Apache License 2.0 协议全文；找不到文件时打开官方协议地址。"""
        try:
            p = asset_file("LICENSE.txt")
            if p and os.path.isfile(str(p)):
                os.startfile(str(p))
                return
        except Exception:
            pass
        try:
            import webbrowser
            webbrowser.open("https://www.apache.org/licenses/LICENSE-2.0")
        except Exception:
            pass

    def _migrate_data_and_restart(self, new_dir):
        """保存当前设置 → 迁移全部旧数据 → 记住新位置 → 自动重启新进程。"""
        try:
            try:
                cfg = self._collect_cfg(strict=False)
            except Exception:
                cfg = copy.deepcopy(self.app.cfg)
            try:
                self.app.cfg = cfg
                save_config(cfg)
            except Exception:
                pass
            self._closing = True
            try:
                self.destroy()
            except Exception:
                pass
            ok, msg = migrate_data_dir(new_dir)
            if not ok:
                messagebox.showerror("更改数据存储位置失败", msg)
                return False
            try:
                self.app.cfg = load_config()
            except Exception:
                pass
            # 先释放旧实例的单实例事件，再启动新进程；否则新进程会以为已有实例在运行而直接退出
            sig = getattr(self.app, "_show_signal", None)
            if sig is not None:
                try:
                    sig.close()
                except Exception:
                    pass
            if not restart_application():
                messagebox.showwarning(f"请手动重启{APP_NAME}",
                                       f"{msg}\n\n数据已迁移成功，请手动关闭并重新打开{APP_NAME}，新位置才会生效。")
                return True
            try:
                self.app.quit()
            except Exception:
                pass
            return True
        except Exception as e:
            try:
                messagebox.showerror("更改数据存储位置失败", short_err(e))
            except Exception:
                pass
            return False

    def _choose_data_dir(self):
        cur = Path(DATA_DIR)
        start = str(cur.parent if cur.name.lower() in ("xuanzhu", "artfloat") else cur)
        d = filedialog.askdirectory(
            parent=self,
            title="选择新的数据存储位置（会在所选文件夹里创建 xuanzhu 数据文件夹）",
            initialdir=start, mustexist=True)
        if not d:
            return
        try:
            base = Path(d).expanduser()
            new_dir = base if base.name.lower() in ("xuanzhu", "artfloat") else base / "xuanzhu"
        except Exception as e:
            messagebox.showerror("位置无效", short_err(e), parent=self)
            return
        if _paths_same(new_dir, DATA_DIR):
            messagebox.showinfo("数据存储位置", f"当前已经在使用这个位置：\n{new_dir}", parent=self)
            return
        try:
            if new_dir.exists() and any(p.name != "location.txt" for p in new_dir.iterdir()):
                if not messagebox.askyesno(
                        "目标位置已有数据",
                        f"目标位置已经存在数据：\n{new_dir}\n\n继续会把当前数据搬过去，并覆盖同名文件。确定继续吗？",
                        parent=self):
                    return
        except Exception:
            pass
        if not messagebox.askyesno(
                "更改数据存储位置",
                f"将把当前数据文件夹里的全部内容（配置、收藏、缓存、壁纸等）移动到：\n{new_dir}\n\n"
                "移动完成后程序会自动重启生效。确定继续吗？", parent=self):
            return
        self._migrate_data_and_restart(new_dir)

    def _restore_default_data_dir(self):
        if _paths_same(DATA_DIR, DEFAULT_DATA_DIR):
            messagebox.showinfo("数据存储位置", f"当前已经在使用默认位置：\n{DEFAULT_DATA_DIR}", parent=self)
            return
        if not messagebox.askyesno(
                "恢复默认数据位置",
                f"将把数据从：\n{DATA_DIR}\n移回默认位置：\n{DEFAULT_DATA_DIR}\n\n"
                "移动完成后程序会自动重启生效。确定继续吗？", parent=self):
            return
        self._migrate_data_and_restart(DEFAULT_DATA_DIR)

    # ---- 检查更新（GitHub Releases）
    def _post_ui(self, fn):
        try:
            self.app._ui_msgs.put(fn)
        except Exception:
            pass

    def _dialog_alive(self):
        try:
            return bool(self.winfo_exists())
        except Exception:
            return False

    def _check_update(self):
        if getattr(self, "_update_checking", False) or getattr(self, "_update_downloading", False):
            return
        raw = self.update_repo_var.get().strip() or UPDATE_REPO
        repo = normalize_update_repo(raw)
        if not repo:
            if raw:
                msg = "GitHub 更新仓库格式应为「用户名/仓库名」，例如 Fiy414/xuanzhu。"
            else:
                msg = "GitHub 更新仓库为空，请填写“用户名/仓库名”后重试。"
            try:
                self.update_status_var.set(msg.split("\n")[0])
            except Exception:
                pass
            messagebox.showinfo("检查更新", msg, parent=self)
            return
        self._update_checking = True
        try:
            self.update_btn.config(state="disabled")
            self.update_status_var.set("正在检查更新…")
        except Exception:
            pass

        def work():
            manifest = None
            err = None
            try:
                manifest = fetch_update_manifest(repo)
            except Exception as e:
                err = e
            self._post_ui(lambda: self._update_check_done(manifest, err, repo))

        threading.Thread(target=work, daemon=True).start()

    def _update_check_done(self, manifest, err, repo):
        self._update_checking = False
        if not self._dialog_alive():
            return
        try:
            self.update_btn.config(state="normal")
        except Exception:
            pass
        if err is not None:
            msg = "检查更新失败：" + short_err(err)
            try:
                self.update_status_var.set(msg)
            except Exception:
                pass
            messagebox.showwarning("检查更新", msg + "\n\n请检查网络连接，以及 GitHub 更新仓库是否填写正确。", parent=self)
            return
        remote = str((manifest or {}).get("version") or "").strip().lstrip("vV")
        if not parse_version_tuple(remote):
            try:
                self.update_status_var.set("更新信息里没有有效的版本号")
            except Exception:
                pass
            messagebox.showwarning("检查更新", "GitHub 上的 update.json 缺少有效的 version 字段。", parent=self)
            return
        if not is_newer_version(remote, VERSION):
            msg = f"当前已经是最新版本 V{VERSION}。"
            try:
                self.update_status_var.set(msg)
            except Exception:
                pass
            messagebox.showinfo("检查更新", msg, parent=self)
            return
        notes = str((manifest or {}).get("notes") or "").strip() or "（没有填写更新说明）"
        try:
            sz = int((manifest or {}).get("size") or 0)
        except Exception:
            sz = 0
        sz_txt = f"约 {sz / 1024 / 1024:.1f} MB" if sz > 0 else "大小未知"
        try:
            self.update_status_var.set(f"发现新版本 V{remote}（当前 V{VERSION}）")
        except Exception:
            pass
        ok = messagebox.askyesno(
            "发现新版本",
            f"发现新版本 V{remote}（当前版本 V{VERSION}）\n\n更新内容：\n{notes}\n\n更新包：{sz_txt}\n\n点「是」立即下载并自动更新：下载、校验 SHA256、替换当前 exe 并重新打开，期间无需其他操作。",
            parent=self)
        if ok:
            self._start_update_download(manifest, repo, remote)

    def _start_update_download(self, manifest, repo, remote):
        sha = str((manifest or {}).get("sha256") or "").strip().lower()
        if not re.match(r"^[0-9a-f]{64}$", sha):
            try:
                self.update_status_var.set("更新信息缺少 SHA256 校验值，已停止下载")
            except Exception:
                pass
            messagebox.showwarning("无法更新", "更新信息缺少有效的 SHA256 校验值，已停止下载。", parent=self)
            return
        url = resolve_update_asset_url(repo, manifest)
        if not url.lower().startswith("https://"):
            try:
                self.update_status_var.set("更新下载地址不是 HTTPS，已停止下载")
            except Exception:
                pass
            messagebox.showwarning("无法更新", "更新包下载地址不是 HTTPS，已停止下载。", parent=self)
            return
        self._update_downloading = True
        try:
            self.update_btn.config(state="disabled")
            self.update_status_var.set("开始下载更新包…")
        except Exception:
            pass
        dest = Path(tempfile.gettempdir()) / "xuanzhuUpdate" / f"{APP_NAME}_{remote}.exe"

        def progress(done, total):
            self._post_ui(lambda d=done, t=total: self._update_progress(d, t))

        def work():
            info = None
            err = None
            try:
                info = download_update_file(url, dest, expected_sha256=sha, progress_cb=progress)
            except Exception as e:
                err = e
            self._post_ui(lambda: self._update_download_done(info, err, remote))

        threading.Thread(target=work, daemon=True).start()

    def _update_progress(self, done, total):
        if not self._dialog_alive() or not getattr(self, "_update_downloading", False):
            return
        try:
            if total and total > 0:
                pct = min(100, int(done * 100 / total))
                self.update_status_var.set(f"正在下载更新… {pct}%（{done / 1024 / 1024:.1f} / {total / 1024 / 1024:.1f} MB）")
            else:
                self.update_status_var.set(f"正在下载更新… {done / 1024 / 1024:.1f} MB")
        except Exception:
            pass

    def _update_download_done(self, info, err, remote):
        self._update_downloading = False
        if not self._dialog_alive():
            return
        try:
            self.update_btn.config(state="normal")
        except Exception:
            pass
        if err is not None:
            msg = "更新包下载失败：" + short_err(err)
            try:
                self.update_status_var.set(msg)
            except Exception:
                pass
            messagebox.showerror("更新失败", msg, parent=self)
            return
        sha_short = str((info or {}).get("sha256") or "")[:12]
        try:
            self.update_btn.config(state="disabled")
            self.update_status_var.set(f"新版本 V{remote} 已通过 SHA256 校验（{sha_short}…），正在自动替换并重启…")
        except Exception:
            pass
        # 用户点过「立即更新」后不再二次询问：下载并校验通过就直接替换 exe、重启
        self._install_update(str((info or {}).get("path") or ""), remote)

    def _install_update(self, new_path, remote=""):
        try:
            if not new_path or not os.path.isfile(new_path):
                messagebox.showerror("安装更新失败", "找不到已下载的更新包，请重新检查更新。", parent=self)
                return
            if not getattr(sys, "frozen", False):
                messagebox.showinfo(
                    "更新包已就绪",
                    f"当前是源码运行模式，不会自动替换程序。\n更新包已保存到：\n{new_path}", parent=self)
                return
            target = Path(sys.executable)
            # 先复制到目标 exe 同目录，更新脚本只需本机改名，避免跨盘移动失败
            same_dir_new = target.with_name(target.stem + ".update.exe")
            shutil.copyfile(new_path, same_dir_new)
            schedule_update_install(target, same_dir_new)
            self._closing = True
            try:
                self.destroy()
            except Exception:
                pass
            try:
                self.app.quit()
            except Exception:
                pass
        except Exception as e:
            try:
                self.update_status_var.set("安装更新失败")
            except Exception:
                pass
            messagebox.showerror(
                "安装更新失败",
                "无法准备替换程序：" + short_err(e) + "\n\n请稍后重试，或到 GitHub Releases 手动下载。", parent=self)

    def _reset(self):
        d = DEFAULT_CONFIG
        self.interval_var.set(str(d["interval"]))
        self.width_var.set(str(d["width"]))
        self.height_var.set(str(d["height"]))
        self.opacity_var.set(d["opacity"])
        self._on_opacity()
        self.fit_label_var.set(self._fit_label(d["fit"]))
        self.frame_label_var.set(self._frame_label(d["frame"]))
        self.cfg["frame_fixed"] = 0
        try:
            self.frame_fixed_var.set(0)
            self.frame_fixed_scale.set(0.0)
            self._update_fw_label()
        except Exception:
            pass
        self.click_var.set(bool(d["click_to_wallpaper"]))
        self.topmost_var.set(d["topmost"])
        self.glow_var.set(bool(d["frame_glow"]))
        self.theme_fx_var.set(bool(d.get("theme_fx", True)))
        try:
            self.incense_type_var.set(normalize_incense_type(d.get("incense_type", "hongjin")))
            self._on_incense_type_change(schedule=False)
        except Exception:
            pass
        try:
            self.slot_fx_var.set(bool(d.get("slot_fx", True)))
            try:
                op_r = max(0.15, min(1.0, float(d.get("slot_fx_opacity", 0.92))))
            except Exception:
                op_r = 0.92
            self.slot_fx_opacity_var.set(op_r)
            self._slot_op_label.config(text=f"{int(round(op_r * 100))}%")
            d_slots = normalize_custom_slots(d.get("custom_slots"))
            for i, sv in enumerate(self.slot_vars):
                sv["name"].set(d_slots[i]["name"])
                sv["path"].set(d_slots[i]["path"])
                sv["sfx"].set(bool(d_slots[i]["sfx"]))
        except Exception:
            pass
        self.label_var.set(bool(d["show_label"]))
        self.hover_label_var.set(bool(d["hover_show_label"]))
        self.hover_toolbar_var.set(bool(d["hover_toolbar"]))
        self.auto_ratio_var.set(bool(d["auto_ratio"]))
        try:
            self.autoplay_var.set(True)
        except Exception:
            pass
        self.cfg["manual_current"] = None
        self.cfg["paused"] = False
        self.cfg["charm_base_w"] = int(d["width"])
        self.cfg["charm_base_h"] = int(d["height"])
        try:
            self.update_repo_var.set(str(d.get("update_repo") or ""))
        except Exception:
            pass
        self.locked_var.set(bool(d["locked"]))
        self.autostart_var.set(d["autostart"])
        try:
            self.skin_var.set(d.get("skin", "auto"))
            self.charm_var.set(bool(d.get("charm_enabled", True)))
            self.charm_attached_var.set(bool(d.get("charm_attached_show", True)))
            try:
                self.charm_fade_start_var.set(str(int(round(float(d.get("charm_fade_start_h", 4.0))))))
                self.charm_fade_total_var.set(str(int(round(float(d.get("charm_fade_total_h", 12.0))))))
            except Exception:
                pass
            self.cfg["charm_enabled"] = bool(self.charm_var.get())
            self.cfg["charm_attached_show"] = bool(self.charm_attached_var.get())
            start_h_r, total_h_r = self._charm_fade_values()
            self.cfg["charm_fade_start_h"] = start_h_r
            self.cfg["charm_fade_total_h"] = total_h_r
            self.app.cfg["charm_enabled"] = bool(self.charm_var.get())
            self.app.cfg["charm_attached_show"] = bool(self.charm_attached_var.get())
            self.app.cfg["charm_fade_start_h"] = start_h_r
            self.app.cfg["charm_fade_total_h"] = total_h_r
            self._apply_skin_theme()
            if hasattr(self.app, "_charms_apply_enabled"):
                self.app._charms_apply_enabled()
        except Exception:
            pass
        for k, var in self.action_vars.items():
            var.set(k in DEFAULT_ACTIONS)
        for k, var in self.preset_vars.items():
            var.set(bool(d["preset_sources"].get(k, False)))
        for act, var in self.shortcut_vars.items():
            var.set(DEFAULT_SHORTCUTS.get(act) or SHORTCUT_KEY_NONE)
        self.folders = []
        self.customs = []
        self._active_source_key = "all"
        self._folder_sel = None
        self._refresh_folders()
        self._refresh_custom()
        self._show_folder_preview(None)
        self._schedule_preview()

    def _cancel(self):
        # 没点保存：只有预览期间确实改过配置才需要还原；
        # 打开设置没动任何选项时直接关掉，绝不清空画面 / 重建画廊 / 恢复轮播。
        try:
            orig = copy.deepcopy(self.orig_cfg)
            changed = (self.app.cfg != orig)
        except Exception:
            orig = self.orig_cfg
            changed = True
        paused = self._orig_paused
        pinned = self._orig_pinned
        self.destroy()
        if changed:
            try:
                self.app.cancel_preview(orig, restore_paused=paused, restore_pinned=pinned)
            except Exception:
                pass

    def _save(self):
        try:
            cfg = self._collect_cfg(strict=True)
        except ValueError as e:
            messagebox.showwarning("参数有误", str(e), parent=self)
            return
        # 快捷键重复提示
        raw_sc = {}
        for act, var in self.shortcut_vars.items():
            v = var.get()
            raw_sc[act] = "" if v == SHORTCUT_KEY_NONE else v
        norm = normalize_shortcuts(raw_sc)
        dropped = [SHORTCUT_NAMES.get(a, a) for a, v in raw_sc.items() if v and norm.get(a) != v]
        cfg["shortcuts"] = norm
        if dropped:
            messagebox.showinfo("快捷键有重复", "这些动作的按键和前面的动作重复，已自动留空：\n" + "、".join(dropped),
                                parent=self)
        # 没改任何设置直接点保存：同样不重建画廊、不打断当前画面
        try:
            unchanged = (cfg == self.orig_cfg)
        except Exception:
            unchanged = False
        desired_paused = bool(cfg.get("paused", self._orig_paused))
        paused = desired_paused
        pinned = self._orig_pinned
        self._closing = True
        self.destroy()
        if not unchanged:
            self.app.apply_config(cfg, restore_paused=desired_paused, restore_pinned=pinned)


SHORTCUT_NAMES = dict(SHORTCUT_ACTIONS)


# ---------------------------------------------------------------- main app
# 4 款关公的 AI 逐帧动画图集（16 帧竖向排列的 PPM 绿幕图集；最后一帧=壁纸原图动作）
# 用 PPM 而非 PNG：Tk 读取整张长图集只要约 0.2 秒，运行时子 Canvas 裁剪逐帧播放
GUANYU_ANIM_FILES = {
    "jinlong": "anim_01_jinlong.png",
    "qinglong": "anim_02_qinglong.png",
    "liehuo": "anim_03_liehuo.png",
    "chitu": "anim_04_chitu.png",
    "leizhan": "anim_05_leizhan.png",
    "chiyan": "anim_06_chiyan.png",
    "jinwei": "anim_07_jinwei.png",
    "yuezhan": "anim_08_yuezhan.png",
    "pojun": "anim_09_pojun.png",
    "shenwei": "anim_10_shenwei.png",
}
GUANYU_ANIM_FRAMES = 27

# 4 款关公大屏特效的风格配置：配色 / 射线 / 冲击波 / 闪电 / 粒子 / 刀光弧线，全部由对应那张关公图驱动
SHOWCASE_STYLES = {
    "classic": {
        "name": "经典金焰",
        "ray_cols": ["#ffe27a", "#ff9f2e", "#6ff2e2", "#fff3b0"],
        "ray_n": 26, "ray_rot": 0.55, "ray_len": (0.20, 0.17), "ray_flat": 0.84, "ray_shape": "radial",
        "ring_cols": ["#ffe27a", "#ff9a2e", "#6ff2e2", "#fff2c0"], "ring_flat": 0.74, "ring_max": 0.40,
        "charge": ("#ffd77a", "#6ff2e2"),
        "bolt_cols": ("#ff9a2e", "#ffe9a8", "#ffffff"), "bolts": (2, 3), "bolt_every": 0.09, "bolt_until": 1.9,
        "slash_start": 42, "slash_extent": -196, "slash_flat": 0.72, "slash_r": 0.34,
        "slash_cols": ("#ffffff", "#ffe27a", "#ff9f2e"),
        "ember_cols": ["#ffe9a8", "#ffc24d", "#ff8a2a", "#fff6dd", "#5ff0dc", "#ff5a2a", "#ffe27a"],
        "ember_n": 64, "mode": "classic",
        "motion": [(-0.02, 0.52, 0.00, 0.00, 0), (0.13, 0.84, 0.03, -0.02, 5), (0.26, 1.13, 0.01, 0.00, -4),
                   (0.42, 1.16, -0.05, 0.02, -9), (0.62, 1.07, -0.02, 0.00, -2), (0.90, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.62, 4), (0.90, 5)],
    },
    "jinlong": {
        # 01 金龙破云：万道金光、金龙法阵、金色刀光从右上斜斩到左下
        "name": "金龙破云 · 万道金光",
        "ray_cols": ["#fff4c2", "#ffd24a", "#ffb31f", "#ffe27a", "#ffef9e"],
        "ray_n": 38, "ray_rot": 0.42, "ray_len": (0.33, 0.24), "ray_flat": 0.82, "ray_shape": "radial",
        "ring_cols": ["#fff3b0", "#ffc531", "#ff9d1c", "#ffe27a"], "ring_flat": 0.78, "ring_max": 0.43,
        "charge": ("#ffe27a", "#fff3b0"),
        "bolt_cols": ("#ffb52e", "#fff0b0", "#ffffff"), "bolts": (2, 3), "bolt_every": 0.10, "bolt_until": 1.65,
        "slash_start": 38, "slash_extent": -208, "slash_flat": 0.82, "slash_r": 0.35,
        "slash_cols": ("#ffffff", "#ffe27a", "#ffab1f"),
        "ember_cols": ["#fff3b0", "#ffd24a", "#ffb31f", "#ffe27a", "#ff8a1f", "#fffbe6"],
        "ember_n": 88, "mode": "gold",
        "motion": [(-0.02, 0.52, 0.00, 0.00, 0), (0.13, 0.85, 0.06, -0.03, 8), (0.26, 1.10, 0.03, -0.01, -3),
                   (0.42, 1.16, -0.06, 0.03, -12), (0.64, 1.08, -0.02, 0.01, -3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "qinglong": {
        # 02 青龙惊雷：青白电弧、雷云法阵、举刀劈落
        "name": "青龙惊雷 · 雷霆电弧",
        "ray_cols": ["#e6fdff", "#66e6ff", "#2ea8ff", "#b9f6ff", "#7ef0ff"],
        "ray_n": 42, "ray_rot": 0.92, "ray_len": (0.36, 0.26), "ray_flat": 0.84, "ray_shape": "radial",
        "ring_cols": ["#e6fdff", "#66e6ff", "#2ea8ff", "#ffffff"], "ring_flat": 0.72, "ring_max": 0.45,
        "charge": ("#66e6ff", "#e6fdff"),
        "bolt_cols": ("#2ea8ff", "#bff2ff", "#ffffff"), "bolts": (4, 5), "bolt_every": 0.065, "bolt_until": 2.05,
        "slash_start": 78, "slash_extent": -178, "slash_flat": 0.92, "slash_r": 0.37,
        "slash_cols": ("#ffffff", "#bff6ff", "#39b8ff"),
        "ember_cols": ["#e6fdff", "#7ee9ff", "#39b8ff", "#ffffff", "#5ff0dc"],
        "ember_n": 96, "mode": "storm",
        "motion": [(-0.02, 0.52, 0.00, 0.00, 0), (0.13, 0.86, 0.07, -0.04, -9), (0.26, 1.11, 0.05, -0.02, -4),
                   (0.42, 1.16, -0.07, 0.04, 13), (0.64, 1.07, -0.02, 0.01, 3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "liehuo": {
        # 03 烈火金甲：近景怒目、冲天烈焰、横刀扫屏
        "name": "烈火金甲 · 怒目焚天",
        "ray_cols": ["#ffd27a", "#ff8a2a", "#ff4a1c", "#ffb347", "#ff6a1f"],
        "ray_n": 34, "ray_rot": 0.30, "ray_len": (0.27, 0.23), "ray_flat": 0.80, "ray_shape": "flame",
        "ring_cols": ["#ffe0a0", "#ff7a2a", "#ff3a1a", "#ffc24d"], "ring_flat": 0.84, "ring_max": 0.46,
        "charge": ("#ffb347", "#ff4a1c"),
        "bolt_cols": None, "bolts": (0, 0), "bolt_every": 9.0, "bolt_until": 0.0,
        "slash_start": 196, "slash_extent": -188, "slash_flat": 0.70, "slash_r": 0.36,
        "slash_cols": ("#fff2c0", "#ff8a2a", "#ff2a12"),
        "ember_cols": ["#ffe0a0", "#ff9a2e", "#ff5a1f", "#ff3a1a", "#ffd24a", "#ffb347"],
        "ember_n": 126, "mode": "flame",
        "motion": [(-0.02, 0.54, 0.00, 0.03, 0), (0.13, 0.90, -0.03, 0.02, 6), (0.26, 1.12, 0.02, 0.01, 3),
                   (0.42, 1.17, 0.07, 0.00, -7), (0.62, 1.09, 0.03, 0.00, -2), (0.90, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.62, 4), (0.90, 5)],
    },
    "chitu": {
        # 04 赤兔落日：残阳晚霞、横向疾风刀光、战马冲刺
        "name": "赤兔落日 · 残阳疾风",
        "ray_cols": ["#ffd27a", "#ff9a4a", "#ff5a7a", "#c86bff", "#ffe0a0"],
        "ray_n": 30, "ray_rot": 0.20, "ray_len": (0.44, 0.15), "ray_flat": 0.42, "ray_shape": "horizon",
        "ring_cols": ["#ffe0a0", "#ff9a4a", "#ff5a7a", "#b46bff"], "ring_flat": 0.42, "ring_max": 0.52,
        "charge": ("#ffb347", "#ff5a7a"),
        "bolt_cols": None, "bolts": (0, 0), "bolt_every": 9.0, "bolt_until": 0.0,
        "slash_start": 172, "slash_extent": -158, "slash_flat": 0.36, "slash_r": 0.40,
        "slash_cols": ("#fff4d6", "#ffb347", "#ff5a5a"),
        "ember_cols": ["#fff3b0", "#ffc24d", "#ff8a4a", "#ff5a7a", "#ffd27a"],
        "ember_n": 84, "mode": "sunset",
        "motion": [(-0.02, 0.52, 0.00, 0.02, 0), (0.13, 0.85, -0.06, 0.01, -8), (0.26, 1.10, -0.03, 0.00, -3),
                   (0.42, 1.16, 0.07, -0.02, 11), (0.64, 1.08, 0.02, 0.00, 3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    # ---------------- 新增 6 款（05–10）：各自对应那张新关公的配色 / 射线 / 刀光 / 粒子 ----------------
    "leizhan": {
        # 05 青龙雷斩：青白雷光 + 举刀斜劈到左下
        "name": "青龙雷斩 · 霹雳刀光",
        "ray_cols": ["#e6fdff", "#3fd0ff", "#00a2ff", "#7ef0ff", "#b9f6ff"],
        "ray_n": 40, "ray_rot": 0.78, "ray_len": (0.36, 0.25), "ray_flat": 0.86, "ray_shape": "radial",
        "ring_cols": ["#e6fdff", "#3fd0ff", "#008cff", "#ffffff"], "ring_flat": 0.74, "ring_max": 0.45,
        "charge": ("#66e6ff", "#e6fdff"),
        "bolt_cols": ("#00a2ff", "#bff2ff", "#ffffff"), "bolts": (4, 5), "bolt_every": 0.07, "bolt_until": 1.75,
        "slash_start": 38, "slash_extent": -205, "slash_flat": 0.84, "slash_r": 0.36,
        "slash_cols": ("#ffffff", "#bff6ff", "#00a2ff"),
        "ember_cols": ["#e6fdff", "#7ee9ff", "#39b8ff", "#ffffff", "#5ff0dc"],
        "ember_n": 100, "mode": "storm",
        "motion": [(-0.02, 0.52, 0.00, 0.00, 0), (0.13, 0.86, 0.06, -0.04, 9), (0.26, 1.12, 0.04, -0.02, -3),
                   (0.42, 1.18, -0.07, 0.03, -13), (0.64, 1.09, -0.02, 0.01, -3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "chiyan": {
        # 06 烈焰赤兔：烈焰冲天 + 火马冲锋、赤焰刀光横扫
        "name": "烈焰赤兔 · 火马冲锋",
        "ray_cols": ["#ffe0a0", "#ff9a2e", "#ff3a1a", "#ff5a1f", "#ffc24d"],
        "ray_n": 36, "ray_rot": 0.34, "ray_len": (0.30, 0.24), "ray_flat": 0.80, "ray_shape": "flame",
        "ring_cols": ["#ffe0a0", "#ff7a2a", "#ff2a12", "#ffc24d"], "ring_flat": 0.80, "ring_max": 0.46,
        "charge": ("#ffb347", "#ff3a1a"),
        "bolt_cols": None, "bolts": (0, 0), "bolt_every": 9.0, "bolt_until": 0.0,
        "slash_start": 196, "slash_extent": -190, "slash_flat": 0.70, "slash_r": 0.37,
        "slash_cols": ("#fff2c0", "#ff8a2a", "#ff2a12"),
        "ember_cols": ["#ffe0a0", "#ff9a2e", "#ff5a1f", "#ff3a1a", "#ffd24a", "#ffb347"],
        "ember_n": 134, "mode": "flame",
        "motion": [(-0.02, 0.54, 0.00, 0.03, 0), (0.13, 0.90, -0.04, 0.02, -8), (0.26, 1.13, 0.03, 0.01, 4),
                   (0.42, 1.18, 0.08, 0.00, 9), (0.64, 1.09, 0.03, 0.00, 3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "jinwei": {
        # 07 金龙神威：正面拄刀，万道金环旋绕、金色刀光自上而下重压
        "name": "金龙神威 · 金环镇岳",
        "ray_cols": ["#fff4c2", "#ffd24a", "#ffb31f", "#ffe27a", "#fffbe6"],
        "ray_n": 44, "ray_rot": 0.55, "ray_len": (0.34, 0.26), "ray_flat": 0.88, "ray_shape": "radial",
        "ring_cols": ["#fff3b0", "#ffc531", "#ff9d1c", "#ffffff"], "ring_flat": 0.86, "ring_max": 0.50,
        "charge": ("#ffe27a", "#fff3b0"),
        "bolt_cols": ("#ffb52e", "#fff0b0", "#ffffff"), "bolts": (2, 3), "bolt_every": 0.11, "bolt_until": 1.6,
        "slash_start": 90, "slash_extent": -200, "slash_flat": 0.90, "slash_r": 0.40,
        "slash_cols": ("#ffffff", "#ffe27a", "#ffab1f"),
        "ember_cols": ["#fff3b0", "#ffd24a", "#ffb31f", "#ffe27a", "#ff8a1f", "#fffbe6"],
        "ember_n": 112, "mode": "gold",
        "motion": [(-0.02, 0.54, 0.00, 0.00, 0), (0.13, 0.88, 0.00, -0.03, 0), (0.26, 1.11, 0.00, -0.01, 0),
                   (0.42, 1.16, 0.00, 0.02, 5), (0.64, 1.08, 0.00, 0.01, 1), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "yuezhan": {
        # 08 月夜斩蛟：月华寒蓝、波光冷焰，寒蓝刀光自下而上斜挑
        "name": "月夜斩蛟 · 寒月断浪",
        "ray_cols": ["#eaf7ff", "#8fd4ff", "#3a7bff", "#b9e8ff", "#6fa8ff"],
        "ray_n": 34, "ray_rot": 0.24, "ray_len": (0.38, 0.22), "ray_flat": 0.60, "ray_shape": "radial",
        "ring_cols": ["#eaf7ff", "#8fd4ff", "#3a7bff", "#ffffff"], "ring_flat": 0.68, "ring_max": 0.44,
        "charge": ("#8fd4ff", "#eaf7ff"),
        "bolt_cols": ("#3a7bff", "#b9e8ff", "#ffffff"), "bolts": (2, 3), "bolt_every": 0.13, "bolt_until": 1.4,
        "slash_start": -118, "slash_extent": 205, "slash_flat": 0.80, "slash_r": 0.38,
        "slash_cols": ("#ffffff", "#b9e8ff", "#3a7bff"),
        "ember_cols": ["#eaf7ff", "#8fd4ff", "#3a7bff", "#ffffff", "#c9f0ff"],
        "ember_n": 92, "mode": "storm",
        "motion": [(-0.02, 0.52, 0.02, 0.04, 0), (0.13, 0.86, -0.02, 0.02, 8), (0.26, 1.12, -0.05, 0.00, -4),
                   (0.42, 1.17, 0.07, -0.03, 10), (0.64, 1.08, 0.02, 0.00, 3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "pojun": {
        # 09 残阳破军：赤霞地平线、战旗金红，残阳刀光自右向左横扫千军
        "name": "残阳破军 · 破阵千军",
        "ray_cols": ["#ffd27a", "#ff8a3c", "#ff4a4a", "#b23a8a", "#ffe0a0"],
        "ray_n": 32, "ray_rot": 0.18, "ray_len": (0.46, 0.16), "ray_flat": 0.40, "ray_shape": "horizon",
        "ring_cols": ["#ffe0a0", "#ff8a3c", "#ff4a4a", "#a04ab4"], "ring_flat": 0.44, "ring_max": 0.52,
        "charge": ("#ffb347", "#ff4a4a"),
        "bolt_cols": None, "bolts": (0, 0), "bolt_every": 9.0, "bolt_until": 0.0,
        "slash_start": 10, "slash_extent": -200, "slash_flat": 0.40, "slash_r": 0.42,
        "slash_cols": ("#fff4d6", "#ffb347", "#ff4a4a"),
        "ember_cols": ["#fff3b0", "#ffc24d", "#ff8a4a", "#ff4a4a", "#ffd27a"],
        "ember_n": 96, "mode": "sunset",
        "motion": [(-0.02, 0.52, 0.00, 0.02, 0), (0.13, 0.86, 0.06, 0.01, 9), (0.26, 1.11, 0.03, 0.00, 3),
                   (0.42, 1.17, -0.07, -0.02, -12), (0.64, 1.08, -0.02, 0.00, -3), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
    "shenwei": {
        # 10 神火天威：近景半身、金红神火缠金雷，刀光自下而上劈天
        "name": "神火天威 · 金雷焚天",
        "ray_cols": ["#fff2b0", "#ffb02e", "#ff5a1c", "#ffe27a", "#ff8a2a"],
        "ray_n": 40, "ray_rot": 0.62, "ray_len": (0.34, 0.26), "ray_flat": 0.86, "ray_shape": "flame",
        "ring_cols": ["#fff2b0", "#ffb02e", "#ff5a1c", "#ffe27a"], "ring_flat": 0.84, "ring_max": 0.48,
        "charge": ("#ffd24a", "#ff5a1c"),
        "bolt_cols": ("#ffb02e", "#fff2b0", "#ffffff"), "bolts": (4, 5), "bolt_every": 0.07, "bolt_until": 1.78,
        "slash_start": -110, "slash_extent": 215, "slash_flat": 0.84, "slash_r": 0.40,
        "slash_cols": ("#ffffff", "#ffd24a", "#ff5a1c"),
        "ember_cols": ["#fff2b0", "#ffb02e", "#ff5a1c", "#ffe27a", "#ff8a2a", "#fffbe6"],
        "ember_n": 128, "mode": "flame",
        "motion": [(-0.02, 0.54, 0.00, 0.02, 0), (0.13, 0.90, 0.04, 0.01, -8), (0.26, 1.13, -0.02, 0.00, 2),
                   (0.42, 1.18, -0.06, 0.02, 11), (0.64, 1.09, -0.02, 0.00, 2), (0.92, 1.00, 0.00, 0.00, 0)],
        "frame_seq": [(0.00, 0), (0.13, 1), (0.26, 2), (0.42, 3), (0.64, 4), (0.92, 5)],
    },
}


class ShowcaseOverlay:
    """全屏“霸气弹出”换图特效（只在鼠标右键手动换图 / 设置试放时触发；自动轮播到关公不会触发）。
       透明浮层：不改桌面、不压暗别的地方，只把对应那张关公的透明抠像 + 专属礼物特效浮在桌面上。
       4 张现代关公各自一套：自己的抠像、自己的刀光轨迹与动作（最后定格动作与壁纸原图完全一致）、
       自己的配色 / 射线 / 冲击波 / 闪电或烈焰或疾风 / 粒子 / 专属音效。透明度可在设置里自定义。
    """

    ACTION_DUR = 1.45      # 连续动作（光流驱动）：1.45 秒完成 冲近→奔腾挥刀→定格回原图
    HOLD_END = 1.72        # 定格保持到 1.72 秒
    TOTAL = 2.15           # 1.72–2.15 秒整体渐隐消失（总时长 2.15 秒，不超过 2.5 秒）
    KEY_COLOR = "#00ff01"      # Windows 颜色键透明色（画面中不会用到的亮绿）

    def __init__(self, app, theme="generic", image_path=None, cutout_path=None, sfx_path=None,
                 opacity=0.92, style="classic"):
        self.app = app
        self.theme = theme
        self.style_key = style if style in SHOWCASE_STYLES else "classic"
        self.st = SHOWCASE_STYLES[self.style_key]
        self.closed = False
        try:
            self.opacity = max(0.15, min(1.0, float(opacity)))
        except Exception:
            self.opacity = 0.92
        self.rnd = random.Random(20261228 + sum(ord(c) for c in self.style_key))
        self.MX, self.MY, mr, mb = monitor_rect_near_window(getattr(app, "_hwnd", lambda: None)())
        self.W = int(mr - self.MX)
        self.H = int(mb - self.MY)
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.configure(bg=self.KEY_COLOR)
        try:
            self.win.attributes("-topmost", True)
        except Exception:
            pass
        try:
            self.win.attributes("-alpha", 0.0)
        except Exception:
            pass
        self.win.geometry(f"{self.W}x{self.H}+{self.MX}+{self.MY}")
        self.canvas = tk.Canvas(self.win, width=self.W, height=self.H, bg=self.KEY_COLOR,
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        # 颜色键透明：窗口里只有 KEY_COLOR 的像素透明、鼠标可穿透到桌面，其余像素正常显示
        try:
            self.win.attributes("-transparentcolor", self.KEY_COLOR)
        except Exception:
            pass
        self.canvas.bind("<Button-1>", lambda e: self.finish())
        self.canvas.bind("<Button-3>", lambda e: self.finish())
        self.win.bind("<Escape>", lambda e: self.finish())
        self._keep = []
        app.overlay_active = True
        self._prev_modal = bool(getattr(app, "modal_open", False))
        app.modal_open = True
        try: app.hide_bar()
        except Exception: pass
        try: app.hide_info()
        except Exception: pass
        self.center = (int(self.W * 0.5), int(self.H * 0.54))
        self.char_item = None
        self.char_frames = []
        self.frame_seq = []
        self.actor_canvas = None
        self.actor_win = None
        self.actor_item = None
        self._anim_photo = None
        self.anim_fh = 0
        self._actor_pos = None
        self._rings = []
        self._ember_items = []
        self._last_bolt = -9.0
        self._last_rays = -9.0
        self._last_deco = -9.0
        # 1) 先在后台（alpha=0）准备好这一张关公的透明抠像与动作帧，再统一显示，保证角色与特效同一帧出场
        try:
            self._build_actor(cutout_path, image_path)
        except Exception:
            pass
        # 2) 点击后立刻亮起专属配色的射线（不压暗桌面），主角第一帧同时出场，不再先空转一个圈
        try:
            self._draw_rays(0.0)
            # 角色独立透明窗口在特效窗口上方：角色挡住身后的特效，特效只从角色周围/背后透出，既不会盖住脸也不会出现方框
            try:
                if self.actor_win is not None:
                    self.actor_win.attributes("-alpha", 0.0)
                    self.actor_win.deiconify()
            except Exception:
                pass
            self.win.attributes("-alpha", 0.0)
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
            self.win.update_idletasks()
            if self.actor_win is not None:
                self.actor_win.update_idletasks()
                try:
                    self.actor_win.attributes("-topmost", True)
                    self.actor_win.lift(self.win)
                except Exception:
                    pass
        except Exception:
            pass
        # 3) 动画从两者都就绪的这一刻开始计时
        self.t0 = time.time()
        if sfx_path:
            self._play_sfx(sfx_path)
        self._step()

    # ---------- 专属配色射线 / 蓄力环 / 背景装饰（全部是不透明亮色线条，不会把桌面弄暗）
    def _draw_rays(self, t, charge=False):
        c = self.canvas
        try:
            c.delete("rays")
        except Exception:
            return
        st = self.st
        cx, cy = self.center
        H = self.H
        n = st["ray_n"]
        cols = st["ray_cols"]
        base_r = H * 0.065
        shape = st["ray_shape"]
        flat = st["ray_flat"]
        for k in range(n):
            ang = k * 2 * math.pi / n + t * st["ray_rot"] + (0.11 if k % 2 else 0.0)
            if shape == "horizon":
                # 残阳地平线：左右拉长的横向霞光
                sgn = 1 if k % 2 == 0 else -1
                ang = (0.0 if sgn > 0 else math.pi) + math.sin(k * 1.7) * 0.34
            if charge:
                ln = H * (0.20 + 0.04 * (k % 3))
                wd = 4 if k % 4 == 0 else (3 if k % 2 == 0 else 2)
            else:
                pulse = 0.5 + 0.5 * math.sin(t * 9.0 + k * 1.7)
                if shape == "flame":
                    ln = H * (st["ray_len"][0] + st["ray_len"][1] * pulse) * (0.72 + 0.28 * math.sin(t * 22.0 + k * 1.9))
                else:
                    ln = H * (st["ray_len"][0] + st["ray_len"][1] * pulse) * (0.78 + 0.22 * math.sin(t * 13.0 + k * 0.9))
                wd = 6 if k % 5 == 0 else (4 if k % 3 == 0 else (3 if k % 2 == 0 else 2))
            x0 = cx + math.cos(ang) * base_r
            y0 = cy + math.sin(ang) * base_r * flat
            x1 = cx + math.cos(ang) * (base_r + ln)
            y1 = cy + math.sin(ang) * (base_r + ln * flat)
            col = cols[k % len(cols)]
            c.create_line(x0, y0, x1, y1, fill=col, width=wd, capstyle="round", tags="rays")
            rr = 5 if k % 4 == 0 else (3 if k % 2 == 0 else 2)
            c.create_oval(x1 - rr, y1 - rr, x1 + rr, y1 + rr,
                          fill="#ffffff" if k % 5 == 0 else col, outline="", tags="rays")
            if shape == "flame" and k % 3 == 0:
                # 火舌分叉
                c.create_line(x0, y0, (x0 + x1) / 2 + 8, (y0 + y1) / 2 - 6, x1 + 10, y1 - 8,
                              fill=col, width=max(1, wd - 2), capstyle="round", tags="rays")
        try:
            c.tag_lower("rays")
        except Exception:
            pass

    def _draw_charge_ring(self):
        cx, cy = self.center
        st = self.st
        r = int(self.H * 0.17)
        self.canvas.create_oval(cx - r, cy - int(r * st["ray_flat"]), cx + r, cy + int(r * st["ray_flat"]),
                                outline=st["charge"][0], width=4, tags="chargering")
        r2 = int(self.H * 0.115)
        self.canvas.create_oval(cx - r2, cy - int(r2 * st["ray_flat"]), cx + r2, cy + int(r2 * st["ray_flat"]),
                                outline=st["charge"][1], width=2, tags="chargering")

    def _draw_deco(self, t):
        """每套的专属氛围：金龙法阵 / 青色雷环 / 冲天烈焰 / 落日疾风线。"""
        c = self.canvas
        try:
            c.delete("deco")
        except Exception:
            return
        st = self.st
        cx, cy = self.center
        W, H = self.W, self.H
        mode = st["mode"]
        if mode in ("gold", "storm"):
            cols = st["ray_cols"]
            cols = (cols + ["#ffe27a", "#fff3b0"])[:4]
            for j, rr in enumerate((0.155, 0.185, 0.215)):
                r = H * rr
                flat = 0.82 - j * 0.03
                rot = t * (120 if mode == "storm" else -48) + j * 35
                seg = 105 if mode == "storm" else 128
                for rep in range(3):
                    c.create_arc(cx - r, cy - r * flat, cx + r, cy + r * flat,
                                 start=rot + rep * 120, extent=seg, style="arc",
                                 outline=cols[(j + rep) % len(cols)], width=5 if j == 0 else 3,
                                 tags="deco")
            # 中心光晕（不压暗桌面，只叠亮色光边）
            for rr, wd, col in ((0.115, 2, cols[0]), (0.085, 3, cols[1])):
                r = H * rr
                c.create_oval(cx - r, cy - r * 0.82, cx + r, cy + r * 0.82,
                              outline=col, width=wd, tags="deco")
        elif mode == "flame":
            cols = st["ray_cols"]
            # 底部升腾的烈焰柱
            for k in range(20):
                x = cx + (k - 9.5) / 9.5 * W * 0.34 + math.sin(k * 2.3) * 14
                base_y = cy + H * 0.34 + math.sin(k * 1.1) * H * 0.05
                hgt = H * (0.15 + 0.13 * (0.5 + 0.5 * math.sin(t * 7.5 + k * 1.8))) * (0.7 + 0.3 * (k % 3) / 2)
                sway = math.sin(t * 8.0 + k) * 22
                col = cols[k % len(cols)]
                c.create_line(x, base_y, x + sway * 0.4, base_y - hgt * 0.45,
                              x - sway * 0.5, base_y - hgt * 0.75, x + sway * 0.3, base_y - hgt,
                              fill=col, width=6 if k % 3 == 0 else 3, capstyle="round",
                              joinstyle="round", smooth=True, tags="deco")
                c.create_oval(x - 4, base_y - 4, x + 4, base_y + 4, fill="#fff2c0", outline="", tags="deco")
        elif mode == "sunset":
            cols = st["ray_cols"]
            # 横向疾风线 + 残阳大光环
            for rr, wd in ((0.30, 4), (0.335, 2)):
                r = H * rr
                c.create_oval(cx - r * 1.18, cy - r * 0.42, cx + r * 1.18, cy + r * 0.42,
                              outline=cols[0], width=wd, tags="deco")
            for k in range(24):
                y = cy + (k - 11.5) / 11.5 * H * 0.25
                spd = 0.65 + (k % 4) * 0.18
                off = ((t * spd + k * 0.137) % 1.0)
                x0 = cx - W * 0.42 + off * W * 0.84
                ln = W * (0.06 + 0.05 * (k % 3))
                col = cols[k % len(cols)]
                c.create_line(x0, y, x0 + ln, y, fill=col, width=4 if k % 4 == 0 else 2,
                              capstyle="round", tags="deco")
                c.create_oval(x0 + ln - 2, y - 3, x0 + ln + 4, y + 3, fill="#fff3b0", outline="", tags="deco")
        try:
            c.tag_lower("deco")
            c.tag_lower("rays")
        except Exception:
            pass

    def _draw_slash(self, t):
        """刀光：按每张关公的持刀姿态，从固定起点划到终点；出刀结束就收，最后定格保持壁纸原动作。"""
        c = self.canvas
        try:
            c.delete("slash")
        except Exception:
            return
        st = self.st
        t0, dur = 0.10, 0.80
        if t < t0 or t > t0 + dur:
            return
        p = (t - t0) / dur
        reveal = min(1.0, p / 0.26)
        fade = 1.0 if p < 0.50 else max(0.0, 1.0 - (p - 0.50) / 0.50)
        if fade <= 0:
            return
        cx, cy = self.center
        H = self.H
        r = H * st["slash_r"]
        flat = st["slash_flat"]
        a0 = st["slash_start"]
        ext = st["slash_extent"] * reveal
        cols = st["slash_cols"]
        for j, (wd, col) in enumerate(((16, cols[2]), (10, cols[1]), (4, cols[0]))):
            c.create_arc(cx - r, cy - r * flat, cx + r, cy + r * flat,
                         start=a0 + j * 1.2, extent=ext * (1 - j * 0.03), style="arc",
                         outline=col, width=max(2, int(wd * (0.55 + 0.45 * fade))), tags="slash")
        # 刀光前端亮点 + 迸射火星
        ang = math.radians(a0 + ext)
        tx = cx + r * math.cos(ang)
        ty = cy - r * flat * math.sin(ang)
        for k in range(8):
            aa = ang + self.rnd.uniform(-1.2, 1.2)
            rr = self.rnd.uniform(12, 48) * (0.6 + 0.6 * reveal)
            c.create_line(tx, ty, tx + math.cos(aa) * rr, ty + math.sin(aa) * rr * flat - 4,
                          fill=cols[k % 2], width=2, capstyle="round", tags="slash")
        c.create_oval(tx - 11, ty - 11, tx + 11, ty + 11, fill="#ffffff", outline=cols[1], width=3, tags="slash")
        try:
            c.tag_lower("slash")
            c.tag_lower("deco")
            c.tag_lower("rays")
        except Exception:
            pass

    # ---------- 相框卡片（任意自定义图片用；纯不透明，避免颜色键透明出现暗边）
    def _make_card(self, im, cw, ch):
        pad = max(16, int(self.H * 0.016))
        W, H = cw + pad * 2, ch + pad * 2
        card = Image.new("RGB", (W, H), (10, 8, 6))
        d = ImageDraw.Draw(card)
        d.rectangle([0, 0, W - 1, H - 1], outline=(116, 82, 30), width=3)
        d.rectangle([pad - 15, pad - 15, pad + cw + 15, pad + ch + 15], fill=(206, 158, 70))
        d.rectangle([pad - 11, pad - 11, pad + cw + 11, pad + ch + 11], fill=(255, 226, 152))
        d.rectangle([pad - 7, pad - 7, pad + cw + 7, pad + ch + 7], fill=(150, 104, 36))
        d.rectangle([pad - 2, pad - 2, pad + cw + 2, pad + ch + 2], fill=(22, 15, 9))
        card.paste(im.convert("RGB"), (pad, pad))
        return card

    def _make_actor_canvas(self, fw, fh):
        """角色放在独立的透明全屏窗口里（位于特效窗口下方），子 Canvas 裁剪竖向 PPM 图集显示单帧；
        特效窗口里的射线/粒子画在角色上方，因此角色周围不会再出现矩形空框。"""
        cx, cy = self.center
        try:
            aw = tk.Toplevel(self.win)
            aw.withdraw()
            aw.overrideredirect(True)
            aw.configure(bg=self.KEY_COLOR)
            aw.attributes("-alpha", 0.0)
            try:
                aw.attributes("-topmost", True)
            except Exception:
                pass
            aw.geometry(f"{self.W}x{self.H}+{self.MX}+{self.MY}")
            try:
                aw.attributes("-transparentcolor", self.KEY_COLOR)
            except Exception:
                pass
            aw.bind("<Button-1>", lambda e: self.finish())
            aw.bind("<Button-3>", lambda e: self.finish())
            aw.bind("<Escape>", lambda e: self.finish())
            self.actor_win = aw
            parent = aw
        except Exception:
            self.actor_win = None
            parent = self.win
        self.actor_canvas = tk.Canvas(parent, width=fw, height=fh, bg=self.KEY_COLOR,
                                      highlightthickness=0, bd=0)
        self.actor_item = self.actor_canvas.create_image(0, 0, image=self._anim_photo, anchor="nw")
        self.actor_canvas.place(x=cx, y=cy, anchor="center")
        self._actor_pos = (cx, cy)
        try:
            self.actor_canvas.lift()
        except Exception:
            pass
        self.actor_canvas.bind("<Button-1>", lambda e: self.finish())
        self.actor_canvas.bind("<Button-3>", lambda e: self.finish())

    def _build_actor(self, cutout_path, image_path):
        W, H = self.W, self.H
        cx, cy = self.center
        st = self.st
        scales = [0.58, 0.90, 1.12, 1.00]   # 相框卡片用的 4 帧

        def _bin_alpha(pic):
            # 缩放/旋转插值会产生半透明边缘；颜色键透明下重新二值化，边缘干净不出绿边
            r, g, b, a = pic.split()
            a = a.point(lambda v: 255 if v >= 128 else 0)
            return Image.merge("RGBA", (r, g, b, a))

        use_cut = (self.theme == THEME_GUANYU and cutout_path and os.path.isfile(cutout_path))
        anim_name = GUANYU_ANIM_FILES.get(self.style_key) if use_cut else None
        anim_path = asset_file(anim_name) if anim_name else None
        if anim_path and not os.path.isfile(anim_path):
            anim_path = None
        cache = getattr(self.app, "_showcase_cache", None)
        if cache is None:
            cache = {}
            self.app._showcase_cache = cache
        is_anim = bool(use_cut and anim_path)
        try:
            if is_anim:
                key = ("anim_png_v5", self.style_key, os.path.normpath(str(anim_path)), os.path.getmtime(anim_path))
            elif use_cut:
                key = ("cut_v3", self.style_key, os.path.normpath(cutout_path), os.path.getmtime(cutout_path), W, H)
            else:
                key = ("card", os.path.normpath(image_path or ""), os.path.getmtime(image_path) if image_path else 0, W, H)
        except Exception:
            key = None
        frames = cache.get(key) if key else None
        if isinstance(frames, tuple) and len(frames) == 5 and frames[0] == "png":
            _tag, photo, fw, fh, frame_seq = frames
            self._anim_photo = photo
            self.anim_fh = fh
            self.frame_seq = frame_seq
            self._keep.append(photo)
            self._make_actor_canvas(fw, fh)
            frames = True
        elif frames and isinstance(frames, tuple):
            self.char_frames, self.frame_seq = frames
            self._keep.extend([p for p, _dx, _dy in self.char_frames[:1]])
        elif is_anim:
            # AI 逐帧动画：整张竖向 PPM 图集只读一次；子 Canvas 裁剪出单帧并上下移动，不预生成 16 张 PhotoImage
            try:
                with Image.open(anim_path) as probe:
                    fw, total_h = probe.size
                fh = total_h // GUANYU_ANIM_FRAMES
            except Exception:
                fw = fh = 0
            if fw > 0 and fh > 0:
                photo = tk.PhotoImage(file=str(anim_path))
                self._anim_photo = photo
                self.anim_fh = fh
                self._keep.append(photo)
                self.frame_seq = [(i / max(1, GUANYU_ANIM_FRAMES - 1) * self.ACTION_DUR, i) for i in range(GUANYU_ANIM_FRAMES)]
                self._make_actor_canvas(fw, fh)
                try:
                    cache[key] = ("png", photo, fw, fh, self.frame_seq)
                    while len(cache) > 6:
                        cache.pop(next(iter(cache)))
                except Exception:
                    pass
                frames = True
        if not (isinstance(frames, bool) and frames) and not (isinstance(frames, tuple) and len(frames) == 5):
            if frames and not (isinstance(frames, tuple) and len(frames) == 5):
                pass
            elif use_cut:
                # 兜底：没有 AI 动画图集时，仍用单张抠像的 6 帧旧动作
                im = Image.open(cutout_path).convert("RGBA")
                th = int(H * 0.84)
                tw = max(2, int(im.width * th / im.height))
                base = im.resize((tw, th), Image.LANCZOS)
                motion = st["motion"]
                k = self.ACTION_DUR / 0.92
                for (_stt, sc, xr, yr, ang) in motion:
                    w = max(2, int(tw * sc)); h = max(2, int(th * sc))
                    pic = base.resize((w, h), Image.LANCZOS)
                    if ang:
                        pic = pic.rotate(ang, resample=Image.BICUBIC, expand=True)
                    pic = _bin_alpha(pic)
                    ph = ImageTk.PhotoImage(pic)
                    self.char_frames.append((ph, int(xr * W), int(yr * H)))
                    self._keep.append(ph)
                self.frame_seq = [(stt * k, i) for i, (stt, *_rest) in enumerate(motion)]
            elif image_path and os.path.isfile(image_path):
                im = Image.open(image_path)
                im.load()
                im = im.convert("RGB")
                maxh = int(H * 0.76); maxw = int(W * 0.58)
                r = min(maxw / max(1, im.width), maxh / max(1, im.height))
                cw = max(2, int(im.width * r)); ch = max(2, int(im.height * r))
                card = self._make_card(im.resize((cw, ch), Image.LANCZOS), cw, ch)
                for sc in scales:
                    w = max(2, int(card.width * sc)); h = max(2, int(card.height * sc))
                    ph = ImageTk.PhotoImage(card.resize((w, h), Image.LANCZOS))
                    self.char_frames.append((ph, 0, 0)); self._keep.append(ph)
                self.frame_seq = [(0.00, 0), (0.10, 1), (0.22, 2), (0.38, 3)]
        if self.char_frames:
            if key and not (isinstance(frames, tuple) and len(frames) == 5):
                try:
                    cache[key] = (self.char_frames, self.frame_seq)
                    while len(cache) > 6:
                        cache.pop(next(iter(cache)))
                except Exception:
                    pass
            self.char_item = self.canvas.create_image(cx, cy, image=self.char_frames[0][0], state="hidden")
        # 星火粒子（按每套风格：金粉上飘 / 雷电流泻 / 烈焰升腾 / 落日疾风）
        cols = st["ember_cols"]
        n = st["ember_n"]
        mode = st["mode"]
        for i in range(n):
            ang = self.rnd.uniform(0, math.pi * 2)
            spd = self.rnd.uniform(0.10, 0.52)
            if mode == "flame":
                x = cx + self.rnd.uniform(-W * 0.34, W * 0.34)
                y = cy + self.rnd.uniform(-H * 0.02, H * 0.44)
                vx = self.rnd.uniform(-0.03, 0.03) * W
                vy = -self.rnd.uniform(0.08, 0.22) * H * 0.42
            elif mode == "storm":
                x = cx + self.rnd.uniform(-W * 0.34, W * 0.34)
                y = cy + self.rnd.uniform(-H * 0.42, H * 0.14)
                vx = math.cos(ang) * spd * W * 0.22
                vy = self.rnd.uniform(0.06, 0.20) * H * 0.5
            elif mode == "sunset":
                x = cx + self.rnd.uniform(-W * 0.42, W * 0.42)
                y = cy + self.rnd.uniform(-H * 0.22, H * 0.22)
                vx = self.rnd.choice([-1, 1]) * self.rnd.uniform(0.22, 0.65) * W * 0.46
                vy = self.rnd.uniform(-0.02, 0.04) * H
            else:
                x = cx + self.rnd.uniform(-W * 0.20, W * 0.20)
                y = cy + self.rnd.uniform(-H * 0.22, H * 0.22)
                vx = math.cos(ang) * spd * W * 0.42
                vy = math.sin(ang) * spd * H * 0.36 - H * 0.06
            rad = self.rnd.choice([2, 3, 3, 4, 5, 6])
            col = self.rnd.choice(cols)
            it = self.canvas.create_oval(x - rad, y - rad, x + rad, y + rad,
                                         fill=col, outline="", state="hidden", tags="ember")
            self._ember_items.append([it, x, y, vx, vy, rad, col, self.rnd.uniform(0, 6.28)])

    # ---------- 声音 / 动画循环 / 收尾
    def _play_sfx(self, path):
        try:
            import winsound
            winsound.PlaySound(str(path),
                               winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def _draw_bolt(self, x0, y0, x1, y1, nseg=8):
        cols = self.st.get("bolt_cols") or ("#ff9a2e", "#ffe9a8", "#ffffff")
        pts = []
        amp_x = self.W * (0.030 if self.style_key == "qinglong" else 0.035)
        amp_y = self.H * (0.040 if self.style_key == "qinglong" else 0.05)
        for i in range(nseg + 1):
            p = i / nseg
            jx = (self.rnd.random() - 0.5) * amp_x * (1 - abs(p - 0.5))
            jy = (self.rnd.random() - 0.5) * amp_y * (1 - abs(p - 0.5))
            pts.extend([x0 + (x1 - x0) * p + jx, y0 + (y1 - y0) * p + jy])
        w0 = 7 if self.style_key == "qinglong" else 6
        self.canvas.create_line(*pts, fill=cols[0], width=w0, tags="bolt", capstyle="round", joinstyle="round")
        self.canvas.create_line(*pts, fill=cols[1], width=max(2, w0 - 3), tags="bolt", capstyle="round", joinstyle="round")
        self.canvas.create_line(*pts, fill=cols[2], width=1, tags="bolt", capstyle="round", joinstyle="round")

    def _update_rings(self, t):
        st = self.st
        cols = st["ring_cols"]
        for spawn in (0.10, 0.34, 0.62, 1.10):
            if t < spawn:
                continue
            if not any(r[0] == spawn for r in self._rings):
                item = self.canvas.create_oval(0, 0, 0, 0, outline=cols[0], width=6, tags="ring")
                self._rings.append([spawn, item])
        cx, cy = self.center
        flat = st["ring_flat"]
        rmax = st["ring_max"]
        for r in self._rings:
            spawn, item = r
            p = (t - spawn) / 0.62
            if p < 0 or p >= 1.0:
                try:
                    self.canvas.itemconfig(item, state="hidden")
                except Exception:
                    pass
                continue
            rad = 60 + p * self.W * rmax
            ry = rad * flat
            self.canvas.coords(item, cx - rad, cy - ry, cx + rad, cy + ry)
            self.canvas.itemconfig(item, state="normal",
                                   outline=(cols[0] if p < 0.35 else (cols[1] if p < 0.68 else cols[2])),
                                   width=max(1, int(9 * (1 - p))))

    def _step(self):
        if self.closed:
            return
        # 正常运行时按真实时间推进；测试录制预览可临时冻结在指定时刻逐帧截图
        ft = getattr(self, "_freeze_t", None)
        t = ft if ft is not None else (time.time() - self.t0)
        st = self.st
        try:
            # 透明度：按设置里的透明度自定义；40ms 内快速淡入，HOLD_END 后整体渐隐消失
            if t < 0.04:
                alpha = self.opacity * (0.90 + 0.10 * (t / 0.04))
            elif t < self.HOLD_END:
                alpha = self.opacity
            elif t < self.TOTAL:
                alpha = max(0.0, self.opacity * (1.0 - (t - self.HOLD_END) / (self.TOTAL - self.HOLD_END)))
            else:
                alpha = 0.0
            self.win.attributes("-alpha", alpha)
            if getattr(self, "actor_win", None) is not None:
                try:
                    self.actor_win.attributes("-alpha", alpha)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            if t < 0.08:
                self.canvas.delete("chargering")
            # 专属射线 + 氛围装饰
            if t - self._last_rays >= 0.05:
                self._last_rays = t
                self._draw_rays(t)
            if t - self._last_deco >= 0.055:
                self._last_deco = t
                self._draw_deco(t)
            # 刀光（每张关公的起刀方向 / 轨迹 / 配色不同）
            self._draw_slash(t)
            # 主角 AI 逐帧动作：0.90 秒内完成 远奔 → 冲锋 → 挥刀 → 定格回壁纸原动作（最后一帧 = 原图抠像）
            has_actor = (self.actor_canvas is not None) or (self.char_item is not None and self.char_frames)
            if has_actor:
                idx = 0
                for stt, fi in self.frame_seq:
                    if t >= stt:
                        idx = fi
                idx = min(idx, GUANYU_ANIM_FRAMES - 1 if self.actor_canvas is not None else len(self.char_frames) - 1)
                cx, cy = self.center
                # 出刀阶段加极轻微冲击震动，0.90 秒后完全归零，保证定格与壁纸原图重合
                if t < self.ACTION_DUR:
                    k = max(0.0, 1.0 - t / self.ACTION_DUR)
                    sx = int(math.sin(t * 92.0) * 5.0 * k)
                    sy = int(math.cos(t * 75.0) * 3.0 * k)
                else:
                    sx = sy = 0
                if self.actor_canvas is not None:
                    # 单张 PPM 图集：移动 y 坐标 = 切到第 idx 帧；子 Canvas 尺寸只有单帧大小
                    self.actor_canvas.coords(self.actor_item, 0, -idx * self.anim_fh)
                    pos = (cx + sx, cy + sy)
                    if pos != self._actor_pos:
                        self.actor_canvas.place_configure(x=pos[0], y=pos[1], anchor="center")
                        self._actor_pos = pos
                else:
                    ph, dx, dy = self.char_frames[idx]
                    self.canvas.coords(self.char_item, cx + dx + sx, cy + dy + sy)
                    self.canvas.itemconfig(self.char_item, image=ph, state="normal")
            # 冲击波环
            self._update_rings(t)
            # 专属闪电（金龙少量金雷 / 青龙密集青白雷；烈火、赤兔无闪电）——随 0.9s 动作一起收束
            if st.get("bolt_cols"):
                bolt_end = min(self.ACTION_DUR, float(st["bolt_until"]))
                if 0.08 <= t <= bolt_end and (t - self._last_bolt) >= max(0.05, st["bolt_every"] * 0.7):
                    self._last_bolt = t
                    self.canvas.delete("bolt")
                    cx, cy = self.center
                    for _ in range(self.rnd.randint(*st["bolts"])):
                        side = self.rnd.choice(["top", "top", "left", "right"] if self.style_key == "qinglong" else ["top", "left", "right"])
                        if side == "top":
                            x0 = self.rnd.uniform(0.18, 0.82) * self.W; y0 = 0
                        elif side == "left":
                            x0 = 0; y0 = self.rnd.uniform(0.12, 0.80) * self.H
                        else:
                            x0 = self.W; y0 = self.rnd.uniform(0.12, 0.80) * self.H
                        x1 = cx + self.rnd.uniform(-0.16, 0.16) * self.W
                        y1 = cy + self.rnd.uniform(-0.16, 0.20) * self.H
                        self._draw_bolt(x0, y0, x1, y1)
                elif t > bolt_end + 0.04:
                    self.canvas.delete("bolt")
            # 专属星火粒子
            if t >= 0.03:
                mode = st["mode"]
                dt = 0.030
                for e in self._ember_items:
                    it, x, y, vx, vy, rad, col, ph = e
                    if mode == "flame":
                        x += vx * dt + math.sin(t * 6.5 + ph) * 1.6
                        y += vy * dt
                        vy -= self.H * 0.045 * dt
                        vx *= 0.992
                    elif mode == "storm":
                        x += vx * dt
                        y += vy * dt
                        vy += self.H * 0.055 * dt
                        vx *= 0.985
                    elif mode == "sunset":
                        x += vx * dt
                        y += vy * dt
                        vx *= 0.990
                        vy += self.H * 0.008 * dt
                    else:
                        x += vx * dt
                        y += vy * dt
                        vx *= 0.975
                        vy = vy * 0.975 - self.H * 0.015 * dt
                    self.canvas.coords(it, x - rad, y - rad, x + rad, y + rad)
                    self.canvas.itemconfig(it, state="normal")
                    e[1], e[2], e[3], e[4] = x, y, vx, vy
        except Exception:
            pass
        if t >= self.TOTAL:
            self.finish()
            return
        if ft is None:
            try:
                self.win.after(30, self._step)
            except Exception:
                pass

    def finish(self):
        if self.closed:
            return
        self.closed = True
        try:
            aw = getattr(self, "actor_win", None)
            if aw is not None:
                aw.destroy()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception:
            pass
        try:
            self.app.modal_open = self._prev_modal
            self.app.overlay_active = False
            if getattr(self.app, "overlay", None) is self:
                self.app.overlay = None
            try:
                self.app._fx_kick()
                self.app._charms_apply_enabled()
            except Exception:
                pass
            trim_working_set()
        except Exception:
            pass


# ---------------------------------------------------------------- 贴符（好运符挂件）
# 左侧挂一枚符形小挂件「贴符」：点一下随机跳出 3 张好运符（防小人 / 挡霉运 / 暴富 + 自拟吉语），
# 点哪张哪张就飘到画框最下面贴住（最多同时 3 张）；贴好后每隔 3–5 秒随机一张像被风吹过一样轻摆。
CHARM_POOL = [
    "防小人", "挡霉运", "暴富",
    "保平安", "好运来", "事事顺利", "事事如意", "逢凶化吉",
    "贵人相助", "心想事成", "财源广进", "一帆风顺", "平安喜乐",
    "福星高照", "转运来", "去烦忧", "金玉满堂", "万事胜意",
    "福满门", "财源旺", "招财进宝", "吉星高照",
]
CHARM_MAX = 3
CHARM_TAB_TEXT = "许愿符"
CHARM_TAB_W, CHARM_TAB_H = 52, 80      # 左侧许愿符挂件（无红线，纯符纸）
CHARM_TAB_GAP = 6                       # 离悬浮窗左边缘留一点点距离
CHARM_ATT_W, CHARM_ATT_H = 62, 92      # 贴在画框下方的符尺寸
CHARM_CARD_W, CHARM_CARD_H = 104, 162  # 弹出来供点选的符尺寸
CHARM_SLOT_GAP = 18                    # 已贴 3 张符之间留足空隙，摆动时也不会互相压住
CHARM_SLOT_STEP = CHARM_ATT_W + CHARM_SLOT_GAP
CHARM_STICK_OVERLAP = 2                # 紧贴在悬浮窗底边下方（只压住底边 2px，看起来贴住但不挡画面）
CHARM_KEY_BG = "#010203"
CHARM_FONT_PATHS = [
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\STKAITI.TTF",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
]
_CHARM_FONT_CACHE = {}
_CHARM_PIL_CACHE = {}


def _charm_font(size):
    size = max(8, int(size))
    if size not in _CHARM_FONT_CACHE:
        f = None
        for p in CHARM_FONT_PATHS:
            try:
                if os.path.isfile(p):
                    f = ImageFont.truetype(p, size)
                    break
            except Exception:
                f = None
        if f is None:
            try:
                f = ImageFont.load_default()
            except Exception:
                f = None
        _CHARM_FONT_CACHE[size] = f
    return _CHARM_FONT_CACHE[size]


def _charm_paper_polygon(W, H, rng):
    """手撕 / 手裁符纸轮廓：四边轻微不规则、顶部两个小切角，不要圆角卡片那种塑料感。"""
    m = 0.022
    cut = 0.045

    def j(a):
        return rng.uniform(-a, a)

    pts = []
    n = 16
    # 顶部：左→右
    pts.append((W * (m + cut), H * m + j(H * 0.004)))
    for i in range(1, n):
        t = i / float(n)
        x = W * (m + cut + (1 - 2 * (m + cut)) * t)
        y = H * m + j(H * 0.008) + math.sin(t * math.pi * 2.4 + 0.6) * H * 0.003
        pts.append((x, y))
    pts.append((W * (1 - m - cut), H * m + j(H * 0.004)))
    # 右侧：上→下
    for i in range(1, n + 1):
        t = i / float(n)
        x = W * (1 - m) + j(W * 0.009) + math.sin(t * math.pi * 2.2 + 1.1) * W * 0.004
        y = H * (m + (1 - 2 * m) * t)
        pts.append((x, y))
    # 底部：右→左，带一点手撕毛边
    for i in range(1, n):
        t = 1.0 - i / float(n)
        x = W * (m + (1 - 2 * m) * t)
        y = H * (1 - m) + j(H * 0.013) + math.sin(t * math.pi * 3.2 + 0.9) * H * 0.004
        pts.append((x, y))
    # 左侧：下→上
    for i in range(1, n):
        t = 1.0 - i / float(n)
        x = W * m + j(W * 0.009) + math.sin(t * math.pi * 2.7 + 0.3) * W * 0.004
        y = H * (m + (1 - 2 * m) * t)
        pts.append((x, y))
    pts.append((W * (m + 0.002), H * (m + cut)))
    return pts


def render_charm(text, w, h, rot=0.0, bright=False):
    """画一张有真实纸感的符纸：手裁毛边黄纸 + 纸纤维/折痕/边缘做旧 + 朱砂手写符字与朱印。
    返回 RGBA 图（纸外透明）；rot 为逆时针角度（度），绕顶部像挂着的纸符被风吹动。"""
    key = (text, int(w), int(h), round(float(rot), 1), bool(bright))
    if key in _CHARM_PIL_CACHE:
        return _CHARM_PIL_CACHE[key]
    S = 2
    W, H = int(w) * S, int(h) * S
    seed = int(hashlib.md5(str(text).encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed)
    # 1) 纸张底色：旧黄纸的纵向明暗渐变
    top_c = (252, 236, 180) if bright else (245, 224, 156)
    bot_c = (240, 205, 124) if bright else (222, 184, 103)
    grad = Image.new("RGB", (1, H))
    gp = grad.load()
    for y in range(H):
        t = y / max(1, H - 1)
        # 略带一点不均匀的明暗节奏，避免像纯色卡片
        wave = math.sin(t * math.pi * 1.7 + 0.4) * 0.035
        tt = max(0.0, min(1.0, t + wave))
        gp[0, y] = (int(top_c[0] + (bot_c[0] - top_c[0]) * tt),
                    int(top_c[1] + (bot_c[1] - top_c[1]) * tt),
                    int(top_c[2] + (bot_c[2] - top_c[2]) * tt))
    paper = grad.resize((W, H), Image.BICUBIC)
    # 低频纸浆斑驳
    try:
        nw, nh = max(3, W // 12), max(3, H // 12)
        nimg = Image.new("L", (nw, nh))
        npd = nimg.load()
        for yy in range(nh):
            for xx in range(nw):
                npd[xx, yy] = max(0, min(255, 128 + rng.randint(-13, 13)))
        nimg = nimg.resize((W, H), Image.BICUBIC)
        nrgb = Image.merge("RGB", (nimg, nimg, nimg))
        paper = ImageChops.add(paper, nrgb, 1.0, -128)
    except Exception:
        pass
    paper_rgba = paper.convert("RGBA")
    # 2) 细纸纤维：短细的深浅纤维丝（纸张的关键质感）
    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tex)
    for _ in range(max(40, (W * H) // 460)):
        x = rng.uniform(W * 0.05, W * 0.95)
        y = rng.uniform(H * 0.04, H * 0.96)
        ang = rng.uniform(-0.35, 0.35) + (math.pi / 2 if rng.random() < 0.35 else 0.0)
        ln = rng.uniform(W * 0.035, W * 0.14)
        x2 = x + math.cos(ang) * ln
        y2 = y + math.sin(ang) * ln
        if rng.random() < 0.55:
            fill = (108, 72, 28, rng.randint(12, 30))
        else:
            fill = (255, 247, 216, rng.randint(14, 32))
        td.line([(x, y), (x2, y2)], fill=fill, width=max(1, S // 2))
    paper_rgba = Image.alpha_composite(paper_rgba, tex)
    # 3) 两道很淡的折痕（像折起来随身带的纸符）
    crease = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crease)
    for fy in (0.335, 0.665):
        yy = int(H * fy + rng.randint(-1, 1))
        cd.line([(int(W * 0.05), yy + S), (int(W * 0.95), yy + S)],
                fill=(116, 78, 32, 26), width=max(1, S // 2))
        cd.line([(int(W * 0.05), yy - S), (int(W * 0.95), yy - S)],
                fill=(255, 248, 218, 26), width=max(1, S // 2))
    paper_rgba = Image.alpha_composite(paper_rgba, crease)
    # 4) 手撕轮廓遮罩 + 纸边自然泛黄变深
    pts = _charm_paper_polygon(W, H, rng)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.35 * S))
    try:
        eroded = mask.filter(ImageFilter.MinFilter(5))
        band = ImageChops.subtract(mask, eroded).filter(ImageFilter.GaussianBlur(1.0 * S))
        band = band.point(lambda v: int(v * 0.50))
        edge_overlay = Image.new("RGBA", (W, H), (112, 72, 26, 0))
        edge_overlay.putalpha(band)
        paper_rgba = Image.alpha_composite(paper_rgba, edge_overlay)
    except Exception:
        pass
    # 5) 朱砂墨迹层：手绘细边线 + 符头三点 + 竖排字 + 朱印
    ink = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink)
    red = (186, 34, 20, 240) if bright else (156, 24, 18, 235)
    darkred = (92, 12, 8, 135)
    brush_red = (190, 38, 24, 176) if bright else (158, 28, 20, 160)

    def brush_line(p0, p1, fill, width, jitter=0.0, steps=14):
        px0, py0 = p0
        px1, py1 = p1
        prev = (px0, py0)
        for i in range(1, steps + 1):
            t = i / float(steps)
            x = px0 + (px1 - px0) * t + (rng.uniform(-jitter, jitter) if jitter else 0.0)
            y = py0 + (py1 - py0) * t + (rng.uniform(-jitter, jitter) if jitter else 0.0)
            d.line([prev, (x, y)], fill=fill, width=width)
            prev = (x, y)

    # 细而随性的手绘朱线（四角留缺口，不是 UI 那种圆角粗边框）
    bw = max(2, int(W * 0.013))
    x0, x1 = int(W * 0.105), int(W * 0.895)
    y0, y1 = int(H * 0.072), int(H * 0.928)
    brush_line((int(W * 0.17), y0), (int(W * 0.83), y0), brush_red, bw, jitter=max(1, W * 0.004))
    brush_line((x1, int(H * 0.18)), (x1, int(H * 0.82)), brush_red, bw, jitter=max(1, H * 0.003))
    brush_line((int(W * 0.83), y1), (int(W * 0.17), y1), brush_red, bw, jitter=max(1, W * 0.004))
    brush_line((x0, int(H * 0.82)), (x0, int(H * 0.18)), brush_red, bw, jitter=max(1, H * 0.003))
    # 符头：三颗朱砂点 + 一道小横
    dy = int(H * 0.112)
    rr = max(2, int(W * 0.022))
    for ox in (-W * 0.068, 0.0, W * 0.068):
        cx = W / 2.0 + ox + rng.uniform(-1.0, 1.0)
        cy = dy + rng.uniform(-1.0, 1.0)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(red[0], red[1], red[2], 232))
    cy_bar = int(H * 0.152)
    brush_line((int(W * 0.35), cy_bar), (int(W * 0.65), cy_bar),
               (red[0], red[1], red[2], 220), max(2, int(W * 0.02)), jitter=max(1, S))
    # 竖排朱砂字
    chars = list(str(text))[:4]
    n = max(1, len(chars))
    if n <= 2:
        base_fs = W * 0.375
    elif n == 3:
        base_fs = W * 0.295
    else:
        base_fs = W * 0.24
    fs = max(10, int(min(base_fs, (H * 0.615) / n)))
    font = _charm_font(fs)
    ty0 = int(H * 0.185)
    ty1 = int(H * 0.795)
    step = (ty1 - ty0) / float(n)
    for i, ch in enumerate(chars):
        cy = ty0 + step * (i + 0.5)
        try:
            bb = d.textbbox((0, 0), ch, font=font)
            cw, chh = bb[2] - bb[0], bb[3] - bb[1]
            tx = (W - cw) // 2 - bb[0]
            ty = int(cy - chh / 2) - bb[1]
        except Exception:
            tx, ty = int(W * 0.3), int(cy - fs / 2)
        off = max(1, S // 2)
        d.text((tx + off, ty + off), ch, font=font, fill=darkred)
        d.text((tx, ty), ch, font=font, fill=red)
    # 底部朱印（略带磨损的印章感）
    sw = int(W * 0.155)
    sx = (W - sw) // 2 + rng.randint(-1, 1)
    sy = int(H * 0.822)
    if sy + sw > H - int(H * 0.022) - 2:
        sy = H - int(H * 0.022) - sw - 2
    d.rounded_rectangle([sx, sy, sx + sw, sy + sw], radius=max(2, sw // 7),
                        fill=(red[0], red[1], red[2], 238))
    sf = _charm_font(max(8, int(sw * 0.68)))
    seal_fg = (248, 230, 178, 255) if bright else (238, 216, 158, 255)
    try:
        bb = d.textbbox((0, 0), "吉", font=sf)
        d.text((sx + (sw - (bb[2] - bb[0])) // 2 - bb[0],
                sy + (sw - (bb[3] - bb[1])) // 2 - bb[1]),
               "吉", font=sf, fill=seal_fg)
    except Exception:
        pass
    # 印泥轻微磨损：在印章上点几粒纸色缺点
    try:
        for _ in range(max(4, sw // 4)):
            mx = rng.randint(sx + 1, max(sx + 2, sx + sw - 1))
            my = rng.randint(sy + 1, max(sy + 2, sy + sw - 1))
            d.point((mx, my), fill=(top_c[0], top_c[1], top_c[2], 150))
    except Exception:
        pass
    # 6) 墨迹干湿不匀（alpha 纹理）
    try:
        tw, th = max(3, W // 14), max(3, H // 14)
        tnoise = Image.new("L", (tw, th))
        tp = tnoise.load()
        for yy in range(th):
            for xx in range(tw):
                tp[xx, yy] = rng.randint(170, 255)
        tnoise = tnoise.resize((W, H), Image.BICUBIC)
        ink.putalpha(ImageChops.multiply(ink.getchannel("A"), tnoise))
    except Exception:
        pass
    # 7) 墨迹洇开一层 + 清晰墨层（像印泥/朱砂墨渗进纸纤维）
    try:
        bleed = ink.filter(ImageFilter.GaussianBlur(max(1.0, 0.75 * S)))
        ba = bleed.getchannel("A").point(lambda v: int(v * 0.34))
        bleed.putalpha(ba)
        im = Image.alpha_composite(paper_rgba, bleed)
    except Exception:
        im = paper_rgba
    im = Image.alpha_composite(im, ink)
    im.putalpha(mask)
    out = im.resize((int(w), int(h)), Image.LANCZOS)
    if abs(float(rot)) > 0.15:
        try:
            out = out.rotate(float(rot), resample=Image.BICUBIC, expand=True)
        except Exception:
            pass
    if len(_CHARM_PIL_CACHE) > 260:
        _CHARM_PIL_CACHE.clear()
    _CHARM_PIL_CACHE[key] = out
    return out


# ---------------------------------------------------------------- 设置面板皮肤（白天版 / 黑夜版 / 跟随系统版）
SKIN_OPTIONS = [
    ("auto", "跟随系统", "自动跟随 Windows 浅色 / 深色模式"),
    ("day", "白天版", "清爽蓝白 · 明亮通透"),
    ("night", "黑夜版", "鎏金暗夜 · 沉稳护眼"),
]
SKIN_PALETTES = {
    "day": {
        "mode": "day", "name": "白天版",
        "bg": "#f2f4f8", "panel": "#ffffff", "panel_alt": "#f4f6fa", "card": "#ffffff",
        "border": "#e2e6ee", "text": "#1d2433", "subtext": "#6d778a",
        "accent": "#3457c4", "accent_hover": "#2748ab", "accent_fg": "#ffffff", "accent_soft": "#e9eefb",
        "selected_bg": "#edf1fc", "selected_border": "#a8b8e4",
        "unselected_bg": "#f4f6fa", "unselected_border": "#e2e6ee",
        "entry_bg": "#ffffff", "danger": "#c94a4a", "success": "#2f9e74",
        "header_bg": "#f2f4f8", "header_fg": "#1d2433", "header_sub": "#7b8496",
        "swatches": ["#f2f4f8", "#3457c4", "#1d2433"],
    },
    "night": {
        "mode": "night", "name": "黑夜版",
        "bg": "#121419", "panel": "#1a1d24", "panel_alt": "#20242c", "card": "#1a1d24",
        "border": "#2b303b", "text": "#e9ecf2", "subtext": "#959dac",
        "accent": "#c8a66e", "accent_hover": "#d9bb89", "accent_fg": "#1c1509", "accent_soft": "#2a261f",
        "selected_bg": "#26231d", "selected_border": "#77664a",
        "unselected_bg": "#1e222a", "unselected_border": "#2b303b",
        "entry_bg": "#13161c", "danger": "#d97a7a", "success": "#5fbf9a",
        "header_bg": "#121419", "header_fg": "#f0eee9", "header_sub": "#8d95a4",
        "swatches": ["#121419", "#c8a66e", "#e9ecf2"],
    },
}


def system_prefers_dark():
    """Windows 浅色/深色模式：读注册表 AppsUseLightTheme；读不到时按时间兜底（19:00–06:59 视为夜间）。"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            val, _typ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return int(val) == 0
    except Exception:
        pass
    try:
        h = time.localtime().tm_hour
        return h < 7 or h >= 19
    except Exception:
        return False


def resolve_skin_mode(skin):
    if skin == "day":
        return "day"
    if skin == "night":
        return "night"
    return "night" if system_prefers_dark() else "day"


def skin_palette(skin):
    return SKIN_PALETTES[resolve_skin_mode(skin)]


def _hex_mix(c1, c2, t):
    try:
        a = c1.lstrip("#"); b = c2.lstrip("#")
        r1, g1, b1 = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
        r2, g2, b2 = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
        t = max(0.0, min(1.0, float(t)))
        return "#%02x%02x%02x" % (int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t))
    except Exception:
        return c1


def apply_round_window(win, radius=14):
    """让窗口四角呈圆角（Win11 用系统 DWM 圆角 + 阴影；旧系统用圆角窗口区域兜底）。"""
    try:
        win.update_idletasks()
        uid = win.winfo_id()
        u = ctypes.windll.user32
        hwnd = u.GetParent(uid) or uid
        try:
            pref = ctypes.c_int(2)   # DWMWCP_ROUND
            hr = ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
            if hr == 0:
                return
        except Exception:
            pass
        # 兜底圆角区域：必须用整个窗口的物理外框尺寸（GetWindowRect），
        # 不能用 Toplevel 的 winfo_width/height（那是客户区），否则底栏和右侧会被裁掉。
        class _RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        rc = _RECT()
        try:
            u.GetWindowRect(hwnd, ctypes.byref(rc))
        except Exception:
            rc.right = rc.left
        w = int(rc.right - rc.left) if rc.right > rc.left else max(10, win.winfo_width())
        h = int(rc.bottom - rc.top) if rc.bottom > rc.top else max(10, win.winfo_height())
        rgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, radius * 2, radius * 2)
        if rgn:
            u.SetWindowRgn(hwnd, rgn, True)
    except Exception:
        pass


def apply_settings_theme(dlg, pal):
    """把设置窗口里原本固定浅灰的 tk 控件 + ttk 控件统一换成当前皮肤色，并突出选中/未选中状态。"""
    style = ttk.Style(dlg)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    try:
        dlg.configure(bg=pal["bg"])
        dlg.option_add("*TCombobox*Listbox.background", pal["entry_bg"])
        dlg.option_add("*TCombobox*Listbox.foreground", pal["text"])
        dlg.option_add("*TCombobox*Listbox.selectBackground", pal["selected_bg"])
        dlg.option_add("*TCombobox*Listbox.selectForeground", pal["accent"])
        dlg.option_add("*TCombobox*Listbox.font", ("Microsoft YaHei UI", 9))
    except Exception:
        pass
    base_font = ("Microsoft YaHei UI", 9)
    bold_font = ("Microsoft YaHei UI", 9, "bold")
    try:
        style.theme_use("clam")
        style.configure(".", background=pal["bg"], foreground=pal["text"], fieldbackground=pal["entry_bg"],
                        bordercolor=pal["border"], darkcolor=pal["border"], lightcolor=pal["panel"],
                        troughcolor=pal["unselected_bg"], focuscolor=pal["accent"],
                        selectbackground=pal["selected_bg"], selectforeground=pal["text"], font=base_font)
        style.configure("TFrame", background=pal["bg"])
        style.configure("TLabel", background=pal["panel"], foreground=pal["text"], font=base_font)
        # 大厂风：分组卡片用干净的大圆角面板色块，不加生硬外框线；标题低饱和
        style.configure("TLabelframe", background=pal["panel"], foreground=pal["subtext"],
                        bordercolor=pal["panel"], lightcolor=pal["panel"], darkcolor=pal["panel"],
                        relief="flat", borderwidth=0, padding=(12, 6, 12, 10))
        style.configure("TLabelframe.Label", background=pal["bg"], foreground=pal["subtext"], font=bold_font)
        # 复选框：未选中=低对比底色；选中=皮肤强调色填充 + 对比色勾
        style.configure("TCheckbutton", background=pal["panel"], foreground=pal["text"], font=base_font,
                        indicatorbackground=pal["unselected_bg"], indicatorforeground=pal["accent"],
                        upperbordercolor=pal["border"], focuscolor=pal["panel"],
                        selectcolor=pal["accent"], padding=(2, 4))
        style.map("TCheckbutton",
                  background=[("active", pal["panel"]), ("pressed", pal["panel"])],
                  foreground=[("disabled", pal["subtext"]), ("active", pal["text"])],
                  selectcolor=[("selected", pal["accent"]), ("active", pal["accent_hover"])],
                  indicatorbackground=[("selected", pal["accent"]), ("pressed", pal["accent"])],
                  indicatorforeground=[("selected", pal["accent_fg"])])
        style.configure("TRadiobutton", background=pal["panel"], foreground=pal["text"], font=base_font,
                        indicatorbackground=pal["unselected_bg"], indicatorforeground=pal["accent_fg"],
                        upperbordercolor=pal["border"], focuscolor=pal["panel"],
                        selectcolor=pal["accent"], padding=(4, 3))
        style.map("TRadiobutton",
                  background=[("active", pal["selected_bg"])],
                  selectcolor=[("selected", pal["accent"])],
                  indicatorbackground=[("selected", pal["accent"])],
                  indicatorforeground=[("selected", pal["accent_fg"])])
        style.configure("TButton", background=pal["panel_alt"], foreground=pal["text"], font=base_font,
                        bordercolor=pal["border"], lightcolor=pal["panel"], darkcolor=pal["border"],
                        focuscolor=pal["accent"], padding=(11, 5), relief="flat")
        style.map("TButton",
                  background=[("active", pal["selected_bg"]), ("pressed", pal["accent_soft"])],
                  foreground=[("active", pal["accent"]), ("disabled", pal["subtext"])],
                  bordercolor=[("active", pal["accent"])])
        style.configure("Accent.TButton", background=pal["accent"], foreground=pal["accent_fg"],
                        bordercolor=pal["accent_hover"], lightcolor=pal["accent_hover"], darkcolor=pal["accent"],
                        font=bold_font, padding=(16, 6), relief="flat")
        style.map("Accent.TButton",
                  background=[("active", pal["accent_hover"]), ("pressed", pal["accent"])],
                  foreground=[("active", pal["accent_fg"])])
        style.configure("TEntry", fieldbackground=pal["entry_bg"], foreground=pal["text"],
                        insertcolor=pal["text"], bordercolor=pal["border"], lightcolor=pal["border"],
                        darkcolor=pal["border"], padding=4)
        style.map("TEntry", bordercolor=[("focus", pal["accent"])],
                  fieldbackground=[("readonly", pal["panel_alt"]), ("disabled", pal["panel_alt"])],
                  foreground=[("disabled", pal["subtext"])])
        style.configure("TCombobox", fieldbackground=pal["entry_bg"], background=pal["panel_alt"],
                        foreground=pal["text"], arrowcolor=pal["accent"], bordercolor=pal["border"],
                        lightcolor=pal["border"], darkcolor=pal["border"], padding=4)
        style.map("TCombobox",
                  fieldbackground=[("readonly", pal["entry_bg"]), ("disabled", pal["panel_alt"])],
                  foreground=[("disabled", pal["subtext"])],
                  selectbackground=[("readonly", pal["selected_bg"])],
                  selectforeground=[("readonly", pal["text"])],
                  bordercolor=[("focus", pal["accent"])])
        style.configure("TSpinbox", fieldbackground=pal["entry_bg"], background=pal["panel_alt"],
                        foreground=pal["text"], arrowcolor=pal["accent"], bordercolor=pal["border"],
                        lightcolor=pal["border"], darkcolor=pal["border"], padding=4)
        style.configure("TScale", background=pal["panel"], troughcolor=pal["unselected_bg"])
        style.map("TScale", background=[("active", pal["panel"])])
        style.configure("TScrollbar", background=pal["panel_alt"], troughcolor=pal["bg"],
                        bordercolor=pal["border"], arrowcolor=pal["text"], gripcount=0, relief="flat")
        style.map("TScrollbar", background=[("active", pal["accent_soft"])])
        style.configure("Treeview", background=pal["entry_bg"], fieldbackground=pal["entry_bg"],
                        foreground=pal["text"], bordercolor=pal["border"], rowheight=24)
        style.map("Treeview", background=[("selected", pal["selected_bg"])],
                  foreground=[("selected", pal["text"])])
        style.configure("Treeview.Heading", background=pal["panel_alt"], foreground=pal["accent"],
                        bordercolor=pal["border"], font=bold_font)
    except Exception:
        pass

    neutral_bg = {"#f2f2f2": "panel", "#ffffff": "panel", "#ececec": "panel_alt",
                  "#d6d6d6": "border", "#d5d5d5": "border", "#e9e9e9": "panel_alt"}
    neutral_fg = {"#777777": "subtext", "#9a9a9a": "subtext", "#8a8a8a": "subtext", "#555555": "subtext",
                  "#333333": "text", "#222222": "text", "#262626": "text", "#8a6d3b": "accent"}
    outer = set()
    try:
        for x in (getattr(dlg, "_legacy_outer", None) or []):
            outer.add(str(x))
    except Exception:
        pass
    for name in ("bottom", "wrap", "inner", "canvas"):
        w = getattr(dlg, name, None)
        if w is not None:
            outer.add(str(w))

    def walk(w):
        try:
            cls = w.winfo_class()
        except Exception:
            return
        try:
            cur_bg = str(w.cget("bg")).lower() if "bg" in w.keys() else None
        except Exception:
            cur_bg = None
        try:
            cur_fg = str(w.cget("fg")).lower() if "fg" in w.keys() else None
        except Exception:
            cur_fg = None
        if hasattr(w, "apply_theme"):
            try:
                w.apply_theme(pal)
            except Exception:
                pass
        try:
            if cls in ("Frame", "Labelframe"):
                role = "bg" if str(w) in outer else getattr(w, "_af_bg_role", None)
                if role is None and cur_bg in neutral_bg:
                    role = neutral_bg[cur_bg]
                if role in pal:
                    try:
                        w._af_bg_role = role
                    except Exception:
                        pass
                    w.configure(bg=pal[role])
                if "highlightbackground" in w.keys():
                    w.configure(highlightbackground=pal["border"])
            elif cls == "Canvas":
                if w is getattr(dlg, "canvas", None):
                    w.configure(bg=pal["bg"], highlightthickness=0)
            elif cls == "Label":
                role = getattr(w, "_af_bg_role", None)
                if role is None and cur_bg in neutral_bg:
                    try:
                        par = str(w.winfo_parent())
                    except Exception:
                        par = ""
                    role = "bg" if par in outer else neutral_bg[cur_bg]
                if role in pal:
                    try:
                        w._af_bg_role = role
                    except Exception:
                        pass
                    w.configure(bg=pal[role])
                fgrole = getattr(w, "_af_fg_role", None)
                if fgrole is None:
                    if cur_fg in neutral_fg:
                        fgrole = neutral_fg[cur_fg]
                    elif cur_fg == "#ffffff":
                        fgrole = "text"
                if fgrole in pal:
                    try:
                        w._af_fg_role = fgrole
                    except Exception:
                        pass
                    w.configure(fg=pal[fgrole])
                if "highlightbackground" in w.keys():
                    w.configure(highlightbackground=pal["border"])
            elif cls == "Listbox":
                w.configure(bg=pal["entry_bg"], fg=pal["text"], selectbackground=pal["selected_bg"],
                            selectforeground=pal["accent"], highlightbackground=pal["border"],
                            highlightcolor=pal["accent"], activestyle="none")
            elif cls == "Text":
                w.configure(bg=pal["entry_bg"], fg=pal["text"], insertbackground=pal["text"],
                            selectbackground=pal["selected_bg"], selectforeground=pal["text"])
            elif cls == "Checkbutton":
                w.configure(bg=pal["panel"], fg=pal["text"], activebackground=pal["selected_bg"],
                            activeforeground=pal["accent"], selectcolor=pal["selected_bg"])
        except Exception:
            pass
        try:
            for c in w.winfo_children():
                walk(c)
        except Exception:
            pass

    walk(dlg)


class ArtApp:
    def __init__(self):
        ensure_dirs()
        set_eco_priority()      # 低占用：进程优先级降到「低于正常」，不跟前台/游戏抢 CPU
        self.cfg = load_config()
        if _CONFIG_NEEDS_SAVE:
            try:
                save_config(self.cfg)
            except Exception:
                pass
        self.items = []
        self.pos = -1
        self.current = None
        self.current_base = None
        self.tk_img = None
        self.engine = None
        self.paused = bool(self.cfg.get("paused", False))
        self.pinned = False
        self.hovering = False
        self.hidden = False
        self.waiting_next = False
        self.load_started = time.time()
        self.loading_error_shown = False
        self.modal_open = False
        self.bar_visible = False
        self._mode = None
        self._press = None
        self._drag = None
        self._resize = None
        self._resize_draw_pending = False
        self._last_resize_draw = 0.0
        self._toast_after = None
        self._settings = None
        self._last_auto_error = 0.0
        self._ui_msgs = queue.Queue()
        # 壁纸点击手势：双击隐藏/显示左侧许愿符，连续三击触发上香仪式
        self._click_seq_count = 0
        self._click_seq_last = 0.0
        self._click_seq_job = None
        self._incense_active = False
        self._incense_job = None
        self._incense_img_id = None
        self._incense_start = 0.0
        self._incense_base_card = None
        self._incense_pic = None
        self._incense_b = 12
        self._incense_W = 0
        self._incense_H = 0
        # 图源专属特效（关公 · 青龙耀金）动画状态
        self.fx_active = False
        self.fx_items = []
        self.fx_particles = []
        self.fx_streams = []
        self.fx_stream_items = []
        self.fx_aura = None
        self.fx_glow_items = []
        self.fx_size = (0, 0)
        self._fx_boost = 0.0
        self.tray = None
        self._tray_ready = False
        self.last_advance = time.time()
        self.win_w = int(self.cfg["width"])
        self.win_h = int(self.cfg["height"])

        set_frame_glow(bool(self.cfg.get("frame_glow", True)))
        self.root = tk.Tk()
        self.root.title(APP_TITLE_FULL)
        self.root.overrideredirect(True)
        self.root.configure(bg="#101010")
        # 默认只贴在桌面上（不置顶），其他软件窗口可以遮住它；设置/右键里可开启“始终置顶于所有窗口之前”
        self.root.attributes("-topmost", bool(self.cfg.get("topmost", False)))
        self.root.attributes("-alpha", float(self.cfg.get("opacity", 0.97)))

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.wx, self.wy = self._parse_geometry(sw, sh)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.wx}+{self.wy}")
        self.root.update_idletasks()
        self.apply_round_region()

        self.canvas = tk.Canvas(self.root, width=self.win_w, height=self.win_h, bg="#101010",
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        # hover toolbar（按配置的快捷按钮动态生成）
        self.bar = None
        self.bar_visible = False
        self._action_btns = {}
        self._build_toolbar()

        self.toast_label = tk.Label(self.root, text="", bg="#1f1f1f", fg="#ffe9b0",
                                    font=("Microsoft YaHei UI", 9), padx=12, pady=5)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_hover_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-3>", self._on_menu)
        # 自定义快捷键：点击悬浮窗（画窗拿到键盘焦点）后，按键按“设置 → 自定义快捷键”的映射执行
        self.root.bind("<KeyPress>", self._on_key)
        self._bind_canvas_keys()

        self.overlay = None
        self.overlay_active = False
        self._pending_after = None
        self._showcase_cache = {}
        self._prewarm_done = set()
        set_autostart(bool(self.cfg.get("autostart", False)))
        self._start_tray()
        self.show_loading("正在准备画廊…", "名画、风景马上就来")
        self.engine = Engine(self.cfg)
        self.root.after(60, self._startup_load)
        self.root.after(120, self._tick)
        self.root.after(220, self._charm_init)
        self.root.after(4000, self._prewarm_showcase_next)
        self.root.after(900, self._prewarm_incense_assets)

    # ---------- 大屏特效图集预热：启动后每次空闲预载 1 套，点击换图时大屏特效零等待
    def _prewarm_showcase_next(self):
        try:
            # 省资源：启动只预热第 1 套（约 40MB），其余 9 套点播时按需加载；内存里最多留 2 套，旧的自动释放
            pre = list(GUANYU_ANIM_FILES)[:1]
            styles = [s for s in pre if s not in self._prewarm_done]
            if not styles:
                return
            self._prewarm_showcase(styles[0])
        except Exception:
            pass

    def _prewarm_showcase(self, style):
        try:
            cache = getattr(self, "_showcase_cache", None)
            if cache is None:
                cache = {}
                self._showcase_cache = cache
            name = GUANYU_ANIM_FILES.get(style)
            pth = asset_file(name) if name else None
            if not pth or not os.path.isfile(pth):
                return
            # 图集是固定像素的多帧长图，与显示器尺寸无关：同一份缓存副屏也能直接用
            key = ("anim_png_v5", style, os.path.normpath(str(pth)), os.path.getmtime(pth))
            if key not in cache:
                with Image.open(pth) as probe:
                    fw, total_h = probe.size
                fh = total_h // GUANYU_ANIM_FRAMES
                if fw > 0 and fh > 0:
                    photo = tk.PhotoImage(file=str(pth))
                    seq = [(i / max(1, GUANYU_ANIM_FRAMES - 1) * ShowcaseOverlay.ACTION_DUR, i)
                           for i in range(GUANYU_ANIM_FRAMES)]
                    cache[key] = ("png", photo, fw, fh, seq)
                    while len(cache) > 2:
                        cache.pop(next(iter(cache)))
            self._prewarm_done.add(style)
        except Exception:
            pass

    # ---------- geometry
    def _parse_geometry(self, sw, sh):
        geo = str(self.cfg.get("geometry") or "")
        rects = monitor_work_rects()
        m = re.match(r"^\+(-?\d+)\+(-?\d+)$", geo)
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            cx, cy = clamp_window_to_visible(x, y, self.win_w, self.win_h, rects)
            new_geo = f"+{cx}+{cy}"
            if new_geo != geo:
                # 旧位置落在多屏空隙里（或那块屏已拔掉）：立刻写回校正后的可见坐标，避免下次再跑丢
                self.cfg["geometry"] = new_geo
                try:
                    save_config(self.cfg)
                except Exception:
                    pass
            return cx, cy
        return default_window_position(self.win_w, self.win_h, rects)

    # ---------- topmost / shortcuts / sources
    def _apply_topmost(self):
        try:
            self.root.attributes("-topmost", bool(self.cfg.get("topmost", False)))
        except Exception:
            pass
        self._apply_aux_topmost()

    def _aux_topmost(self):
        """辅助小窗（许愿符、弹窗、已贴符、悬停按钮栏等）与悬浮窗使用同一套置顶规则。"""
        try:
            return bool(self.cfg.get("topmost", False))
        except Exception:
            return False

    def _apply_aux_topmost(self):
        on = self._aux_topmost()
        wins = [getattr(self, "_charm_tab_win", None), getattr(self, "_charm_tip", None),
                getattr(self, "_charm_panel", None), getattr(self, "_charm_fly", None),
                getattr(self, "bar_win", None), getattr(self, "_info_win", None)]
        try:
            wins += [e.get("win") for e in getattr(self, "_charm_attached", [])]
        except Exception:
            pass
        for w in wins:
            if w is None:
                continue
            try:
                if w.winfo_exists():
                    w.attributes("-topmost", on)
            except Exception:
                pass

    def _aux_lift(self, win):
        """只有悬浮窗本身置顶时，辅助小窗才跟着提到最前；否则不把许愿符抬到其他普通窗口前面。"""
        try:
            if win is not None and self._aux_topmost():
                win.lift()
        except Exception:
            pass

    def toggle_topmost(self, value=None):
        if value is None:
            value = not bool(self.cfg.get("topmost", False))
        self.cfg["topmost"] = bool(value)
        save_config(self.cfg)
        self._apply_topmost()
        try:
            self.update_toolbar_labels()
        except Exception:
            pass
        if self.cfg["topmost"]:
            self.toast("已开启：始终置顶于所有窗口之前", 1700)
        else:
            self.toast("已关闭置顶：只贴在桌面上，其他窗口可遮住", 1900)

    def _bind_canvas_keys(self):
        try:
            self.canvas.bind("<KeyPress>", self._on_key)
            self.canvas.focus_set()
        except Exception:
            pass

    @staticmethod
    def _norm_key(keysym: str) -> str:
        ks = str(keysym or "")
        low = ks.lower()
        if low in ("space", "spacebar"):
            return "Space"
        if low in ("left", "right", "up", "down"):
            return low.capitalize()
        if len(ks) == 1 and ks.isalpha():
            return ks.upper()
        return ks

    def _on_key(self, e):
        key = self._norm_key(getattr(e, "keysym", ""))
        if not key:
            return None
        sc = self.cfg.get("shortcuts") or {}
        action = None
        for act, k in sc.items():
            if k and k == key:
                action = act
                break
        if not action:
            return None
        self._run_action(action)
        return "break"

    def _run_action(self, action):
        try:
            if action == "prev":
                self.prev_image(announce=True)
            elif action == "next":
                self.next_image(announce=True)
            elif action == "source_prev":
                self.cycle_source(-1)
            elif action == "source_next":
                self.cycle_source(1)
            elif action == "pause":
                self.toggle_pause()
            elif action == "pin":
                self.toggle_pin()
            elif action == "wallpaper":
                self.set_wallpaper()
            elif action == "lock":
                self.toggle_lock()
            elif action == "hide":
                self.hide_window()
            elif action == "settings":
                self.open_settings()
            elif action == "text":
                self.toggle_hover_text()
        except Exception:
            pass

    def source_label(self, key=None):
        key = self.cfg.get("active_source", "all") if key is None else key
        for k, label in list_sources(self.cfg):
            if k == key:
                return label
        return "全部已启用图源（混合轮播）"

    def cycle_source(self, step: int):
        keys = [k for k, _ in list_sources(self.cfg)]
        if not keys:
            return
        cur = self.cfg.get("active_source", "all")
        if cur not in keys:
            cur = "all" if "all" in keys else keys[0]
        idx = (keys.index(cur) + step) % len(keys)
        self.set_active_source(keys[idx])

    def set_active_source(self, key: str, announce: bool = True):
        """切换当前播放的图源 / 文件夹（立刻重建图片流水线）。"""
        valid = [k for k, _ in list_sources(self.cfg)]
        if key not in valid:
            key = "all"
            if key not in valid and valid:
                key = valid[0]
        if key == self.cfg.get("active_source", "all") and self.engine is not None and announce:
            if announce:
                self.toast("当前就是：" + self.source_label(key), 1500)
            return
        self.cfg["active_source"] = key
        save_config(self.cfg)
        self.waiting_next = False
        if self.engine:
            self.engine.stop()
        self.engine = Engine(self.cfg)
        self.items = []
        self.pos = -1
        self.current = None
        self.current_base = None
        self.show_loading("正在切换图源…", self.source_label(key))
        self.root.after(60, self.next_image)
        if announce:
            self.toast("正在播放：" + self.source_label(key), 1800)
        self.update_toolbar_labels()

    def show_source_menu(self):
        """工具栏「图源」按钮：弹出当前可用的文件夹 / 在线图源，点一下即可切换播放。"""
        srcs = list_sources(self.cfg)
        m = tk.Menu(self.root, tearoff=0, font=("Microsoft YaHei UI", 9))
        if not srcs:
            m.add_command(label="还没有启用的图源（请在设置里添加文件夹或勾选在线图源）", state="disabled")
            m.add_separator()
            m.add_command(label="打开设置…", command=self.open_settings)
        else:
            cur = self.cfg.get("active_source", "all")
            var = tk.StringVar(value=cur)
            self._menu_source_var = var
            for k, label in srcs:
                m.add_radiobutton(label=label, value=k, variable=var,
                                  command=lambda kk=k: self.set_active_source(kk))
            m.add_separator()
            m.add_command(label="下一个图源 / 文件夹", command=lambda: self.cycle_source(1))
            m.add_command(label="上一个图源 / 文件夹", command=lambda: self.cycle_source(-1))
            m.add_separator()
            m.add_command(label="管理图源（设置）…", command=self.open_settings)
        try:
            x = self.root.winfo_pointerx()
            y = self.root.winfo_pointery()
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def apply_round_region(self):
        if sys.platform != "win32":
            return
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            rgn = gdi32.CreateRoundRectRgn(0, 0, self.win_w + 1, self.win_h + 1, 16, 16)
            user32.SetWindowRgn(hwnd, rgn, True)
        except Exception:
            pass

    def save_geometry(self):
        # 只保存窗口位置；宽高作为基准尺寸由设置/手动缩放维护（自动比例时不覆盖）
        self.cfg["geometry"] = f"+{self.wx}+{self.wy}"
        save_config(self.cfg)

    # ---------- rendering
    def _current_frame(self):
        style = self.cfg.get("frame", "painting")
        if style not in FRAME_NAMES:
            style = "painting"
        # 图源专属特效：播放「霸气关公」图源时自动套用「关公 · 青龙耀金」边框（可在设置/右键关闭）
        if bool(self.cfg.get("theme_fx", True)) and item_theme(getattr(self, "current", None)) == THEME_GUANYU:
            return THEME_GUANYU
        return style

    def _frame_b(self, W=None, H=None):
        """当前应使用的边框厚度：cfg["frame_fixed"]>0 时固定不变，否则按窗口大小自动计算。"""
        W = self.win_w if W is None else W
        H = self.win_h if H is None else H
        return frame_width_fixed(self._current_frame(), W, H, self.cfg.get("frame_fixed", 0))

    def render_loading(self, text="正在加载图片…", sub=""):
        if getattr(self, "_incense_active", False):
            self._cancel_incense_ritual()
        W, H = max(80, self.win_w), max(60, self.win_h)
        style = self._current_frame()
        b = self._frame_b(W, H)
        iw, ih = max(40, W - 2 * b), max(40, H - 2 * b)
        pic = Image.new("RGB", (iw, ih), (18, 18, 20))
        d = ImageDraw.Draw(pic)
        for y in range(ih):
            c = int(17 + 9 * (y / max(1, ih)))
            d.line([(0, y), (iw, y)], fill=(c, c, c + 2))
        f1 = get_font(max(12, int(ih * 0.060)), True)
        d.text((iw / 2, ih / 2 - 8), text, font=f1, fill=(232, 228, 220), anchor="mm")
        if sub:
            f2 = get_font(max(9, int(ih * 0.040)))
            d.text((iw / 2, ih / 2 + int(ih * 0.080) + 4), sub, font=f2, fill=(150, 148, 145), anchor="mm")
        card = Image.new("RGB", (W, H), (14, 14, 14))
        card.paste(pic, (b, b))
        card = draw_frame(card, style, b)
        self.tk_img = ImageTk.PhotoImage(card)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)
        self._fx_sync()

    def show_loading(self, text="正在加载图片…", sub=""):
        self.render_loading(text, sub)
        self.load_started = time.time()
        self.loading_error_shown = False

    def render(self):
        if getattr(self, "_incense_active", False):
            self._cancel_incense_ritual()
        base = self.current_base
        if base is None:
            return
        W, H = max(80, self.win_w), max(60, self.win_h)
        style = self._current_frame()
        b = self._frame_b(W, H)
        iw, ih = max(40, W - 2 * b), max(40, H - 2 * b)
        click_wall = bool(self.cfg.get("click_to_wallpaper", False))
        hint = "单击设为壁纸" if click_wall else "悬停点「设为壁纸」"
        show_text = bool(self.cfg.get("show_label", False)) or (
            self.hovering and bool(self.cfg.get("hover_show_label", False)))
        pic = compose_picture(base, self.current, iw, ih, self.cfg.get("fit", "cover"), show_text, hint)
        card = Image.new("RGB", (W, H), (14, 14, 14))
        card.paste(pic, (b, b))
        card = draw_frame(card, style, b)
        self.tk_img = ImageTk.PhotoImage(card)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)
        self._fx_sync()

# ---------- 壁纸连续点 3 次：上香祈福仪式（约 7.0 秒：双手持香敬拜两次 → 插入香炉 → 停顿 → 三支香错峰烧完、烟随风散 → 香炉慢慢淡出）
    def _play_sfx(self, path):
        try:
            import winsound
            winsound.PlaySound(str(path),
                               winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def _prewarm_incense_assets(self):
        """启动后在后台预解码两张透明素材，首次三击上香时不用等 PNG 解码。"""
        def _worker():
            try:
                self._incense_raw_asset("ritual_hands.png", (0, 0, 1254, 1661))
                self._incense_raw_asset("ritual_censer.png", (160, 320, 1370, 1350))
            except Exception:
                pass
        try:
            threading.Thread(target=_worker, daemon=True).start()
        except Exception:
            pass

    def _incense_raw_asset(self, name, box):
        cache = getattr(self, "_incense_raw_cache", None)
        if cache is None:
            cache = {}
            self._incense_raw_cache = cache
        if name not in cache:
            p = asset_file(name)
            if p is None:
                raise FileNotFoundError(name)
            im = Image.open(p).convert("RGBA").crop(box)
            cache[name] = im
        return cache[name]

    def _incense_style_sprite(self, style, gap, wpx, length):
        """按设置里选的香型程序化绘制三支竖直香束（3 倍超采样）。
        持香、插炉、燃烧全部共用同一张香束，保证拜的时候和烧的时候是同一种香。"""
        S = 3
        pad = 6
        w_px = max(20, int(math.ceil(2.0 * gap + wpx + 2.0 * pad)))
        h_px = max(28, int(math.ceil(length + 2.0 * pad)))
        hi = Image.new("RGBA", (w_px * S, h_px * S), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hi, "RGBA")
        cxm = w_px * 0.5 * S
        y0 = pad * S
        y1 = (pad + length) * S
        L = max(1.0, y1 - y0)
        bw = max(2.0, wpx * S)
        kind = style["id"]

        palettes = {
            "suya": ((205, 168, 120), (238, 214, 172), (152, 112, 70), (132, 94, 56)),
            "hongjin": ((178, 36, 28), (232, 92, 66), (102, 14, 12), (244, 206, 112)),
            "baitan": ((232, 222, 202), (255, 250, 238), (162, 146, 122), (206, 174, 102)),
            "chenxiang": ((82, 50, 32), (128, 88, 58), (46, 28, 18), (208, 176, 116)),
            "zitan": ((78, 36, 62), (146, 82, 112), (38, 16, 30), (238, 188, 98)),
            "longwen": ((152, 24, 18), (224, 66, 42), (82, 8, 8), (248, 196, 84)),
            "liujin": ((202, 146, 58), (252, 220, 134), (124, 78, 22), (255, 240, 192)),
        }
        base, hi_c, edge, gold = palettes.get(kind, palettes["hongjin"])

        def band(xc, f0, f1, col, alpha=255, inset=0.53):
            ya = y0 + L * f0
            yb = y0 + L * max(f1, f0 + 0.004)
            hd.rounded_rectangle((xc - bw * inset, ya, xc + bw * inset, yb),
                                 radius=max(1.0, bw * 0.18),
                                 fill=(col[0], col[1], col[2], alpha))

        for k in range(3):
            xc = cxm + (k - 1) * gap * S
            # 圆柱香身：底色 + 两侧暗边 + 中间高光
            hd.rounded_rectangle((xc - bw * 0.5, y0, xc + bw * 0.5, y1),
                                 radius=max(1.5, bw * 0.42), fill=(base[0], base[1], base[2], 255))
            hd.rounded_rectangle((xc - bw * 0.5, y0, xc - bw * 0.28, y1),
                                 radius=max(1.0, bw * 0.14), fill=(edge[0], edge[1], edge[2], 185))
            hd.rounded_rectangle((xc - bw * 0.18, y0, xc + bw * 0.12, y1),
                                 radius=max(1.0, bw * 0.10), fill=(hi_c[0], hi_c[1], hi_c[2], 210))
            hd.rounded_rectangle((xc + bw * 0.28, y0, xc + bw * 0.5, y1),
                                 radius=max(1.0, bw * 0.12), fill=(edge[0], edge[1], edge[2], 120))

            if kind == "suya":
                for f in (0.08, 0.24, 0.40, 0.56, 0.72, 0.88):
                    band(xc, f, f + 0.006, (156, 116, 72), 150, 0.50)
                band(xc, 0.0, 0.018, (126, 90, 54), 235)
                band(xc, 0.972, 1.0, (120, 86, 52), 240)
            elif kind == "hongjin":
                band(xc, 0.0, 0.032, gold, 255)
                band(xc, 0.14, 0.165, gold, 240)
                band(xc, 0.78, 0.805, gold, 240)
                band(xc, 0.958, 1.0, gold, 250)
                for f in (0.25, 0.36, 0.47, 0.58, 0.68, 0.88):
                    yc = y0 + L * f
                    dx = bw * 0.30
                    dy = max(2.0, L * 0.011)
                    hd.polygon([(xc, yc - dy), (xc + dx, yc), (xc, yc + dy), (xc - dx, yc)],
                               fill=(255, 227, 150, 235))
            elif kind == "baitan":
                band(xc, 0.0, 0.030, gold, 255)
                band(xc, 0.18, 0.192, gold, 230)
                band(xc, 0.64, 0.652, gold, 230)
                band(xc, 0.970, 1.0, gold, 250)
                for f in (0.10, 0.30, 0.41, 0.52, 0.74, 0.86):
                    yc = y0 + L * f
                    dx = bw * 0.27
                    dy = max(2.0, L * 0.010)
                    hd.polygon([(xc, yc - dy), (xc + dx, yc), (xc, yc + dy), (xc - dx, yc)],
                               fill=(214, 178, 104, 235))
            elif kind == "chenxiang":
                band(xc, 0.0, 0.024, gold, 240)
                band(xc, 0.17, 0.182, gold, 225)
                band(xc, 0.61, 0.622, gold, 225)
                band(xc, 0.968, 1.0, (52, 32, 20), 245)
                # 油润木纹细线
                for f in (0.27, 0.36, 0.45, 0.52, 0.72, 0.80):
                    band(xc, f, f + 0.006, (150, 108, 72), 95, 0.34)
            elif kind == "zitan":
                band(xc, 0.0, 0.040, gold, 255)
                band(xc, 0.052, 0.068, gold, 225)
                band(xc, 0.960, 1.0, gold, 255)
                for f in (0.14, 0.24, 0.34, 0.44, 0.54, 0.64, 0.74, 0.84, 0.92):
                    band(xc, f, f + 0.010, gold, 215, 0.52)
                hd.line([(xc, y0 + L * 0.09), (xc, y0 + L * 0.95)],
                        fill=(255, 206, 132, 95), width=max(1, int(bw * 0.09)))
            elif kind == "longwen":
                band(xc, 0.0, 0.045, gold, 255)
                band(xc, 0.062, 0.085, gold, 245)
                band(xc, 0.952, 1.0, gold, 255)
                # 盘龙金鳞：沿香身连续 V 形金纹
                lw = max(2, int(bw * 0.17))
                f = 0.14
                while f < 0.90:
                    yc = y0 + L * f
                    dy = max(3.0, L * 0.022)
                    pts = [(xc - bw * 0.40, yc), (xc, yc + dy), (xc + bw * 0.40, yc)]
                    hd.line(pts, fill=(250, 202, 92, 235), width=lw, joint="curve")
                    f += 0.068
                hd.line([(xc, y0 + L * 0.10), (xc, y0 + L * 0.94)],
                        fill=(255, 226, 148, 110), width=max(1, int(bw * 0.10)))
            elif kind == "liujin":
                band(xc, 0.0, 0.038, (255, 244, 208), 255)
                band(xc, 0.275, 0.300, (60, 158, 120), 255)
                band(xc, 0.312, 0.326, (142, 224, 186), 245)
                band(xc, 0.962, 1.0, gold, 255)
                for f in (0.11, 0.20, 0.42, 0.52, 0.63, 0.74, 0.86):
                    yc = y0 + L * f
                    dx = bw * 0.28
                    dy = max(2.0, L * 0.010)
                    hd.polygon([(xc, yc - dy), (xc + dx, yc), (xc, yc + dy), (xc - dx, yc)],
                               fill=(255, 246, 214, 235))
                # 香顶翠玉珠
                pr = max(2.5, bw * 0.66)
                hd.ellipse((xc - pr, y0 - pr * 0.35, xc + pr, y0 + pr * 1.35),
                           fill=(248, 242, 222, 255))
                hd.ellipse((xc - pr * 0.42, y0 - pr * 0.10, xc + pr * 0.08, y0 + pr * 0.50),
                           fill=(255, 255, 250, 240))
        return hi.resize((w_px, h_px), Image.LANCZOS)

    def _cancel_incense_ritual(self):
        was_active = bool(getattr(self, "_incense_active", False))
        try:
            if getattr(self, "_incense_job", None):
                try:
                    self.root.after_cancel(self._incense_job)
                except Exception:
                    pass
            self._incense_job = None
        except Exception:
            pass
        self._incense_active = False
        self._incense_img_id = None
        self._incense_base_card = None
        self._incense_pic = None
        self._incense_plan = None
        if was_active:
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass

    def _finish_incense_ritual(self):
        try:
            if getattr(self, "_incense_job", None):
                try:
                    self.root.after_cancel(self._incense_job)
                except Exception:
                    pass
        except Exception:
            pass
        self._incense_active = False
        self._incense_job = None
        self._incense_img_id = None
        self._incense_base_card = None
        self._incense_pic = None
        self._incense_plan = None
        try:
            self.render()
        except Exception:
            pass
        try:
            msg = random.choice(INCENSE_BLESSINGS)
            tries = 0
            while msg == getattr(self, "_incense_last_blessing", None) and tries < 5:
                msg = random.choice(INCENSE_BLESSINGS)
                tries += 1
            self._incense_last_blessing = msg
            self.toast(msg, 2200)
        except Exception:
            pass

    def _build_incense_plan(self, W, H, b, incense_type="hongjin"):
        """准备上香仪式要用的几何布局、缩放素材与烟团出生点（按香型缓存复用）。"""
        cache = getattr(self, "_incense_plan_cache", None)
        if cache is None:
            cache = {}
            self._incense_plan_cache = cache
        inc = normalize_incense_type(incense_type)
        key = (int(W), int(H), int(b), inc)
        if key in cache:
            return cache[key]
        style = get_incense_style(inc)
        s = max(0.55, min(2.3, min(W, H) / 420.0))
        cx = W / 2.0
        # 青铜香炉放在画面底部内缘
        cw = max(84.0, 122.0 * s)
        ch = cw * 1030.0 / 1210.0
        c_left = cx - cw * 0.5
        c_bottom = H - b - max(2.0, 3.0 * s)
        c_top = c_bottom - ch
        rim_y = c_top + (100.0 / 1030.0) * ch
        # 双手合握三支香：十指弯曲包住香束、双拇指压住香杆，香从指间竖直伸出
        hand_h = max(205.0, min(355.0, H * 0.62))
        hand_w = hand_h * (1254.0 / 1661.0)
        hand_wpx = max(1, int(round(hand_w)))
        hand_hpx = max(1, int(round(hand_h)))
        # 手整体再往下沉一点，只露出手掌和少量袖口，不必把整个手都完整露出来
        sink = hand_h * 0.18
        home_bottom = H - b - max(2.0, 2.0 * s) + sink
        hand_left0 = cx - hand_w * 0.5
        hand_top0 = home_bottom - hand_h
        grip_frac = 0.50
        grip_y_home = hand_top0 + grip_frac * hand_h
        drop_ins = max(14.0, rim_y + 2.0 * s - grip_y_home)
        grip_y_fixed = grip_y_home + drop_ins
        ws = hand_h / 245.0
        gap = style["gap"] * ws
        wpx = style["w"] * ws
        max_len = max(48.0, grip_y_home - (b + 10.0 * s))
        stick_len = min((grip_frac + 0.40) * hand_h * style["len"], max_len)
        bundle = self._incense_style_sprite(style, gap, wpx, stick_len)
        pad = 6

        raw_hands = self._incense_raw_asset("ritual_hands.png", (0, 0, 1254, 1661))
        raw_censer = self._incense_raw_asset("ritual_censer.png", (160, 320, 1370, 1350))
        hand_img = raw_hands.resize((hand_wpx, hand_hpx), Image.LANCZOS)
        censer_img = raw_censer.resize((max(1, int(round(cw))), max(1, int(round(ch)))), Image.LANCZOS)

        # 关键时间节点（秒）；三支香的具体燃烧结束时间每次随机，在 _make_incense_ritual_plan 里生成
        B1 = (0.50, 0.82, 1.14)      # 第一次：手与香一起往前敬拜一下
        B2 = (1.28, 1.64, 2.02)      # 第二次：端正地往前拜一下
        DROP = (2.08, 2.58)          # 插到下方香炉
        OUT = (2.58, 3.02)           # 双手离开
        BURN_START = 3.45            # 插炉后停顿约 0.45 秒再开始燃烧
        CENSER_OUT = (5.50, 6.75)

        plan = {
            "W": W, "H": H, "b": int(b), "s": s, "cx": cx,
            "incense_type": inc, "style": style, "style_name": style["name"],
            "censer_img": censer_img, "c_left": c_left, "c_top": c_top, "cw": cw, "ch": ch,
            "rim_y": rim_y,
            "hand_img": hand_img, "hand_left0": hand_left0, "hand_top0": hand_top0,
            "hand_h": hand_h, "hand_w": hand_w,
            "bundle": bundle, "bundle_pad": pad, "bundle_gap": gap, "bundle_w": wpx,
            "stick_len": stick_len, "grip_y_home": grip_y_home, "grip_y_fixed": grip_y_fixed,
            "drop_ins": drop_ins, "B1": B1, "B2": B2, "DROP": DROP, "OUT": OUT,
            "BURN_START": BURN_START, "BURN": (BURN_START, 5.25), "CENSER_OUT": CENSER_OUT,
            "SMOKE_FADE": (6.02, 6.76), "puffs": [], "puff_life": 1.65,
        }
        if len(cache) > 4:
            cache.clear()
        cache[key] = plan
        return plan

    def _make_incense_ritual_plan(self, base):
        """每次三击上香时生成一份随机燃烧方案：两根烧得快一些、一根烧得慢一些，
        三支香错峰烧完、但最终结束时间相差不太远；并据此生成每支香的烟团出生点。"""
        plan = dict(base)
        s = plan["s"]
        cx = plan["cx"]
        gap = plan["bundle_gap"]
        rim_y = plan["rim_y"]
        stick_len = plan["stick_len"]
        grip_home = plan["grip_y_home"]
        grip_fixed = plan["grip_y_fixed"]
        drop_ins = plan["drop_ins"]
        B1, B2, DROP, OUT = plan["B1"], plan["B2"], plan["DROP"], plan["OUT"]
        burn_start = float(plan.get("BURN_START", 3.45))

        # 三支香的结束时间：一慢、一中、一快，随机分配给左/中/右；最慢与最快相差约 0.5～0.6 秒
        slow_end = random.uniform(5.20, 5.27)
        mid_end = slow_end - random.uniform(0.26, 0.32)
        fast_end = mid_end - random.uniform(0.20, 0.26)
        ends = [slow_end, mid_end, fast_end]
        random.shuffle(ends)
        sched = []
        for k in range(3):
            st = burn_start + random.uniform(0.0, 0.10)
            du = max(0.80, float(ends[k]) - st)
            ph = random.uniform(0.0, math.tau)
            sched.append((st, du, ph))
        burn_end = max(st + du for st, du, _ph in sched)

        def _b1(tb):
            return _smoothstep(B1[0], B1[1], tb) * (1.0 - _smoothstep(B1[1] + 0.04, B1[2], tb))

        def _b2(tb):
            return _smoothstep(B2[0], B2[1], tb) * (1.0 - _smoothstep(B2[1] + 0.04, B2[2], tb))

        def _burn_len(tb, k):
            st, du, ph = sched[k]
            if tb <= st:
                return stick_len
            if tb >= st + du:
                return 0.0
            p = (tb - st) / du
            e = _smoothstep(0.0, 1.0, p)
            # 每支香自身的燃烧快慢起伏：中段快一点、首尾慢一点，彼此相位不同，烧起来有层次
            e += 0.035 * math.sin(p * math.pi * 2.0 + ph) * math.sin(math.pi * p)
            e = max(0.0, min(1.0, e))
            return stick_len * (1.0 - e)

        # 烟团出生点：进场起从每支香的香头持续冒烟；插炉后停顿期间保持不变；燃烧时从各自燃点冒出
        puffs = []
        for j in range(3):
            xoff = (j - 1) * gap
            tb = 0.30 + j * 0.04
            while tb < burn_end - 0.01:
                if tb < DROP[1]:
                    enter_b = 1.0 - _smoothstep(0.0, 0.45, tb)
                    b1_b = _b1(tb)
                    b2_b = _b2(tb)
                    drop_b = drop_ins * _smoothstep(DROP[0], DROP[1], tb)
                    grip = grip_home + 18.0 * s * enter_b + 14.0 * s * b1_b + 28.0 * s * b2_b + drop_b
                    stick_now = stick_len
                else:
                    grip = grip_fixed
                    stick_now = _burn_len(tb, j)
                if stick_now > 0.04:
                    puffs.append((float(tb), float(cx + xoff), float(grip - stick_now),
                                  float(j * 1.7 + tb * 2.13), 1.0))
                tb += 0.036 if tb < burn_start else 0.026
        # 香炉口几缕余烟
        tb = burn_end - 0.10
        while tb < burn_end + 0.55:
            puffs.append((float(tb), float(cx + math.sin(tb * 7.0) * 3.0 * s), float(rim_y - 2.0 * s),
                          float(9.0 + tb * 2.3), 0.55))
            tb += 0.085

        plan["burn_sched"] = sched
        plan["burn_ends"] = [st + du for st, du, _ph in sched]
        plan["BURN"] = (burn_start, burn_end)
        plan["CENSER_OUT"] = (burn_end + 0.22, burn_end + 1.46)
        plan["SMOKE_FADE"] = (burn_end + 0.78, burn_end + 1.50)
        plan["puffs"] = puffs
        return plan

    def _play_incense_ritual(self):
        """连续点壁纸 3 次：双手持香（已点燃）→ 手与香一起拜两下 → 插入香炉、双手离开 → 停顿 → 三支香错峰烧完 → 烟随风散，香炉慢慢淡出。"""
        try:
            if bool(getattr(self, "hidden", False)) or bool(getattr(self, "overlay_active", False)):
                return
            if self.current_base is None:
                return
            self._cancel_incense_ritual()
            W, H = max(80, self.win_w), max(60, self.win_h)
            style = self._current_frame()
            b = self._frame_b(W, H)
            iw, ih = max(40, W - 2 * b), max(40, H - 2 * b)
            click_wall = bool(self.cfg.get("click_to_wallpaper", False))
            hint = "单击设为壁纸" if click_wall else "悬停点「设为壁纸」"
            show_text = bool(self.cfg.get("show_label", False)) or (
                self.hovering and bool(self.cfg.get("hover_show_label", False)))
            pic = compose_picture(self.current_base, self.current, iw, ih,
                                  self.cfg.get("fit", "cover"), show_text, hint)
            card = Image.new("RGB", (W, H), (14, 14, 14))
            card.paste(pic, (b, b))
            card = draw_frame(card, style, b)
            self._incense_pic = pic
            self._incense_style = style
            self._incense_b = int(b)
            self._incense_W, self._incense_H = W, H
            self._incense_base_card = card
            inc = normalize_incense_type(self.cfg.get("incense_type", "hongjin"))
            self._incense_plan = self._make_incense_ritual_plan(
                self._build_incense_plan(W, H, int(b), inc))
            self._incense_start = time.time()
            self._incense_active = True
            self._incense_img_id = None
            sfx_path = asset_file("sfx_incense_ritual.wav")
            if sfx_path is not None:
                self._play_sfx(sfx_path)
            self._incense_frame()
        except Exception:
            self._cancel_incense_ritual()
            try:
                self.render()
            except Exception:
                pass

    def _incense_frame(self):
        if not bool(getattr(self, "_incense_active", False)):
            return
        elapsed = max(0.0, time.time() - float(getattr(self, "_incense_start", time.time())))
        u = max(0.0, min(1.0, elapsed / float(INCENSE_RITUAL_TOTAL)))
        try:
            card = self._render_incense_frame(u)
            ph = ImageTk.PhotoImage(card)
            self.tk_img = ph
            if self._incense_img_id is None:
                self.canvas.delete("all")
                self._incense_img_id = self.canvas.create_image(0, 0, anchor="nw", image=ph, tags="ritual")
            else:
                self.canvas.itemconfigure(self._incense_img_id, image=ph)
                try:
                    self.canvas.tag_lower(self._incense_img_id)
                except Exception:
                    pass
        except Exception:
            self._finish_incense_ritual()
            return
        if u >= 0.999:
            self._finish_incense_ritual()
        else:
            try:
                self._incense_job = self.root.after(20, self._incense_frame)
            except Exception:
                self._finish_incense_ritual()

    def _render_incense_frame(self, u):
        base = self._incense_base_card
        if base is None:
            return Image.new("RGB", (max(80, self.win_w), max(60, self.win_h)), (14, 14, 14))
        plan = getattr(self, "_incense_plan", None)
        if not plan:
            return base.copy()
        W, H = base.size
        s = plan["s"]
        b = plan["b"]
        cx = plan["cx"]
        u = max(0.0, min(1.0, float(u)))
        t = u * float(INCENSE_RITUAL_TOTAL)
        B1, B2, DROP, OUT, BURN, CENSER_OUT = (
            plan["B1"], plan["B2"], plan["DROP"], plan["OUT"], plan["BURN"], plan["CENSER_OUT"])
        SMOKE_FADE = plan.get("SMOKE_FADE", (6.02, 6.76))
        burn_sched = plan.get("burn_sched") or []

        b1 = _smoothstep(B1[0], B1[1], t) * (1.0 - _smoothstep(B1[1] + 0.04, B1[2], t))
        b2 = _smoothstep(B2[0], B2[1], t) * (1.0 - _smoothstep(B2[1] + 0.04, B2[2], t))
        bow = max(b1, b2)
        bow_rush = (math.exp(-((t - B1[1]) / 0.16) ** 2)
                    + 0.95 * math.exp(-((t - B2[1]) / 0.18) ** 2))
        burn_e = _smoothstep(BURN[0], BURN[0] + 0.22, t) * (1.0 - _smoothstep(BURN[1], BURN[1] + 0.35, t))
        pulse = 0.80 + 0.20 * math.sin((t * 2.6 + 0.15) * math.pi)
        aura_env = _smoothstep(0.05, 0.50, t) * (1.0 - _smoothstep(CENSER_OUT[0] + 0.42, CENSER_OUT[1], t))
        aura = aura_env * (0.40 + 0.14 * pulse + 0.26 * bow + 0.20 * burn_e) + 0.28 * bow_rush

        rim_y = plan["rim_y"]
        cw = plan["cw"]
        hand_h = plan["hand_h"]
        hand_left0 = plan["hand_left0"]
        hand_top0 = plan["hand_top0"]
        stick_len = plan["stick_len"]
        grip_y_home = plan["grip_y_home"]
        grip_y_fixed = plan["grip_y_fixed"]
        drop_ins = plan["drop_ins"]
        gap = plan["bundle_gap"]
        bundle = plan["bundle"]
        pad = plan["bundle_pad"]

        canvas = base.copy()  # RGB：半透明光效直接 alpha 混合到画面，速度更快
        d = ImageDraw.Draw(canvas, "RGBA")

        def paste_sprite(src, x, y, alpha=1.0, clip=None):
            if alpha <= 0.002:
                return
            x = int(round(x))
            y = int(round(y))
            x_min, y_min, x_max, y_max = (0, 0, canvas.width, canvas.height)
            if clip is not None:
                x_min = max(x_min, int(clip[0])); y_min = max(y_min, int(clip[1]))
                x_max = min(x_max, int(clip[2])); y_max = min(y_max, int(clip[3]))
            if x_max <= x_min or y_max <= y_min:
                return
            # 先把目标区域裁剪到允许范围（如画框内缘），再取源图对应区域
            sx0 = max(0, x_min - x)
            sy0 = max(0, y_min - y)
            dx0 = max(x_min, x)
            dy0 = max(y_min, y)
            w = min(src.width - sx0, x_max - dx0)
            h = min(src.height - sy0, y_max - dy0)
            if w <= 0 or h <= 0:
                return
            if sx0 or sy0 or w != src.width or h != src.height:
                part = src.crop((sx0, sy0, sx0 + w, sy0 + h))
            else:
                part = src
            if alpha < 0.999:
                part = part.copy()
                part.putalpha(part.getchannel("A").point(lambda v: int(v * max(0.0, min(1.0, alpha)))))
            canvas.paste(part, (dx0, dy0), part)

        def soft_dot(x, y, r, col, a, squash=1.0):
            """不用高斯模糊的柔和光点：三层同心半透明椭圆叠出光晕。"""
            if a <= 0.5 or r <= 0.2:
                return
            a = max(0.0, min(255.0, a))
            r1 = r * 1.85
            d.ellipse((x - r1, y - r1 * squash, x + r1, y + r1 * squash), fill=(col[0], col[1], col[2], int(a * 0.26)))
            d.ellipse((x - r, y - r * squash, x + r, y + r * squash), fill=(col[0], col[1], col[2], int(a * 0.55)))
            r2 = r * 0.50
            d.ellipse((x - r2, y - r2 * squash, x + r2, y + r2 * squash), fill=(col[0], col[1], col[2], int(a * 0.85)))

        # 1) 上方洒下的金色灵光光柱（拜礼与香火旺盛时更明显）
        origin_y = b + (H - 2 * b) * 0.07
        ray_alpha = int(max(0, min(255, 21 * aura + 26 * bow_rush)))
        if ray_alpha > 0:
            for k in range(-4, 5):
                xb = cx + k * W * 0.145
                wd = W * (0.055 + 0.010 * (abs(k) % 2))
                d.polygon([(cx - 4 * s, origin_y), (xb, H), (xb + wd, H)],
                          fill=(255, 226, 156, ray_alpha))

        # 2) 金色光晕与画面内缘反光
        halo_cy = rim_y - hand_h * 0.36
        if aura > 0.012:
            for k in range(10, 0, -1):
                rx = (8.0 + k * 6.2) * s
                aa = int(max(0, min(120, (1.5 + 0.62 * k) * aura)))
                if aa > 0:
                    d.ellipse((cx - rx, halo_cy - rx * 0.88, cx + rx, halo_cy + rx * 0.88),
                              fill=(255, 180, 70, aa))

        # 两次拜礼各荡开一圈淡金涟漪
        for (peak, tau0) in ((B1[1], 0.72), (B2[1], 0.86)):
            tau = t - (peak - 0.30)
            if 0.0 <= tau <= tau0:
                q = tau / tau0
                rr = (30.0 + 100.0 * q) * s * (1.0 if peak == B1[1] else 1.12)
                ra = int(max(0, min(255, 132 * (1.0 - q) * aura_env)))
                rw = max(2, int(3.2 * s))
                d.ellipse((cx - rr, halo_cy - rr * 0.62, cx + rr, halo_cy + rr * 0.62),
                          outline=(255, 223, 142, ra), width=rw)
                d.ellipse((cx - rr * 0.86, halo_cy - rr * 0.53, cx + rr * 0.86, halo_cy + rr * 0.53),
                          outline=(255, 240, 196, int(ra * 0.45)), width=max(1, rw // 2))

        rim_a = int(max(0, min(255, (85 * aura_env + 120 * bow * aura_env + 65 * bow_rush + 46 * burn_e)
                                 * (0.72 + 0.28 * pulse))))
        pad_r = b + max(2, int(2.5 * s))
        if rim_a > 0 and W - 2 * pad_r > 8 and H - 2 * pad_r > 8:
            rad_rim = max(4, int(9 * s))
            rw_out = max(4, int(7.0 * s))
            d.rounded_rectangle((pad_r - 1, pad_r - 1, W - pad_r, H - pad_r), radius=rad_rim + 1,
                                outline=(255, 206, 110, int(rim_a * 0.30)), width=rw_out)
            d.rounded_rectangle((pad_r, pad_r, W - 1 - pad_r, H - 1 - pad_r), radius=rad_rim,
                                outline=(255, 224, 150, rim_a), width=max(2, int(3.2 * s)))
            inset = max(1, int(2 * s))
            d.rounded_rectangle((pad_r + inset, pad_r + inset, W - 1 - pad_r - inset, H - 1 - pad_r - inset),
                                radius=max(3, int(7 * s)),
                                outline=(255, 247, 218, int(rim_a * 0.55)), width=max(1, int(1.5 * s)))
        # 内框下缘被香火映亮的暖色反光
        refl_a = int(max(0, min(255, 44 * aura + 28 * burn_e)))
        if refl_a > 0:
            rw = max(24.0, W * 0.34)
            for k in range(4, 0, -1):
                f = k / 4.0
                d.ellipse((cx - rw * f, H - b - 24 * s * f, cx + rw * f, H - b + 8 * s * f),
                          fill=(255, 165, 62, int(refl_a * (0.55 - 0.10 * k))))

        # 3) 当前持香 / 插炉 / 燃烧状态（拜礼时手和香作为整体一起移动，香不会在手里上下滑动）
        enter = 1.0 - _smoothstep(0.0, 0.45, t)
        drop_now = drop_ins * _smoothstep(DROP[0], DROP[1], t)
        out_e = _smoothstep(OUT[0], OUT[1], t)
        dx_h = 20.0 * s * enter + 32.0 * s * out_e
        dy_inc = 16.0 * s * enter + 14.0 * s * b1 + 28.0 * s * b2 + drop_now
        dy_h = dy_inc + 4.0 * s * out_e
        hand_a = _smoothstep(0.0, 0.40, t) * (1.0 - out_e)
        stick_a = _smoothstep(0.0, 0.36, t)
        burning = t >= DROP[1]
        if not burning:
            grip_now = grip_y_home + dy_inc
            lens = [stick_len, stick_len, stick_len]
        else:
            grip_now = grip_y_fixed
            lens = []
            for k in range(3):
                if k < len(burn_sched):
                    st_k, du_k, ph_k = burn_sched[k]
                    if t <= st_k:
                        L_k = stick_len
                    elif t >= st_k + du_k:
                        L_k = 0.0
                    else:
                        p_k = (t - st_k) / du_k
                        e_k = _smoothstep(0.0, 1.0, p_k)
                        e_k += 0.035 * math.sin(p_k * math.pi * 2.0 + ph_k) * math.sin(math.pi * p_k)
                        e_k = max(0.0, min(1.0, e_k))
                        L_k = stick_len * (1.0 - e_k)
                else:
                    L_k = max(0.0, stick_len * (1.0 - _smoothstep(BURN[0], BURN[1], t)))
                lens.append(L_k)
        tips_now = [(cx + (k - 1) * gap, grip_now - lens[k]) for k in range(3)]

        # 4) 香炉（先淡入，香烧完后慢慢淡出）
        censer_a = _smoothstep(0.02, 0.50, t) * (1.0 - _smoothstep(CENSER_OUT[0], CENSER_OUT[1], t))
        paste_sprite(plan["censer_img"], plan["c_left"], plan["c_top"], censer_a)

        # 5) 三支香束（与手共用同一张香束；持香阶段整束与双手一起移动，燃烧时三支各自错峰缩短）
        if stick_a > 0.004:
            bx_spr = cx - bundle.width / 2.0
            all_full = all(L >= stick_len - 0.01 for L in lens)
            if all_full:
                # 持香/插炉前：整束香与双手保持固定相对位置，不单独伸缩
                y_end = int(round(pad + stick_len + 1.5))
                part = bundle.crop((0, 0, bundle.width, max(2, min(bundle.height, y_end))))
                paste_sprite(part, bx_spr, grip_now - stick_len - pad, stick_a)
            else:
                # 错峰燃烧：按列切出每一支香，各自从当前燃点向下保留
                for k in range(3):
                    L_k = lens[k]
                    if L_k <= 0.6:
                        continue
                    y_crop = int(round(pad + (stick_len - L_k)))
                    if y_crop >= bundle.height - 2:
                        continue
                    col_center = bundle.width / 2.0 + (k - 1) * gap
                    col_half = max(1.0, gap * 0.5)
                    x0 = max(0, int(math.floor(col_center - col_half)))
                    x1 = min(bundle.width, int(math.ceil(col_center + col_half)))
                    if x1 <= x0:
                        continue
                    part = bundle.crop((x0, y_crop, x1, bundle.height))
                    paste_x = (cx + (k - 1) * gap) - (col_center - x0)
                    paste_sprite(part, paste_x, grip_now - L_k, stick_a)

        # 6) 双手合握（在最上层，手指自然包住香的下端）→ 插炉后向右轻轻离开并淡出
        if hand_a > 0.004:
            inner_clip = (b + 2, b + 2, W - b - 2, H - b - 2)
            paste_sprite(plan["hand_img"], hand_left0 + dx_h, hand_top0 + dy_h, hand_a, clip=inner_clip)

        # 7) 香烟：点燃后袅袅升起，燃烧时被风压向左侧飘散
        d = ImageDraw.Draw(canvas, "RGBA")
        smoke_master = 1.0 - _smoothstep(SMOKE_FADE[0], SMOKE_FADE[1], t)
        if smoke_master > 0.01:
            life = plan["puff_life"]
            wind = _smoothstep(BURN[0] - 0.10, BURN[0] + 0.30, t)
            for (tb, ox, oy, seed, lit0) in plan["puffs"]:
                age = t - tb
                if age <= 0.0 or age >= life:
                    continue
                p = age / life
                up = (14.0 + 84.0 * p) * s
                drift = math.sin(seed * 1.7 + age * 2.6) * (3.0 + 14.0 * p) * s
                pull = wind * 145.0 * s * (p ** 1.25)
                swirl = wind * math.sin(seed * 1.3 + age * 2.2) * 20.0 * s * p
                xx = ox + drift - pull + swirl
                yy = (oy - up - wind * 5.0 * s * p
                      + wind * math.cos(seed * 1.1 + age * 2.0) * 12.0 * s * p)
                rr = (3.4 + 14.5 * p + 7.0 * wind * p) * s
                fade = (1.0 - p) ** 1.05
                dense = 0.55 + 0.65 * wind
                aa = 42.0 * fade * min(1.0, age / 0.10) * lit0 * smoke_master * dense
                if tb > BURN[0]:
                    aa *= 1.22
                rx = rr * (1.10 + 0.75 * wind * p * (0.6 + 0.4 * math.sin(seed + age * 3.0)))
                ry = rr * (0.66 + 0.10 * math.sin(seed * 1.9 + age * 2.2))
                if aa > 0.8 and rx > 0.3:
                    d.ellipse((xx - rx * 1.45, yy - ry * 1.45, xx + rx * 1.45, yy + ry * 1.45),
                              fill=(235, 229, 214, int(max(0, min(180, aa * 0.36)))))
                    d.ellipse((xx - rx, yy - ry, xx + rx, yy + ry),
                              fill=(240, 234, 220, int(max(0, min(200, aa * 0.64)))))
                    d.ellipse((xx - rx * 0.58, yy - ry * 0.58, xx + rx * 0.58, yy + ry * 0.58),
                              fill=(245, 240, 228, int(max(0, min(210, aa * 0.42)))))

        # 8) 香头火光、燃烧爆闪与拜礼金光（三支香各自随自己的燃点移动，烧完即熄）
        if stick_a > 0.02:
            for j in range(3):
                if lens[j] <= 0.5:
                    continue
                tx, ty = tips_now[j]
                rr = max(2.0, (4.4 + 1.3 * math.sin(t * 25.0 + j * 1.9) + 2.5 * bow + 2.2 * burn_e) * s)
                soft_dot(tx, ty, rr, (255, 126, 36), 170 * stick_a * (1.0 + 0.35 * burn_e))
                if burn_e > 0.05:
                    fh = (9.0 + 5.0 * math.sin(t * 31.0 + j * 1.8)) * s * burn_e
                    fw = max(1.6, 2.2 * s) * (0.8 + 0.3 * burn_e)
                    d.polygon([(tx - fw, ty), (tx + fw, ty), (tx, ty - fh)],
                              fill=(255, 168, 54, int(185 * burn_e * stick_a)))
                core = max(1.4, (2.1 + 0.6 * burn_e) * s)
                d.ellipse((tx - core, ty - core, tx + core, ty + core),
                          fill=(255, 244, 192, int(238 * stick_a)))
        if bow > 0.05 or bow_rush > 0.05:
            gb = (bow * 0.65 + bow_rush) * aura_env
            rr = (46.0 + 20.0 * bow) * s
            soft_dot(cx, halo_cy, rr, (255, 205, 110), 88 * gb, squash=0.65)
        if censer_a > 0.01 and (bow > 0.03 or burn_e > 0.03):
            rw2 = cw * 0.33
            d.ellipse((cx - rw2, rim_y - 5 * s, cx + rw2, rim_y + 5 * s),
                      fill=(255, 206, 118, int(72 * censer_a * (bow + burn_e))))

        # 9) 被风吹散的细火星与风痕
        if BURN[0] < t < BURN[1] + 0.95:
            spark_env = _smoothstep(BURN[0] + 0.04, BURN[0] + 0.22, t) * (1.0 - _smoothstep(BURN[1] + 0.15, BURN[1] + 0.60, t))
            for k in range(14):
                ph = ((t - BURN[0]) * 0.62 + k * 0.137) % 1.0
                if ph <= 0.0 or ph >= 0.96:
                    continue
                sx = (cx + (10.0 - 16.0 * (k % 3)) * s - 118.0 * s * ph
                      + math.sin(k * 2.1 + ph * 8.0) * 9.0 * s)
                sy = (rim_y - (34.0 + 14.0 * (k % 3)) * s - 46.0 * s * ph
                      + math.cos(k * 1.3 + ph * 6.0) * 11.0 * s)
                aa = int(max(0, min(220, 190 * ((1.0 - ph) ** 1.2) * spark_env)))
                if aa > 1:
                    rr = max(1.0, (2.2 - 1.3 * ph) * s)
                    d.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=(255, 190, 88, aa))

        if BURN[0] < t < BURN[1] + 0.72:
            we = _smoothstep(BURN[0], BURN[0] + 0.34, t) * (1.0 - _smoothstep(BURN[1] + 0.10, BURN[1] + 0.72, t))
            for k in range(6):
                p = ((t - BURN[0]) * 0.58 + k * 0.167) % 1.0
                xx = cx + W * 0.64 - W * 1.32 * p
                yy = H * (0.17 + 0.108 * k) + math.sin(p * 7.5 + k * 1.7) * 10.0 * s
                ln = (22.0 + 20.0 * (k % 3)) * s
                pts = [(xx, yy),
                       (xx + ln * 0.55, yy + 4.0 * s * math.sin(p * 6.0 + k)),
                       (xx + ln, yy - 2.0 * s)]
                aa = int(max(0, min(120, 82 * we * (math.sin(math.pi * p) ** 0.75))))
                if aa > 1:
                    wl_w = max(1, int(round(2.0 * s)))
                    d.line(pts, fill=(246, 240, 224, aa), width=wl_w * 2)
                    d.line(pts, fill=(252, 248, 236, min(255, aa + 30)), width=wl_w)

        # 10) 全局暖金显灵薄光（跟着呼吸、拜礼与香火变化）
        veil_a = int(max(0, min(55, 16 * aura_env + 12 * bow_rush + 14 * bow + 10 * burn_e)))
        if veil_a > 0:
            d.rectangle((0, 0, W, H), fill=(255, 205, 120, veil_a))

        return canvas

    def _fx_theme_on(self):
        return bool(self.cfg.get("theme_fx", True)) and item_theme(getattr(self, "current", None)) == THEME_GUANYU

    def _fx_sync(self):
        """根据当前是否处于关公霸气主题，创建 / 清空画布上的悬浮特效元素。"""
        try:
            self.canvas.delete("fx")
        except Exception:
            pass
        self.fx_items = []
        self.fx_particles = []
        self.fx_streams = []
        self.fx_stream_items = []
        self.fx_aura = None
        self.fx_glow_items = []
        self.fx_active = self._fx_theme_on()
        if not self.fx_active:
            return
        W, H = self.win_w, self.win_h
        self.fx_size = (W, H)
        rnd = random.Random(20261228)
        try:
            b = self._frame_b()
        except Exception:
            b = 16
        band = max(4, b + 8)
        n = max(22, min(56, int((W + H) / 22)))
        rscale = max(1.0, min(2.4, min(W, H) / 200.0))
        palette = ["#fff3c4", "#ffe08a", "#ffd166", "#ffb347", "#ff8a3c", "#8ff5de"]
        for i in range(n):
            side = rnd.randrange(4)
            if side == 0:
                x = rnd.uniform(6, max(7, W - 6)); y = rnd.uniform(0, band)
            elif side == 1:
                x = rnd.uniform(6, max(7, W - 6)); y = H - rnd.uniform(0, band)
            elif side == 2:
                x = rnd.uniform(0, band); y = rnd.uniform(6, max(7, H - 6))
            else:
                x = W - rnd.uniform(0, band); y = rnd.uniform(6, max(7, H - 6))
            p = {"x": x, "y": y, "vx": rnd.uniform(-0.55, 0.55), "vy": rnd.uniform(-1.25, -0.35),
                 "r": rnd.choice([1.2, 1.6, 2.0, 2.6, 3.3]) * rscale, "ph": rnd.uniform(0, 6.28),
                 "col": rnd.choice(palette)}
            p["item"] = self.canvas.create_oval(x - p["r"], y - p["r"], x + p["r"], y + p["r"],
                                                fill=p["col"], outline="", tags="fx")
            self.fx_particles.append(p)
            self.fx_items.append(p["item"])
        # 沿内框巡游的两条流光（金 + 青玉）
        for (t0, sp, ln, col) in ((0.05, 0.0034, 0.14, "#fff0b0"), (0.55, -0.0026, 0.10, "#7ff5da")):
            it = self.canvas.create_line(0, 0, 1, 1, fill=col, width=3, tags="fx", capstyle="round")
            self.fx_stream_items.append(it)
            self.fx_items.append(it)
            self.fx_streams.append({"t": t0, "speed": sp, "len": ln, "col": col, "item": it})
        # 最外层金色气场细框（呼吸闪烁）
        self.fx_aura = self.canvas.create_rectangle(1, 1, W - 2, H - 2, outline="#ffd97a", width=3, tags="fx")
        self.fx_items.append(self.fx_aura)
        # 四角灵光点
        cr = max(2, int(b * 0.16))
        for (cx, cy) in ((int(b * 0.5), int(b * 0.5)), (W - 1 - int(b * 0.5), int(b * 0.5)),
                         (int(b * 0.5), H - 1 - int(b * 0.5)), (W - 1 - int(b * 0.5), H - 1 - int(b * 0.5))):
            it = self.canvas.create_oval(cx - cr, cy - cr, cx + cr, cy + cr, fill="#fff2c0", outline="", tags="fx")
            self.fx_items.append(it)
            self.fx_glow_items.append((it, cx, cy, cr))
        self._fx_draw(0.0)
        self._fx_kick()

    @staticmethod
    def _fx_perim(t, b, W, H):
        """边框内缘周长上参数 t∈[0,1) 对应的坐标（top→right→bottom→left）。"""
        t = t % 1.0
        x0, y0, x1, y1 = b, b, max(b + 1, W - 1 - b), max(b + 1, H - 1 - b)
        w = max(1, x1 - x0); h = max(1, y1 - y0); L = 2.0 * (w + h)
        d = t * L
        if d <= w:
            return x0 + d, y0
        d -= w
        if d <= h:
            return x1, y0 + d
        d -= h
        if d <= w:
            return x1 - d, y1
        d -= w
        return x0, y1 - d

    def _fx_draw(self, dt):
        if not getattr(self, "fx_active", False):
            return
        W, H = self.win_w, self.win_h
        try:
            b = self._frame_b()
        except Exception:
            b = 16
        band = max(4, b + 10)
        boost = max(0.0, float(getattr(self, "_fx_boost", 0.0)))
        if dt > 0:
            self._fx_boost = max(0.0, boost - dt * 0.85)
        k = 1.0 + boost * 2.6
        for p in self.fx_particles:
            p["x"] += p["vx"] * k
            p["y"] += p["vy"] * k * (0.9 if dt <= 0 else dt * 45)
            if p["y"] < -6:
                p["y"] = H + 4; p["x"] = random.uniform(0, max(1, W))
            if p["x"] < -6:
                p["x"] = W + 4
            if p["x"] > W + 6:
                p["x"] = -4
            # 只在边框附近飘：如果飘进了画面深处，就拉回最近的一条边
            if band < p["x"] < W - band and band < p["y"] < H - band:
                if p["x"] < W / 2:
                    p["x"] = max(1, b * 0.45)
                else:
                    p["x"] = min(W - 2, W - b * 0.45)
            tw = 0.62 + 0.38 * math.sin(time.time() * 5.2 + p["ph"])
            r = p["r"] * (1.0 + 0.6 * boost) * (0.8 + 0.45 * tw)
            try:
                self.canvas.coords(p["item"], p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r)
            except Exception:
                pass
        # 流光：沿内框四条边巡游
        for s in self.fx_streams:
            s["t"] = (s["t"] + s["speed"] * (1.0 + boost * 1.5)) % 1.0
            pts = []
            steps = 8
            for i in range(steps + 1):
                tt = s["t"] + s["len"] * i / steps
                pts.extend(self._fx_perim(tt, b, W, H))
            try:
                self.canvas.coords(s["item"], *pts)
                self.canvas.itemconfig(s["item"], width=4 if boost > 0.45 else 3)
            except Exception:
                pass
        # 金色气场呼吸 + 四角灵光
        if self.fx_aura is not None:
            try:
                cols = ("#ffe6a0", "#ffd166", "#ffb347", "#ff9a3c")
                idx = int(time.time() * 7) % 4
                self.canvas.itemconfig(self.fx_aura, outline=cols[idx], width=4 if boost > 0.5 else 3)
            except Exception:
                pass
        for (it, cx, cy, cr) in self.fx_glow_items:
            rr = cr * (1.0 + 0.55 * math.sin(time.time() * 6.0 + cx * 0.05) + 0.8 * boost)
            try:
                self.canvas.coords(it, cx - rr, cy - rr, cx + rr, cy + rr)
            except Exception:
                pass

    def _fx_kick(self):
        """省电：只有关公主题的火星流光真正在跑时才启动循环；平时完全不唤醒 CPU。"""
        try:
            if getattr(self, "_fx_job_running", False):
                return
            if not bool(getattr(self, "fx_active", False)):
                return
            self._fx_job_running = True
            self.root.after(80, self._fx_loop)
        except Exception:
            pass

    def _fx_loop(self):
        delay = None
        try:
            if bool(getattr(self, "fx_active", False)) and bool(self.cfg.get("theme_fx", True)):
                if self.hidden:
                    delay = 600          # 窗口隐藏到托盘时暂停绘制，只低频等恢复；打开设置时特效照常运行
                else:
                    if (self.win_w, self.win_h) != getattr(self, "fx_size", None) or not self.canvas.find_withtag("fx"):
                        self._fx_sync()
                    else:
                        # 鼠标悬停时约 16fps 顺滑；平时闲置约 9fps，火星流光仍可见但 CPU 占用极低
                        dt = 0.060 if self.hovering else 0.110
                        self._fx_draw(dt)
                    delay = 60 if self.hovering else 110
        except Exception:
            delay = None
        finally:
            try:
                if delay is None:
                    self._fx_job_running = False
                else:
                    self.root.after(delay, self._fx_loop)
            except Exception:
                self._fx_job_running = False

    # ---------- data flow
    def show_item(self, item) -> bool:
        try:
            with Image.open(item.preview) as im:
                im.load()
                base = to_rgb(im)
        except Exception:
            return False
        prev_theme = item_theme(getattr(self, "current", None))
        self.current = item
        self.current_base = base
        self.loading_error_shown = False
        new_theme = item_theme(item)
        if new_theme == THEME_GUANYU and prev_theme != THEME_GUANYU:
            self._fx_boost = 1.0 if bool(self.cfg.get("theme_fx", True)) else 0.0
            if bool(self.cfg.get("theme_fx", True)):
                self.toast("关公专属特效：青龙耀金 · 霸气登场", 1600)
        elif new_theme != THEME_GUANYU:
            self._fx_boost = 0.0
        self._apply_auto_ratio(base)
        self.render()
        self.last_advance = time.time()
        self.update_toolbar_labels()
        return True

    def _accept(self, item) -> bool:
        if item is None:
            return False
        if not self.show_item(item):
            return False
        self.items.append(item)
        self.pos = len(self.items) - 1
        if len(self.items) > 160:
            self.items = self.items[-80:]
            self.pos = len(self.items) - 1
        return True

    def next_image(self, announce=False):
        if self.pos + 1 < len(self.items):
            self.pos += 1
            self.show_item(self.items[self.pos])
            if announce:
                self._show_image_info()
            return
        for _ in range(4):
            item = self.engine.pop() if self.engine else None
            if item is None:
                self.waiting_next = True
                if self.current is None:
                    self.show_loading("正在加载图片…", "首次加载在线图源可能需要几秒")
                elif announce:
                    self.toast("下一张还在路上…", 1200)
                return
            if self._accept(item):
                self.waiting_next = False
                if announce:
                    self._show_image_info()
                return
        self.waiting_next = True

    def prev_image(self, announce=False):
        if self.waiting_next and self.engine:
            # 放弃等待中的“下一张”
            self.waiting_next = False
        if self.pos > 0:
            self.pos -= 1
            self.show_item(self.items[self.pos])
            if announce:
                self._show_image_info()
        else:
            self.toast("已经是第一张了", 1100)

    # ---------- 画框下方临时“来源信息条”（手动上一张/下一张、右键换图时显示几秒）
    def _ensure_info_win(self):
        if getattr(self, "_info_win", None) is not None:
            return
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.configure(bg="#161616")
        try:
            w.attributes("-topmost", self._aux_topmost())
        except Exception:
            pass
        w.withdraw()
        fr = tk.Frame(w, bg="#161616", highlightthickness=1, highlightbackground="#7a6a3e", padx=10, pady=5)
        fr.pack()
        lbl = tk.Label(fr, text="", fg="#efe6cf", bg="#161616",
                       font=("Microsoft YaHei UI", 9), justify="center")
        lbl.pack()
        self._info_win = w
        self._info_label = lbl

    def hide_info(self):
        self._info_visible = False
        self._info_until = 0
        try:
            if getattr(self, "_info_win", None) is not None:
                self._info_win.withdraw()
        except Exception:
            pass

    def _place_info(self):
        try:
            w = getattr(self, "_info_win", None)
            if w is None or not getattr(self, "_info_visible", False):
                return
            w.update_idletasks()
            iw = max(1, w.winfo_reqwidth()); ih = max(1, w.winfo_reqheight())
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            maxw = int(min(sw, vw) * 0.86)
            if iw > maxw:
                try:
                    self._info_label.config(wraplength=max(240, maxw - 40))
                    w.update_idletasks()
                    iw = max(1, w.winfo_reqwidth()); ih = max(1, w.winfo_reqheight())
                except Exception:
                    pass
            ix = int(self.wx + (self.win_w - iw) / 2)
            ix = max(vx + 4, min(max(vx + 4, vx + vw - iw - 4), ix))
            iy = int(self.wy + self.win_h + 10)
            # 若按钮栏在下方（窗口贴顶时按钮栏会放下面），信息条让到更下面
            br = getattr(self, "_bar_rect", (0, 0, 0, 0)) or (0, 0, 0, 0)
            if self.bar_visible and br[1] > self.wy + self.win_h:
                iy = int(br[3] + 8)
            if iy + ih > vy + vh - 4:
                iy = max(vy + 4, int(self.wy - ih - 10))
            w.geometry(f"{iw}x{ih}+{ix}+{iy}")
            self._info_rect = (ix, iy, ix + iw, iy + ih)
        except Exception:
            pass

    def _image_info_text(self, item=None):
        item = item or getattr(self, "current", None)
        if item is None:
            return ""
        src = str(getattr(item, "source", "") or "")
        title = str(getattr(item, "title", "") or "").strip()
        name = str(getattr(item, "name", "") or "").strip()
        path = str(getattr(item, "full", "") or getattr(item, "preview", "") or "")
        if src == "自定义图片":
            out = f"自定义图片 · {name or title}"
            if path:
                out += f" · 本地：{os.path.normpath(path)}"
            return out
        parts = []
        # 本地图片的序号（当前文件夹内第几张 / 共几张）
        ordn = total = 0
        if getattr(item, "is_local", False) and path:
            try:
                folder = os.path.dirname(os.path.normpath(path))
                files = scan_folder_images(folder)
                if files:
                    total = len(files)
                    target = os.path.normcase(os.path.normpath(path))
                    for i, f in enumerate(files):
                        if os.path.normcase(os.path.normpath(f)) == target:
                            ordn = i + 1
                            break
                    if not ordn:
                        base = os.path.normcase(os.path.basename(path))
                        for i, f in enumerate(files):
                            if os.path.normcase(os.path.basename(f)) == base:
                                ordn = i + 1
                                break
            except Exception:
                ordn = total = 0
        if src.startswith("霸气关公"):
            parts.append("霸气关公")
            if ordn and total:
                parts.append(f"第 {ordn} / {total} 张")
            if title:
                parts.append(title)
            meta = guanyu_show_by_style(guanyu_style_for(item=item, path=path, title=title))
            if meta:
                parts.append("专属特效：" + meta["sub"])
            if path and os.path.isfile(path):
                parts.append("本地：" + os.path.normpath(path))
            return " · ".join(p for p in parts if p)
        parts.append(src or "图源")
        if ordn and total:
            parts.append(f"第 {ordn} / {total} 张")
        if title:
            parts.append(title)
        if getattr(item, "is_local", False):
            if path:
                parts.append("本地：" + os.path.normpath(path))
        else:
            if path and os.path.isfile(path):
                parts.append("已下载到：" + os.path.normpath(path))
            elif path and str(path).startswith("http"):
                parts.append("在线图册：" + src)
        return " · ".join(p for p in parts if p)

    def _show_image_info(self, item=None, hold=5.0):
        try:
            text = self._image_info_text(item)
            if not text:
                return
            self._ensure_info_win()
            self._info_label.config(text=text)
            self._info_visible = True
            self._info_until = time.time() + hold
            self._info_shown_at = time.time()
            self._place_info()
            self._info_win.deiconify()
            self._aux_lift(self._info_win)
            try:
                self._info_win.attributes("-topmost", self._aux_topmost())
            except Exception:
                pass
            self._place_info()
        except Exception:
            pass

    def _manual_item_from_cfg(self):
        """读取手动固定的壁纸（自定义图片 / 关公）；文件不在了返回 None。"""
        try:
            mc = self.cfg.get("manual_current")
            if not isinstance(mc, dict):
                return None, None
            path = str(mc.get("path") or "").strip()
            if not path or not os.path.isfile(path):
                return None, None
            kind = str(mc.get("kind") or "custom")
            name = str(mc.get("name") or "").strip() or os.path.basename(path)
            src = "霸气关公" if kind == "guanyu" else "自定义图片"
            item = Item(source=src, title=name, artist=src, preview=path, full=path, is_local=True)
            return item, mc
        except Exception:
            return None, None

    def _load_manual_item(self):
        """把配置里手动固定的壁纸重新显示出来（不轮播），用于启动 / 取消设置后还原。"""
        item, _mc = self._manual_item_from_cfg()
        if item is None:
            return False
        try:
            with Image.open(item.preview) as im:
                im.load()
                base = to_rgb(im)
        except Exception:
            return False
        prev_theme = item_theme(getattr(self, "current", None))
        self.current = item
        self.current_base = base
        self.loading_error_shown = False
        self.waiting_next = False
        self.paused = True
        self.pinned = False
        new_theme = item_theme(item)
        if new_theme == THEME_GUANYU and prev_theme != THEME_GUANYU:
            self._fx_boost = 1.0 if bool(self.cfg.get("theme_fx", True)) else 0.0
        elif new_theme != THEME_GUANYU:
            self._fx_boost = 0.0
        self._apply_auto_ratio(base)
        self.render()
        self.last_advance = time.time()
        self.update_toolbar_labels()
        return True

    def _startup_load(self):
        try:
            # 启动时先恢复上次保存的暂停/轮播状态
            self.paused = bool(self.cfg.get("paused", self.paused))
            item, mc = self._manual_item_from_cfg()
            if item is not None and self._load_manual_item():
                self.items = [item]
                self.pos = 0
                self.cfg["paused"] = True
                self.cfg["manual_current"] = mc
                try:
                    save_config(self.cfg)
                except Exception:
                    pass
                return
            if isinstance(self.cfg.get("manual_current"), dict):
                # 手动固定的图片文件被删/移走了：解除锁定并回到普通图源加载
                self.cfg["manual_current"] = None
                try:
                    save_config(self.cfg)
                except Exception:
                    pass
        except Exception:
            pass
        self.next_image()

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused and self.pinned:
            self.pinned = False
        if not self.paused:
            # 用户主动点“继续轮播”：解除手动固定壁纸的锁定
            self.cfg["manual_current"] = None
            self.last_advance = time.time()
        self.cfg["paused"] = bool(self.paused)
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self.update_toolbar_labels()
        self.toast("已暂停轮播" if self.paused else "继续轮播", 1100)

    def toggle_pin(self):
        """定格当前画：不再自动轮播；仍可用上一张/下一张自己挑画，挑到哪张就定格在哪张。"""
        self.pinned = not self.pinned
        if self.pinned:
            self.paused = False
            self.toast("已定格这张画，不再自动轮播", 1500)
        else:
            # 恢复自动轮播：解除手动固定壁纸锁定
            self.cfg["manual_current"] = None
            self.last_advance = time.time()
            self.toast("已恢复自动轮播", 1300)
        self.cfg["paused"] = bool(self.paused)
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self.update_toolbar_labels()

    def toggle_lock(self):
        """固定窗口位置：鼠标怎么拖都不会动。"""
        self.cfg["locked"] = not bool(self.cfg.get("locked", False))
        save_config(self.cfg)
        self.update_toolbar_labels()
        if self.cfg["locked"]:
            self.toast("已固定位置，鼠标拖动不会移动窗口", 1600)
        else:
            self.toast("已取消固定，可以拖动窗口了", 1400)

    def toggle_hover_text(self):
        self.cfg["hover_show_label"] = not bool(self.cfg.get("hover_show_label", False))
        save_config(self.cfg)
        if self.current_base is not None:
            self.render()
        self.update_toolbar_labels()
        self.toast("悬停文字：已开启" if self.cfg["hover_show_label"] else "悬停文字：已关闭", 1300)

    # ---------- system tray（任务栏右下角小图标）
    def _start_tray(self):
        """任务栏（时间附近）常驻小图标：左键点图标唤回画窗；右键可显示 / 消失 / 设壁纸 / 固定 / 退出。"""
        if sys.platform != "win32":
            return
        try:
            import pystray
        except Exception:
            self.tray = None
            return
        try:
            def _show(icon=None, item=None):
                self.post(self.show_window)

            def _settings(icon=None, item=None):
                self.post(self.open_settings_from_tray)

            def _hide(icon=None, item=None):
                self.post(self.hide_window)

            def _wall(icon=None, item=None):
                self.post(self.set_wallpaper)

            def _lock(icon=None, item=None):
                self.post(self.toggle_lock)

            def _exit(icon=None, item=None):
                self.post(self.quit)

            def _about(icon=None, item=None):
                self.post(self.show_about)

            menu = pystray.Menu(
                pystray.MenuItem(f"显示{APP_NAME}（左键点图标）", _show, default=True),
                pystray.MenuItem("打开设置…", _settings),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("消失到任务栏", _hide),
                pystray.MenuItem("设为当前壁纸", _wall),
                pystray.MenuItem("固定窗口位置", _lock, checked=lambda item: bool(self.cfg.get("locked", False))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(f"关于{APP_NAME}", _about),
                pystray.MenuItem(f"退出{APP_NAME}", _exit),
            )
            self.tray = pystray.Icon("XuanFuGuaJianTray", tray_icon_image(), f"{APP_TITLE_FULL} · 左键显示 / 右键菜单", menu)
            self.tray.run_detached()
            self._tray_ready = True
            dbg("tray started")
        except Exception as e:
            self.tray = None
            self._tray_ready = False
            dbg("tray start failed: " + short_err(e))

    def _stop_tray(self):
        try:
            if self.tray is not None:
                self.tray.stop()
        except Exception:
            pass
        self.tray = None
        self._tray_ready = False

    def _tray_notify(self, msg, title=APP_TITLE):
        # 低占用：pystray 在 Windows 上弹气泡通知会额外起消息循环空转，占 CPU；
        # 悬浮窗隐藏后托盘图标本身就常驻，不再弹系统气泡，避免后台高占用。
        return

    def hide_window(self):
        """消失：窗口不再显示在桌面上，但程序继续在后台轮播，缩到任务栏右下角托盘图标里。"""
        self.hovering = False
        self.hide_bar()
        self.hidden = True
        try:
            self._charms_sync_visibility()
        except Exception:
            pass
        try:
            self.root.withdraw()
        except Exception:
            pass
        trim_working_set()
        self._tray_notify(f"{APP_NAME}已消失到任务栏，点任务栏小图标即可重新显示。")

    def show_window(self):
        self.hidden = False
        try:
            self.root.deiconify()
            self.root.lift()
            self._apply_topmost()
            self.root.geometry(f"{self.win_w}x{self.win_h}+{self.wx}+{self.wy}")
            self.apply_round_region()
            if self.current_base is not None:
                self.render()
            else:
                self.render_loading("正在加载图片…")
            self.toast(f"{APP_NAME}回来啦", 1300)
        except Exception:
            pass
        try:
            self._charms_apply_enabled()
        except Exception:
            pass

    # ---------- 左侧「贴符」好运挂件
    def _charm_metrics(self):
        """以配置里的基准窗口尺寸为 V5 原始大小（1.0），窗口变小/变大时符纸等比缩小/放大（0.35–2.0 倍）。"""
        try:
            ww = max(1, int(getattr(self, "win_w", 440)))
            wh = max(1, int(getattr(self, "win_h", 310)))
            bw = max(1, int(self.cfg.get("charm_base_w") or 440))
            bh = max(1, int(self.cfg.get("charm_base_h") or 310))
            s = min(ww / float(bw), wh / float(bh))
            # 许愿符宁可保持原尺寸也不跟着窄窗口缩小：最低 1.0 倍，窗口变大时才按比例放大
            s = max(1.0, min(2.0, round(s * 20.0) / 20.0))
        except Exception:
            s = 1.0
        return {
            "scale": s,
            "tab_w": max(20, int(round(CHARM_TAB_W * s))),
            "tab_h": max(30, int(round(CHARM_TAB_H * s))),
            "tab_gap": max(2, int(round(CHARM_TAB_GAP * s))),
            "att_w": max(24, int(round(CHARM_ATT_W * s))),
            "att_h": max(36, int(round(CHARM_ATT_H * s))),
            "card_w": max(40, int(round(CHARM_CARD_W * s))),
            "card_h": max(62, int(round(CHARM_CARD_H * s))),
            "slot_gap": max(4, int(round(CHARM_SLOT_GAP * s))),
            "stick_overlap": max(1, int(round(CHARM_STICK_OVERLAP * s))),
        }

    def _charm_photo(self, text, w, h, rot=0.0, keyed=False, bright=False):
        """缓存的 PhotoImage；keyed=True 时把透明边压到颜色键上，给透明浮窗用。"""
        key = (str(text), int(w), int(h), round(float(rot), 1), bool(keyed), bool(bright))
        cache = getattr(self, "_charm_photos", None)
        if cache is None:
            cache = {}
            self._charm_photos = cache
        ph = cache.get(key)
        if ph is None:
            im = render_charm(text, w, h, rot=rot, bright=bright)
            if keyed:
                bg = Image.new("RGB", im.size, (1, 2, 3))
                bg.paste(im, (0, 0), im)
                ph = ImageTk.PhotoImage(bg)
            else:
                ph = ImageTk.PhotoImage(im)
            cache[key] = ph
        return ph

    def _charm_tab_photo(self, bright=False):
        m = self._charm_metrics()
        tw, th = m["tab_w"], m["tab_h"]
        key = ("__tab__", tw, th, bool(bright))
        cache = getattr(self, "_charm_photos", None)
        if cache is None:
            cache = {}
            self._charm_photos = cache
        ph = cache.get(key)
        if ph is None:
            paper = render_charm(CHARM_TAB_TEXT, tw, th, 0.0, bright=bright)
            # 去掉顶部红线，只保留符纸本体，透明边压成颜色键
            bg = Image.new("RGB", paper.size, (1, 2, 3))
            bg.paste(paper, (0, 0), paper)
            ph = ImageTk.PhotoImage(bg)
            cache[key] = ph
        return ph

    def _charm_dim_photo(self, text):
        """已贴上的符在弹窗里变暗，表示不能再点。"""
        m = self._charm_metrics()
        cw, ch = m["card_w"], m["card_h"]
        key = ("__dim__", str(text), cw, ch)
        cache = getattr(self, "_charm_photos", {})
        ph = cache.get(key)
        if ph is None:
            im = render_charm(text, cw, ch, 0.0)
            r, g, b, a = im.split()
            # 去饱和 + 压暗
            gray = Image.new("L", im.size, 0)
            gray.putdata([int(sum(p[:3]) / 3 * 0.72) for p in im.getdata()])
            im2 = Image.merge("RGBA", (gray, gray, gray, a))
            bg = Image.new("RGB", im2.size, (1, 2, 3))
            bg.paste(im2, (0, 0), im2)
            ph = ImageTk.PhotoImage(bg)
            cache[key] = ph
        return ph

    def _charm_init(self):
        try:
            self._charm_photos = getattr(self, "_charm_photos", {})
            self._charm_attached = []
            self._charm_candidates = []
            self._charm_panel = None
            self._charm_fly = None
            self._charm_tip = None
            self._charm_auto_close_job = None
            self._charm_sway_job = None
            self._charm_swaying = False
            self._charm_next_sway = time.time() + random.uniform(3.0, 5.0)
            self._charm_last_tab_pos = None
            self._charm_tab_hover = False
            self._charm_tab_visible = False          # 挂件平时隐藏，只有鼠标移到悬浮窗/挂件/弹窗上才显示
            self._charm_tab_hidden = False           # 双击壁纸手动隐藏左侧挂件；已贴上的符不受影响
            self._charm_tab_size = None              # 当前左侧挂件像素尺寸，窗口缩放时随 _charm_metrics 更新
            self._charm_hover_grace_until = 0.0      # 从画框移到左侧挂件时留一点缓冲，不闪没
            self._charm_enabled = bool(self.cfg.get("charm_enabled", True))
            self._context_menu_open = False          # 右键菜单打开期间，许愿符与弹窗不置顶盖在菜单上

            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.configure(bg=CHARM_KEY_BG)
            win.withdraw()   # 先藏起来，避免刚创建时在屏幕左上角闪一下
            try:
                win.attributes("-topmost", self._aux_topmost())
                win.attributes("-transparentcolor", CHARM_KEY_BG)
            except Exception:
                pass
            lab = tk.Label(win, image=self._charm_tab_photo(False), bg=CHARM_KEY_BG, bd=0, cursor="hand2")
            lab.pack()
            # 只绑在 Label 上：Tk 事件会从 Label 冒泡到 Toplevel，两处都绑会导致一次点击开、关各一次，看起来像没反应
            lab.bind("<Enter>", lambda e: self._charm_tab_enter())
            lab.bind("<Leave>", lambda e: self._charm_tab_leave())
            lab.bind("<Button-1>", lambda e: self._charm_toggle_panel())
            self._charm_tab_win = win
            self._charm_tab_label = lab
            self._charm_place_tab(force=True)
            self._charms_apply_enabled()
        except Exception:
            pass
        try:
            self.root.after(380, self._charms_housekeeping_loop)
        except Exception:
            pass
        try:
            # 稍等悬浮窗完成布局后，再恢复上次还没满 12 小时的已贴符（按原来贴上的时间继续变淡）
            self._charm_restored = False
            self.root.after(450, self._charm_restore_attached)
        except Exception:
            pass

    def _charm_tab_enter(self):
        if bool(getattr(self, "_charm_tab_hidden", False)):
            return
        self._charm_tab_hover = True
        self._charm_tab_show_now()
        try:
            if self._charm_tab_label is not None:
                self._charm_tab_label.configure(image=self._charm_tab_photo(True))
        except Exception:
            pass
        self._charm_show_tip("许愿符 · 点我许愿得 3 张好运符")
        self._charm_place_tab(force=True)

    def _charm_tab_leave(self):
        self._charm_tab_hover = False
        try:
            if self._charm_tab_label is not None:
                self._charm_tab_label.configure(image=self._charm_tab_photo(False))
        except Exception:
            pass
        self._charm_hide_tip()
        self._charm_hover_grace_until = time.time() + 0.35

    def _toggle_charm_tab_by_click(self):
        """双击壁纸：隐藏 / 重新显示左侧许愿符挂件；已经贴在画框下方的符不受影响。"""
        try:
            if not bool(getattr(self, "_charm_enabled", False)):
                self.toast("左侧「许愿符」挂件已关闭，可在设置或右键菜单重新打开", 1900)
                return
            hide = not bool(getattr(self, "_charm_tab_hidden", False))
            self._charm_tab_hidden = hide
            if hide:
                self._charm_tab_visible = False
                self._charm_tab_hover = False
                self._charm_hide_tip()
                self._charm_close_panel()
                self._charms_sync_visibility()
                self._charm_sync_tab_only()
                n_att = len(getattr(self, "_charm_attached", None) or [])
                if n_att >= CHARM_MAX:
                    self.toast("左侧许愿符已隐藏（已贴的 3 张符不受影响）", 1900)
                else:
                    self.toast("左侧许愿符已隐藏，双击图片可恢复", 1900)
            else:
                self._charm_tab_visible = True
                self._charm_tab_hover = True
                self._charm_hover_grace_until = time.time() + 0.55
                self._charms_sync_visibility()
                self._charm_sync_tab_only()
                self._charm_place_tab(force=True)
                self.toast("左侧许愿符已显示", 1600)
        except Exception:
            pass

    def _charm_tab_show_now(self):
        """鼠标移到画框上：立即把左侧许愿符挂件显示出来（已经显示时只续期，不重复刷新）。"""
        try:
            if bool(getattr(self, "_charm_tab_hidden", False)):
                return
            if not bool(getattr(self, "_charm_enabled", False)):
                return
            if bool(getattr(self, "hidden", False)) or bool(getattr(self, "overlay_active", False)):
                return
            self._charm_hover_grace_until = time.time() + 0.45
            if bool(getattr(self, "_charm_tab_visible", False)):
                return
            self._charm_tab_visible = True
            self._charms_sync_visibility()
            self._charm_place_tab(force=True)
        except Exception:
            pass

    def _charm_hover_update(self):
        """根据鼠标位置决定左侧许愿符挂件是否显示；已贴上的符不受这个开关影响。"""
        try:
            win = getattr(self, "_charm_tab_win", None)
            if win is None:
                return
            on = bool(getattr(self, "_charm_enabled", False))
            ctx = (on and not bool(getattr(self, "hidden", False))
                   and not bool(getattr(self, "overlay_active", False))
                   and not bool(getattr(self, "_context_menu_open", False)))
            if not ctx:
                self._charm_tab_visible = False
                self._charm_tab_hover = False
                return
            if bool(getattr(self, "_charm_tab_hidden", False)):
                # 用户双击壁纸把左侧挂件收起来了：鼠标悬停不再自动弹出，直到再次双击显示
                self._charm_tab_visible = False
                self._charm_tab_hover = False
                return
            try:
                px, py = self.root.winfo_pointerxy()
            except Exception:
                px, py = -99999, -99999

            def inside(rect):
                try:
                    x, y, w, h = rect
                    return w > 0 and h > 0 and x <= px < x + w and y <= py < y + h
                except Exception:
                    return False

            wx, wy = self._real_win_pos()
            in_main = inside((wx, wy, int(self.win_w), int(self.win_h)))
            in_bar = False
            try:
                bw = getattr(self, "bar_win", None)
                if bw is not None and bool(getattr(self, "bar_visible", False)):
                    in_bar = inside((bw.winfo_rootx(), bw.winfo_rooty(), bw.winfo_width(), bw.winfo_height()))
            except Exception:
                pass
            in_tab = False
            try:
                if win.state() != "withdrawn":
                    m = self._charm_metrics()
                    in_tab = inside((win.winfo_rootx(), win.winfo_rooty(), m["tab_w"], m["tab_h"]))
            except Exception:
                pass
            panel = getattr(self, "_charm_panel", None)
            panel_open = panel is not None
            in_panel = False
            if panel_open:
                try:
                    in_panel = inside((panel.winfo_rootx(), panel.winfo_rooty(),
                                       panel.winfo_width(), panel.winfo_height()))
                except Exception:
                    pass
            now = time.time()
            if in_main or in_bar or in_tab or in_panel:
                self._charm_tab_visible = True
                self._charm_hover_grace_until = now + 0.45
            elif panel_open:
                self._charm_tab_visible = True
            elif now < getattr(self, "_charm_hover_grace_until", 0.0):
                pass
            else:
                self._charm_tab_visible = False
        except Exception:
            pass

    def _charm_show_tip(self, text):
        try:
            if not self._charm_enabled or self.hidden:
                return
            self._charm_hide_tip()
            tip = tk.Toplevel(self.root)
            tip.overrideredirect(True)
            tip.configure(bg="#2b1c0b")
            try:
                tip.attributes("-topmost", self._aux_topmost())
            except Exception:
                pass
            tk.Label(tip, text=text, bg="#2b1c0b", fg="#ffe4a8", font=("Microsoft YaHei UI", 9),
                     padx=10, pady=5).pack()
            tip.update_idletasks()
            tw, th = tip.winfo_reqwidth(), tip.winfo_reqheight()
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            wx0, wy0 = self._real_win_pos()
            tw0 = tip.winfo_reqwidth(); th0 = tip.winfo_reqheight()
            # 放到「许愿符」挂件左侧，别盖住挂件（否则鼠标一碰上去就被提示条挡住）
            m = self._charm_metrics()
            tx = int(wx0 - m["tab_w"] - m["tab_gap"] - tw0 - 10)
            if tx < vx + 2:
                tx = int(wx0 + self.win_w + 8)
            tx = max(vx + 2, min(vx + vw - tw0 - 2, tx))
            ty = int(wy0 + (self.win_h - th0) // 2)
            tip.geometry(f"{tw0}x{th0}+{tx}+{ty}")
            self._aux_lift(tip)
            self._charm_tip = tip
        except Exception:
            pass

    def _charm_hide_tip(self):
        try:
            if getattr(self, "_charm_tip", None) is not None:
                self._charm_tip.destroy()
                self._charm_tip = None
        except Exception:
            self._charm_tip = None

    def _charm_place_tab(self, force=False):
        try:
            win = getattr(self, "_charm_tab_win", None)
            if win is None or not self._charm_enabled or self.hidden or getattr(self, "overlay_active", False):
                return
            m = self._charm_metrics()
            tw, th, gap = m["tab_w"], m["tab_h"], m["tab_gap"]
            # 窗口变大/缩小时，左侧许愿符挂件也跟着一起缩放
            try:
                if getattr(self, "_charm_tab_size", None) != (tw, th):
                    self._charm_tab_size = (tw, th)
                    self._charm_tab_label.configure(image=self._charm_tab_photo(bool(self._charm_tab_hover)))
            except Exception:
                pass
            wx, wy = self._real_win_pos()
            ww, wh = int(self.win_w), int(self.win_h)
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            # 贴在悬浮窗左侧外面，离边框留一点点距离；左边没空间时贴到窗口内侧左边
            x = int(wx - tw - gap)
            if x < vx + 2:
                x = int(wx + gap)
            # 垂直方向始终跟随窗口居中，窗口/图片比例变化时不会乱跳
            y = int(wy + (wh - th) // 2)
            y = max(wy + 4, min(wy + wh - th - 4, y))
            x = max(vx + 2, min(vx + vw - tw - 2, x))
            y = max(vy + 2, min(vy + vh - th - 2, y))
            pos = (x, y)
            try:
                cur = (int(win.winfo_x()), int(win.winfo_y()))
            except Exception:
                cur = None
            # 不只信缓存：Tk 在窗口刚缩放/移动时偶尔会丢掉第一次 geometry 请求，位置没真正变化就再设一次
            if force or cur != pos:
                self._charm_last_tab_pos = pos
                place_toplevel_exact(win, tw, th, x, y)
                self._aux_lift(win)
                # 左键打开的许愿弹窗始终在左侧挂件之上，挂件不会压住弹窗
                panel = getattr(self, "_charm_panel", None)
                if panel is not None:
                    self._aux_lift(panel)
        except Exception:
            pass

    def _charm_toggle_panel(self):
        if getattr(self, "_charm_panel", None) is not None:
            self._charm_close_panel()
        else:
            self._charm_open_panel()

    def _charm_close_panel(self, commit=True):
        """关闭三张许愿符浮窗：点过的符已经在点击当下贴到窗下，关闭时未选的直接消失。"""
        picked = []
        if commit:
            try:
                picked = [str(c.get("text") or "") for c in (getattr(self, "_charm_candidates", []) or [])
                          if c.get("picked") and not c.get("attached") and c.get("text")]
            except Exception:
                picked = []
        try:
            if getattr(self, "_charm_auto_close_job", None):
                try:
                    self.root.after_cancel(self._charm_auto_close_job)
                except Exception:
                    pass
                self._charm_auto_close_job = None
        except Exception:
            pass
        self._charm_panel_watch_active = False
        try:
            if getattr(self, "_charm_panel", None) is not None:
                self._charm_panel.destroy()
        except Exception:
            pass
        self._charm_panel = None
        self._charm_candidates = []
        try:
            for text in picked:
                self._charm_attach(text)
        except Exception:
            pass
        try:
            self._charm_hover_update()
            self._charm_sync_tab_only()
        except Exception:
            pass

    def _charm_panel_click_watch(self):
        """浮窗打开时监听全局鼠标：点浮窗以外任何地方就关闭浮窗，并把已选的符贴上。"""
        try:
            panel = getattr(self, "_charm_panel", None)
            if panel is None:
                self._charm_panel_watch_active = False
                return
            u = ctypes.windll.user32
            states = tuple(bool(u.GetAsyncKeyState(vk) & 0x8000) for vk in (0x01, 0x02, 0x04))
            prev = getattr(self, "_charm_watch_prev", None)
            self._charm_watch_prev = states
            if prev is None:
                prev = states
            pressed = any(cur and not old for cur, old in zip(states, prev))
            if pressed:
                from ctypes import wintypes
                pt = wintypes.POINT()
                try:
                    u.GetCursorPos(ctypes.byref(pt))
                except Exception:
                    pt.x = pt.y = 0
                px, py = int(pt.x), int(pt.y)
                inside_panel = False
                try:
                    x, y = panel.winfo_rootx(), panel.winfo_rooty()
                    inside_panel = x <= px <= x + panel.winfo_width() and y <= py <= y + panel.winfo_height()
                except Exception:
                    inside_panel = False
                inside_tab = False
                try:
                    tw = getattr(self, "_charm_tab_win", None)
                    if tw is not None and tw.state() != "withdrawn":
                        tx, ty = tw.winfo_rootx(), tw.winfo_rooty()
                        inside_tab = tx <= px <= tx + tw.winfo_width() and ty <= py <= ty + tw.winfo_height()
                except Exception:
                    inside_tab = False
                if not inside_panel and not inside_tab:
                    self._charm_close_panel(commit=True)
                    return
        except Exception:
            pass
        try:
            if getattr(self, "_charm_panel", None) is not None:
                self.root.after(55, self._charm_panel_click_watch)
        except Exception:
            pass

    def _charm_sync_tab_only(self):
        """只同步左侧许愿符挂件的显示/隐藏（不改动已贴上的符，避免和弹窗关闭互相递归）。"""
        try:
            win = getattr(self, "_charm_tab_win", None)
            if win is None:
                return
            show = (bool(self._charm_tab_visible)
                    and not bool(getattr(self, "_charm_tab_hidden", False))
                    and bool(getattr(self, "_charm_enabled", False))
                    and not bool(getattr(self, "hidden", False))
                    and not bool(getattr(self, "overlay_active", False)))
            st = win.state()
            if show and st == "withdrawn":
                win.deiconify()
                self._charm_place_tab(force=True)
            elif not show and st != "withdrawn":
                win.withdraw()
                self._charm_tab_hover = False
                self._charm_hide_tip()
        except Exception:
            pass

    def _charm_open_panel(self):
        """点「许愿符」：在悬浮窗左边浮出 3 张符（弹窗背景透明，只露出 3 张符和下方「再次许愿」按钮）。"""
        try:
            if bool(getattr(self, "_charm_tab_hidden", False)):
                return
            if not self._charm_enabled:
                return
            if bool(getattr(self, "hidden", False)) or bool(getattr(self, "overlay_active", False)):
                return
            self._charm_close_panel()
            m = self._charm_metrics()
            # 弹窗开着时挂件保持显示，方便再次点击关闭弹窗
            self._charm_tab_visible = True
            self._charm_hover_grace_until = time.time() + 0.45
            self._charm_sync_tab_only()
            pool = list(CHARM_POOL)
            random.shuffle(pool)
            chosen = pool[:3]
            bg = CHARM_KEY_BG
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.configure(bg=bg)
            try:
                win.attributes("-topmost", self._aux_topmost())
                win.attributes("-transparentcolor", CHARM_KEY_BG)
            except Exception:
                pass
            outer = tk.Frame(win, bg=bg, highlightthickness=0, bd=0, padx=max(2, int(round(4 * m["scale"]))), pady=max(1, int(round(2 * m["scale"]))))
            outer.pack()
            row = tk.Frame(outer, bg=bg, highlightthickness=0, bd=0)
            row.pack()
            self._charm_candidates = []
            pad_x = max(3, int(round(6 * m["scale"])))
            for i, text in enumerate(chosen):
                holder = tk.Frame(row, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
                holder.pack(side="left", padx=pad_x)
                img_l = tk.Label(holder, image=self._charm_photo(text, m["card_w"], m["card_h"], 0.0, keyed=True),
                                 bg=bg, bd=0, highlightthickness=0, cursor="hand2")
                img_l.pack()
                cand = {"text": text, "frame": holder, "img": img_l, "picked": False}
                self._charm_candidates.append(cand)
                for w in (holder, img_l):
                    w.bind("<Button-1>", lambda e, idx=i: self._charm_pick(idx))
                    w.bind("<Button-3>", lambda e: self._charm_close_panel())
                    w.bind("<Enter>", lambda e, idx=i: self._charm_hover_cand(idx, True))
                    w.bind("<Leave>", lambda e, idx=i: self._charm_hover_cand(idx, False))
            # 3 张符下方：只留一个「再次许愿」按钮，点击重新随机 3 张不同的符
            btn = tk.Frame(outer, bg="#2a1c0c", highlightthickness=1, highlightbackground="#8a6a35",
                           cursor="hand2", padx=max(8, int(round(14 * m["scale"]))),
                           pady=max(2, int(round(5 * m["scale"]))))
            btn.pack(pady=(max(4, int(round(8 * m["scale"]))), max(1, int(round(2 * m["scale"])))))
            btn_l = tk.Label(btn, text="✦ 再次许愿 ✦", bg="#2a1c0c", fg="#ffe2a6",
                             font=("Microsoft YaHei UI", 9 if m["scale"] >= 0.75 else 8, "bold"), cursor="hand2")
            btn_l.pack()
            for w in (btn, btn_l):
                w.bind("<Button-1>", lambda e: self._charm_reroll())
                w.bind("<Enter>", lambda e: self._charm_btn_hover(True))
                w.bind("<Leave>", lambda e: self._charm_btn_hover(False))
            self._charm_reroll_btn = (btn, btn_l)
            self._charm_panel = win
            win.update_idletasks()
            pw, ph = win.winfo_reqwidth(), win.winfo_reqheight()
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            wx0, wy0 = self._real_win_pos()
            # 弹在悬浮窗左边，并且给左侧的「许愿符」挂件让开位置，不把挂件压在弹窗下面
            gap_right = m["tab_w"] + m["tab_gap"] + 8
            x = int(wx0 - gap_right - pw)
            if x < vx + 4:
                x = int(vx + 4)
            x = max(vx + 4, min(vx + vw - pw - 4, x))
            y = int(wy0 + (self.win_h - ph) // 2)
            y = max(vy + 4, min(vy + vh - ph - 4, y))
            place_toplevel_exact(win, pw, ph, x, y)
            self._aux_lift(win)
            self._charm_watch_prev = None
            self._charm_panel_watch_active = True
            self.root.after(45, self._charm_panel_click_watch)
        except Exception:
            self._charm_panel = None

    def _charm_btn_hover(self, on):
        try:
            btn, btn_l = getattr(self, "_charm_reroll_btn", (None, None))
            if btn is None:
                return
            bg = "#3a2812" if on else "#2a1c0c"
            btn.configure(bg=bg, highlightbackground="#c8963e" if on else "#8a6a35")
            btn_l.configure(bg=bg, fg="#fff0c8" if on else "#ffe2a6")
        except Exception:
            pass

    def _charm_reroll(self):
        """再次许愿：重新随机 3 张（不与当前这 3 张重复），原地刷新不闪窗。"""
        try:
            if getattr(self, "_charm_auto_close_job", None):
                try:
                    self.root.after_cancel(self._charm_auto_close_job)
                except Exception:
                    pass
                self._charm_auto_close_job = None
            if getattr(self, "_charm_panel", None) is None:
                self._charm_open_panel()
                return
            prev = {c.get("text") for c in self._charm_candidates}
            pool = [t for t in CHARM_POOL if t not in prev]
            if len(pool) < 3:
                pool = list(CHARM_POOL)
            chosen = random.sample(pool, 3)
            m = self._charm_metrics()
            for cand, text in zip(self._charm_candidates, chosen):
                cand["text"] = text
                cand["picked"] = False
                cand["img"].configure(image=self._charm_photo(text, m["card_w"], m["card_h"], 0.0, keyed=True))
            if self._charm_panel is not None:
                try:
                    self._aux_lift(self._charm_panel)
                except Exception:
                    pass
        except Exception:
            pass

    def _charm_hover_cand(self, idx, on):
        try:
            cand = self._charm_candidates[idx]
            if cand["picked"]:
                return
            m = self._charm_metrics()
            cw, ch = m["card_w"], m["card_h"]
            if on:
                cand["img"].configure(image=self._charm_photo(cand["text"], cw, ch, 0.0, keyed=True, bright=True))
            else:
                cand["img"].configure(image=self._charm_photo(cand["text"], cw, ch, 0.0, keyed=True))
        except Exception:
            pass

    def _charm_pick(self, idx):
        """点选一张符：当时立刻贴到悬浮窗下方；浮窗继续保留没选的符，点别处就只剩下没选的自动消失。"""
        try:
            if idx < 0 or idx >= len(self._charm_candidates):
                return
            cand = self._charm_candidates[idx]
            if cand.get("picked"):
                return
            cand["picked"] = True
            cand["img"].configure(image=self._charm_dim_photo(cand["text"]))
            self._charm_attach(str(cand["text"]))
            cand["attached"] = True
            if all(c.get("picked") for c in self._charm_candidates):
                try:
                    if getattr(self, "_charm_auto_close_job", None):
                        self.root.after_cancel(self._charm_auto_close_job)
                except Exception:
                    pass
                self._charm_auto_close_job = self.root.after(
                    260, lambda: self._charm_close_panel(commit=False))
        except Exception:
            pass

    def _charm_detach_index(self, i):
        try:
            entry = self._charm_attached.pop(i)
            try:
                entry["win"].destroy()
            except Exception:
                pass
            self._charm_save_attached()
        except Exception:
            pass

    def _charm_save_attached(self):
        """把当前已贴上的符连同贴上时间写入配置，重启后仍能按剩余时间继续淡出。"""
        try:
            self.cfg["charm_attached"] = [
                {"text": str(e.get("text", "")), "ts": float(e.get("created_at", time.time()))}
                for e in (getattr(self, "_charm_attached", None) or [])
                if e.get("text")
            ]
            save_config(self.cfg)
        except Exception:
            pass

    def _charm_fade_spec(self):
        """返回 (开始淡出秒数, 完全消失秒数)。"""
        try:
            total_h = max(1.0, min(72.0, float(self.cfg.get("charm_fade_total_h", 12.0))))
        except Exception:
            total_h = 12.0
        try:
            start_h = max(0.25, float(self.cfg.get("charm_fade_start_h", 4.0)))
        except Exception:
            start_h = 4.0
        if start_h >= total_h:
            start_h = max(0.25, total_h / 2.0)
        return start_h * 3600.0, total_h * 3600.0

    def _charm_alpha_for(self, entry, now=None):
        now = time.time() if now is None else now
        try:
            created = float(entry.get("created_at", now))
        except Exception:
            created = now
        start_s, total_s = self._charm_fade_spec()
        elapsed = max(0.0, now - created)
        if elapsed >= total_s:
            return 0.0
        if elapsed <= start_s:
            return 1.0
        t = (elapsed - start_s) / max(1.0, total_s - start_s)
        return max(0.0, min(1.0, 1.0 - t))

    def _charm_update_fade(self):
        """按时间把已贴上的符慢慢变透明；到设定总时长就完全透明并移除。"""
        att = list(getattr(self, "_charm_attached", None) or [])
        if not att:
            return
        now = time.time()
        expired = []
        for e in att:
            if e not in (getattr(self, "_charm_attached", None) or []):
                continue
            alpha = self._charm_alpha_for(e, now)
            if alpha <= 0.02:
                expired.append(e)
                continue
            old = e.get("alpha")
            if old is None or abs(alpha - float(old)) >= 0.01:
                e["alpha"] = alpha
                try:
                    e["win"].attributes("-alpha", alpha)
                except Exception:
                    pass
        for e in expired:
            try:
                if e in self._charm_attached:
                    self._charm_attached.remove(e)
                e["win"].destroy()
            except Exception:
                pass
        if expired:
            self._charm_reflow()
            self._charm_save_attached()
            try:
                self.toast("许愿符已经慢慢变透明消失了", 1800)
            except Exception:
                pass

    def _charm_restore_attached(self):
        """启动后恢复配置里保存的已贴符（已过期的不再恢复）。"""
        try:
            if getattr(self, "_charm_restored", False):
                return
            self._charm_restored = True
            if getattr(self, "_charm_attached", None):
                # 启动恢复前用户已经抢先贴了新的符，以现场为准
                return
            saved = self.cfg.get("charm_attached") or []
            if not isinstance(saved, list) or not saved:
                self.cfg["charm_attached"] = []
                return
            now = time.time()
            _start_s, total_s = self._charm_fade_spec()
            valid = []
            for it in saved[:CHARM_MAX]:
                try:
                    text = str(it.get("text") or "")[:4]
                    ts = float(it.get("ts", 0.0))
                except Exception:
                    continue
                if text and ts > 0 and (now - ts) < total_s:
                    valid.append((text, ts))
            for text, ts in valid:
                if len(self._charm_attached) < CHARM_MAX:
                    self._charm_attach(text, created_at=ts, save=False)
            if len(valid) != len(saved):
                self._charm_save_attached()
        except Exception:
            pass

    def _charm_fly_to_bottom(self, text, src_widget):
        try:
            # 最多贴 3 张：已经满了就把最早贴上的那张换下来
            while len(self._charm_attached) >= CHARM_MAX:
                self._charm_detach_index(0)
            idx_att = len(self._charm_attached)
            n = idx_att + 1
            m = self._charm_metrics()
            aw, ah = m["att_w"], m["att_h"]
            start_x, slot_step, _total = self._charm_slot_layout(n)
            tgt_left = start_x + idx_att * slot_step
            tgt_top = int(self.wy + self.win_h - m["stick_overlap"])
            tx, ty = tgt_left + aw / 2.0, tgt_top + ah / 2.0
            try:
                sx = src_widget.winfo_rootx() + src_widget.winfo_width() / 2.0
                sy = src_widget.winfo_rooty() + src_widget.winfo_height() / 2.0
            except Exception:
                sx = self.wx - 200.0
                sy = self.wy + 120.0
            try:
                if getattr(self, "_charm_fly", None) is not None:
                    self._charm_fly.destroy()
            except Exception:
                pass
            fly = tk.Toplevel(self.root)
            fly.overrideredirect(True)
            fly.configure(bg=CHARM_KEY_BG)
            try:
                fly.attributes("-topmost", self._aux_topmost())
                fly.attributes("-transparentcolor", CHARM_KEY_BG)
            except Exception:
                pass
            lab = tk.Label(fly, bg=CHARM_KEY_BG, bd=0)
            lab.pack()
            self._charm_fly = fly
            steps = 16
            def frame(step):
                try:
                    if self._charm_fly is not fly or not fly.winfo_exists():
                        return
                    t = min(1.0, step / float(steps))
                    ease = 1.0 - (1.0 - t) ** 3
                    cx = sx + (tx - sx) * ease
                    cy = sy + (ty - sy) * ease - math.sin(math.pi * t) * 64.0 * m["scale"]
                    start_w = max(aw, int(round(92 * m["scale"])))
                    start_h = max(ah, int(round(142 * m["scale"])))
                    w = int(round(start_w + (aw - start_w) * ease))
                    h = int(round(start_h + (ah - start_h) * ease))
                    im = render_charm(text, max(24, w), max(36, h), rot=0.0)
                    bg = Image.new("RGB", im.size, (1, 2, 3))
                    bg.paste(im, (0, 0), im)
                    ph = ImageTk.PhotoImage(bg)
                    lab.configure(image=ph)
                    lab.image = ph
                    fly.geometry(f"{im.size[0]}x{im.size[1]}+{int(cx - im.size[0] / 2)}+{int(cy - im.size[1] / 2)}")
                    self._aux_lift(fly)
                    if step < steps:
                        self.root.after(17, lambda: frame(step + 1))
                    else:
                        try:
                            fly.destroy()
                        except Exception:
                            pass
                        if self._charm_fly is fly:
                            self._charm_fly = None
                        self._charm_attach(text)
                except Exception:
                    try:
                        fly.destroy()
                    except Exception:
                        pass
                    if getattr(self, "_charm_fly", None) is fly:
                        self._charm_fly = None
            frame(0)
        except Exception:
            # 动画失败兜底：直接贴上
            try:
                if getattr(self, "_charm_fly", None) is not None:
                    self._charm_fly.destroy()
            except Exception:
                pass
            self._charm_fly = None
            self._charm_attach(text)

    def _charm_attach(self, text, created_at=None, save=True):
        try:
            # 悬浮窗下面最多只贴 3 张；超过 3 张时顶掉最早贴上的那张
            while len(self._charm_attached) >= CHARM_MAX:
                self._charm_detach_index(0)
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.configure(bg=CHARM_KEY_BG)
            try:
                win.attributes("-topmost", self._aux_topmost())
                win.attributes("-transparentcolor", CHARM_KEY_BG)
            except Exception:
                pass
            m = self._charm_metrics()
            aw, ah = m["att_w"], m["att_h"]
            lab = tk.Label(win, image=self._charm_photo(text, aw, ah, 0.0, keyed=True),
                           bg=CHARM_KEY_BG, bd=0)
            lab.pack()
            entry = {"text": text, "win": win, "label": lab, "angle": 0.0, "cx": 0, "top": 0,
                     "photo": None, "scheduled": False, "alpha": None, "size": (aw, ah),
                     "created_at": float(created_at) if created_at else time.time()}
            lab.bind("<Button-3>", lambda e, en=entry: self._charm_remove_entry(en))
            win.bind("<Button-3>", lambda e, en=entry: self._charm_remove_entry(en))
            # 鼠标左键双击符纸＝把它撕掉
            lab.bind("<Double-Button-1>", lambda e, en=entry: self._charm_tear_entry(en))
            # 鼠标按住左键拖动符纸也能把它撕掉
            for _w in (lab, win):
                _w.bind("<Button-1>", lambda e, en=entry: self._charm_drag_start(en, e))
                _w.bind("<B1-Motion>", lambda e, en=entry: self._charm_drag_move(en, e))
                _w.bind("<ButtonRelease-1>", lambda e, en=entry: self._charm_drag_end(en, e))
            self._charm_attached.append(entry)
            self._charm_reflow()
            self._charm_update_fade()
            self._charms_sync_visibility()
            if save:
                self._charm_save_attached()
            self._aux_lift(win)
            self._charm_next_sway = time.time() + random.uniform(3.0, 5.0)
        except Exception:
            pass

    def _charm_remove_entry(self, entry):
        try:
            if entry in self._charm_attached:
                self._charm_attached.remove(entry)
            entry["win"].destroy()
        except Exception:
            pass
        self._charm_reflow()
        self._charm_save_attached()

    def _charm_drag_start(self, entry, event):
        """按住左键：记下抓取点，拖出一定距离后松手就把这张符撕掉。"""
        try:
            if entry not in (getattr(self, "_charm_attached", None) or []):
                return
            win = entry.get("win")
            if win is None:
                return
            entry["dragging"] = True
            entry["drag_moved"] = False
            entry["drag_start"] = (int(event.x_root), int(event.y_root))
            entry["drag_off"] = (int(event.x_root - win.winfo_rootx()), int(event.y_root - win.winfo_rooty()))
            entry["drag_size"] = (int(win.winfo_width()), int(win.winfo_height()))
            self._aux_lift(win)
        except Exception:
            pass

    def _charm_drag_move(self, entry, event):
        try:
            if not entry.get("dragging") or entry not in (getattr(self, "_charm_attached", None) or []):
                return
            sx, sy = entry.get("drag_start", (0, 0))
            dx, dy = int(event.x_root) - sx, int(event.y_root) - sy
            if (dx * dx + dy * dy) >= 36:
                entry["drag_moved"] = True
            if entry.get("drag_moved"):
                ox, oy = entry.get("drag_off", (0, 0))
                w, h = entry.get("drag_size", entry.get("size", (62, 92)))
                place_toplevel_exact(entry["win"], int(w), int(h),
                                     int(event.x_root - ox), int(event.y_root - oy))
        except Exception:
            pass

    def _charm_drag_end(self, entry, event):
        try:
            if not entry.get("dragging"):
                return
            moved = bool(entry.get("drag_moved"))
            entry["dragging"] = False
            entry["drag_moved"] = False
            if entry not in (getattr(self, "_charm_attached", None) or []):
                return
            if moved:
                self._charm_tear_entry(entry)
            else:
                self._charm_reflow()
        except Exception:
            pass

    def _charm_tear_entry(self, entry):
        """鼠标左键双击已贴上的符：把它撕掉（移除下来）。"""
        try:
            if entry not in self._charm_attached:
                return
            txt = str(entry.get("text", ""))
            self._charm_attached.remove(entry)
            try:
                entry["win"].destroy()
            except Exception:
                pass
            self._charm_reflow()
            self._charm_save_attached()
            self.toast(f"已撕掉「{txt}」", 1300)
        except Exception:
            pass

    def _charm_apply_angle(self, entry, angle):
        """把符旋转到 angle（度），绕顶部中点摆动；保持贴住画框底边的中心不变。"""
        try:
            entry["angle"] = float(angle)
            m = self._charm_metrics()
            aw, ah = m["att_w"], m["att_h"]
            im = render_charm(entry["text"], aw, ah, rot=angle, bright=False)
            bg = Image.new("RGB", im.size, (1, 2, 3))
            bg.paste(im, (0, 0), im)
            ph = ImageTk.PhotoImage(bg)
            entry["photo"] = ph
            entry["size"] = (aw, ah)
            entry["label"].configure(image=ph)
            w, h = im.size
            x = int(entry["cx"] - w / 2.0)
            y = int(entry["top"] - max(0, (h - ah) * 0.45))
            place_toplevel_exact(entry["win"], w, h, x, y)
        except Exception:
            pass

    def _charm_slot_layout(self, n):
        """已贴 n 张符时，算出居中的起点 x 与间距：符与符之间始终留出空隙，不重叠。"""
        n = max(1, int(n))
        m = self._charm_metrics()
        aw, gap = m["att_w"], m["slot_gap"]
        win_w = max(aw, int(getattr(self, "win_w", 440)))
        avail = win_w - 6
        need = n * aw + max(0, n - 1) * gap
        if n > 1 and need > avail:
            gap = max(4, (avail - n * aw) // (n - 1))
        total = n * aw + max(0, n - 1) * gap
        start_x = int(self.wx + (win_w - total) // 2)
        return start_x, aw + gap, total

    def _charms_reflow(self):
        """兼容方法：窗口拖动/缩放时立即重排已贴上的符，让它们始终紧跟在悬浮窗下方。"""
        self._charm_reflow()

    def _charm_reflow(self):
        try:
            att = getattr(self, "_charm_attached", None) or []
            n = len(att)
            if n <= 0:
                return
            m = self._charm_metrics()
            aw, ah = m["att_w"], m["att_h"]
            start_x, step, _total = self._charm_slot_layout(n)
            top = int(self.wy + self.win_h - m["stick_overlap"])
            for i, e in enumerate(att):
                if e.get("dragging"):
                    continue
                # 窗口缩放导致符纸尺寸变化时，立刻重渲染成新的小尺寸
                if tuple(e.get("size") or ()) != (aw, ah):
                    try:
                        if abs(e.get("angle", 0.0)) > 0.1:
                            self._charm_apply_angle(e, e["angle"])
                        else:
                            ph = self._charm_photo(e["text"], aw, ah, 0.0, keyed=True)
                            e["label"].configure(image=ph)
                            e["photo"] = ph
                            e["size"] = (aw, ah)
                    except Exception:
                        pass
                e["cx"] = start_x + i * step + aw // 2
                e["top"] = top
                if abs(e.get("angle", 0.0)) > 0.1:
                    self._charm_apply_angle(e, e["angle"])
                else:
                    # 用 Tk geometry + Win32 SetWindowPos 双保险定位：拖动主窗时已贴符能立刻紧跟，不会卡在原位
                    place_toplevel_exact(e["win"], aw, ah,
                                         int(e["cx"] - aw / 2), top)
                    self._aux_lift(e["win"])
        except Exception:
            pass

    def _charm_sway_entry(self, entry):
        """一张符像被风吹过：轻轻左右摆两下再回正。"""
        try:
            self._charm_swaying = True
            seq = [3.5, -4.2, 2.8, -1.8, 1.0, 0.0]
            def step(i):
                try:
                    if entry not in self._charm_attached or not entry["win"].winfo_exists() or entry.get("dragging"):
                        self._charm_swaying = False
                        return
                    self._charm_apply_angle(entry, seq[i])
                    if i + 1 < len(seq):
                        self.root.after(88, lambda: step(i + 1))
                    else:
                        self._charm_apply_angle(entry, 0.0)
                        self._charm_swaying = False
                except Exception:
                    self._charm_swaying = False
            step(0)
        except Exception:
            self._charm_swaying = False

    def _charms_sync_visibility(self):
        """统一同步显示状态：挂件只在悬停时显示；已贴上的符默认常显（可用设置关闭）；大屏特效/托盘隐藏时全部收起。"""
        try:
            on = bool(getattr(self, "_charm_enabled", False))
            ctx = (on and not bool(getattr(self, "hidden", False))
                   and not bool(getattr(self, "overlay_active", False))
                   and not bool(getattr(self, "_context_menu_open", False)))
            tab_show = (ctx and bool(getattr(self, "_charm_tab_visible", False))
                        and not bool(getattr(self, "_charm_tab_hidden", False)))
            att_show = ctx and bool(self.cfg.get("charm_attached_show", True))
            def sync(win, show):
                if win is None:
                    return
                try:
                    st = win.state()
                    if show and st == "withdrawn":
                        win.deiconify()
                    elif not show and st != "withdrawn":
                        win.withdraw()
                except Exception:
                    pass
            sync(getattr(self, "_charm_tab_win", None), tab_show)
            for e in (getattr(self, "_charm_attached", None) or []):
                sync(e.get("win"), att_show)
            sync(getattr(self, "_charm_fly", None), ctx)
            if not ctx:
                self._charm_tab_visible = False
                self._charm_tab_hover = False
                self._charm_close_panel()
                self._charm_hide_tip()
            elif not tab_show:
                self._charm_hide_tip()
        except Exception:
            pass

    def _charms_apply_enabled(self):
        on = bool(self.cfg.get("charm_enabled", True))
        self._charm_enabled = on
        if not on:
            self._charm_tab_visible = False
            self._charm_tab_hover = False
            self._charm_close_panel()
            self._charm_hide_tip()
        try:
            self._charms_sync_visibility()
            if on:
                self._charm_hover_update()
                self._charms_sync_visibility()
                self._charm_place_tab(force=True)
                self._charm_reflow()
        except Exception:
            pass

    def _toggle_charm(self):
        try:
            val = bool(self._menu_charm_var.get())
        except Exception:
            val = not bool(self.cfg.get("charm_enabled", True))
        self.cfg["charm_enabled"] = val
        save_config(self.cfg)
        self._charms_apply_enabled()
        self.toast("左侧「许愿符」挂件：已显示" if val else "左侧「许愿符」挂件：已隐藏（可在设置里重新打开）", 1700)

    def _charms_housekeeping_loop(self):
        try:
            if bool(getattr(self, "_charm_enabled", False)):
                was_visible = bool(getattr(self, "_charm_tab_visible", False))
                self._charm_hover_update()
                self._charms_sync_visibility()
                if self._charm_tab_visible and not was_visible:
                    self._charm_place_tab(force=True)
                else:
                    self._charm_place_tab()
                self._charm_reflow()
                self._charm_update_fade()
                now = time.time()
                att = getattr(self, "_charm_attached", None) or []
                if (att and bool(self.cfg.get("charm_attached_show", True))
                        and not self._charm_swaying and now >= getattr(self, "_charm_next_sway", 0)
                        and not any(e.get("dragging") for e in att)
                        and not self.hidden and not getattr(self, "overlay_active", False)):
                    self._charm_next_sway = now + random.uniform(3.0, 5.0)
                    self._charm_sway_entry(random.choice(att))
        except Exception:
            pass
        try:
            self.root.after(380, self._charms_housekeeping_loop)
        except Exception:
            pass

    def _build_toolbar(self):
        # 悬停按钮栏做成独立无边框浮窗：鼠标移入时浮现在画框外“上方居中”，不会被画框裁掉
        try:
            if getattr(self, "bar_win", None) is not None:
                self.bar_win.destroy()
        except Exception:
            pass
        try:
            if self.bar is not None:
                self.bar.destroy()
        except Exception:
            pass
        self.bar_win = tk.Toplevel(self.root)
        self.bar_win.overrideredirect(True)
        self.bar_win.configure(bg="#161616")
        try:
            self.bar_win.attributes("-topmost", self._aux_topmost())
        except Exception:
            pass
        self.bar_win.withdraw()
        self.bar = tk.Frame(self.bar_win, bg="#161616", highlightthickness=1, highlightbackground="#3c3c3c",
                            padx=4, pady=3)
        self.bar.pack()
        self._action_btns = {}
        self.bar_visible = False
        self._bar_rect = (0, 0, 0, 0)
        self.bar_win.update_idletasks()
        self.bar_win.bind("<Enter>", lambda e: setattr(self, "_bar_hover", True))
        self.bar_win.bind("<Leave>", lambda e: setattr(self, "_bar_hover", False))
        try:
            if getattr(self, "_pin_img_off", None) is None:
                self._pin_img_off = ImageTk.PhotoImage(make_pin_icon((168, 168, 168, 255)))
                self._pin_img_on = ImageTk.PhotoImage(make_pin_icon((255, 209, 102, 255)))
        except Exception:
            self._pin_img_off = self._pin_img_on = None
        defs = {
            "prev": (lambda: self.prev_image(announce=True), {}),
            "pause": (self.toggle_pause, {}),
            "next": (lambda: self.next_image(announce=True), {}),
            "source": (self.show_source_menu, {"fg": "#8fd6ff"}),
            "topmost": (self.toggle_topmost, {}),
            "pin": (self.toggle_pin, {}),
            "wallpaper": (self.set_wallpaper, {"fg": "#ffd77a"}),
            "lock": (self.toggle_lock, {}),
            "hide": (self.hide_window, {}),
            "text": (self.toggle_hover_text, {}),
            "settings": (self.open_settings, {}),
            "close": (self.quit, {"fg": "#ff9f9f"}),
        }
        for key, display_name, short in TOOLBAR_ACTIONS:
            if key not in self.cfg.get("toolbar_actions", DEFAULT_ACTIONS):
                continue
            cmd, kw = defs[key]
            if key == "topmost":
                kw = dict(kw, image=self._pin_img_off)
            btn = FlatButton(self.bar, short, cmd, **kw)
            self._action_btns[key] = btn
        self._reflow_toolbar()
        self.update_toolbar_labels()

    def _reflow_toolbar(self):
        """5 个按钮排成一行（横向居中由外置浮窗位置控制，不再折行）。"""
        try:
            btns = list(self._action_btns.values())
            for b in btns:
                b.grid_forget()
                b.pack_forget()
            # 悬浮窗缩小时，顶部悬停按钮也跟着收小一点，不会压过小画框
            s = self._charm_metrics().get("scale", 1.0)
            fs = 8 if s >= 0.75 else 7
            pad_x = max(1, int(round(4 * max(0.6, s))))
            pad_y = 2 if s >= 0.75 else 1
            gap = 2 if s >= 0.75 else 1
            for b in btns:
                b.configure(font=("Microsoft YaHei UI", fs), padx=pad_x, pady=pad_y)
                b.pack(side="left", padx=gap, pady=0)
            if getattr(self, "bar_win", None) is not None:
                self.bar_win.update_idletasks()
                if self.bar_visible:
                    self._place_bar()
        except Exception:
            pass

    def _place_bar(self):
        """把悬停按钮栏放到悬浮窗正上方、水平居中；若上方没空间（窗口贴着屏幕顶）则放到正下方。"""
        try:
            if getattr(self, "bar_win", None) is None or not self.bar_visible:
                return
            self.bar_win.update_idletasks()
            bw = max(1, self.bar_win.winfo_reqwidth())
            bh = max(1, self.bar_win.winfo_reqheight())
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            bx = int(self.wx + (self.win_w - bw) / 2)
            bx = max(vx + 4, min(max(vx + 4, vx + vw - bw - 4), bx))
            by = int(self.wy - bh - 8)
            if by < vy + 4:
                by = int(self.wy + self.win_h + 8)
            self.bar_win.geometry(f"{bw}x{bh}+{bx}+{by}")
            self._bar_rect = (bx, by, bx + bw, by + bh)
        except Exception:
            pass

    def update_toolbar_labels(self):
        btns = getattr(self, "_action_btns", {})
        try:
            if "pause" in btns:
                btns["pause"].config(text="继续" if self.paused else "暂停")
            if "pin" in btns:
                btns["pin"].config(text="恢复" if self.pinned else "定格")
            if "lock" in btns:
                btns["lock"].config(text="解锁" if self.cfg.get("locked", False) else "固定")
            if "text" in btns:
                btns["text"].config(text="无字" if self.cfg.get("hover_show_label", False) else "文字")
            if "topmost" in btns:
                on = bool(self.cfg.get("topmost", False))
                btns["topmost"].set_look(
                    fg="#ffd166" if on else "#a8a8a8",
                    bg="#4a3410" if on else "#161616",
                    hover="#5e4315" if on else "#343434",
                    image=(self._pin_img_on if on else self._pin_img_off),
                    text="置顶",
                )
        except Exception:
            pass

    # ---------- auto aspect ratio
    def _apply_auto_ratio(self, base):
        """让窗口外框比例贴合当前图片，画面铺满内框，不出现黑边/白边；同时保持窗口整体面积大致不变，保持“小窗”感。"""
        if not self.cfg.get("auto_ratio", True):
            return
        try:
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            style = self._current_frame()
            ratio = base.width / max(1, base.height)
            base_w = max(MIN_WIN_W, min(1600, int(self.cfg.get("width", 440))))
            base_h = max(MIN_WIN_H, min(1200, int(self.cfg.get("height", 310))))
            area = base_w * base_h
            max_w = max(MIN_WIN_W + 20, min(1200, sw - 60))
            max_h = max(MIN_WIN_H + 20, min(1100, int(sh * 0.78)))
            fixed_b = self.cfg.get("frame_fixed", 0)

            def fw_(w, h):
                return frame_width_fixed(style, w, h, fixed_b)

            def dims_for_width(w):
                b = fw_(w, max(120, int(w / ratio)))
                h = int(round((w - 2 * b) / ratio)) + 2 * b
                return w, h

            W = int(round(math.sqrt(area * ratio)))
            W = max(MIN_WIN_W, min(1200, W))
            b = fw_(W, int(round(W / ratio)))
            H = int(round((W - 2 * b) / ratio)) + 2 * b
            if W > max_w:
                W = max_w
                W, H = dims_for_width(W)
            if H > max_h:
                H = max_h
                b = fw_(W, H)
                W = int(round((H - 2 * b) * ratio)) + 2 * b
                W = max(MIN_WIN_W, min(max_w, W))
                W, H = dims_for_width(W)
                if H > max_h:
                    H = max_h
            if H < MIN_WIN_H:
                H = MIN_WIN_H
                b = fw_(W, H)
                W = int(round((H - 2 * b) * ratio)) + 2 * b
                W = max(MIN_WIN_W, min(max_w, W))
                W, H = dims_for_width(W)
                H = max(MIN_WIN_H, min(max_h, H))
            W = max(MIN_WIN_W, min(max_w, W))
            H = max(MIN_WIN_H, min(max_h, H))
            if (W, H) != (self.win_w, self.win_h):
                # 以当前窗口的右下角为锚点缩放：窗口贴着右下角时始终稳在角落，放在别处也不会越聚越偏
                x0, y0 = self._real_win_pos()
                nx = x0 + self.win_w - W
                ny = y0 + self.win_h - H
                vx, vy, vw, vh = virtual_screen_rect(self.root)
                nx = max(vx, min(max(vx, vx + vw - W), nx))
                ny = max(vy, min(max(vy, vy + vh - H - 40), ny))
                dbg(f"auto_ratio base={base.size} cur=({self.win_w},{self.win_h}) pos0=({x0},{y0}) -> ({nx},{ny},{W},{H})")
                self._set_win_rect(nx, ny, W, H)
                self._reflow_toolbar()
        except Exception:
            pass

    def _hwnd(self):
        try:
            u = ctypes.windll.user32
            return u.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        except Exception:
            return None

    def _real_win_pos(self):
        """取窗口在屏幕上的真实左上角（Win32 口径，避免 Tk 在无边框窗口上的坐标偏差）。"""
        try:
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.GetWindowRect(self._hwnd(), ctypes.byref(r)):
                return int(r.left), int(r.top)
        except Exception:
            pass
        return int(self.wx), int(self.wy)

    def _set_win_rect(self, x, y, w, h):
        """一次性设置窗口位置和大小（位置+尺寸由 Win32 原子完成，Tk 再同步一次）。"""
        self.win_w, self.win_h = int(w), int(h)
        self.wx, self.wy = int(x), int(y)
        try:
            self.canvas.config(width=self.win_w, height=self.win_h)
        except Exception:
            pass
        try:
            # SWP_NOZORDER=0x4, SWP_NOACTIVATE=0x10
            ctypes.windll.user32.SetWindowPos(self._hwnd(), 0, self.wx, self.wy, self.win_w, self.win_h, 0x0004 | 0x0010)
        except Exception:
            pass
        try:
            self.root.geometry(f"{self.win_w}x{self.win_h}+{self.wx}+{self.wy}")
        except Exception:
            pass
        self.apply_round_region()
        try:
            self._charms_reflow()
            self._charm_place_tab()
        except Exception:
            pass
        try:
            dbg(f"set_win_rect req=({self.wx},{self.wy},{self.win_w},{self.win_h}) real={self._real_win_pos()} "
                f"tk=({self.root.winfo_x()},{self.root.winfo_y()},{self.root.winfo_width()},{self.root.winfo_height()})")
        except Exception:
            pass

    # ---------- interaction
    RESIZE_CURSORS = {
        "nw": "size_nw_se", "se": "size_nw_se",
        "ne": "size_ne_sw", "sw": "size_ne_sw",
        "e": "size_we", "w": "size_we",
        "n": "size_ns", "s": "size_ns",
    }

    def _resize_zone(self, x, y):
        """鼠标所在窗口边缘 / 四角区域：n/s/e/w/ne/nw/se/sw，画面中间返回 None。"""
        W, H = self.win_w, self.win_h
        edge = 8 if min(W, H) > 260 else 6
        corner = max(20, edge + 12)
        L, R = x <= edge, x >= W - 1 - edge
        T, B = y <= edge, y >= H - 1 - edge
        LC, RC = x <= corner, x >= W - 1 - corner
        TC, BC = y <= corner, y >= H - 1 - corner
        if LC and TC:
            return "nw"
        if RC and TC:
            return "ne"
        if LC and BC:
            return "sw"
        if RC and BC:
            return "se"
        if L:
            return "w"
        if R:
            return "e"
        if T:
            return "n"
        if B:
            return "s"
        return None

    def _set_cursor(self, zone):
        try:
            cur = self.RESIZE_CURSORS.get(zone or "", "")
            if self.canvas.cget("cursor") != cur:
                self.canvas.config(cursor=cur)
        except Exception:
            pass

    def _on_hover_motion(self, e):
        """鼠标移到窗口：显示左侧许愿符挂件；移到边缘 / 四角时显示对应缩放箭头。"""
        try:
            self._charm_tab_show_now()
        except Exception:
            pass
        if self._press is not None or self.cfg.get("locked", False):
            return
        self._set_cursor(self._resize_zone(e.x, e.y))

    def _on_leave(self, _e=None):
        if self._press is None:
            self._set_cursor(None)
        try:
            # 给鼠标从画框挪到左侧许愿符留一小段缓冲时间，离开画框后很快自动隐藏
            self._charm_hover_grace_until = time.time() + 0.30
        except Exception:
            pass

    def _on_press(self, e):
        self._press = (e.x_root, e.y_root, self.wx, self.wy, self.win_w, self.win_h, time.time())
        self._resize = None
        dbg(f"press at ({e.x_root},{e.y_root}) rel=({e.x},{e.y}) win=({self.wx},{self.wy},{self.win_w},{self.win_h})")
        # 点击悬浮窗后让它拿到键盘焦点：这样自定义快捷键（左/右/上/下等）才会生效
        try:
            self.root.focus_force()
        except Exception:
            pass
        if not self.cfg.get("topmost", False):
            # 未开启“始终置顶”时，被点到的画窗临时浮到最前（但不会压住之后激活的其他软件）
            try:
                self.root.lift()
            except Exception:
                pass
        zone = None if self.cfg.get("locked", False) else self._resize_zone(e.x, e.y)
        if self.cfg.get("locked", False):
            self._mode = "locked"
        elif zone:
            self._mode = "resize"
            ratio = 0.0
            if self.current_base is not None:
                ratio = self.current_base.width / max(1, self.current_base.height)
            elif self.win_h > 0:
                ratio = self.win_w / max(1, self.win_h)
            b = self._frame_b()
            if not self.cfg.get("frame_fixed"):
                # 从这次手动缩放开始，把边框厚度锁定为“最开始”的宽度，窗口拉多大边框都不变粗
                self.cfg["frame_fixed"] = int(b)
                dbg(f"frame_fixed locked at {b}px (zone={zone}, win={self.win_w}x{self.win_h})")
            self._resize = {
                "zone": zone, "ratio": ratio, "b": b,
                "iw": max(40, self.win_w - 2 * b), "ih": max(40, self.win_h - 2 * b),
                "x0": self.wx, "y0": self.wy, "w0": self.win_w, "h0": self.win_h,
                "px": e.x_root, "py": e.y_root,
            }
            self._set_cursor(zone)
        else:
            self._mode = "pending"

    def _on_motion(self, e):
        if not self._press or not self._mode or self._mode == "locked":
            return
        px, py, x0, y0, w0, h0, _t = self._press
        dx, dy = e.x_root - px, e.y_root - py
        if self._mode == "pending" and (abs(dx) > 3 or abs(dy) > 3):
            self._mode = "move"
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if self._mode == "move":
            vx, vy, vw, vh = virtual_screen_rect(self.root)
            nx = max(vx - self.win_w + 90, min(vx + vw - 90, x0 + dx))
            ny = max(vy, min(vy + vh - 50, y0 + dy))
            if (nx, ny) != (self.wx, self.wy):
                self.wx, self.wy = nx, ny
                self.root.geometry(f"{self.win_w}x{self.win_h}+{nx}+{ny}")
                try:
                    self._charm_place_tab()
                    self._charms_reflow()
                except Exception:
                    pass
        elif self._mode == "resize" and self._resize:
            self._resize_drag(e.x_root, e.y_root)

    def _resize_drag(self, px_now, py_now):
        """拖任意边缘 / 四角实时缩放窗口；默认锁住当前画面的宽高比，画面始终铺满不裁剪、不露边。"""
        rs = self._resize
        if not rs:
            return
        zone = rs["zone"]
        dx, dy = px_now - rs["px"], py_now - rs["py"]
        x0, y0, w0, h0 = rs["x0"], rs["y0"], rs["w0"], rs["h0"]
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        keep_ratio = bool(self.cfg.get("auto_ratio", True)) and rs["ratio"] > 0
        min_w, max_w = MIN_WIN_W, min(1600, max(MIN_WIN_W + 20, sw - 20))
        min_h, max_h = MIN_WIN_H, min(1200, max(MIN_WIN_H + 20, sh - 56))
        horiz = ("e" in zone) or ("w" in zone)
        vert = ("n" in zone) or ("s" in zone)
        if keep_ratio:
            ratio = rs["ratio"]
            iw0, ih0 = rs["iw"], rs["ih"]
            # 角部拖动时按位移更大的那个方向做主轴；单边拖动按该边方向
            if horiz and vert:
                use_w = abs(dx) >= abs(dy)
            else:
                use_w = horiz
            if use_w:
                ddx = dx if "e" in zone else -dx
                iw = iw0 + ddx
                ih = iw / ratio
            else:
                ddy = dy if "s" in zone else -dy
                ih = ih0 + ddy
                iw = ih * ratio
            b0 = rs["b"]
            iw_min = max(min_w - 2 * b0, (min_h - 2 * b0) * ratio, 24)
            iw_max = max(iw_min, min(max_w - 2 * b0, (max_h - 2 * b0) * ratio))
            iw = max(iw_min, min(iw_max, iw))
            ih = iw / ratio
            # 边框厚度固定为开始缩放时的宽度，不随窗口大小变化
            b = rs["b"]
            W = int(round(iw)) + 2 * b
            H = int(round(ih)) + 2 * b
        else:
            # 关闭“自动比例”时允许自由拉伸（不锁比例）
            W = w0 + (dx if "e" in zone else (-dx if "w" in zone else 0))
            H = h0 + (dy if "s" in zone else (-dy if "n" in zone else 0))
        W = max(min_w, min(max_w, int(round(W))))
        H = max(min_h, min(max_h, int(round(H))))
        # 锚定：拖左边固定右边缘，拖上边固定下边缘，窗口不会被“拖着跑”
        nx = x0 + w0 - W if "w" in zone else x0
        ny = y0 + h0 - H if "n" in zone else y0
        vx, vy, vw, vh = virtual_screen_rect(self.root)
        nx = max(vx, min(max(vx, vx + vw - W), nx))
        ny = max(vy, min(max(vy, vy + vh - H - 40), ny))
        if (nx, ny, W, H) != (self.wx, self.wy, self.win_w, self.win_h):
            self._set_win_rect(nx, ny, W, H)
            self._reflow_toolbar()
            self._live_resize_render()

    def _live_resize_render(self, force=False):
        """拖动缩放时实时重绘（约 30ms 一帧，避免卡顿；松手后强制补一帧最终尺寸）。"""
        now = time.time()
        if not force and now - getattr(self, "_last_resize_draw", 0.0) < 0.03:
            self._resize_draw_pending = True
            return
        self._last_resize_draw = now
        self._resize_draw_pending = False
        try:
            if self.current_base is not None:
                self.render()
            else:
                self.render_loading("正在加载图片…")
        except Exception:
            pass

    def _on_release(self, e):
        mode = self._mode
        self._mode = None
        press = self._press
        self._press = None
        if press:
            dbg(f"release mode={mode} now=({self.wx},{self.wy}) real={self._real_win_pos()}")
        if not press:
            return
        if mode in ("pending", "locked") and time.time() - press[6] < 1.2:
            # 单击可设为壁纸（按设置） / 双击隐藏或显示左侧许愿符 / 连续三击上香祈福
            self._handle_wallpaper_click()
        elif mode == "move":
            self.save_geometry()
        elif mode == "resize":
            self._set_cursor(None)
            self.cfg["width"], self.cfg["height"] = self.win_w, self.win_h
            if self._resize:
                # 把本次缩放的固定边框厚度写盘，之后换图 / 自动比例也用这个厚度
                self.cfg["frame_fixed"] = int(self._resize.get("b") or 0)
                self._resize = None
            try:
                save_config(self.cfg)
            except Exception:
                pass
            self.save_geometry()
            self._live_resize_render(force=True)

    def _handle_wallpaper_click(self):
        """壁纸点击手势识别：1 次按设置设壁纸，2 次隐藏/显示左侧许愿符，3 次触发上香祈福。"""
        try:
            now = time.time()
            if now - float(getattr(self, "_click_seq_last", 0.0)) > 0.72:
                self._click_seq_count = 0
            self._click_seq_count = int(getattr(self, "_click_seq_count", 0)) + 1
            self._click_seq_last = now
            try:
                if getattr(self, "_click_seq_job", None):
                    self.root.after_cancel(self._click_seq_job)
            except Exception:
                pass
            self._click_seq_job = None
            cnt = self._click_seq_count
            if cnt <= 1:
                if bool(self.cfg.get("click_to_wallpaper", False)):
                    self._click_seq_job = self.root.after(340, self._single_click_wallpaper)
            elif cnt == 2:
                # 先等一小会儿，确认不是连续第三击（三击要上香，不能顺手把许愿符藏了）
                self._click_seq_job = self.root.after(340, self._double_click_wallpaper)
            else:
                self._click_seq_count = 0
                self._click_seq_last = 0.0
                self._click_seq_job = None
                self._play_incense_ritual()
        except Exception:
            pass

    def _single_click_wallpaper(self):
        self._click_seq_job = None
        if bool(self.cfg.get("click_to_wallpaper", False)):
            self.set_wallpaper()

    def _double_click_wallpaper(self):
        self._click_seq_job = None
        self._toggle_charm_tab_by_click()

    def _on_menu(self, e):
        m = tk.Menu(self.root, tearoff=0, font=("Microsoft YaHei UI", 9))
        # 右键顶部直接换自定义图片 1–5（名称来自设置，例如「关公」）
        for i, s in enumerate(normalize_custom_slots(self.cfg.get("custom_slots"))):
            nm = (s.get("name") or "").strip() or f"图片{i+1}"
            p = s.get("path") or ""
            if p and os.path.isfile(p):
                m.add_command(label=f"{i+1}. {nm}", command=lambda idx=i: self.apply_custom_slot(idx))
            else:
                m.add_command(label=f"{i+1}. {nm}（未设置，去设置里选图）", state="disabled")
        m.add_separator()
        # 4 张现代霸气关公：每张一套自己的大屏特效（自己的抠像 + 自己的刀光动作/配色/音效）
        gm = tk.Menu(m, tearoff=0, font=("Microsoft YaHei UI", 9))
        for g in GUANYU_SHOWS:
            gm.add_command(
                label=f"{g['idx']}. {g['title']} · {g['sub'].split(' · ')[-1]}（{g['slash']}）",
                command=lambda gi=g["idx"]: self.play_guanyu_show(gi))
        m.add_cascade(label="⚔ 霸气关公 · 10 款专属大屏特效", menu=gm)
        self._menu_guanyu = gm
        m.add_separator()
        click_on = bool(self.cfg.get("click_to_wallpaper", False))
        m.add_command(label="设为桌面壁纸" + ("  （或单击图片）" if click_on else "  （右键菜单）"),
                      command=self.set_wallpaper)
        m.add_separator()
        m.add_command(label="下一张", command=lambda: self.next_image(announce=True))
        m.add_command(label="上一张", command=lambda: self.prev_image(announce=True))
        m.add_command(label=("继续轮播" if self.paused else "暂停轮播"), command=self.toggle_pause)
        m.add_command(label=("恢复轮播（取消定格）" if self.pinned else "定格这张画（不再轮播）"),
                      command=self.toggle_pin)
        m.add_separator()
        self._menu_frame_var = tk.StringVar(value=self._current_frame())
        fm = tk.Menu(m, tearoff=0, font=("Microsoft YaHei UI", 9))
        for key, name in FRAME_META:
            fm.add_radiobutton(label=name, variable=self._menu_frame_var, value=key,
                               command=lambda k=key: self.set_frame(k))
        m.add_cascade(label="边框风格", menu=fm)
        # 快速选择要播放的文件夹 / 图源
        srcs = list_sources(self.cfg)
        self._menu_source_var = tk.StringVar(value=self.cfg.get("active_source", "all"))
        sm = tk.Menu(m, tearoff=0, font=("Microsoft YaHei UI", 9))
        sm.add_radiobutton(label="全部已启用图源（混合轮播）", value="all", variable=self._menu_source_var,
                           command=lambda: self.set_active_source("all"))
        if srcs:
            sm.add_separator()
        for k, label in srcs:
            if k == "all":
                continue
            sm.add_radiobutton(label=label, value=k, variable=self._menu_source_var,
                               command=lambda kk=k: self.set_active_source(kk))
        sm.add_separator()
        sm.add_command(label="下一个图源 / 文件夹", command=lambda: self.cycle_source(1))
        sm.add_command(label="上一个图源 / 文件夹", command=lambda: self.cycle_source(-1))
        sm.add_command(label="管理图源（设置）…", command=self.open_settings)
        m.add_cascade(label="快速选择播放的文件夹 / 图源", menu=sm)
        self._menu_source = sm
        self._menu_topmost_var = tk.BooleanVar(value=bool(self.cfg.get("topmost", False)))
        m.add_checkbutton(label="始终置顶于所有窗口之前（不勾选=只贴桌面，可被其他窗口遮住）",
                          variable=self._menu_topmost_var,
                          command=lambda: self.toggle_topmost(bool(self._menu_topmost_var.get())))
        self._menu_theme_var = tk.BooleanVar(value=bool(self.cfg.get("theme_fx", True)))
        m.add_checkbutton(label="图源专属特效（霸气关公 → 青龙耀金边框 + 火星流光）",
                          variable=self._menu_theme_var,
                          command=self._toggle_theme_fx)
        self._menu_slot_fx_var = tk.BooleanVar(value=bool(self.cfg.get("slot_fx", True)))
        m.add_checkbutton(label="右键换图时播放全屏霸气弹出特效（抠像登台 + 特效音）",
                          variable=self._menu_slot_fx_var,
                          command=self._toggle_slot_fx)
        self._menu_charm_var = tk.BooleanVar(value=bool(self.cfg.get("charm_enabled", True)))
        m.add_checkbutton(label="左侧「许愿符」好运挂件（点击许愿得 3 张符，可贴在画框下方）",
                          variable=self._menu_charm_var,
                          command=self._toggle_charm)
        self._menu_lock_var = tk.BooleanVar(value=bool(self.cfg.get("locked", False)))
        m.add_checkbutton(label="固定窗口位置（锁定后拖不动）", variable=self._menu_lock_var,
                          command=self.toggle_lock)
        self._menu_hover_text_var = tk.BooleanVar(value=bool(self.cfg.get("hover_show_label", False)))
        m.add_checkbutton(label="悬停时显示文字介绍", variable=self._menu_hover_text_var,
                          command=self.toggle_hover_text)
        self._menu_click_var = tk.BooleanVar(value=click_on)
        m.add_checkbutton(label="单击图片直接设为壁纸", variable=self._menu_click_var,
                          command=self._toggle_click_wallpaper)
        m.add_separator()
        m.add_command(label="收藏这张到收藏夹", command=self.collect_current)
        m.add_command(label="消失到任务栏（点任务栏小图标唤回）", command=self.hide_window)
        m.add_separator()
        m.add_command(label="设置…", command=self.open_settings)
        m.add_command(label="打开收藏夹", command=lambda: self._safe_open(FAV_DIR))
        m.add_separator()
        m.add_command(label=f"关于{APP_NAME}", command=self.show_about)
        m.add_command(label=f"退出{APP_NAME}（同时移除任务栏图标）", command=self.quit)
        self._menu = m
        self._menu_frame = fm
        # 右键菜单打开期间，许愿符挂件 / 许愿弹窗 / 已贴的符都不置顶在菜单面板上
        try:
            self._context_menu_open = True
            self._charm_hide_tip()
            self._charm_close_panel()
            self._charm_tab_visible = False
            self._charm_sync_tab_only()
            self._charms_sync_visibility()
        except Exception:
            pass
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            try:
                m.grab_release()
            except Exception:
                pass
            self._context_menu_open = False
            try:
                self._charm_hover_grace_until = 0.0
                self._charm_hover_update()
                self._charms_sync_visibility()
                self._charm_sync_tab_only()
            except Exception:
                pass

    def set_frame(self, key: str):
        if key not in FRAME_NAMES:
            return
        self.cfg["frame"] = key
        # 画框宽度若已自定义 / 已锁定，换风格时保持不变（想改宽度可在设置里调，或调成 0 自动）
        save_config(self.cfg)
        if self.current_base is not None:
            self._apply_auto_ratio(self.current_base)
            self.render()
        else:
            self.render_loading("正在加载图片…", "边框：" + FRAME_NAMES[key])
        if (bool(self.cfg.get("theme_fx", True)) and key != THEME_GUANYU
                and item_theme(getattr(self, "current", None)) == THEME_GUANYU):
            self.toast("关公专属特效生效中：想换边框请先在右键菜单关闭「图源专属特效」", 2300)
        else:
            self.toast("边框：" + FRAME_NAMES[key], 1500)

    def _toggle_theme_fx(self):
        val = bool(self._menu_theme_var.get())
        self.cfg["theme_fx"] = val
        save_config(self.cfg)
        if self.current_base is not None:
            self._apply_auto_ratio(self.current_base)
            self.render()
        self.toast("图源专属特效：已开启（霸气关公自动套青龙耀金）" if val else "图源专属特效：已关闭", 1600)

    def _toggle_slot_fx(self):
        val = bool(self._menu_slot_fx_var.get())
        self.cfg["slot_fx"] = val
        save_config(self.cfg)
        self.toast("右键换图全屏特效：已开启" if val else "右键换图全屏特效：已关闭（只直接换图）", 1600)

    def apply_custom_slot(self, idx):
        """右键菜单 1–5：立刻把自定义图片换成当前画面并定格；按设置播放全屏弹出特效与音效。"""
        slots = normalize_custom_slots(self.cfg.get("custom_slots"))
        if idx < 0 or idx >= len(slots):
            return
        s = slots[idx]
        path = s.get("path") or ""
        if not path or not os.path.isfile(path):
            self.toast(f"图片 {idx+1} 还没设置，请在 设置 → 自定义图片 里选图", 2200)
            return
        name = (s.get("name") or "").strip() or f"图片{idx+1}"
        try:
            with Image.open(path) as im:
                im.load()
                base = to_rgb(im)
        except Exception as e:
            self.toast("这张图片打不开：" + short_err(e), 2400)
            return
        prev_theme = item_theme(getattr(self, "current", None))
        item = Item(source="自定义图片", title=name, artist="自定义图片", preview=path, full=path, is_local=True)
        self.current = item
        self.current_base = base
        self.loading_error_shown = False
        new_theme = item_theme(item)
        # 手动右键选图 / 试放后默认暂停轮播：定在选中的这张，不自动切到下一张
        self.paused = True
        self.pinned = False
        self.waiting_next = False
        # 持久化“手动固定壁纸 + 暂停轮播”：重启/进出设置后仍显示这张，不会自动切走
        self.cfg["paused"] = True
        self.cfg["manual_current"] = {"kind": "custom", "index": int(idx), "path": path, "name": name}
        try:
            save_config(self.cfg)
        except Exception:
            pass
        if new_theme == THEME_GUANYU and prev_theme != THEME_GUANYU:
            self._fx_boost = 1.0 if bool(self.cfg.get("theme_fx", True)) else 0.0
            if bool(self.cfg.get("theme_fx", True)):
                self.toast("关公专属特效：青龙耀金 · 霸气登场", 1600)
        elif new_theme != THEME_GUANYU:
            self._fx_boost = 0.0
        self._apply_auto_ratio(base)
        self.render()
        self.last_advance = time.time()
        self.update_toolbar_labels()
        if bool(self.cfg.get("slot_fx", True)):
            # 大屏特效期间先不显示来源条/提示；等特效播完再由 _tick 弹出来源信息
            self._pending_after = (item, f"已换成：{name}（已暂停轮播；右键「继续轮播」继续）")
            self.play_slot_show(item, s)
        else:
            self._show_image_info(item, hold=5.5)
            self.toast(f"已换成：{name}（已暂停轮播；右键「继续轮播」继续）", 1800)

    def play_guanyu_show(self, idx_1based, opacity=None, manual=True):
        """右键「霸气关公 · 4 款专属大屏特效」：切到对应那张关公图并定格，再播它自己的大屏刀光特效。"""
        meta = guanyu_show_by_idx(idx_1based)
        if meta is None:
            return
        root = guanyu_root()
        path = str(root / meta["image"]) if root is not None else ""
        if not path or not os.path.isfile(path):
            self.toast("没找到「霸气关公」文件夹里的关公图，请确认它在程序旁边", 2600)
            return
        try:
            with Image.open(path) as im:
                im.load()
                base = to_rgb(im)
        except Exception as e:
            self.toast("这张关公图打不开：" + short_err(e), 2400)
            return
        title = meta["title"] + " · " + meta["sub"].split(" · ")[-1]
        item = Item(source="霸气关公", title=title, artist="霸气关公",
                    preview=path, full=path, is_local=True)
        prev_theme = item_theme(getattr(self, "current", None))
        # 手动从右键菜单选关公：同样默认暂停轮播，不自动切走
        self.paused = True
        self.pinned = False
        self.waiting_next = False
        if manual:
            self.cfg["paused"] = True
            self.cfg["manual_current"] = {"kind": "guanyu", "index": int(idx_1based), "path": path, "name": title}
            try:
                save_config(self.cfg)
            except Exception:
                pass
        self.current = item
        self.current_base = base
        self.loading_error_shown = False
        if prev_theme != THEME_GUANYU:
            self._fx_boost = 1.0 if bool(self.cfg.get("theme_fx", True)) else 0.0
        self._apply_auto_ratio(base)
        self.render()
        self.last_advance = time.time()
        self.update_toolbar_labels()
        if bool(self.cfg.get("slot_fx", True)):
            self._pending_after = (item, f"霸气关公 · {meta['title']}（{meta['sub']}；已暂停轮播）")
            self.play_slot_show(item, {"path": path, "sfx": True, "guanyu_style": meta["style"]}, opacity=opacity)
        else:
            self._show_image_info(item, hold=5.5)
            self.toast(f"霸气关公 · {meta['title']}（已暂停轮播）", 1900)

    def show_about(self):
        """关于弹窗：版本与创作者简要信息。"""
        try:
            messagebox.showinfo(
                f"关于 {APP_NAME} {VERSION_TAG}",
                f"{APP_NAME} {VERSION_TAG}\n\n"
                f"{CREDIT_LINE}\n\n"
                "桌面悬浮画廊小工具：自动轮播图片、单击设为壁纸、右键换图与大屏特效。",
                parent=self.root)
        except Exception:
            pass

    def play_slot_show(self, item, slot, opacity=None):
        """全屏霸气弹出特效（只在手动换图时调用）：透明浮层只显示对应关公抠像 + 礼物特效，不压暗桌面。
        4 张现代关公各用自己那张图的透明抠像、自己的刀光动作轨迹与配色音效；其它自定义图片用金色相框卡片。"""
        try:
            if getattr(self, "overlay", None) is not None:
                self.overlay.finish()
        except Exception:
            pass
        try:
            theme = item_theme(item) or "generic"
            style = "classic"
            cut = None
            sfx_name = "sfx_guanyu_show.wav"
            if theme == THEME_GUANYU:
                style = guanyu_style_for(item=item, slot=slot, path=slot.get("path"),
                                         name=(slot.get("name") or ""), title=(getattr(item, "title", "") or ""))
                meta = guanyu_show_by_style(style)
                cut_name = meta["cutout"] if meta else "guanyu_02_qinglong.png"
                sfx_name = meta["sfx"] if meta else "sfx_guanyu_show.wav"
                cut = asset_file(cut_name)
                if not cut:
                    cut = asset_file("guanyu_02_qinglong.png") or asset_file("guanyu_cutout.png")
                if cut and not os.path.isfile(cut):
                    cut = None
            sfx = asset_file(sfx_name) if bool(slot.get("sfx", True)) else None
            if sfx and not os.path.isfile(sfx):
                sfx = None
            if opacity is None:
                opacity = self.cfg.get("slot_fx_opacity", 0.92)
            self.overlay = ShowcaseOverlay(self, theme=theme, image_path=slot.get("path"),
                                           cutout_path=cut, sfx_path=sfx, opacity=opacity, style=style)
            try:
                self._charms_sync_visibility()
            except Exception:
                pass
        except Exception as e:
            self.overlay = None
            self.overlay_active = False
            try:
                self.modal_open = False
            except Exception:
                pass
            self.toast("大屏特效播放失败：" + short_err(e), 2200)

    def _toggle_click_wallpaper(self):
        val = bool(self._menu_click_var.get())
        self.cfg["click_to_wallpaper"] = val
        save_config(self.cfg)
        if self.current_base is not None:
            self.render()
        self.toast("已开启：单击图片直接设为壁纸" if val else "已关闭：单击图片不再自动改壁纸", 1900)

    @staticmethod
    def _safe_open(path):
        try:
            os.startfile(str(path))
        except Exception:
            pass

    # ---------- wallpaper
    def post(self, fn):
        self._ui_msgs.put(fn)

    def toast(self, text, ms=1800):
        try:
            self.toast_label.config(text=text)
            self.toast_label.place(relx=0.5, rely=1.0, y=-14, anchor="s")
            self.toast_label.lift()
            if self._toast_after:
                self.root.after_cancel(self._toast_after)
            self._toast_after = self.root.after(ms, self._hide_toast)
        except Exception:
            pass

    def _hide_toast(self):
        self._toast_after = None
        try:
            self.toast_label.place_forget()
        except Exception:
            pass

    def set_wallpaper(self):
        item = self.current
        if item is None:
            self.toast("图片还在加载，稍等一下…", 1300)
            return
        self.toast("正在准备壁纸…", 1500)
        threading.Thread(target=self._wallpaper_worker, args=(item,), daemon=True).start()

    def _wallpaper_worker(self, item: Item):
        try:
            im = None
            if item.is_local:
                with Image.open(item.full) as src:
                    src.load()
                    im = to_rgb(src)
            else:
                try:
                    raw = download_bytes(item.full, timeout=60, tries=2)
                    with Image.open(io.BytesIO(raw)) as src:
                        src.load()
                        im = to_rgb(src)
                except Exception:
                    # 高清原图下载失败时，退回已缓存的预览图
                    with Image.open(item.preview) as src:
                        src.load()
                        im = to_rgb(src)
            if im.mode != "RGB":
                im = im.convert("RGB")
            if max(im.size) > 3840:
                im.thumbnail((3840, 3840), Image.LANCZOS)
            out = WALL_DIR / f"wallpaper_{int(time.time() * 1000)}.jpg"
            im.save(out, "JPEG", quality=95)
            apply_wallpaper(str(out))
            # 清理旧壁纸文件，保留最近 2 个
            olds = sorted(WALL_DIR.glob("wallpaper_*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
            for p in olds[2:]:
                try:
                    p.unlink()
                except Exception:
                    pass
            self.post(lambda: self.toast("已设为桌面壁纸 ✓", 2200))
        except Exception as e:
            msg = "设置壁纸失败：" + short_err(e)
            self.post(lambda m=msg: self.toast(m, 3500))

    def collect_current(self):
        item = self.current
        if item is None:
            return
        try:
            if item.is_local:
                src_path = item.full
            else:
                src_path = item.preview
            with Image.open(src_path) as src:
                src.load()
                im = to_rgb(src)
            name = sanitize_filename(item.title)
            dest = FAV_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{name}.jpg"
            im.save(dest, "JPEG", quality=94)
            self.toast("已收藏到收藏夹文件夹 ✓", 2200)
        except Exception as e:
            self.toast("收藏失败：" + short_err(e), 3000)

    # ---------- toolbar / settings
    def show_bar(self):
        if self.hidden or getattr(self, "overlay_active", False) or getattr(self, "bar_win", None) is None:
            return
        if not self.bar_visible:
            self.bar_visible = True
            self._place_bar()
            try:
                self.bar_win.deiconify()
                self._aux_lift(self.bar_win)
                self.bar_win.attributes("-topmost", self._aux_topmost())
            except Exception:
                pass
            self._place_bar()
        else:
            self._place_bar()

    def hide_bar(self):
        if self.bar_visible or getattr(self, "bar_win", None) is not None:
            self.bar_visible = False
            self._bar_rect = (0, 0, 0, 0)
            try:
                if getattr(self, "bar_win", None) is not None:
                    self.bar_win.withdraw()
            except Exception:
                pass

    def open_settings_from_tray(self):
        """任务栏托盘右键「打开设置…」：直接打开设置（隐藏到托盘时先唤回悬浮窗）。"""
        try:
            if self.hidden:
                self.show_window()
        except Exception:
            pass
        self.open_settings()

    def open_settings(self):
        try:
            if self._settings is not None and self._settings.winfo_exists():
                try:
                    hwnd = self._settings._win_hwnd()
                    if hwnd and ctypes.windll.user32.IsIconic(hwnd):
                        ctypes.windll.user32.ShowWindow(hwnd, 9)   # SW_RESTORE
                        self._settings._regrab_modal()
                except Exception:
                    pass
                self._settings.lift()
                self._settings.focus_set()
                return
        except Exception:
            pass
        self._settings = None
        try:
            self._settings = SettingsDialog(self)
        except Exception as e:
            self.modal_open = False
            self._settings = None
            messagebox.showerror("设置", "打开设置窗口失败：" + short_err(e))

    def apply_config(self, new_cfg, restore_paused=None, restore_pinned=None):
        old_cfg = self.cfg
        if restore_paused is None:
            was_paused = bool(new_cfg.get("paused", self.paused))
        else:
            was_paused = bool(restore_paused)
        was_pinned = bool(self.pinned) if restore_pinned is None else bool(restore_pinned)
        # 恢复自动轮播时解除“手动固定壁纸”锁定；暂停时保留固定壁纸
        new_cfg["paused"] = bool(was_paused)
        if not was_paused:
            new_cfg["manual_current"] = None
        self.cfg = new_cfg
        save_config(self.cfg)
        self.win_w = int(new_cfg["width"])
        self.win_h = int(new_cfg["height"])
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        vx, vy, vw, vh = virtual_screen_rect(self.root)
        self.wx = max(vx, min(max(vx, vx + vw - self.win_w), self.wx))
        self.wy = max(vy, min(max(vy, vy + vh - self.win_h - 40), self.wy))
        self.canvas.config(width=self.win_w, height=self.win_h)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.wx}+{self.wy}")
        self.root.attributes("-alpha", float(new_cfg.get("opacity", 0.97)))
        set_frame_glow(bool(new_cfg.get("frame_glow", True)))
        if new_cfg.get("active_source", "all") not in [k for k, _ in list_sources(new_cfg)]:
            new_cfg["active_source"] = "all"
        self.cfg = new_cfg
        self._apply_topmost()
        self.apply_round_region()
        set_autostart(bool(new_cfg.get("autostart", False)))
        self.save_geometry()
        # 重建悬浮快捷按钮栏
        self.bar_visible = False
        self._build_toolbar()
        self._bind_canvas_keys()
        # 只有图源变了、或目前根本没有画面时才重建画廊；
        # 只改外观 / 尺寸 / 轮播等设置时原地重绘当前这张，不闪加载、不回到第一张。
        source_changed = _source_signature(old_cfg) != _source_signature(self.cfg)
        if source_changed or self.current is None:
            if self.engine:
                self.engine.stop()
            self.engine = Engine(self.cfg)
            self.items = []
            self.pos = -1
            self.waiting_next = False
            manual_restored = False
            if was_paused:
                # 手动固定的壁纸不因改设置/重建图源而被换掉，继续显示原来那张
                try:
                    manual_restored = self._load_manual_item()
                    if manual_restored:
                        self.items = [self.current]
                        self.pos = 0
                except Exception:
                    manual_restored = False
            if not manual_restored:
                self.current = None
                self.current_base = None
                self.show_loading("正在准备画廊…", "已应用新设置")
                self.root.after(100, self.next_image)
        elif self.current_base is not None:
            try:
                self._apply_auto_ratio(self.current_base)
            except Exception:
                pass
            self.render()
        # 保留打开设置前的暂停/定格状态：手动选图暂停的，保存设置后仍然暂停
        self.paused = was_paused
        self.pinned = was_pinned
        self.hovering = False
        self.last_advance = time.time()
        self.update_toolbar_labels()
        try:
            self._charms_apply_enabled()
            self._charm_place_tab(force=True)
            self._charms_reflow()
        except Exception:
            pass
        trim_working_set()

    # ---------- 设置窗口的“实时预览”（不写盘，取消可还原）
    def preview_config(self, new_cfg):
        """设置窗口里的每次改动：立刻把效果预览到悬浮窗，但不保存到磁盘；点“取消”由 cancel_preview 还原。"""
        try:
            old = self.cfg
            self.cfg = copy.deepcopy(new_cfg)
            self.cfg["shortcuts"] = normalize_shortcuts(self.cfg.get("shortcuts"))
            set_frame_glow(bool(self.cfg.get("frame_glow", True)))
            try:
                self.root.attributes("-alpha", float(self.cfg.get("opacity", 0.97)))
            except Exception:
                pass
            self._apply_topmost()
            # 悬停快捷按钮栏
            if list(old.get("toolbar_actions", [])) != list(self.cfg.get("toolbar_actions", [])):
                self.bar_visible = False
                self._build_toolbar()
            if not self.cfg.get("hover_toolbar", True) and self.bar_visible:
                self.hide_bar()
            # 图源（文件夹启用 / 当前播放 / 在线源）变了 → 静默重建图片流水线，当前画面先保留
            if _source_signature(old) != _source_signature(self.cfg):
                if self.engine:
                    self.engine.stop()
                self.engine = Engine(self.cfg)
                self.items = []
                self.pos = -1
                self.waiting_next = True
            # 尺寸 / 比例 / 边框 / 文字 → 立刻重绘
            if self.current_base is not None:
                self._apply_auto_ratio(self.current_base)
                self.render()
            elif not self.waiting_next:
                self.render_loading("正在加载图片…")
            self._bind_canvas_keys()
            self.update_toolbar_labels()
            try:
                self._charms_apply_enabled()
            except Exception:
                pass
        except Exception:
            pass

    def cancel_preview(self, orig_cfg, restore_paused=None, restore_pinned=None):
        """设置里点了“取消”或关掉窗口：只还原预览期间改过的设置，不打断当前画面和原来的暂停状态。"""
        try:
            preview_cfg = self.cfg
            was_paused = bool(self.paused) if restore_paused is None else bool(restore_paused)
            was_pinned = bool(self.pinned) if restore_pinned is None else bool(restore_pinned)
            self.cfg = copy.deepcopy(orig_cfg)
            self.cfg["paused"] = bool(was_paused)
            if not was_paused:
                self.cfg["manual_current"] = None
            set_frame_glow(bool(self.cfg.get("frame_glow", True)))
            self._apply_topmost()
            try:
                self.root.attributes("-alpha", float(self.cfg.get("opacity", 0.97)))
            except Exception:
                pass
            self.bar_visible = False
            self._build_toolbar()
            self._bind_canvas_keys()
            source_changed = _source_signature(preview_cfg) != _source_signature(self.cfg)
            manual_restored = False
            if was_paused:
                # 取消设置时，如果原来手动固定了壁纸，要恢复回那张，不能停在预览试放的图上
                try:
                    manual_restored = self._load_manual_item()
                except Exception:
                    manual_restored = False
            if source_changed:
                if self.engine:
                    self.engine.stop()
                self.engine = Engine(self.cfg)
                self.items = []
                self.pos = -1
                self.waiting_next = False
                if manual_restored:
                    self.items = [self.current]
                    self.pos = 0
                else:
                    self.current = None
                    self.current_base = None
                    self.show_loading("正在准备画廊…", "已取消修改，恢复原设置")
                    self.root.after(100, self.next_image)
            elif manual_restored:
                self.items = [self.current]
                self.pos = 0
            elif self.current is None:
                self.waiting_next = False
                self.show_loading("正在准备画廊…", "已取消修改，恢复原设置")
                self.root.after(100, self.next_image)
            elif self.current_base is not None:
                try:
                    self._apply_auto_ratio(self.current_base)
                except Exception:
                    pass
                self.render()
            self.paused = was_paused
            self.pinned = was_pinned
            self.hovering = False
            self.last_advance = time.time()
            self.update_toolbar_labels()
            try:
                self._charms_apply_enabled()
                self._charm_place_tab(force=True)
                self._charms_reflow()
            except Exception:
                pass
        except Exception:
            pass

    def quit(self):
        try:
            self._stop_tray()
            if self.engine:
                self.engine.stop()
            self.save_geometry()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # ---------- periodic tick
    def _drain_msgs(self):
        for _ in range(20):
            try:
                fn = self._ui_msgs.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                pass

    def _tick(self):
        resume_delay = 300   # 空闲省电：没悬停 / 没弹条 / 没特效时每 0.3 秒醒一次（原来 0.12 秒）
        try:
            self._drain_msgs()
            # 等待的下一张到了吗
            if self.waiting_next and self.engine:
                item = self.engine.pop()
                if item is not None:
                    if self._accept(item):
                        self.waiting_next = False
                elif self.current is None:
                    if (self.engine.last_error and time.time() - self.load_started > 4
                            and not self.loading_error_shown):
                        self.loading_error_shown = True
                        self.render_loading("暂时没加载出图片", self.engine.last_error + " · 正在自动重试")
            # 自动轮播（暂停或定格时都不轮播）
            if (self.current is not None and not self.paused and not self.pinned
                    and not self.waiting_next):
                if time.time() - self.last_advance >= int(self.cfg.get("interval", 20)):
                    self.next_image()
            # 鼠标悬停状态：按设置显示/隐藏文字与快捷按钮栏
            px, py = self.root.winfo_pointerxy()
            inside = inside_bar = False
            if self.hidden:
                if self.bar_visible:
                    self.hide_bar()
            else:
                px, py = self.root.winfo_pointerxy()
                inside = (self.wx <= px <= self.wx + self.win_w) and (self.wy <= py <= self.wy + self.win_h)
                br = getattr(self, "_bar_rect", (0, 0, 0, 0)) or (0, 0, 0, 0)
                inside_bar = (self.bar_visible and br[2] > br[0]
                              and (br[0] - 2 <= px <= br[2] + 2) and (br[1] - 2 <= py <= br[3] + 2))
                if inside != self.hovering:
                    self.hovering = inside
                    if (self.current_base is not None and not self.cfg.get("show_label", False)
                            and self.cfg.get("hover_show_label", False)):
                        self.render()
                want_bar = ((inside or inside_bar) and bool(self.cfg.get("hover_toolbar", True))
                            and bool(self._action_btns) and not self.modal_open
                            and not getattr(self, "overlay_active", False))
                if want_bar and not self.bar_visible and self._mode is None:
                    self.show_bar()
                elif not want_bar and self.bar_visible and self._mode is None:
                    self.hide_bar()
                elif self.bar_visible:
                    self._place_bar()
            # 来源信息条：几秒后自动消失；鼠标移开画框 / 悬停栏 / 信息条就立刻消失
            if getattr(self, "_info_visible", False):
                now_t = time.time()
                ir = getattr(self, "_info_rect", (0, 0, 0, 0)) or (0, 0, 0, 0)
                inside_info = (ir[2] > ir[0] and (ir[0] - 2 <= px <= ir[2] + 2) and (ir[1] - 2 <= py <= ir[3] + 2))
                pointer_left = not (inside or inside_bar or inside_info)
                leave_hide = pointer_left and (now_t - getattr(self, "_info_shown_at", 0) >= 0.28)
                if (now_t >= getattr(self, "_info_until", 0) or self.hidden
                        or self.modal_open or getattr(self, "overlay_active", False) or leave_hide):
                    self.hide_info()
                else:
                    self._place_info()
            # 大屏特效播完后：补弹来源信息条 + 换图提示（手动换图时才会走到这里）
            if (getattr(self, "_pending_after", None) is not None and getattr(self, "overlay", None) is None
                    and not self.hidden and not self.modal_open and not getattr(self, "overlay_active", False)):
                try:
                    p_item, p_msg = self._pending_after
                    self._pending_after = None
                    if self.current is p_item:
                        self._show_image_info(p_item, hold=5.0)
                        if p_msg:
                            self.toast(p_msg, 1800)
                except Exception:
                    self._pending_after = None
            # 拖动缩放时被节流的最后一帧，补画出来
            if self._resize_draw_pending and self._mode == "resize":
                self._live_resize_render(force=True)
            # 有交互 / 有浮层时保持灵敏，空闲时降到 0.3 秒一次
            busy = (self.hovering or self.bar_visible or bool(getattr(self, "_info_visible", False))
                    or self.waiting_next or self._mode is not None
                    or bool(getattr(self, "overlay_active", False))
                    or getattr(self, "_pending_after", None) is not None
                    or bool(getattr(self, "_resize_draw_pending", False))
                    or bool(getattr(self, "_charm_busy", False)))
            resume_delay = 80 if busy else 300
        except Exception:
            pass
        finally:
            try:
                self.root.after(resume_delay, self._tick)
            except Exception:
                pass

    def run(self):
        self.root.mainloop()


SHOW_EVENT_NAME = "Local\\xuanzhu_ShowEvent_v1"


class ShowSignal:
    """单实例 + “唤回窗口”信号：窗口被隐藏或已运行时，再次双击程序会通知它把窗口显示出来。"""

    def __init__(self):
        self.handle = None
        self.already_exists = False
        if sys.platform == "win32":
            try:
                k32 = ctypes.windll.kernel32
                k32.CreateEventW.restype = ctypes.c_void_p
                k32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_bool, ctypes.c_wchar_p]
                k32.GetLastError.restype = ctypes.c_uint
                self.handle = k32.CreateEventW(None, False, False, SHOW_EVENT_NAME)
                self.already_exists = (k32.GetLastError() == 183)  # ERROR_ALREADY_EXISTS
            except Exception:
                self.handle = None

    def close(self):
        """释放单实例唤回事件（换数据位置重启时先释放，避免新进程误以为旧实例还在而直接退出）。"""
        try:
            if self.handle and sys.platform == "win32":
                k32 = ctypes.windll.kernel32
                k32.CloseHandle.argtypes = [ctypes.c_void_p]
                k32.CloseHandle(ctypes.c_void_p(self.handle))
        except Exception:
            pass
        self.handle = None
        self.already_exists = False

    def signal(self):
        if sys.platform != "win32":
            return
        try:
            k32 = ctypes.windll.kernel32
            k32.OpenEventW.restype = ctypes.c_void_p
            k32.OpenEventW.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_wchar_p]
            k32.SetEvent.argtypes = [ctypes.c_void_p]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            h = k32.OpenEventW(0x0002, False, SHOW_EVENT_NAME)  # EVENT_MODIFY_STATE
            if h:
                k32.SetEvent(ctypes.c_void_p(h))
                k32.CloseHandle(ctypes.c_void_p(h))
        except Exception:
            pass

    def listen(self, callback):
        if not self.handle:
            return

        def run():
            try:
                k32 = ctypes.windll.kernel32
                k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
                k32.WaitForSingleObject.restype = ctypes.c_uint
                while True:
                    r = k32.WaitForSingleObject(ctypes.c_void_p(self.handle), 0xFFFFFFFF)
                    if r == 0:
                        try:
                            callback()
                        except Exception:
                            pass
                    else:
                        time.sleep(0.2)
            except Exception:
                pass

        threading.Thread(target=run, daemon=True).start()


def main():
    sig = ShowSignal() if sys.platform == "win32" else None
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        if sig and sig.already_exists:
            # 已有实例在运行：发信号让它显示窗口，然后本实例退出
            sig.signal()
            return
    try:
        ensure_dirs()
        app = ArtApp()
        app._show_signal = sig
        if sig:
            sig.listen(lambda: app.post(app.show_window))
        app.run()
    except Exception:
        import traceback
        log = DATA_DIR / "error.log"
        try:
            ensure_dirs()
            log.write_text(traceback.format_exc(), encoding="utf-8")
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(0, f"{APP_NAME}启动失败，错误日志已写入：\n" + str(log), APP_TITLE_FULL, 0x10)
        except Exception:
            pass


if __name__ == "__main__":
    main()
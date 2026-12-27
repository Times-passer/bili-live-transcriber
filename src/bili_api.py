"""B站直播接口：房间号解析、直播状态、取流地址。仅使用公开接口，无需登录。"""
import json
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
REFERER = "https://live.bilibili.com/"


def normalize_cookie(cookie: str) -> str:
    """支持填入完整 Cookie 或纯 SESSDATA 值。"""
    c = (cookie or "").strip()
    if not c:
        return ""
    if "=" not in c:
        return f"SESSDATA={c}"
    return c


def _get_json(url: str, params: dict | None = None, timeout: int = 10, cookie: str = "") -> dict:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": UA, "Referer": REFERER}
    c = normalize_cookie(cookie)
    if c:
        headers["Cookie"] = c
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_room_input(text: str) -> int:
    """从直播间链接或纯数字中提取房间号（可能是短号）。"""
    text = text.strip()
    m = re.search(r"live\.bilibili\.com/(?:h5/|blanc/)?(\d+)", text) or re.fullmatch(r"(\d+)", text)
    if not m:
        raise ValueError("无法识别房间号，请输入直播间链接或数字房间号")
    return int(m.group(1))


def get_room_info(room_input: str, cookie: str = "") -> dict:
    """返回 {room_id, live, title, anchor}。"""
    rid = parse_room_input(room_input)
    init = _get_json("https://api.live.bilibili.com/room/v1/Room/room_init", {"id": rid}, cookie=cookie)
    if init.get("code") != 0:
        raise RuntimeError(f"房间不存在或查询失败：{init.get('message')}")
    d = init["data"]
    real_id, uid = d["room_id"], d["uid"]
    title, anchor = "", f"uid{uid}"
    try:
        info = _get_json("https://api.live.bilibili.com/room/v1/Room/get_info", {"room_id": real_id}, cookie=cookie)
        title = info.get("data", {}).get("title", "")
    except Exception:
        pass
    try:
        m = _get_json("https://api.live.bilibili.com/live_user/v1/Master/info", {"uid": uid}, cookie=cookie)
        anchor = m.get("data", {}).get("info", {}).get("uname") or anchor
    except Exception:
        pass
    return {"room_id": real_id, "live": d.get("live_status") == 1, "title": title, "anchor": anchor}


def get_stream_url(room_id: int, cookie: str = "") -> str:
    """获取直播流地址（优先 http-flv，其次 hls）。"""
    data = _get_json(
        "https://api.live.bilibili.com/xlive/web-room/v2/index/getRoomPlayInfo",
        {"room_id": room_id, "protocol": "0,1", "format": "0,1,2", "codec": "0,1",
         "qn": 80, "platform": "web", "ptype": 8},
        cookie=cookie,
    )
    if data.get("code") != 0:
        raise RuntimeError(f"获取直播流失败：{data.get('message')}")
    info = data.get("data") or {}
    playurl = (info.get("playurl_info") or {}).get("playurl")
    if not playurl:
        if info.get("live_status") == 1:
            if not normalize_cookie(cookie):
                raise RuntimeError(
                    "当前直播间已开播，但未返回直播流。\n"
                    "可能是充电/付费/需登录观看的直播，请在界面填写 B站 Cookie 后重试（点击「如何获取?」查看步骤）。"
                )
            raise RuntimeError(
                "当前直播间已开播，但仍未返回直播流。\n"
                "可能 Cookie 已过期，或当前账号没有该充电/付费直播的观看权限。"
            )
        raise RuntimeError("当前没有可用的直播流（可能未开播）")
    candidates = []
    for stream in playurl.get("stream", []):
        for fmt in stream.get("format", []):
            for codec in fmt.get("codec", []):
                for ui in codec.get("url_info", []):
                    url = ui["host"] + codec["base_url"] + ui["extra"]
                    # flv 优先，avc(7) 优先，减少兼容问题
                    score = (fmt.get("format_name") == "flv", codec.get("codec_name") == "avc")
                    candidates.append((score, url))
    if not candidates:
        raise RuntimeError("未找到可用的流地址")
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]

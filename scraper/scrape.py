#!/usr/bin/env python3
"""上海房地产数据采集：优先调用网上房地产公开 JSON 接口。

当前已验证的接口资料只明确提供二手房昨日成交套数 sellcount。
成交面积、成交总金额、挂牌量等字段未在该接口资料中得到证实，
因此不猜字段、不用 0 填充，也不把未采集标记成成功。
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "history"
DATA_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_FILE = DATA_DIR / "data.json"
DEBUG_DIR = DATA_DIR / "debug"
DEBUG_DIR.mkdir(exist_ok=True)

PAGE_URL = "https://www.fangdi.com.cn/old_house/old_house.html"
API_URL = "https://www.fangdi.com.cn/oldhouse/getSHYesterdaySell.action"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36")


def load_history():
    if not HISTORY_FILE.exists():
        return []
    return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))


def save_history(records):
    HISTORY_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def fetch_second_hand_units():
    """按公开技术文章记录的流程请求接口；首页 4xx 不应提前阻断 API 测试。"""
    session = requests.Session()
    headers_page = {"User-Agent": UA}
    print(f"  → 尝试初始化公开页面会话：{PAGE_URL}")
    try:
        page = session.get(PAGE_URL, headers=headers_page, timeout=30)
        print(f"  → 页面 HTTP 状态：{page.status_code}（继续测试数据接口）")
        print(f"  → 页面 Set-Cookie 数量：{len(page.cookies)}")
        (DEBUG_DIR / f"homepage_{date.today().isoformat()}.txt").write_text(
            f"status={page.status_code}\nurl={page.url}\n"
            f"headers={dict(page.headers)}\nbody_prefix={page.text[:2000]}",
            encoding="utf-8",
        )
    except requests.RequestException as exc:
        print(f"  ⚠️ 首页请求失败，但仍继续直接测试 API：{exc}")

    headers = {
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
        "Content-Type": "application/x-www-form-urlencoded;charset=utf-8",
        "Origin": "https://www.fangdi.com.cn",
        "Referer": PAGE_URL,
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "User-Agent": UA,
        "X-Requested-With": "XMLHttpRequest",
        "sec-ch-ua": '"Not:A-Brand";v="24", "Chromium";v="134"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Linux"',
    }
    print(f"  → 请求公开 JSON 接口：{API_URL}")
    response = session.post(API_URL, headers=headers, data="", timeout=30)
    print(f"  → API HTTP 状态：{response.status_code}")
    raw_path = DEBUG_DIR / f"oldhouse_api_{date.today().isoformat()}.txt"
    raw_path.write_text(
        f"status={response.status_code}\nurl={response.url}\n"
        f"headers={dict(response.headers)}\nbody={response.text[:10000]}",
        encoding="utf-8",
    )
    response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(
            f"接口响应不是 JSON；响应前 500 字符：{response.text[:500]!r}"
        ) from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"接口 JSON 结构不是对象：{type(payload).__name__}")

    print("  → API 返回字段：" + ", ".join(sorted(payload.keys())))
    value = payload.get("sellcount")
    if value is None:
        raise RuntimeError(
            "接口响应中没有 sellcount；原始响应已保存到 " + str(raw_path)
        )
    try:
        units = int(str(value).replace(",", "").strip())
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"sellcount 不是有效整数：{value!r}") from exc
    if units < 0:
        raise RuntimeError(f"sellcount 不应为负数：{units}")

    print(f"  ✅ 二手房昨日网签成交套数：{units}")
    print(f"  ℹ️ 原始接口响应已保存：{raw_path}")
    return units, payload


def main():
    today = date.today().isoformat()
    force = "--force" in sys.argv
    print(f"\n🏠 上海房地产数据采集 [{today}]")
    print("─" * 48)

    history = load_history()
    if any(r.get("date") == today for r in history) and not force:
        print("⚠️ 今日数据已存在，跳过（加 --force 强制重采）")
        return

    units, raw_payload = fetch_second_hand_units()

    # 该公开接口资料仅确认 sellcount。其他指标保持 null，等待找到可验证的数据源。
    record = {
        "date": today,
        "scraped_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "second_hand": {
            "units": units,
            "area": None,
            "avg_area": None,
            "total_amount": None,
            "avg_price": None,
            "note": "昨日网签成交套数；来源接口字段 sellcount",
        },
        "new_house": {
            "units": None,
            "area": None,
            "avg_area": None,
            "note": "尚未接入可验证数据源",
        },
        "listing": {
            "total": None,
            "new": None,
            "removed": None,
            "price_reduced": None,
            "note": "尚未接入可验证数据源",
        },
        "source": {
            "name": "上海网上房地产",
            "endpoint": API_URL,
            "raw_fields": sorted(raw_payload.keys()),
        },
    }

    history = [r for r in history if r.get("date") != today]
    history.append(record)
    history.sort(key=lambda x: x.get("date", ""))
    save_history(history)

    print(f"\n✅ 已保存：{HISTORY_FILE}")
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

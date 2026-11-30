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


def sync_public_archive():
    """从公开的逐日归档同步成交套数和面积；不再直连会返回 412 的房管局站点。"""
    api = "https://api.github.com/repos/ahbencat/shanghai_fangdi_data/contents/monthly"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "shanghai-realestate-daily-sync",
    }
    print(f"  → 获取公开月度数据目录：{api}")
    listing = requests.get(api, headers=headers, timeout=30)
    print(f"  → GitHub API HTTP 状态：{listing.status_code}")
    listing.raise_for_status()
    files = listing.json()
    monthly_files = [
        item for item in files
        if item.get("type") == "file"
        and item.get("name", "").endswith(".md")
        and len(item.get("name", "")) == 10
    ]
    if not monthly_files:
        raise RuntimeError("公开归档目录没有找到 YYYY-MM.md 月度文件")

    # date -> record; 从归档中提取二手房和一手房每日明细
    by_date = {}

    for item in sorted(monthly_files, key=lambda x: x["name"]):
        url = item.get("download_url") or (
            "https://raw.githubusercontent.com/ahbencat/shanghai_fangdi_data/main/monthly/"
            + item["name"]
        )
        response = requests.get(url, headers={"User-Agent": headers["User-Agent"]}, timeout=30)
        response.raise_for_status()
        section = None
        for line in response.text.splitlines():
            line = line.strip()
            if line.startswith("## "):
                if "二手房每日明细" in line:
                    section = "second_hand"
                elif "一手房每日明细" in line:
                    section = "new_house"
                else:
                    section = None
                continue
            if section not in ("second_hand", "new_house"):
                continue
            if not line.startswith("|"):
                continue
            cells = [cell.strip() for cell in line.split("|")]
            if len(cells) < 4 or not cells[1].startswith("20"):
                continue
            day, units_text, area_text = cells[1], cells[2], cells[3]
            try:
                datetime.strptime(day, "%Y-%m-%d")
                units = int(units_text.replace(",", ""))
                area = float(area_text.replace(",", ""))
            except ValueError:
                continue
            record = by_date.setdefault(day, {
                "date": day,
                "scraped_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "second_hand": {
                    "units": None, "area": None, "avg_area": None,
                    "total_amount": None, "avg_price": None,
                    "note": "公开归档：上海网上房地产网签数据；由第三方每日归档同步",
                },
                "new_house": {
                    "units": None, "area": None, "avg_area": None,
                    "note": "公开归档：上海网上房地产网签数据；由第三方每日归档同步",
                },
                "listing": {
                    "total": None, "new": None, "removed": None, "price_reduced": None,
                    "note": "尚未接入可验证数据源",
                },
                "source": {
                    "name": "ahbencat/shanghai_fangdi_data（归档注明数据源为上海网上房地产）",
                    "url": "https://github.com/ahbencat/shanghai_fangdi_data",
                },
            })
            record[section]["units"] = units
            record[section]["area"] = area
            record[section]["avg_area"] = round(area / units, 2) if units else None

    if not by_date:
        raise RuntimeError("成功访问公开归档，但没有解析到任何每日成交明细；拒绝写入空数据")

    print(f"  ✅ 从公开归档解析到 {len(by_date)} 个日期")
    latest = max(by_date)
    print(f"  ✅ 最新归档日期：{latest}")
    return by_date


def main():
    print(f"\\n🏠 上海房地产数据同步 [{date.today().isoformat()}]")
    print("─" * 48)
    history = load_history()
    archived = sync_public_archive()

    merged = {r.get("date"): r for r in history if r.get("date")}
    updated = 0
    for day, incoming in archived.items():
        old = merged.get(day, {})
        # 仅覆盖归档明确提供的成交套数、面积；保留其他历史字段及挂牌数据。
        for market in ("second_hand", "new_house"):
            source_data = incoming.get(market, {})
            if source_data.get("units") is not None and source_data.get("area") is not None:
                old.setdefault(market, {}).update(source_data)
        old.setdefault("date", day)
        old.setdefault("scraped_at", incoming["scraped_at"])
        old.setdefault("listing", incoming["listing"])
        old["source"] = incoming["source"]
        merged[day] = old
        updated += 1

    result = sorted(merged.values(), key=lambda r: r.get("date", ""))
    save_history(result)
    print(f"\\n✅ 已同步 {updated} 天数据；数据库共 {len(result)} 天")
    print(f"📁 已保存：{HISTORY_FILE}")
    print(f"📅 最新日期：{max(archived)}")
    print("ℹ️ 日频成交数据源：公开归档（成交套数、面积）。")
    try:
        from market_monthly import sync_monthly_report
        sync_monthly_report()
    except Exception as exc:
        # 月报是补充源；即使第三方报告页暂时不可用，也不影响日频成交数据入库。
        print(f"⚠️ 月度挂牌/价格摘要暂不可用，本次保留历史月报数据：{exc}")


if __name__ == "__main__":
    main()

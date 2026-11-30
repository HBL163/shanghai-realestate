#!/usr/bin/env python3
"""同步公开可见的上海二手住宅月报摘要。

只提取报告摘要中的全市月度汇总指标，不下载/复制付费报告正文。
挂牌库存、挂牌均价与网签成交量分别标注，绝不混作成交均价。
"""
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "history" / "market_monthly.json"
INDEX_URL = "https://fdc.fang.com/data/house/house_sh/d1-p1-s2/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.links = []
        self._href = None
        self._anchor_parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._anchor_parts = []

    def handle_data(self, data):
        value = data.strip()
        if value:
            self.text_parts.append(value)
        if self._href is not None:
            self._anchor_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            label = " ".join(" ".join(self._anchor_parts).split())
            self.links.append((self._href, label))
            self._href = None
            self._anchor_parts = []


def number(pattern, text, cast=float):
    match = re.search(pattern, text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        return cast(raw)
    except ValueError:
        return None


def signed_percent(pattern_base, text):
    match = re.search(pattern_base + r"，同比(增长|下降)\s*([\d.]+)%", text)
    if not match:
        return None
    value = float(match.group(2))
    return value if match.group(1) == "增长" else -value

def load_existing():
    if OUTPUT.exists():
        try:
            return json.loads(OUTPUT.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    return []


def sync_monthly_report():
    session = requests.Session()
    session.headers.update(HEADERS)
    print("  → 查找公开的上海二手房月报摘要...")
    index_response = session.get(INDEX_URL, timeout=30)
    print(f"  → 房天下数据页 HTTP 状态：{index_response.status_code}")
    index_response.raise_for_status()

    index_parser = PageParser()
    index_parser.feed(index_response.text)
    candidates = []
    for href, label in index_parser.links:
        if "reportdetail" in href and "上海二手房市场监测月报" in label:
            candidates.append((label, urljoin(INDEX_URL, href)))
    if not candidates:
        # 页面可能将标题放在链接外层，使用页面原始 HTML 的标题/链接邻近结构兜底。
        pattern = re.compile(
            r'<a[^>]+href=["\']([^"\']*reportdetail/\d+\.html)["\'][^>]*>\s*'
            r'上海二手房市场监测月报(20\d{2}年\d{1,2}月)',
            re.S,
        )
        candidates = [
            (f"上海二手房市场监测月报{m.group(2)}", urljoin(INDEX_URL, m.group(1)))
            for m in pattern.finditer(index_response.text)
        ]
    if not candidates:
        raise RuntimeError("数据页没有找到公开的上海二手房月报链接")

    # 从报告标题中选择月份最新的一份。
    def period_of(item):
        m = re.search(r"(20\d{2})年(\d{1,2})月", item[0])
        return f"{m.group(1)}-{int(m.group(2)):02d}" if m else ""

    title, report_url = sorted(candidates, key=period_of)[-1]
    period = period_of((title, report_url))
    if not period:
        raise RuntimeError(f"无法从月报标题识别月份：{title}")

    print(f"  → 读取月报摘要：{title}")
    report_response = session.get(report_url, timeout=30)
    print(f"  → 月报 HTTP 状态：{report_response.status_code}")
    report_response.raise_for_status()
    parser = PageParser()
    parser.feed(report_response.text)
    text = " ".join(parser.text_parts)
    text = re.sub(r"\s+", " ", text)

    stock = number(r"存量挂牌套数为\s*([\d,]+)\s*套", text, int)
    stock_change = number(r"存量挂牌套数为\s*[\d,]+\s*套，较上月(增加|减少)\s*([\d,]+)\s*套", text)
    if stock_change is None:
        change_match = re.search(r"存量挂牌套数为\s*[\d,]+\s*套，较上月(增加|减少)\s*([\d,]+)\s*套", text)
        if change_match:
            stock_change = int(change_match.group(2).replace(",", "")) * (1 if change_match.group(1) == "增加" else -1)

    tx_units = number(r"二手住宅成交([\d,]+)套", text, int)
    tx_area = number(r"二手住宅成交面积为\s*([\d,.]+)\s*万㎡", text)
    listing_price = number(r"二手住宅挂牌均价为\s*([\d,]+)\s*元/㎡", text, int)
    tx_yoy = signed_percent(r"二手住宅成交[\d,]+套", text)
    area_yoy = signed_percent(r"二手住宅成交面积为\s*[\d,.]+\s*万㎡", text)
    listing_price_yoy = number(r"二手住宅挂牌均价为\s*[\d,]+\s*元/㎡，同比下降\s*([\d.]+)%", text)
    if listing_price_yoy is None:
        listing_price_yoy = number(r"二手住宅挂牌均价为\s*[\d,]+\s*元/㎡，同比上涨\s*([\d.]+)%", text)
        if listing_price_yoy is not None:
            listing_price_yoy = -listing_price_yoy

    if all(value is None for value in (stock, tx_units, tx_area, listing_price)):
        raise RuntimeError("月报摘要中未解析到任何目标指标，拒绝写入空记录")

    record = {
        "period": period,
        "report_title": title,
        "report_url": report_url,
        "retrieved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "listing_stock_units": stock,
        "listing_stock_mom_change": stock_change,
        "second_hand_residential_units": tx_units,
        "second_hand_residential_units_yoy_pct": tx_yoy,
        "second_hand_residential_area_wan_sqm": tx_area,
        "second_hand_residential_area_yoy_pct": area_yoy,
        "listing_avg_price_yuan_sqm": listing_price,
        "listing_avg_price_yoy_pct": listing_price_yoy,
        "source_name": "中指云/CREIS 上海二手房市场监测月报公开摘要",
        "frequency": "monthly",
        "notes": [
            "挂牌存量、挂牌均价为中指二手房版统计口径，不等于全平台去重房源数。",
            "成交套数和成交面积为二手住宅口径，与网上房地产含商业/车位的网签口径不同。",
            "此公开摘要未提供全市二手住宅成交总金额及成交均价。",
        ],
    }

    history = {item.get("period"): item for item in load_existing() if item.get("period")}
    history[period] = record
    rows = [history[key] for key in sorted(history)]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"  ✅ 月报摘要已保存：{period}；挂牌库存={stock}，"
        f"挂牌均价={listing_price}元/㎡，二手住宅成交={tx_units}套"
    )
    print("  ℹ️ 这是月度二手住宅统计，不会伪装成每日挂牌或网签成交均价。")
    return record


if __name__ == "__main__":
    sync_monthly_report()

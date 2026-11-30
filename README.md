# 上海房地产数据看板

上海楼市日频网签成交 + 月度二手住宅市场监测。GitHub Actions 每天北京时间 08:00 自动同步并构建看板。

## 数据模块与统计口径

| 模块 | 指标 | 频率 | 数据源 | 说明 |
|---|---|---|---|---|
| 日频成交 | 二手房网签套数、成交面积 | 每日 | [上海网上房地产公开归档](https://github.com/ahbencat/shanghai_fangdi_data) | 官方网签统计口径，可能包含商业及车位 |
| 日频成交 | 一手房网签套数、成交面积 | 每日 | [上海网上房地产公开归档](https://github.com/ahbencat/shanghai_fangdi_data) | 归档从 2026-10 起提供 |
| 月度供给 | 二手住宅存量挂牌套数、环比变化 | 月度 | [中指云/CREIS公开月报摘要](https://www.cih-index.com/) | 二手住宅口径，不等同全平台去重挂牌房源 |
| 月度价格 | 二手住宅挂牌均价、同比变化 | 月度 | [中指云/CREIS公开月报摘要](https://www.cih-index.com/) | 是挂牌报价，不是成交均价 |
| 月度成交 | 二手住宅成交套数、面积及同比 | 月度 | [中指云/CREIS公开月报摘要](https://www.cih-index.com/) | 住宅口径，不含商业及车位 |

## 当前暂未接通的数据

以下指标不以估算值冒充真实数据，数据源验证成功后再接入：

- 每日新增挂牌、撤牌、降价房源数量
- 每日全市挂牌库存变化
- 二手住宅成交总金额、成交均价
- 上海 16 区每日成交量价

特别注意：日频网签套数/面积与中指云月度二手住宅口径不同，不能直接拼接计算同一个价格指标。挂牌均价也不能当成成交均价。

## 技术架构

```text
GitHub Actions（北京时间每天 08:00）
  ├─ 同步公开归档中的日频一手/二手成交套数与面积
  ├─ 抓取中指云公开月报列表及摘要
  ├─ 更新 data/history/data.json
  ├─ 更新 data/history/market_monthly.json
  ├─ 提交数据
  └─ 构建并部署 frontend/dist
```

## 目录

```text
scraper/
  scrape.py             # 日频成交归档同步与总流程
  market_monthly.py     # 中指云月报摘要解析
  requirements.txt
data/history/
  data.json             # 日频成交历史
  market_monthly.json   # 月度挂牌与二手住宅市场摘要
frontend/
  src/pages/Dashboard.tsx
.github/workflows/
  daily-scrape.yml
```

## 手动运行

进入仓库 GitHub Actions，选择「每日采集上海房地产数据」→ Run workflow。运行成功后，Pages 会随工作流构建部署更新。

## 数据质量原则

1. 缺失字段保留为 null，不填 0。
2. 记录来源链接、统计周期和口径。
3. 日频网签与月度二手住宅统计分别展示。
4. 月度挂牌均价与成交均价严格区分。
5. 第三方摘要暂时不可用时，不影响日频成交数据同步，也不覆盖已有月度历史。

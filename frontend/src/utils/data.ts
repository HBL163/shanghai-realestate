import { DayRecord, MarketMonthlyRecord } from '../types';
import rawData from '../../../data/history/data.json';
import rawMonthlyMarketData from '../../../data/history/market_monthly.json';

export const allData: DayRecord[] = rawData as DayRecord[];
export const monthlyMarketData: MarketMonthlyRecord[] = rawMonthlyMarketData as MarketMonthlyRecord[];

function hasTransactionData(row: DayRecord): boolean {
  return row.second_hand?.units != null || row.second_hand?.area != null ||
    row.new_house?.units != null || row.new_house?.area != null;
}

export function getLatest(): DayRecord | null {
  return [...allData].reverse().find(hasTransactionData) ?? null;
}

export function getLast(n: number): DayRecord[] {
  return allData.filter(hasTransactionData).slice(-n);
}

export interface MonthlyDailySummary {
  period: string;
  days: number;
  units: number;
  area: number;
  avgArea: number | null;
}

export function getMonthlySecondHandSummary(): MonthlyDailySummary[] {
  const grouped = new Map<string, { days: number; units: number; area: number }>();
  for (const row of allData) {
    if (row.second_hand?.units == null || row.second_hand?.area == null) continue;
    const period = row.date.slice(0, 7);
    const current = grouped.get(period) ?? { days: 0, units: 0, area: 0 };
    current.days += 1;
    current.units += row.second_hand.units;
    current.area += row.second_hand.area;
    grouped.set(period, current);
  }
  return [...grouped.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([period, v]) => ({
    period, days: v.days, units: v.units, area: Number(v.area.toFixed(2)),
    avgArea: v.units ? Number((v.area / v.units).toFixed(2)) : null,
  }));
} }

export function formatArea(sqm: number | null): string {
  if (sqm === null) return '—';
  if (sqm >= 10000) return `${(sqm / 10000).toFixed(2)}万㎡`;
  return `${sqm.toLocaleString('zh-CN', { maximumFractionDigits: 2 })}㎡`;
}

export function formatNum(n: number | null): string {
  if (n === null) return '—';
  return n.toLocaleString('zh-CN');
}

export function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

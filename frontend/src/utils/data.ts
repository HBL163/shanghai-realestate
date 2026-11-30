import { DayRecord, MarketMonthlyRecord } from '../types';
import rawData from '../../../data/history/data.json';
import rawMonthlyMarketData from '../../../data/history/market_monthly.json';

export const allData: DayRecord[] = rawData as DayRecord[];
export const monthlyMarketData: MarketMonthlyRecord[] = rawMonthlyMarketData as MarketMonthlyRecord[];

export function getLatest(): DayRecord | null {
  if (allData.length === 0) return null;
  return allData[allData.length - 1];
}

export function getLast(n: number): DayRecord[] { return allData.slice(-n); }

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

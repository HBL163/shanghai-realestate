export interface DayRecord {
  date: string;
  scraped_at: string;
  second_hand: { units: number | null; area: number | null; avg_area: number | null; total_amount?: number | null; avg_price?: number | null; note: string; };
  new_house: { units: number | null; area: number | null; avg_area: number | null; note: string; };
  listing: { total: number | null; new?: number | null; removed?: number | null; price_reduced?: number | null; note: string; };
}

export interface MarketMonthlyRecord {
  period: string;
  report_title: string;
  report_url: string;
  retrieved_at: string;
  listing_stock_units: number | null;
  listing_stock_mom_change: number | null;
  second_hand_residential_units: number | null;
  second_hand_residential_units_yoy_pct: number | null;
  second_hand_residential_area_wan_sqm: number | null;
  second_hand_residential_area_yoy_pct: number | null;
  listing_avg_price_yuan_sqm: number | null;
  listing_avg_price_yoy_pct: number | null;
  source_name: string;
  frequency: 'monthly';
  notes: string[];
}

export interface MonthlyDailySummary {
  period: string;
  days: number;
  units: number;
  area: number;
  avgArea: number | null;
}

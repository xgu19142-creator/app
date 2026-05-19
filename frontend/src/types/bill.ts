export interface BillRecord {
  transaction_time: string;
  category: string;
  counterparty: string;
  product: string;
  income_or_expense: "收入" | "支出" | "不计收支";
  amount: number;
  payment_method: string;
  status: string;
  order_id: string;
  merchant_order_id?: string;
  note?: string;
  ai_category?: string;
}

export interface BillSummary {
  total_income: number;
  total_expense: number;
  net: number;
  record_count: number;
  by_category: Record<string, number>;
  date_range_start?: string;
  date_range_end?: string;
}

export interface AnalysisResponse {
  summary: BillSummary;
  ai_insights?: string;
}

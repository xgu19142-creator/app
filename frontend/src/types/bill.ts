export interface BillRecord {
  transaction_time: string;
  income_or_expense: "收入" | "支出" | "不计收支";
  amount: number;
  category?: string | null;
  counterparty?: string | null;
  product?: string | null;
  payment_method?: string | null;
  status?: string | null;
  order_id?: string | null;
  merchant_order_id?: string | null;
  note?: string | null;
  ai_category?: string | null;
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

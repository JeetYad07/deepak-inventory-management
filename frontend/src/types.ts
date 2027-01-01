export type Size = { id: string; size_name: string; is_active: boolean; piece_weight_grams: string | null };
export type Product = { id: string; name: string; is_active: boolean; sizes: Size[] };
export type Component = { id: string; name: string; default_unit: string; is_active: boolean };
export type Worker = { id: string; name: string; worker_code: string };
export type WorkType = { id: string; name: string };
export type SetupWorker = Worker & { phone: string | null; status: "ACTIVE" | "INACTIVE" };
export type SetupWorkType = WorkType & { is_active: boolean };
export type WorkRate = {
  id: string;
  work_type_id: string;
  product_id: string | null;
  product_size_id: string | null;
  rate: string;
  effective_from: string;
  is_active: boolean;
  created_at: string;
};
export type SizeMaterial = {
  product_size_id: string;
  product_name: string;
  size_name: string;
  component_name: string;
  pieces_left: number;
  days_left: string;
  low: boolean;
};
export type Dashboard = {
  day: string;
  made: string;
  accepted: string;
  rejected: string;
  to_check: string;
  made_day_before: string;
  work_amount: string;
  workers_worked: number;
  owed: string;
  corrections_waiting: number;
  setup_unfinished: boolean;
  sizes_without_materials: number;
  work_types_without_rate: number;
  workers: {
    worker_id: string;
    worker_code: string;
    name: string;
    name_is_shared: boolean;
    amount: string;
    balance: string;
  }[];
  week: { day: string; made: string; rejected: string }[];
  products: { product_id: string; product_name: string; made: string }[];
  other_products_made: string;
  materials: SizeMaterial[];
  low_materials: SizeMaterial[];
  more_low: number;
};
export type SetupSummary = {
  workers: number;
  materials: number;
  products: number;
  work_types: number;
  sizes_without_materials: string[];
  work_types_without_rate: string[];
};
export type Supervisor = { id: string; full_name: string; username: string | null; email: string | null; can_pay: boolean };
export type User = { full_name: string; username: string | null; email: string | null; role: "OWNER" | "SUPERVISOR"; can_pay: boolean };

export type WorkEntry = {
  id: string;
  worker_id: string;
  worker_name: string;
  product_name: string;
  size_name: string;
  work_type_name: string;
  quantity: string;
  amount: string;
};

export type Stock = {
  id: string;
  product_id: string;
  product_size_id: string;
  component_id: string;
  product_name: string;
  size_name: string;
  component_name: string;
  quantity: string;
  unit: string;
};

export type RecipeItem = { component_id: string; quantity_per_piece: string };

export type HeldItem = {
  material_issue_id: string;
  material_issue_item_id: string;
  product_name: string;
  size_name: string;
  component_name: string;
  issued: string;
  outstanding: string;
  unit: string;
};

export type SegregationBatch = {
  id: string;
  batch_number: string;
  segregation_date: string;
  status: "DRAFT" | "CONFIRMED";
  items: { id: string; product_size_id: string; component_id: string; quantity: string; unit: string }[];
};

export type ProductionBatch = {
  id: string;
  batch_number: string;
  product_id: string;
  product_size_id: string;
  product_name: string;
  size_name: string;
  production_date: string;
  total_produced_quantity: string;
  quality_records: { id: string; accepted_quantity: string; rejected_quantity: string }[];
};

export type PackingRecord = { id: string; number_of_bags: number; total_packed_weight_kg: string };

export type Requirement = {
  can_produce: boolean;
  items: {
    component_id: string;
    component_name: string;
    unit: string;
    required: string;
    in_warehouse: string;
    with_workers: string;
    shortage: string;
  }[];
};

export type Adjustment = {
  id: string;
  adjustment_number: string;
  product_size_id: string;
  component_id: string;
  system_quantity: string;
  physical_quantity: string;
  reason: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
};

export type EarningsRow = {
  worker_id: string;
  worker_code: string;
  worker_name: string;
  total_earned: string;
  total_paid: string;
  outstanding_balance: string;
};

export type Earnings = {
  breakdown_by_operation: { work_type_id: string; work_type_name: string; total_quantity: string; total_amount: string }[];
};

export type Payment = { id: string; payment_number: string; paid_by_name: string; payment_date: string; amount: string; payment_mode: "CASH" | "UPI" | "BANK_TRANSFER" | "CHEQUE"; cancelled_at: string | null; cancelled_by_name: string | null; cancel_reason: string | null };

export type ImportNote = { sheet: string; row: number; message: string };

/** What an Excel file would add, or has added. */
export type ImportResult = {
  workers: number;
  materials: number;
  products: number;
  sizes: number;
  skipped: ImportNote[];
  mistakes: ImportNote[];
  saved: boolean;
};

export type MaterialLine = { product_name: string; size_name: string; component_name: string; quantity: string; unit: string };

export type WorkerReport = {
  worker_id: string;
  worker_code: string;
  worker_name: string;
  given: MaterialLine[];
  moved: (MaterialLine & { movement_type: "CONSUMPTION" | "RETURN" | "SCRAP" })[];
  /** Amounts are empty for someone who may not see wages. */
  work: { product_name: string; size_name: string; work_type_name: string; quantity: string; unit: string; amount: string | null }[];
  /** As of now, whichever day the rest is from. */
  held_now: MaterialLine[];
  work_amount: string | null;
};

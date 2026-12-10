// types/index.ts

export type Material = {
    id: number;
    name: string;
    color?: string | null;
};

export type Machine = {
    id: number;
    name: string;
    spool_capacity: number;
    status: string;
};

export type Spool = {
    id: number;
    material_id: number;
    original_filament_weight: number;
    empty_spool_weight: number;
    low_stock_threshold: number;

    // From the spool's material
    material_type?: string | null;
    color?: string | null;

    // Derived values from backend event stream
    current_weight: number;
    current_machine_id: number | null;
    reserved_amount: number;
    available: number;

    // Date the spool was opened
    date_opened?: string | null;
};

export type PrintRequest = {
    id: number;
    requested_by: string;
    project_name: string;
    material_id: number;
    material_type?: string | null;
    material_color?: string | null;
    amount_grams: number;
    hours_needed?: number;
    color_count: number;
    status: "Pending" | "Approved" | "Printing" | "Complete" | "Rejected";
    machine_id: number | null;
    spool_replacements?: SpoolReplacement[];
    waiting_reason?: string | null;
};

export type SpoolCreate = {
    id?: number;
    material_id?: number;
    material_type?: string | null;
    color?: string | null;
    original_weight: number;
    empty_spool_weight: number;
    low_stock_threshold: number;
    date_opened?: string | null;
};

export type MachineCreate = {
    name: string;
    spool_capacity: number;
    status?: string;
};

export type PrintRequestCreate = {
    id?: number;
    requested_by: string;
    project_name: string;
    material_id?: number;
    amount_grams: number;
    hours_needed: number;
    color_count: number;
    material_type?: string;
    material_color?: string;
};

export type ReservationCreate = {
    spool_id: number;
    amount: number;
    user_id: string;
};

export type InventoryEvent = {
    id: number;
    spool_id: number;
    event_type: string;
    quantity_change?: number | null;
    machine_id?: number | null;
    user_id: string;
    related_event_id?: number | null;
    related_request_id?: number | null;
    note?: string;
    created_at: string;
};

export type ReservationEvent = {
    id: number;
    spool_id: number;
    print_request_id: number;
    event_type: string;
    amount: number;
    user_id: string;
    related_event_id?: number | null;
    created_at: string;
};

export type SpoolReplacement = {
    original_spool_id: number;
    replacement_spool_id: number;
    amount: number;
};

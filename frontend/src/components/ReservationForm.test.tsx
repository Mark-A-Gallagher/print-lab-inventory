import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ReservationForm from "./ReservationForm";
import type { PrintRequest, Spool } from "../types";

describe("ReservationForm", () => {
    it("renders without crashing before an allocation is entered", () => {
        const request: PrintRequest = {
            id: 1,
            requested_by: "alice",
            project_name: "Test",
            material_id: 1,
            material_type: "PLA",
            amount_grams: 100,
            color_count: 1,
            status: "Pending",
            machine_id: null,
        };
        const spool: Spool = {
            id: 10,
            material_id: 1,
            original_filament_weight: 1000,
            empty_spool_weight: 100,
            low_stock_threshold: 200,
            material_type: "PLA",
            color: "Red",
            current_weight: 1000,
            current_machine_id: null,
            reserved_amount: 0,
            available: 500,
        };

        const markup = renderToStaticMarkup(
            <ReservationForm
                request={request}
                availableSpools={[spool]}
                onReserve={async () => undefined}
            />
        );

        expect(markup).toContain("Reserve Filament");
        expect(markup).toContain("Spool #10");
    });
});

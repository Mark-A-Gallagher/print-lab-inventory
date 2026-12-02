import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import SpoolCard from "./SpoolCard";
import type { Spool } from "../types";

function makeSpool(dateOpened: string | null): Spool {
    return {
        id: 1,
        material_id: 1,
        original_filament_weight: 1000,
        empty_spool_weight: 100,
        low_stock_threshold: 200,
        material_type: "PLA",
        color: "Red",
        current_weight: 800,
        current_machine_id: null,
        reserved_amount: 0,
        available: 800,
        date_opened: dateOpened,
    };
}

describe("SpoolCard date opened", () => {
    it("shows a populated date", () => {
        const markup = renderToStaticMarkup(<SpoolCard spool={makeSpool("2026-12-02")} />);
        expect(markup).toContain("Date opened:");
        expect(markup).toContain("2026");
    });

    it("shows Unknown when date is empty", () => {
        const markup = renderToStaticMarkup(<SpoolCard spool={makeSpool(null)} />);
        expect(markup).toContain("Date opened: Unknown");
    });
});

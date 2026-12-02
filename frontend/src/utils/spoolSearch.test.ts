import { describe, expect, it } from "vitest";
import { filterSpoolsByColor } from "./spoolSearch";
import type { Spool } from "../types";

function spool(id: number, color: string | null): Spool {
    return {
        id,
        material_id: id,
        original_filament_weight: 1000,
        empty_spool_weight: 100,
        low_stock_threshold: 200,
        material_type: "PLA",
        color,
        current_weight: 800,
        current_machine_id: null,
        reserved_amount: 0,
        available: 800,
    };
}

const spools = [
    spool(1, "Blue"),
    spool(2, "Light Blue"),
    spool(3, "Red"),
    spool(4, null),
];

describe("filterSpoolsByColor", () => {
    it("matches an exact color", () => {
        expect(filterSpoolsByColor(spools, "Red").map((item) => item.id)).toEqual([3]);
    });

    it("matches partial color names", () => {
        expect(filterSpoolsByColor(spools, "blu").map((item) => item.id)).toEqual([1, 2]);
    });

    it("is case-insensitive", () => {
        expect(filterSpoolsByColor(spools, "lIGhT bLUe").map((item) => item.id)).toEqual([2]);
    });

    it("returns no matches for unknown colors", () => {
        expect(filterSpoolsByColor(spools, "green")).toEqual([]);
    });

    it("returns all spools for an empty search", () => {
        expect(filterSpoolsByColor(spools, "  ")).toEqual(spools);
    });
});

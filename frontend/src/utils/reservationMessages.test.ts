import { describe, expect, it } from "vitest";
import { formatReplacementNotice } from "./reservationMessages";

describe("formatReplacementNotice", () => {
    it("names both the original and replacement spool", () => {
        const notice = formatReplacementNotice([
            { original_spool_id: 12, replacement_spool_id: 29, amount: 100 },
        ], "activated");

        expect(notice).toContain("Spool #12");
        expect(notice).toContain("Spool #29");
        expect(notice).toContain("100g");
    });

    it("uses completion wording when requested", () => {
        const notice = formatReplacementNotice([
            { original_spool_id: 4, replacement_spool_id: 8, amount: 75 },
        ], "completed");

        expect(notice).toContain("ticket completed using Spool #8");
    });
});

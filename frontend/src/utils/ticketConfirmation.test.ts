import { describe, expect, it } from "vitest";
import { getTicketDeleteSentence, isExactTicketDeleteConfirmation } from "./ticketConfirmation";

describe("ticket deletion confirmation", () => {
    it("requires the exact displayed sentence", () => {
        expect(getTicketDeleteSentence(42)).toBe("DELETE TICKET 42");
        expect(isExactTicketDeleteConfirmation(42, "DELETE TICKET 42")).toBe(true);
        expect(isExactTicketDeleteConfirmation(42, "delete ticket 42")).toBe(false);
        expect(isExactTicketDeleteConfirmation(42, "DELETE TICKET 42 ")).toBe(false);
    });
});

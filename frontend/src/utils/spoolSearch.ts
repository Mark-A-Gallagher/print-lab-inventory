import type { Spool } from "../types";

export function filterSpoolsByColor(spools: Spool[], searchTerm: string): Spool[] {
    const normalizedSearch = searchTerm.trim().toLowerCase();
    if (!normalizedSearch) return spools;

    return spools.filter((spool) =>
        (spool.color ?? "").trim().toLowerCase().includes(normalizedSearch)
    );
}

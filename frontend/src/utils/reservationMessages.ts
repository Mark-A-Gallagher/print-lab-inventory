import type { SpoolReplacement } from "../types";

export function formatReplacementNotice(
    replacements: SpoolReplacement[],
    action: "activated" | "completed" = "activated",
): string {
    return replacements
        .map((replacement) =>
            `Spool #${replacement.original_spool_id} was unavailable; ticket ${action} using Spool #${replacement.replacement_spool_id} (${replacement.amount}g).`
        )
        .join(" ");
}

export function getTicketDeleteSentence(ticketId: number): string {
    return `DELETE TICKET ${ticketId}`;
}

export function isExactTicketDeleteConfirmation(ticketId: number, value: string): boolean {
    return value === getTicketDeleteSentence(ticketId);
}

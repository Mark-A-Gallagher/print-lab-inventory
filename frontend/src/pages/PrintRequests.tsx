// PrintRequests.tsx

import { useEffect, useState } from "react";
import { api } from "../api/client";
import ReservationForm from "../components/ReservationForm";
import Modal from "../components/Modal";
import PrintRequestForm from "../components/PrintRequestForm";
import type { Machine, PrintRequest, ReservationEvent, Spool } from "../types";
import { formatReplacementNotice } from "../utils/reservationMessages";
import { getTicketDeleteSentence, isExactTicketDeleteConfirmation } from "../utils/ticketConfirmation";
import "./PrintRequests.css";

function formatPrintTime(hoursNeeded?: number): string {
    if (hoursNeeded == null) return "1h 0m";

    const totalMinutes = Math.round(hoursNeeded * 60);
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;

    if (hours === 0) return `${minutes}m`;
    if (minutes === 0) return `${hours}h`;
    return `${hours}h ${minutes}m`;
}

export default function PrintRequests() {
    const [requests, setRequests] = useState<PrintRequest[]>([]);
    const [spools, setSpools] = useState<Spool[]>([]);
    const [machines, setMachines] = useState<Machine[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [notice, setNotice] = useState<string | null>(null);
    const [selectedRequest, setSelectedRequest] = useState<PrintRequest | null>(
        null
    );
    const [reservationLoading, setReservationLoading] = useState(false);
    const [showRequestForm, setShowRequestForm] = useState(false);
    const [reservations, setReservations] = useState<Record<number, ReservationEvent[]>>({});
    const [selectedMachineIds, setSelectedMachineIds] = useState<Record<number, number>>({});
    const [editingTicket, setEditingTicket] = useState<PrintRequest | null>(null);
    const [deletingTicket, setDeletingTicket] = useState<PrintRequest | null>(null);
    const [deleteConfirmation, setDeleteConfirmation] = useState("");

    useEffect(() => {
        loadData();
    }, []);

    const loadData = async () => {
        try {
            setError(null);
            setLoading(true);
            const [requestsData, spoolsData, machinesData] = await Promise.all([
                api.getPrintRequests(),
                api.getSpools(),
                api.getMachines(),
            ]);
            setRequests(requestsData);
            setSpools(spoolsData);
            setMachines(machinesData);

            const reservationEntries = await Promise.all(
                requestsData.map(async (request) => [
                    request.id,
                    await api.getRequestReservations(request.id),
                ] as const)
            );
            setReservations(Object.fromEntries(reservationEntries));
            return requestsData;
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load data");
            return [];
        } finally {
            setLoading(false);
        }
    };

    const handleReserve = async (
        allocations: Array<{ spoolId: number; amount: number }>
    ) => {
        if (!selectedRequest) return;

        try {
            setReservationLoading(true);
            await api.reserveRequestBatch(selectedRequest.id, allocations);

            await loadData();
            setSelectedRequest(null);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to reserve");
        } finally {
            setReservationLoading(false);
        }
    };

    const handleMoveToActive = async (requestId: number, machineId: number) => {
        try {
            setReservationLoading(true);
            setNotice(null);
            setError(null);
            const updated = await api.updateRequestStatus(requestId, "Printing", machineId);
            if (updated.spool_replacements?.length) {
                setNotice(formatReplacementNotice(updated.spool_replacements, "activated"));
            }
            await loadData();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to move ticket to Active");
        } finally {
            setReservationLoading(false);
        }
    };

    const handleComplete = async (requestId: number) => {
        try {
            setReservationLoading(true);
            setNotice(null);
            setError(null);
            const updated = await api.completeRequest(requestId);
            if (updated.spool_replacements?.length) {
                setNotice(formatReplacementNotice(updated.spool_replacements, "completed"));
            }
            await loadData();
            setSelectedRequest(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to complete ticket");
        } finally {
            setReservationLoading(false);
        }
    };

    const handleDeleteTicket = async () => {
        if (!deletingTicket) return;
        if (!isExactTicketDeleteConfirmation(deletingTicket.id, deleteConfirmation)) {
            setError(`Type exactly: ${getTicketDeleteSentence(deletingTicket.id)}`);
            return;
        }

        try {
            setReservationLoading(true);
            await api.deletePrintRequest(deletingTicket.id, deleteConfirmation);
            setDeletingTicket(null);
            setDeleteConfirmation("");
            setNotice(`Ticket #${deletingTicket.id} was deleted.`);
            await loadData();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to delete ticket");
        } finally {
            setReservationLoading(false);
        }
    };

    if (loading) return <div className="loading">Loading requests...</div>;
    if (error) return <div className="error">Error: {error}</div>;

    const availableSpools = spools.filter((s) => s.available > 0);
    const groupedRequests = {
        pending: requests.filter((r) => r.status === "Pending"),
        active: requests.filter((r) => ["Approved", "Printing"].includes(r.status)),
        completed: requests.filter((r) =>
            ["Complete", "Rejected"].includes(r.status)
        ),
    };

    return (
        <>
            <div className="print-requests">
                {notice && <div className="reservation-notice" role="status">{notice}</div>}
                <div className="print-requests-header">
                    <h1>Print Requests</h1>
                    <button
                        className="btn-primary"
                        onClick={() => setShowRequestForm(true)}
                    >
                        + Add Request
                    </button>
                </div>

                <div className="requests-container">
                    <div className="requests-list">
                        <div className="request-section">
                            <h2>Pending ({groupedRequests.pending.length})</h2>
                            {groupedRequests.pending.length === 0 ? (
                                <p className="empty-text">No pending requests</p>
                            ) : (
                                <div className="request-cards">
                                    {groupedRequests.pending.map((req) => {
                                        const ticketReservations = reservations[req.id] ?? [];
                                        const isReserved = ticketReservations.length > 0;

                                        return (
                                            <div
                                                key={req.id}
                                                className={`request-card ${selectedRequest?.id === req.id ? "selected" : ""}`}
                                                onClick={() => {
                                                    if (!isReserved) {
                                                        setSelectedRequest((current) =>
                                                            current?.id === req.id ? null : req
                                                        );
                                                    }
                                                }}
                                            >
                                                <h4>{req.project_name}</h4>
                                                <p className="by">by {req.requested_by}</p>
                                                <p className="amount">Ticket #{req.id}</p>
                                                <p className="amount">Total Filament: {req.amount_grams}g</p>
                                                <p className="amount">Colors: {req.color_count}</p>
                                                <p className="amount">Time Needed: {formatPrintTime(req.hours_needed)}</p>
                                                {isReserved && (
                                                    <div className="ticket-reservations">
                                                        <strong>Reserved From:</strong>
                                                        {ticketReservations.map((reservation) => (
                                                            <p key={reservation.id}>
                                                                Spool #{reservation.spool_id}: {reservation.amount}g
                                                                {(() => {
                                                                    const spool = spools.find((item) => item.id === reservation.spool_id);
                                                                    if (!spool?.current_machine_id) return null;
                                                                    const currentMachine = machines.find((machine) => machine.id === spool.current_machine_id);
                                                                    return (
                                                                        <span className="spool-location">
                                                                            {" "}— Currently on {currentMachine?.name ?? "Unknown Machine"}
                                                                        </span>
                                                                    );
                                                                })()}
                                                            </p>
                                                        ))}
                                                    </div>
                                                )}
                                                <label className="machine-select-label" htmlFor={`machine-${req.id}`}>
                                                    Running on
                                                </label>
                                                <select
                                                    id={`machine-${req.id}`}
                                                    className="machine-select"
                                                    value={selectedMachineIds[req.id] ?? ""}
                                                    onChange={(event) =>
                                                        setSelectedMachineIds((current) => ({
                                                            ...current,
                                                            [req.id]: Number(event.target.value),
                                                        }))
                                                    }
                                                    onClick={(event) => event.stopPropagation()}
                                                >
                                                    <option value="">Select a machine</option>
                                                    {machines
                                                        .filter((machine) =>
                                                            ["open", "offline", "online"].includes(machine.status.toLowerCase())
                                                        )
                                                        .map((machine) => (
                                                            <option key={machine.id} value={machine.id}>
                                                                {machine.name}
                                                            </option>
                                                        ))}
                                                </select>
                                                <button
                                                    type="button"
                                                    className="ticket-action"
                                                    disabled={reservationLoading || !selectedMachineIds[req.id]}
                                                    onClick={async (event) => {
                                                        event.stopPropagation();
                                                        if (selectedMachineIds[req.id]) {
                                                            await handleMoveToActive(req.id, selectedMachineIds[req.id]);
                                                        }
                                                    }}
                                                >
                                                    Move to Active
                                                </button>
                                                <div className="ticket-card-actions">
                                                    <button type="button" className="ticket-action" onClick={(event) => { event.stopPropagation(); setEditingTicket(req); }}>
                                                        Edit
                                                    </button>
                                                    <button type="button" className="ticket-action ticket-action-delete" onClick={(event) => { event.stopPropagation(); setDeletingTicket(req); setDeleteConfirmation(""); setError(null); }}>
                                                        Delete
                                                    </button>
                                                </div>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>

                        <div className="request-section">
                            <h2>Active ({groupedRequests.active.length})</h2>
                            {groupedRequests.active.length === 0 ? (
                                <p className="empty-text">No active requests</p>
                            ) : (
                                <div className="request-cards">
                                    {groupedRequests.active.map((req) => {
                                        const ticketReservations = reservations[req.id] ?? [];
                                        return (
                                            <div key={req.id} className="request-card active">
                                                <h4>{req.project_name}</h4>
                                                <p className="by">by {req.requested_by}</p>
                                                <p className="amount">Ticket #{req.id}</p>
                                                <p className="amount">Time Needed: {formatPrintTime(req.hours_needed)}</p>
                                                <p className={`status status-${req.status.toLowerCase()}`}>
                                                    {req.status}
                                                </p>
                                                {ticketReservations.length > 0 && (
                                                    <div className="ticket-reservations">
                                                        <strong>Reserved From:</strong>
                                                        {ticketReservations.map((reservation) => (
                                                            <p key={reservation.id}>
                                                                Spool #{reservation.spool_id}: {reservation.amount}g
                                                            </p>
                                                        ))}
                                                    </div>
                                                )}
                                                {req.machine_id && (
                                                    <p className="ticket-machine">
                                                        Running on: {machines.find((machine) => machine.id === req.machine_id)?.name ?? "Unknown Machine"}
                                                    </p>
                                                )}
                                                <button
                                                    type="button"
                                                    className="ticket-action"
                                                    disabled={reservationLoading}
                                                    onClick={() => void handleComplete(req.id)}
                                                >
                                                    Mark Complete
                                                </button>
                                                <div className="ticket-card-actions">
                                                    <button type="button" className="ticket-action" disabled title="Active tickets cannot be edited">
                                                        Edit
                                                    </button>
                                                    <button type="button" className="ticket-action ticket-action-delete" disabled title="Active tickets cannot be deleted">
                                                        Delete
                                                    </button>
                                                </div>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>

                        <div className="request-section">
                            <h2>Completed ({groupedRequests.completed.length})</h2>
                            {groupedRequests.completed.length === 0 ? (
                                <p className="empty-text">No completed requests</p>
                            ) : (
                                <div className="request-cards">
                                    {groupedRequests.completed.map((req) => (
                                        <div key={req.id} className="request-card completed">
                                            <h4>{req.project_name}</h4>
                                            <p className="by">by {req.requested_by}</p>
                                            <p className="amount">Ticket #{req.id}</p>
                                            <p className="amount">Time Needed: {formatPrintTime(req.hours_needed)}</p>
                                            <div className="ticket-card-actions">
                                                <button type="button" className="ticket-action" disabled title="Completed tickets cannot be edited">
                                                    Edit
                                                </button>
                                                <button type="button" className="ticket-action ticket-action-delete" onClick={(event) => { event.stopPropagation(); setDeletingTicket(req); setDeleteConfirmation(""); setError(null); }}>
                                                    Delete
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {selectedRequest &&
                        (reservations[selectedRequest.id] ?? []).length === 0 &&
                        availableSpools.length > 0 && (
                            <div className="reservation-panel">
                                <h3>Reserve Filament for {selectedRequest.project_name}</h3>
                                <ReservationForm
                                    request={selectedRequest}
                                    availableSpools={availableSpools}
                                    onReserve={handleReserve}
                                    loading={reservationLoading}
                                />
                            </div>
                        )}

                    {selectedRequest && availableSpools.length === 0 && (
                        <div className="no-spools-message">
                            No filament available to reserve
                        </div>
                    )}
                </div>
            </div>

            <Modal
                isOpen={showRequestForm}
                title="Create Print Request"
                onClose={() => setShowRequestForm(false)}
            >
                <PrintRequestForm
                    onSuccess={async () => {
                        setShowRequestForm(false);
                        await loadData();
                    }}
                    onCancel={() => setShowRequestForm(false)}
                />
            </Modal>

            {editingTicket && (
                <Modal
                    isOpen={editingTicket !== null}
                    title={editingTicket ? `Edit Ticket #${editingTicket.id}` : "Edit Ticket"}
                    onClose={() => setEditingTicket(null)}
                >
                    {editingTicket && (
                        <PrintRequestForm
                            key={editingTicket.id}
                            initialTicket={editingTicket}
                            onSuccess={async (updatedTicket, reservationReset) => {
                                setEditingTicket(null);
                                setNotice(`Ticket #${(updatedTicket ?? editingTicket).id} was updated.`);
                                const refreshed = await loadData();
                                if (reservationReset) {
                                    const reselected = refreshed.find(
                                        (ticket) => ticket.id === (updatedTicket ?? editingTicket).id
                                    );
                                    setSelectedRequest(reselected ?? updatedTicket ?? editingTicket);
                                }
                            }}
                            onCancel={() => setEditingTicket(null)}
                        />
                    )}
                </Modal>
            )}

            <Modal
                isOpen={deletingTicket !== null}
                title={deletingTicket ? `Delete Ticket #${deletingTicket.id}` : "Delete Ticket"}
                onClose={() => { setDeletingTicket(null); setDeleteConfirmation(""); }}
            >
                {deletingTicket && (
                    <div className="delete-ticket-confirmation">
                        <p>This action removes the ticket from the active inventory workflow. Ticket and event history are preserved.</p>
                        <p>Type this exact sentence:</p>
                        <strong>{getTicketDeleteSentence(deletingTicket.id)}</strong>
                        <input
                            aria-label="Delete confirmation"
                            value={deleteConfirmation}
                            onChange={(event) => setDeleteConfirmation(event.target.value)}
                            placeholder={getTicketDeleteSentence(deletingTicket.id)}
                        />
                        {error && <div className="error-message">{error}</div>}
                        <div className="form-actions">
                            <button
                                type="button"
                                className="btn-delete-confirm"
                                disabled={reservationLoading || !isExactTicketDeleteConfirmation(deletingTicket.id, deleteConfirmation)}
                                onClick={() => void handleDeleteTicket()}
                            >
                                {reservationLoading ? "Deleting..." : "Delete Ticket"}
                            </button>
                            <button type="button" className="btn-secondary" onClick={() => { setDeletingTicket(null); setDeleteConfirmation(""); }}>
                                Cancel
                            </button>
                        </div>
                    </div>
                )}
            </Modal>
        </>
    );
}
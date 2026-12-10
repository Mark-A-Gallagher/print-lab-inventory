// Dashboard.tsx

import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Spool, Machine, PrintRequest } from "../types";
import "./Dashboard.css";

export default function Dashboard() {
    const [spools, setSpools] = useState<Spool[]>([]);
    const [machines, setMachines] = useState<Machine[]>([]);
    const [requests, setRequests] = useState<PrintRequest[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const loadData = async () => {
            try {
                setError(null);
                const [spoolsData, machinesData, requestsData] = await Promise.all([
                    api.getSpools(),
                    api.getMachines(),
                    api.getPrintRequests(),
                ]);
                setSpools(spoolsData);
                setMachines(machinesData);
                setRequests(requestsData);
            } catch (err) {
                setError(err instanceof Error ? err.message : "Failed to load data");
            } finally {
                setLoading(false);
            }
        };

        loadData();
    }, []);

    if (loading)
        return <div className="loading">Loading inventory data...</div>;
    if (error) return <div className="error">Error: {error}</div>;

    const lowStockSpools = spools.filter(
        (s) => s.current_weight <= s.low_stock_threshold
    );
    const assignedSpools = spools.filter((s) => s.current_machine_id !== null);
    const pendingRequests = requests.filter((r) => r.status === "Pending");

    return (
        <div className="dashboard">
            <h1>Lab Inventory Dashboard</h1>

            <div className="stats-grid">
                <div className="stat-card">
                    <h3>Total Spools</h3>
                    <div className="stat-value">{spools.length}</div>
                </div>

                <div className="stat-card warning">
                    <h3>Low Stock</h3>
                    <div className="stat-value">{lowStockSpools.length}</div>
                </div>

                <div className="stat-card">
                    <h3>Machines</h3>
                    <div className="stat-value">{machines.length}</div>
                </div>

                <div className="stat-card">
                    <h3>Pending Requests</h3>
                    <div className="stat-value">{pendingRequests.length}</div>
                </div>
            </div>

            {lowStockSpools.length > 0 && (
                <section className="alert-section">
                    <h2>Low Stock Spools ({lowStockSpools.length})</h2>
                    <ul className="low-stock-list">
                        {lowStockSpools.map((spool) => (
                            <li key={spool.id}>
                                Spool #{spool.id}: {spool.current_weight.toFixed(1)}g /
                                {spool.low_stock_threshold}g threshold
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            <section className="info-section">
                <h2>Active Machine Assignments</h2>
                {assignedSpools.length > 0 ? (
                    <ul className="assignment-list">
                        {assignedSpools.map((spool) => (
                            <li key={spool.id}>
                                Spool #{spool.id} →{" "}
                                {machines.find(
                                    (machine) => machine.id === spool.current_machine_id
                                )?.name ?? "Unknown Machine"} (
                                {spool.current_weight.toFixed(1)}g)
                            </li>
                        ))}
                    </ul>
                ) : (
                    <p className="empty-state">No spools currently assigned to machines</p>
                )}
            </section>

            <section className="info-section">
                <h2>Pending Requests ({pendingRequests.length})</h2>
                {pendingRequests.length > 0 ? (
                    <ul className="request-list">
                        {pendingRequests.map((req) => (
                            <li key={req.id}>
                                <strong>{req.project_name}</strong> by {req.requested_by} —{" "}
                                {req.amount_grams}g needed
                            </li>
                        ))}
                    </ul>
                ) : (
                    <p className="empty-state">No pending requests</p>
                )}
            </section>

            <section className="workflow-section">
                <h2>How the Lab Workflow Works</h2>
                <p className="workflow-intro">
                    Follow these steps in order. The button and ticket locations below are intentional.
                </p>

                <div className="workflow-grid">
                    <article className="workflow-step">
                        <div className="workflow-number">1</div>
                        <div>
                            <h3>Set Up Filament Inventory</h3>
                            <p>
                                Open <strong>Inventory</strong>, then use <strong>+ Add Spool</strong>.
                                Enter the spool's material, color, starting weight, empty spool weight,
                                low-stock threshold, and opening date if applicable. To view or update
                                a spool, click its card rather than only one of the text fields.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">2</div>
                        <div>
                            <h3>Add and Configure Machines</h3>
                            <p>
                                Open <strong>Machines</strong> and use <strong>+ Add Machine</strong>.
                                Give the machine a clear name and set its spool capacity. Machine cards
                                show the spools currently assigned to them. Open a spool's detail page,
                                choose <strong>Assign to Machine</strong>, and select the machine by name.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">3</div>
                        <div>
                            <h3>Create a Print Ticket</h3>
                            <p>
                                Open <strong>Print Requests</strong> and select <strong>+ Add Request</strong>.
                                Enter the requester, project name, total filament, color count, filament
                                material, and time needed. Use the separate <strong>Hours</strong> and
                                <strong> Minutes</strong> fields—if the estimate includes seconds, round
                                it to the nearest minute. A new ticket starts in <strong>Pending</strong>.
                                Use <strong>Edit</strong> later only for a Pending or Rejected ticket.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">4</div>
                        <div>
                            <h3>Select the Ticket for Reservation</h3>
                            <p>
                                In the <strong>Pending</strong> section, click the center of the ticket card.
                                Do not click <strong>Edit</strong> or <strong>Delete</strong>—those buttons
                                perform separate actions. Selecting the card opens the filament reservation
                                panel beside or below the ticket list.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">5</div>
                        <div>
                            <h3>Reserve Compatible Filament</h3>
                            <p>
                                In the reservation panel, choose a compatible spool and enter the number
                                of grams to reserve. Use <strong>+ Add another spool</strong> when filament
                                must come from multiple spools. The total must meet the ticket's filament
                                requirement, and the system will prevent over-reserving available stock.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">6</div>
                        <div>
                            <h3>Move the Ticket to Active</h3>
                            <p>
                                Find the reserved ticket in <strong>Pending</strong>. Use the
                                <strong> Running on </strong> menu to select a machine by name, then click
                                <strong> Move to Active</strong>. The ticket moves to <strong>Active</strong>
                                and is shown as Approved or Printing.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">7</div>
                        <div>
                            <h3>Complete the Print</h3>
                            <p>
                                When printing finishes, find the ticket in <strong>Active</strong> and select
                                <strong> Mark Complete</strong>. The reservation becomes recorded filament
                                usage and the ticket moves to <strong>Completed</strong>. Completed tickets
                                cannot be edited, but they can be deleted using the confirmation sentence.
                            </p>
                        </div>
                    </article>

                    <article className="workflow-step">
                        <div className="workflow-number">8</div>
                        <div>
                            <h3>Edit or Delete a Ticket Safely</h3>
                            <p>
                                <strong>Edit</strong> is available only for Pending or Rejected tickets.
                                Changing the ticket amount or color count may reset existing reservations.
                                <strong> Delete</strong> requires typing the exact confirmation shown in
                                the dialog. Active tickets cannot be deleted; Pending, Rejected, and
                                Completed tickets can be deleted through the confirmation dialog.
                            </p>
                        </div>
                    </article>
                </div>

                <div className="workflow-statuses">
                    <strong>Ticket statuses:</strong>
                    <span>Pending → Active (Approved/Printing) → Completed</span>
                    <span>Rejected tickets can be edited and returned to Pending.</span>
                </div>
            </section>
        </div>
    );
}

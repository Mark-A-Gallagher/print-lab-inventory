import { type FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import type { PrintRequest } from "../types";
import "./PrintRequestForm.css";

const FILAMENT_TYPES = [
    "PLA",
    "PETG",
    "ABS",
    "ASA",
    "TPU/TPE",
    "Nylon (PA)",
    "Polycarbonate (PC)",
];

interface PrintRequestFormProps {
    onSuccess: (updatedTicket?: PrintRequest, reservationReset?: boolean) => void;
    onCancel: () => void;
    initialTicket?: PrintRequest | null;
}

export default function PrintRequestForm({
    onSuccess,
    onCancel,
    initialTicket = null,
}: PrintRequestFormProps) {
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [formData, setFormData] = useState({
        id: initialTicket?.id || 1,
        requested_by: initialTicket?.requested_by || "",
        project_name: initialTicket?.project_name || "",
        amount_grams: initialTicket?.amount_grams || 100,
        hours_needed: initialTicket
            ? Math.floor(Math.round((initialTicket.hours_needed ?? 1) * 60) / 60)
            : 1,
        minutes_needed: initialTicket
            ? Math.round((initialTicket.hours_needed ?? 1) * 60) % 60
            : 0,
        color_count: initialTicket?.color_count || 1,
        material_type: initialTicket?.material_type ?? "PLA",
    });

    useEffect(() => {
        if (!initialTicket) {
            api.getNextTicketId()
                .then(({ id }) => setFormData((current) => ({ ...current, id })))
                .catch(() => undefined);
        }
    }, [initialTicket]);

    useEffect(() => {
        if (!initialTicket) return;

        setFormData({
            id: initialTicket.id,
            requested_by: initialTicket.requested_by,
            project_name: initialTicket.project_name,
            material_type: initialTicket.material_type ?? "PLA",
            amount_grams: initialTicket.amount_grams,
            hours_needed: Math.floor(Math.round((initialTicket.hours_needed ?? 1) * 60) / 60),
            minutes_needed: Math.round((initialTicket.hours_needed ?? 1) * 60) % 60,
            color_count: initialTicket.color_count,
        });
    }, [initialTicket]);

    const handleChange = (
        e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>
    ) => {
        const { name, value } = e.target;

        setFormData((prev) => ({
            ...prev,
            [name]:
                name === "id" ||
                    name === "amount_grams" ||
                    name === "hours_needed" ||
                    name === "minutes_needed" ||
                    name === "color_count"
                    ? Number(value)
                    : value,
        }));
    };

    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();
        setError(null);
        setLoading(true);

        const combinedHours =
            (formData.hours_needed * 60 + formData.minutes_needed) / 60;

        if (combinedHours <= 0) {
            setError("Enter at least 1 minute for Time Needed.");
            setLoading(false);
            return;
        }

        try {
            if (initialTicket) {
                const reservationReset =
                    initialTicket.amount_grams !== formData.amount_grams ||
                    initialTicket.color_count !== formData.color_count;
                const updated = await api.updatePrintRequest(initialTicket.id, {
                    requested_by: formData.requested_by,
                    project_name: formData.project_name,
                    material_type: formData.material_type,
                    amount_grams: formData.amount_grams,
                    hours_needed: combinedHours,
                    color_count: formData.color_count,
                });
                onSuccess(updated, reservationReset);
            } else {
                const created = await api.createPrintRequest({
                    requested_by: formData.requested_by,
                    project_name: formData.project_name,
                    material_type: formData.material_type,
                    amount_grams: formData.amount_grams,
                    hours_needed: combinedHours,
                    color_count: formData.color_count,
                });
                onSuccess(created, false);
            }
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "Failed to save print request"
            );
        } finally {
            setLoading(false);
        }
    };

    return (
        <form className="print-request-form" onSubmit={handleSubmit}>
            <div className="form-group">
                <label htmlFor="requested_by">Requested By *</label>
                <input
                    id="requested_by"
                    name="requested_by"
                    type="text"
                    value={formData.requested_by}
                    onChange={handleChange}
                    placeholder="e.g. Jane Student"
                    required
                />
            </div>

            <div className="form-group">
                <label htmlFor="project_name">Project Name *</label>
                <input
                    id="project_name"
                    name="project_name"
                    type="text"
                    value={formData.project_name}
                    onChange={handleChange}
                    placeholder="e.g. Robot Arm 2"
                    required
                />
            </div>

            <div className="form-group">
                <label htmlFor="id">Ticket Number *</label>
                <input
                    id="id"
                    name="id"
                    type="number"
                    min="1"
                    value={formData.id}
                    onChange={handleChange}
                    required
                    disabled={Boolean(initialTicket)}
                />
            </div>

            <div className="form-group">
                <label htmlFor="amount_grams">Total Filament (g) *</label>
                <input
                    id="amount_grams"
                    name="amount_grams"
                    type="number"
                    min="1"
                    step="0.1"
                    value={formData.amount_grams}
                    onChange={handleChange}
                    required
                />
            </div>

            <div className="form-group">
                <label htmlFor="color_count">Color Count *</label>
                <input
                    id="color_count"
                    name="color_count"
                    type="number"
                    min="1"
                    value={formData.color_count}
                    onChange={handleChange}
                    required
                />
            </div>

            <div className="form-group">
                <label>Time Needed *</label>
                <div className="time-needed-fields">
                    <div>
                        <label htmlFor="hours_needed">Hours</label>
                        <input
                            id="hours_needed"
                            name="hours_needed"
                            type="number"
                            min="0"
                            step="1"
                            value={formData.hours_needed}
                            onChange={handleChange}
                            required
                        />
                    </div>
                    <div>
                        <label htmlFor="minutes_needed">Minutes</label>
                        <input
                            id="minutes_needed"
                            name="minutes_needed"
                            type="number"
                            min="0"
                            max="59"
                            step="1"
                            value={formData.minutes_needed}
                            onChange={handleChange}
                            required
                        />
                    </div>
                </div>
                <small className="field-help">If the estimate includes seconds, round to the nearest minute.</small>
            </div>

            <div className="form-group">
                <label htmlFor="material_type">Filament Material Type</label>
                <select
                    id="material_type"
                    name="material_type"
                    value={formData.material_type}
                    onChange={handleChange}
                >
                    {FILAMENT_TYPES.map((type) => (
                        <option key={type} value={type}>
                            {type}
                        </option>
                    ))}
                </select>
            </div>

            {error && <div className="error-message">{error}</div>}

            <div className="form-actions">
                <button type="submit" className="btn-primary" disabled={loading}>
                    {loading ? "Saving..." : initialTicket ? "Update Request" : "Create Request"}
                </button>
                <button
                    type="button"
                    className="btn-secondary"
                    onClick={onCancel}
                    disabled={loading}
                >
                    Cancel
                </button>
            </div>
        </form>
    );
}
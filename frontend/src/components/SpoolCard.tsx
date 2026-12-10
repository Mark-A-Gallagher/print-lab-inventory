// SpoolCard.tsx

import type { Spool, Material } from "../types";
import LowStockBadge from "./LowStockBadge";
import "./SpoolCard.css";

interface SpoolCardProps {
    spool: Spool;
    material?: Material;
    machineName?: string;
    onClick?: (id: number) => void;
}

export default function SpoolCard({
    spool,
    material,
    machineName,
    onClick,
}: SpoolCardProps) {
    const handleClick = () => onClick?.(spool.id);
    const typeLabel = spool.material_type ?? material?.name;
    const color = spool.color ?? material?.color;

    return (
        <div className="spool-card" onClick={handleClick}>
            <div className="spool-header">
                <h3>{typeLabel ? `${typeLabel} · Spool #${spool.id}` : `Spool #${spool.id}`}</h3>
                {color && (
                    <span className="material-color">
                        <span
                            className="color-swatch"
                            style={{ backgroundColor: color.replace(/\s+/g, "").toLowerCase() }}
                        />
                        {color}
                    </span>
                )}
                <LowStockBadge
                    current={spool.current_weight}
                    threshold={spool.low_stock_threshold}
                />
            </div>

            <div className="date-opened">
                Date opened: {spool.date_opened
                    ? new Date(`${spool.date_opened}T00:00:00`).toLocaleDateString()
                    : "Unknown"}
            </div>

            <div className="spool-stats">
                <div className="stat">
                    <span className="label">Current Weight</span>
                    <span className="value">{spool.current_weight.toFixed(1)}g</span>
                </div>
                <div className="stat">
                    <span className="label">Available</span>
                    <span className="value">{spool.available.toFixed(1)}g</span>
                </div>
                <div className="stat">
                    <span className="label">Reserved</span>
                    <span className="value">{spool.reserved_amount.toFixed(1)}g</span>
                </div>
            </div>

            {spool.current_machine_id && (
                <div className="machine-info">
                    Assigned to {machineName ?? "Unknown Machine"}
                </div>
            )}
        </div>
    );
}

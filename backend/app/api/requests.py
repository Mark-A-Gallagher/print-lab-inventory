# requests.py (API router)
#
# DESIGN.md ref: Section 9 - Print request / reservation endpoints
#
# /{id}/fulfill is the most important endpoint in the whole API - it
# should call your reservations service's fulfill_reservation() function,
# which performs the atomic two-event write from Section 6.4. Keep this
# router thin; don't reimplement that logic here.
#

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    InventoryEvent,
    InventoryEventType,
    Machine,
    PrintRequest,
    PrintRequestStatus,
    Spool,
)
from app.schemas.request import (
    PrintRequestCreate,
    PrintRequestOut,
    PrintRequestStatusUpdate,
    ReservationBatchCreate,
    ReservationCreate,
    PrintRequestDelete,
    PrintRequestUpdate,
    FILAMENT_TYPES,
)
from app.services.reservations import (
    complete_print_request,
    create_reservation,
    create_reservation_batch,
    delete_print_request,
    edit_print_request,
    fulfill_reservation,
    get_active_reservations_for_request,
    release_reservation,
    revalidate_and_replace_reservations,
)
from app.services.inventory import get_current_machine
from app.services.id_allocation import lowest_available_ticket_id

router = APIRouter()


@router.post("/", response_model=PrintRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    request_data: PrintRequestCreate,
    db: Session = Depends(get_db),  # noqa: B008
) -> PrintRequestOut:
    """
    Create a new print request.

    A print request represents a user's request to print a project using
    a specific material and amount of filament. The request starts in
    "Pending" status and can be moved through the workflow via the
    /reserve, /release, and /fulfill endpoints.

    Args:
        request_data: Creation data including requested_by, project_name, material_id, amount_grams
        db: Database session

    Returns:
        The created print request in Pending status

    Raises:
        HTTPException 404: If the material_id does not exist
        HTTPException 422: If validation fails
    """
    from app.models import Material

    if request_data.id is None:
        requested_id = lowest_available_ticket_id(db)
    else:
        requested_id = request_data.id

    if requested_id is not None:
        existing = db.get(PrintRequest, requested_id)
        if existing is not None and not getattr(existing, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Ticket number {requested_id} is already in use.",
            )
    else:
        existing = None

    material = _resolve_ticket_material(
        db,
        request_data.material_id,
        request_data.material_type,
        request_data.material_color,
    )

    if existing is not None and getattr(existing, "is_deleted", False):
        print_request = existing
        print_request.requested_by = request_data.requested_by
        print_request.project_name = request_data.project_name
        print_request.material_id = material.id
        print_request.amount_grams = request_data.amount_grams
        print_request.hours_needed = request_data.hours_needed
        print_request.color_count = request_data.color_count
        print_request.status = PrintRequestStatus.PENDING
        print_request.machine_id = None
        print_request.is_deleted = False
    else:
        print_request = PrintRequest(
            id=requested_id,
            requested_by=request_data.requested_by,
            project_name=request_data.project_name,
            material_id=material.id,
            amount_grams=request_data.amount_grams,
            hours_needed=request_data.hours_needed,
            color_count=request_data.color_count,
            status=PrintRequestStatus.PENDING,
        )
        db.add(print_request)

    db.commit()
    db.refresh(print_request)

    return PrintRequestOut(
        id=print_request.id,
        requested_by=print_request.requested_by,
        project_name=print_request.project_name,
        material_id=print_request.material_id,
        amount_grams=print_request.amount_grams,
        hours_needed=print_request.hours_needed,
        color_count=print_request.color_count,
        status=print_request.status,
        machine_id=print_request.machine_id,
        material_type=_ticket_material_type(db, print_request),
    )


@router.get("/", response_model=list[PrintRequestOut])
def list_requests(db: Session = Depends(get_db)) -> list[PrintRequestOut]:  # noqa: B008
    """
    Retrieve all print requests.

    Returns:
        List of all print requests
    """
    requests = db.query(PrintRequest).filter(PrintRequest.is_deleted.is_(False)).all()

    return [
        PrintRequestOut(
            id=r.id,
            requested_by=r.requested_by,
            project_name=r.project_name,
            material_id=r.material_id,
            amount_grams=r.amount_grams,
            hours_needed=r.hours_needed,
            color_count=r.color_count,
            status=r.status,
            machine_id=r.machine_id,
            material_type=_ticket_material_type(db, r),
        )
        for r in requests
    ]


@router.get("/{request_id}", response_model=PrintRequestOut)
def get_request(
    request_id: int,
    db: Session = Depends(get_db),  # noqa: B008
) -> PrintRequestOut:
    """
    Retrieve a single print request by ID.

    Args:
        request_id: The ID of the print request
        db: Database session

    Returns:
        The print request

    Raises:
        HTTPException 404: If the print request does not exist
    """
    print_request = (
        db.query(PrintRequest)
        .filter(
            PrintRequest.id == request_id,
            PrintRequest.is_deleted.is_(False),
        )
        .first()
    )
    if not print_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Print request with id {request_id} not found",
        )

    return PrintRequestOut(
        id=print_request.id,
        requested_by=print_request.requested_by,
        project_name=print_request.project_name,
        material_id=print_request.material_id,
        amount_grams=print_request.amount_grams,
        hours_needed=print_request.hours_needed,
        color_count=print_request.color_count,
        status=print_request.status,
        machine_id=print_request.machine_id,
        material_type=_ticket_material_type(db, print_request),
    )


@router.post(
    "/{request_id}/reserve",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
def reserve(
    request_id: int,
    reservation_data: ReservationCreate,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict:
    """
    Create a reservation against a spool for a print request.

    V1 recommends the fullest compatible spool but does not auto-split
    across multiple spools. The amount reserved must not exceed the
    spool's available filament (current weight - already reserved amount).

    This endpoint must be called multiple times if the print request
    needs filament from multiple spools.

    Args:
        request_id: The ID of the print request
        reservation_data: Spool ID, amount, and user_id
        db: Database session

    Returns:
        The created reservation event details

    Raises:
        HTTPException 404: If the print request or spool does not exist
        HTTPException 422: If the reservation cannot be created (insufficient filament)
    """
    # Validate that the print request exists
    print_request = db.query(PrintRequest).filter(PrintRequest.id == request_id).first()
    if not print_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Print request with id {request_id} not found",
        )

    # Validate that the spool exists
    spool = db.query(Spool).filter(Spool.id == reservation_data.spool_id).first()
    if not spool:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Spool with id {reservation_data.spool_id} not found",
        )

    try:
        reservation = create_reservation(
            db=db,
            spool_id=reservation_data.spool_id,
            print_request_id=request_id,
            amount=reservation_data.amount,
            user_id=reservation_data.user_id,
        )

        return {
            "id": reservation.id,
            "spool_id": reservation.spool_id,
            "print_request_id": reservation.print_request_id,
            "amount": reservation.amount,
            "event_type": reservation.event_type,
            "created_at": reservation.created_at.isoformat(),
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )


@router.post("/{request_id}/release", status_code=status.HTTP_204_NO_CONTENT)
def release(
    request_id: int,
    reservation_id: int,
    user_id: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> None:
    """
    Release an active reservation, freeing its filament back to availability.

    A reservation can only be released once. Attempting to release an
    already-released or fulfilled reservation will fail.

    Args:
        request_id: The ID of the print request (for validation)
        reservation_id: The ID of the original RESERVATION_CREATED event to release
        user_id: Identifier of the person releasing the reservation (query parameter)
        db: Database session

    Raises:
        HTTPException 404: If the print request or reservation does not exist
        HTTPException 422: If the reservation cannot be released (not active)
    """
    # Validate that the print request exists
    print_request = db.query(PrintRequest).filter(PrintRequest.id == request_id).first()
    if not print_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Print request with id {request_id} not found",
        )

    try:
        release_reservation(db=db, reservation_id=reservation_id, user_id=user_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )


@router.post("/{request_id}/fulfill", status_code=status.HTTP_204_NO_CONTENT)
def fulfill(
    request_id: int,
    reservation_id: int,
    user_id: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> None:
    """
    Fulfill a reservation: convert a planned allocation into an actual physical
    inventory reduction.

    This is the most critical endpoint in the API. It calls the reservations
    service's fulfill_reservation() function, which performs the atomic
    two-event write from Section 6.4 (fulfillment atomicity invariant).

    The fulfillment process:
      1. Confirms the reservation is active (not already released/fulfilled)
      2. Re-validates availability at fulfillment time (not just at reservation time)
      3. Inserts a FILAMENT_USED inventory event
      4. Inserts a RESERVATION_FULFILLED reservation event
      5. Both happen in a single transaction

    Args:
        request_id: The ID of the print request (for validation)
        reservation_id: The ID of the original RESERVATION_CREATED event
        user_id: Identifier of the person fulfilling the reservation (query parameter)
        db: Database session

    Raises:
        HTTPException 404: If the print request or reservation does not exist
        HTTPException 422: If the reservation cannot be fulfilled (not active or insufficient filament)
    """
    # Validate that the print request exists
    print_request = db.query(PrintRequest).filter(PrintRequest.id == request_id).first()
    if not print_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Print request with id {request_id} not found",
        )

    try:
        fulfill_reservation(db=db, reservation_id=reservation_id, user_id=user_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )


@router.get("/{request_id}/reservations")
def get_request_reservations(
    request_id: int,
    db: Session = Depends(get_db),
) -> list[dict]:
    print_request = db.get(PrintRequest, request_id)
    if not print_request:
        raise HTTPException(status_code=404, detail="Print request not found")

    return [
        {
            "id": reservation.id,
            "spool_id": reservation.spool_id,
            "print_request_id": reservation.print_request_id,
            "amount": reservation.amount,
            "created_at": reservation.created_at.isoformat(),
        }
        for reservation in get_active_reservations_for_request(db, request_id)
    ]


@router.patch("/{request_id}/status", response_model=PrintRequestOut)
def update_request_status(
    request_id: int,
    status_data: PrintRequestStatusUpdate,
    db: Session = Depends(get_db),
) -> PrintRequestOut:
    print_request = db.get(PrintRequest, request_id)
    if not print_request:
        raise HTTPException(status_code=404, detail="Print request not found")

    replacements: list[dict] = []

    if status_data.status.value in ("Approved", "Printing"):
        active_reservations = get_active_reservations_for_request(db, request_id)
        if not active_reservations:
            raise HTTPException(
                status_code=422,
                detail="A ticket must have reservations before it can move to Active.",
            )
        if status_data.machine_id is None:
            raise HTTPException(
                status_code=422,
                detail="Select a machine before moving this ticket to Active.",
            )

        machine = db.get(Machine, status_data.machine_id)
        if not machine or machine.status == "retired":
            raise HTTPException(status_code=404, detail="Machine not found")
        if machine.status == "out_of_order":
            raise HTTPException(status_code=422, detail="That machine is out of order.")

        already_printing = (
            db.query(PrintRequest)
            .filter(
                PrintRequest.id != request_id,
                PrintRequest.machine_id == machine.id,
                PrintRequest.status.in_(
                    [PrintRequestStatus.PRINTING, PrintRequestStatus.APPROVED]
                ),
            )
            .first()
        )
        if already_printing:
            raise HTTPException(
                status_code=422,
                detail=f"Machine {machine.name} is already assigned to ticket #{already_printing.id}.",
            )

        try:
            replacements = revalidate_and_replace_reservations(
                db=db,
                print_request_id=request_id,
                target_machine_id=machine.id,
                user_id="system",
            )
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc))

        active_reservations = get_active_reservations_for_request(db, request_id)
        reserved_spool_ids = sorted(
            {reservation.spool_id for reservation in active_reservations}
        )
        spools_to_assign: list[int] = []

        for spool_id in reserved_spool_ids:
            current_machine_id = get_current_machine(db, spool_id)
            if current_machine_id is None:
                spools_to_assign.append(spool_id)
                continue

            if current_machine_id != machine.id:
                current_machine = db.get(Machine, current_machine_id)
                machine_name = (
                    current_machine.name
                    if current_machine
                    else f"Machine #{current_machine_id}"
                )
                raise HTTPException(
                    status_code=422,
                    detail=f"Spool #{spool_id} is currently on {machine_name}.",
                )

        assigned_count = sum(
            1
            for spool in db.query(Spool).all()
            if get_current_machine(db, spool.id) == machine.id
        )
        final_spool_count = assigned_count + len(spools_to_assign)
        if final_spool_count > machine.spool_capacity:
            raise HTTPException(
                status_code=422,
                detail=f"Machine {machine.name} is full ({machine.spool_capacity} spool slots).",
            )

        for spool_id in spools_to_assign:
            db.add(
                InventoryEvent(
                    spool_id=spool_id,
                    event_type=InventoryEventType.ASSIGNED_TO_MACHINE,
                    quantity_change=None,
                    machine_id=machine.id,
                    user_id="system",
                    related_request_id=request_id,
                )
            )

        print_request.machine_id = machine.id
        machine.status = "printing"

    print_request.status = status_data.status
    db.commit()
    db.refresh(print_request)

    return PrintRequestOut(
        id=print_request.id,
        requested_by=print_request.requested_by,
        project_name=print_request.project_name,
        material_id=print_request.material_id,
        amount_grams=print_request.amount_grams,
        hours_needed=print_request.hours_needed,
        color_count=print_request.color_count,
        status=print_request.status,
        machine_id=print_request.machine_id,
        spool_replacements=replacements,
        waiting_reason=None,
        material_type=_ticket_material_type(db, print_request),
    )


@router.post("/{request_id}/reserve-batch", status_code=status.HTTP_201_CREATED)
def reserve_batch(
    request_id: int,
    batch_data: ReservationBatchCreate,
    db: Session = Depends(get_db),
) -> list[dict]:
    print_request = db.get(PrintRequest, request_id)
    if not print_request:
        raise HTTPException(status_code=404, detail="Print request not found")

    try:
        allocations = [
            (allocation.spool_id, allocation.amount)
            for allocation in batch_data.allocations
        ]
        reservations = create_reservation_batch(
            db=db,
            print_request_id=request_id,
            allocations=allocations,
            user_id=batch_data.user_id,
        )
        return [
            {
                "id": reservation.id,
                "spool_id": reservation.spool_id,
                "print_request_id": reservation.print_request_id,
                "amount": reservation.amount,
            }
            for reservation in reservations
        ]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{request_id}/complete", response_model=PrintRequestOut)
def complete_request(
    request_id: int,
    db: Session = Depends(get_db),
) -> PrintRequestOut:
    print_request = db.get(PrintRequest, request_id)
    if not print_request:
        raise HTTPException(status_code=404, detail="Print request not found")

    try:
        replacements = complete_print_request(db, request_id, "system")
        db.refresh(print_request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return PrintRequestOut(
        id=print_request.id,
        requested_by=print_request.requested_by,
        project_name=print_request.project_name,
        material_id=print_request.material_id,
        amount_grams=print_request.amount_grams,
        hours_needed=print_request.hours_needed,
        color_count=print_request.color_count,
        status=print_request.status,
        machine_id=print_request.machine_id,
        spool_replacements=replacements,
        waiting_reason=None,
        material_type=_ticket_material_type(db, print_request),
    )


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_request(
    request_id: int,
    delete_data: PrintRequestDelete,
    db: Session = Depends(get_db),
) -> None:
    print_request = db.get(PrintRequest, request_id)
    if not print_request or getattr(print_request, "is_deleted", False):
        raise HTTPException(status_code=404, detail="Print request not found")

    try:
        delete_print_request(db, request_id, delete_data.confirmation)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.patch("/{request_id}", response_model=PrintRequestOut)
def update_request(
    request_id: int,
    update_data: PrintRequestUpdate,
    db: Session = Depends(get_db),
) -> PrintRequestOut:
    print_request = db.get(PrintRequest, request_id)
    if not print_request or getattr(print_request, "is_deleted", False):
        raise HTTPException(status_code=404, detail="Print request not found")

    try:
        material = _resolve_ticket_material(
            db,
            update_data.material_id,
            update_data.material_type,
            update_data.material_color,
        )
        replacements = edit_print_request(
            db=db,
            print_request_id=request_id,
            requested_by=update_data.requested_by,
            project_name=update_data.project_name,
            material_id=material.id,
            amount_grams=update_data.amount_grams,
            hours_needed=update_data.hours_needed,
            color_count=update_data.color_count,
        )
        db.refresh(print_request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return PrintRequestOut(
        id=print_request.id,
        requested_by=print_request.requested_by,
        project_name=print_request.project_name,
        material_id=print_request.material_id,
        amount_grams=print_request.amount_grams,
        hours_needed=print_request.hours_needed,
        color_count=print_request.color_count,
        status=print_request.status,
        machine_id=print_request.machine_id,
        spool_replacements=replacements,
        waiting_reason=None,
        material_type=_ticket_material_type(db, print_request),
    )


@router.get("/next-id")
def get_next_ticket_id(db: Session = Depends(get_db)) -> dict:
    from app.services.id_allocation import lowest_available_ticket_id

    return {"id": lowest_available_ticket_id(db)}


def _resolve_ticket_material(
    db: Session,
    material_id: int | None,
    material_type: str | None,
    material_color: str | None,
):
    from app.models import Material

    if material_type is not None:
        if material_type not in FILAMENT_TYPES:
            raise HTTPException(
                status_code=422, detail=f"Unsupported filament type: {material_type}"
            )
        color = None
        material = (
            db.query(Material)
            .filter(Material.name == material_type, Material.color == color)
            .first()
        )
        if material is None:
            material = Material(name=material_type, color=color)
            db.add(material)
            db.flush()
        return material

    if material_id is not None:
        material = db.get(Material, material_id)
        if material is not None:
            return material

    material = (
        db.query(Material)
        .filter(Material.name == "Unspecified", Material.color.is_(None))
        .first()
    )
    if material is None:
        material = Material(name="Unspecified", color=None)
        db.add(material)
        db.flush()
    return material


def _ticket_material_type(db: Session, print_request: PrintRequest) -> str | None:
    from app.models import Material

    material = db.get(Material, print_request.material_id)
    return material.name if material else None

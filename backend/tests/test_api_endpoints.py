# test_api_endpoints.py
#
# Endpoint-level tests (request body shapes, status codes) for the
# reserve, unassign, spool material, and machine delete endpoints.

from app.models import Material


def _make_material(client, name="PLA", color="Red") -> int:
    with client.session_factory() as session:
        material = Material(name=name, color=color)
        session.add(material)
        session.commit()
        return material.id


def _make_spool(client, material_id: int, **extra) -> dict:
    payload = {
        "material_id": material_id,
        "original_weight": 1000,
        "empty_spool_weight": 100,
        "low_stock_threshold": 200,
        **extra,
    }
    response = client.post("/spools/", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _make_machine(client, name="Printer 1") -> dict:
    response = client.post("/machines/", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def test_reserve_accepts_spool_id_amount_and_user(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    request = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Toy Truck",
            "material_id": material_id,
            "amount_grams": 100,
        },
    ).json()

    response = client.post(
        f"/requests/{request['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 100, "user_id": "system"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["spool_id"] == spool["id"]
    assert response.json()["print_request_id"] == request["id"]
    assert client.get(f"/spools/{spool['id']}").json()["reserved_amount"] == 100


def test_unassign_only_needs_user_id(client):
    spool = _make_spool(client, _make_material(client))
    machine = _make_machine(client)
    client.post(
        f"/spools/{spool['id']}/assign",
        json={"machine_id": machine["id"], "user_id": "system"},
    )

    response = client.post(
        f"/spools/{spool['id']}/unassign", json={"user_id": "system"}
    )

    assert response.status_code == 204, response.text
    assert client.get(f"/spools/{spool['id']}").json()["current_machine_id"] is None


def test_spool_uses_entered_id_as_physical_spool_id(client):
    response = client.post(
        "/spools/",
        json={
            "id": 42,
            "material_type": "PLA",
            "color": "Green",
            "original_weight": 1000,
            "empty_spool_weight": 100,
            "low_stock_threshold": 200,
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["id"] == 42

    duplicate = client.post(
        "/spools/",
        json={
            "id": 42,
            "material_type": "PETG",
            "color": "Blue",
            "original_weight": 1000,
            "empty_spool_weight": 100,
            "low_stock_threshold": 200,
        },
    )
    assert duplicate.status_code == 422


def test_delete_machine_without_history_removes_it(client):
    machine = _make_machine(client)

    assert client.delete(f"/machines/{machine['id']}").status_code == 204
    assert client.get("/machines/").json() == []
    assert client.get(f"/machines/{machine['id']}").status_code == 404


def test_delete_machine_with_history_retires_it(client):
    spool = _make_spool(client, _make_material(client))
    machine = _make_machine(client)
    body = {"machine_id": machine["id"], "user_id": "system"}
    client.post(f"/spools/{spool['id']}/assign", json=body)
    client.post(f"/spools/{spool['id']}/unassign", json={"user_id": "system"})

    assert client.delete(f"/machines/{machine['id']}").status_code == 204
    assert client.get("/machines/").json() == []
    # A retired machine can't receive spools either.
    assert client.post(f"/spools/{spool['id']}/assign", json=body).status_code == 404


def test_delete_machine_with_assigned_spool_is_rejected(client):
    spool = _make_spool(client, _make_material(client))
    machine = _make_machine(client)
    client.post(
        f"/spools/{spool['id']}/assign",
        json={"machine_id": machine["id"], "user_id": "system"},
    )

    assert client.delete(f"/machines/{machine['id']}").status_code == 422
    assert len(client.get("/machines/").json()) == 1


def test_ticket_uses_entered_number_and_tracks_color_count(client):
    response = client.post(
        "/requests/",
        json={
            "id": 1234,
            "requested_by": "alice",
            "project_name": "Multi-color Project",
            "amount_grams": 150,
            "color_count": 3,
        },
    )

    assert response.status_code == 201, response.text
    ticket = response.json()
    assert ticket["id"] == 1234
    assert ticket["amount_grams"] == 150
    assert ticket["color_count"] == 3


def test_ticket_reservation_lock_status_and_completion(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    machine = _make_machine(client, "Ticket Printer")

    ticket_response = client.post(
        "/requests/",
        json={
            "id": 3001,
            "requested_by": "alice",
            "project_name": "Locked Print",
            "amount_grams": 120,
            "color_count": 2,
        },
    )
    assert ticket_response.status_code == 201, ticket_response.text

    batch = client.post(
        "/requests/3001/reserve-batch",
        json={
            "allocations": [
                {"spool_id": spool["id"], "amount": 70},
                {"spool_id": spool["id"], "amount": 50},
            ],
            "user_id": "system",
        },
    )
    assert batch.status_code == 201, batch.text

    repeat = client.post(
        "/requests/3001/reserve-batch",
        json={
            "allocations": [{"spool_id": spool["id"], "amount": 10}],
            "user_id": "system",
        },
    )
    assert repeat.status_code == 422

    reservations = client.get("/requests/3001/reservations")
    assert reservations.status_code == 200
    assert sum(item["amount"] for item in reservations.json()) == 120

    active = client.patch(
        "/requests/3001/status",
        json={"status": "Printing", "machine_id": machine["id"]},
    )
    assert active.status_code == 200, active.text
    assert active.json()["machine_id"] == machine["id"]
    assert client.get(f"/machines/{machine['id']}").json()["status"] == "printing"
    assert (
        client.get(f"/spools/{spool['id']}").json()["current_machine_id"]
        == machine["id"]
    )

    complete = client.post("/requests/3001/complete")
    assert complete.status_code == 200, complete.text
    assert complete.json()["status"] == "Complete"
    assert client.get(f"/machines/{machine['id']}").json()["status"] == "open"

    spool_after = client.get(f"/spools/{spool['id']}")
    assert spool_after.status_code == 200
    assert spool_after.json()["reserved_amount"] == 0
    assert spool_after.json()["current_weight"] == 880


def test_ticket_reservations_cannot_exceed_total(client):
    ticket = client.post(
        "/requests/",
        json={
            "id": 2001,
            "requested_by": "bob",
            "project_name": "Small Project",
            "amount_grams": 100,
            "color_count": 2,
        },
    ).json()

    material_id = _make_material(client)
    spool = _make_spool(client, material_id)

    first = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 70, "user_id": "system"},
    )
    assert first.status_code == 201, first.text

    second = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 40, "user_id": "system"},
    )
    assert second.status_code == 422


def test_activation_rejects_spool_on_another_machine(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    first_machine = _make_machine(client, "First Printer")
    second_machine = _make_machine(client, "Second Printer")

    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Conflict Print",
            "material_id": material_id,
            "amount_grams": 25,
        },
    ).json()

    reserved = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 25, "user_id": "system"},
    )
    assert reserved.status_code == 201, reserved.text

    assigned = client.post(
        f"/spools/{spool['id']}/assign",
        json={"machine_id": first_machine["id"], "user_id": "system"},
    )
    assert assigned.status_code == 204, assigned.text

    activation = client.patch(
        f"/requests/{ticket['id']}/status",
        json={"status": "Printing", "machine_id": second_machine["id"]},
    )
    assert activation.status_code == 422
    assert "already being used on another machine" in activation.json()["detail"]
    assert "remain Pending" in activation.json()["detail"]


def test_activation_automatically_replaces_spool_used_by_another_machine(client):
    red_pla = _make_material(client, name="PLA", color="Red")
    original = _make_spool(client, red_pla)
    replacement = _make_spool(client, red_pla)
    machine_one = _make_machine(client, "Printer One")
    machine_two = _make_machine(client, "Printer Two")

    client.post(
        f"/spools/{original['id']}/assign",
        json={"machine_id": machine_one["id"], "user_id": "system"},
    )

    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Substitution Test",
            "material_id": red_pla,
            "amount_grams": 100,
        },
    ).json()
    reserve = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": original["id"], "amount": 100, "user_id": "system"},
    )
    assert reserve.status_code == 201, reserve.text

    response = client.patch(
        f"/requests/{ticket['id']}/status",
        json={"status": "Printing", "machine_id": machine_two["id"]},
    )

    assert response.status_code == 200, response.text
    assert response.json()["spool_replacements"] == [
        {
            "original_spool_id": original["id"],
            "replacement_spool_id": replacement["id"],
            "amount": 100.0,
        }
    ]
    active = client.get(f"/requests/{ticket['id']}/reservations").json()
    assert [(item["spool_id"], item["amount"]) for item in active] == [
        (replacement["id"], 100.0)
    ]


def test_activation_keeps_ticket_pending_when_no_compatible_spool_exists(client):
    red_pla = _make_material(client, name="PLA", color="Red")
    blue_petg = _make_material(client, name="PETG", color="Blue")
    original = _make_spool(client, red_pla)
    incompatible = _make_spool(client, blue_petg)
    machine_one = _make_machine(client, "Printer One")
    machine_two = _make_machine(client, "Printer Two")

    client.post(
        f"/spools/{original['id']}/assign",
        json={"machine_id": machine_one["id"], "user_id": "system"},
    )

    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "bob",
            "project_name": "Waiting Ticket",
            "material_id": red_pla,
            "amount_grams": 100,
        },
    ).json()
    reserve = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": original["id"], "amount": 100, "user_id": "system"},
    )
    assert reserve.status_code == 201, reserve.text

    response = client.patch(
        f"/requests/{ticket['id']}/status",
        json={"status": "Printing", "machine_id": machine_two["id"]},
    )

    assert response.status_code == 422
    assert "already being used on another machine" in response.json()["detail"]
    assert "remain Pending" in response.json()["detail"]
    assert client.get(f"/requests/{ticket['id']}").json()["status"] == "Pending"
    assert incompatible["id"] != original["id"]


def test_edit_pending_ticket_validates_fields_and_reservations(client):
    red_pla = _make_material(client, name="PLA", color="Red")
    spool = _make_spool(client, red_pla)

    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Original",
            "material_id": red_pla,
            "amount_grams": 100,
        },
    ).json()
    assert (
        client.post(
            f"/requests/{ticket['id']}/reserve",
            json={"spool_id": spool["id"], "amount": 60, "user_id": "system"},
        ).status_code
        == 201
    )

    updated = client.patch(
        f"/requests/{ticket['id']}",
        json={
            "requested_by": "bob",
            "project_name": "Updated",
            "material_id": red_pla,
            "amount_grams": 120,
            "color_count": 2,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["project_name"] == "Updated"
    assert updated.json()["amount_grams"] == 120

    resized = client.patch(
        f"/requests/{ticket['id']}",
        json={
            "requested_by": "alice",
            "project_name": "Resized",
            "material_id": red_pla,
            "amount_grams": 50,
            "color_count": 1,
        },
    )
    assert resized.status_code == 200, resized.text
    assert client.get(f"/requests/{ticket['id']}/reservations").json() == []
    assert client.get(f"/spools/{spool['id']}").json()["reserved_amount"] == 0


def test_delete_requires_exact_confirmation_and_preserves_history(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Delete Me",
            "material_id": material_id,
            "amount_grams": 40,
        },
    ).json()

    assert (
        client.post(
            f"/requests/{ticket['id']}/reserve",
            json={"spool_id": spool["id"], "amount": 40, "user_id": "system"},
        ).status_code
        == 201
    )

    wrong = client.request(
        "DELETE",
        f"/requests/{ticket['id']}",
        json={
            "confirmation": "delete ticket",
        },
    )
    assert wrong.status_code == 422
    assert client.get(f"/requests/{ticket['id']}").status_code == 200

    deleted = client.request(
        "DELETE",
        f"/requests/{ticket['id']}",
        json={
            "confirmation": f"DELETE TICKET {ticket['id']}",
        },
    )
    assert deleted.status_code == 204
    assert client.get(f"/requests/{ticket['id']}").status_code == 404
    assert client.get(f"/spools/{spool['id']}").json()["reserved_amount"] == 0


def test_active_and_completed_tickets_cannot_be_deleted(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    machine = _make_machine(client)
    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Protected",
            "material_id": material_id,
            "amount_grams": 20,
        },
    ).json()

    client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 20, "user_id": "system"},
    )
    assert (
        client.patch(
            f"/requests/{ticket['id']}/status",
            json={"status": "Printing", "machine_id": machine["id"]},
        ).status_code
        == 200
    )

    response = client.request(
        "DELETE",
        f"/requests/{ticket['id']}",
        json={
            "confirmation": f"DELETE TICKET {ticket['id']}",
        },
    )
    assert response.status_code == 422
    assert "cannot be deleted" in response.json()["detail"]


def test_ticket_type_and_color_create_and_replacement_match(client):
    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "PLA Red Print",
            "material_type": "PLA",
            "material_color": "Red",
            "amount_grams": 100,
        },
    )
    assert ticket.status_code == 201, ticket.text

    ticket_id = ticket.json()["id"]
    detail = client.get(f"/requests/{ticket_id}").json()
    assert detail["material_id"] > 0


def test_completed_ticket_can_be_deleted_with_exact_confirmation(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)
    machine = _make_machine(client)
    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Completed Protected Ticket",
            "material_id": material_id,
            "amount_grams": 20,
        },
    ).json()

    client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": spool["id"], "amount": 20, "user_id": "system"},
    )
    assert (
        client.patch(
            f"/requests/{ticket['id']}/status",
            json={"status": "Printing", "machine_id": machine["id"]},
        ).status_code
        == 200
    )
    assert client.post(f"/requests/{ticket['id']}/complete").status_code == 200

    wrong = client.request(
        "DELETE", f"/requests/{ticket['id']}", json={"confirmation": "wrong"}
    )
    assert wrong.status_code == 422
    deleted = client.request(
        "DELETE",
        f"/requests/{ticket['id']}",
        json={
            "confirmation": f"DELETE TICKET {ticket['id']}",
        },
    )
    assert deleted.status_code == 204
    assert client.get(f"/requests/{ticket['id']}").status_code == 404


def test_reservation_requires_ticket_filament_type(client):
    pla = _make_material(client, name="PLA", color="Red")
    petg = _make_material(client, name="PETG", color="Blue")
    pla_spool = _make_spool(client, pla)
    petg_spool = _make_spool(client, petg)

    ticket = client.post(
        "/requests/",
        json={
            "requested_by": "alice",
            "project_name": "Type Filter",
            "material_type": "PLA",
            "amount_grams": 100,
        },
    ).json()

    wrong = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": petg_spool["id"], "amount": 50, "user_id": "system"},
    )
    assert wrong.status_code == 422
    assert "requires PLA" in wrong.json()["detail"]

    right = client.post(
        f"/requests/{ticket['id']}/reserve",
        json={"spool_id": pla_spool["id"], "amount": 50, "user_id": "system"},
    )
    assert right.status_code == 201, right.text


def test_deleted_ticket_id_can_be_reused(client):
    material_id = _make_material(client)
    ticket = client.post(
        "/requests/",
        json={
            "id": 77,
            "requested_by": "alice",
            "project_name": "First Ticket",
            "material_id": material_id,
            "amount_grams": 50,
        },
    )
    assert ticket.status_code == 201, ticket.text

    deleted = client.request(
        "DELETE",
        "/requests/77",
        json={
            "confirmation": "DELETE TICKET 77",
        },
    )
    assert deleted.status_code == 204

    recreated = client.post(
        "/requests/",
        json={
            "id": 77,
            "requested_by": "bob",
            "project_name": "Reused Ticket",
            "material_id": material_id,
            "amount_grams": 75,
        },
    )
    assert recreated.status_code == 201, recreated.text
    assert recreated.json()["id"] == 77
    assert recreated.json()["requested_by"] == "bob"
    assert recreated.json()["status"] == "Pending"


def test_spool_ids_use_lowest_available_gap(client):
    material_id = _make_material(client)
    one = _make_spool(client, material_id, id=1)
    three = _make_spool(client, material_id, id=3)

    created = _make_spool(client, material_id)
    assert created["id"] == 2


def test_spool_ids_continue_after_consecutive_ids(client):
    material_id = _make_material(client)
    for spool_id in (1, 2, 3):
        _make_spool(client, material_id, id=spool_id)

    created = _make_spool(client, material_id)
    assert created["id"] == 4


def test_deleted_spool_id_is_reused_for_lowest_gap(client):
    material_id = _make_material(client)
    _make_spool(client, material_id, id=1)
    _make_spool(client, material_id, id=2)

    assert client.delete("/spools/1").status_code == 204
    created = _make_spool(client, material_id)
    assert created["id"] == 1


def test_ticket_ids_use_lowest_available_gap(client):
    material_id = _make_material(client)
    first = client.post(
        "/requests/",
        json={
            "id": 1,
            "requested_by": "a",
            "project_name": "A",
            "material_id": material_id,
            "amount_grams": 10,
        },
    ).json()
    third = client.post(
        "/requests/",
        json={
            "id": 3,
            "requested_by": "c",
            "project_name": "C",
            "material_id": material_id,
            "amount_grams": 10,
        },
    ).json()

    second = client.post(
        "/requests/",
        json={
            "requested_by": "b",
            "project_name": "B",
            "material_id": material_id,
            "amount_grams": 10,
        },
    )
    assert second.status_code == 201, second.text
    assert second.json()["id"] == 2


def test_empty_and_consecutive_id_allocation(client):
    material_id = _make_material(client)

    first_spool = _make_spool(client, material_id)
    assert first_spool["id"] == 1

    for spool_id in (2, 3):
        _make_spool(client, material_id, id=spool_id)

    fourth_spool = _make_spool(client, material_id)
    assert fourth_spool["id"] == 4

    first_ticket = client.post(
        "/requests/",
        json={
            "requested_by": "a",
            "project_name": "A",
            "material_id": material_id,
            "amount_grams": 10,
        },
    )
    assert first_ticket.status_code == 201
    assert first_ticket.json()["id"] == 1


def test_spool_date_opened_can_be_populated(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id, date_opened="2026-12-02")

    assert spool["date_opened"] == "2026-12-02"
    fetched = client.get(f"/spools/{spool['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["date_opened"] == "2026-12-02"


def test_spool_date_opened_can_remain_empty(client):
    material_id = _make_material(client)
    spool = _make_spool(client, material_id)

    assert spool["date_opened"] is None
    fetched = client.get(f"/spools/{spool['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["date_opened"] is None


def test_spool_color_search_exact_partial_and_case_insensitive(client):
    blue = _make_material(client, name="PLA", color="Blue")
    light_blue = _make_material(client, name="PETG", color="Light Blue")
    red = _make_material(client, name="ABS", color="Red")

    blue_spool = _make_spool(client, blue)
    light_blue_spool = _make_spool(client, light_blue)
    red_spool = _make_spool(client, red)

    exact = client.get("/spools/?color=Red")
    assert exact.status_code == 200
    assert {item["id"] for item in exact.json()} == {red_spool["id"]}

    partial = client.get("/spools/?color=blu")
    assert partial.status_code == 200
    partial_ids = {item["id"] for item in partial.json()}
    assert partial_ids == {blue_spool["id"], light_blue_spool["id"]}

    capitalized = client.get("/spools/?color=lIgHt BlUe")
    assert capitalized.status_code == 200
    assert [item["id"] for item in capitalized.json()] == [light_blue_spool["id"]]


def test_spool_color_search_returns_empty_for_no_match(client):
    material_id = _make_material(client, name="PLA", color="Red")
    _make_spool(client, material_id)

    response = client.get("/spools/?color=Green")
    assert response.status_code == 200
    assert response.json() == []

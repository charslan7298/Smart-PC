from app.services.inventory import get_inventory, get_room_inventory, get_inventory_summary

def test_inventory_has_64_computers():
    assert len(get_inventory()) == 64

def test_inventory_has_six_live_computers():
    assert get_inventory_summary()["live_pcs"] == 6

def test_inventory_has_58_simulated_computers():
    assert get_inventory_summary()["simulated_pcs"] == 58

def test_only_simulated_computers_are_bookable():
    for pc in get_inventory():
        assert pc["is_bookable"] is (pc["source"] == "simulated")

def test_each_room_has_16_computers():
    for room_id in ("owen", "cantor", "adsetts", "lab1"):
        assert len(get_room_inventory(room_id)) == 16

def test_asset_ids_follow_standard_and_are_unique():
    items = get_inventory()
    ids = [pc["endpoint_id"] for pc in items]
    assert len(ids) == len(set(ids))
    assert "GP-OWEN-001" in ids
    assert "GP-CANTOR-016" in ids
    assert "GP-ADSETTS-001" in ids
    assert "GP-LAB1-016" in ids

def test_cantor_first_six_are_live_and_remaining_ten_simulated():
    cantor = get_room_inventory("cantor")
    assert [pc["source"] for pc in cantor[:6]] == ["live"] * 6
    assert [pc["source"] for pc in cantor[6:]] == ["simulated"] * 10

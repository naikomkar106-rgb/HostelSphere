"""The fixed room positions available in each hostel."""

FLOORS = (("G", "Ground"), ("F", "First"), ("S", "Second"), ("T", "Third"))
ROOMS_PER_FLOOR = 18
SHARING_CAPACITIES = (1, 2, 3)
ROOM_POSITIONS = tuple(f"{prefix}{number}" for prefix, _ in FLOORS
                       for number in range(1, ROOMS_PER_FLOOR + 1))
ROOM_ORDER = {number: index for index, number in enumerate(ROOM_POSITIONS)}

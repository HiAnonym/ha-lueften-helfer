---
id: 20261211-house-entry-with-room-subentries
status: accepted
---

# One house entry with a subentry per room

## Context

The integration needs settings that hold for the whole house (outdoor sensors, weather, zone, phones, heating limit)
and a set of rooms that the user adds, changes and removes. The log and the later "other windows open" counters also
look across all rooms.

## Decision

One config entry holds the house settings; each room is a config subentry of type `room`. A room is one device, owned by
the entry and its subentry, and its entities are added with `config_subentry_id`. The room's stable ID is the subentry
ID. The house settings live in `entry.data` and are overridden by `entry.options`; any change to the entry or a
subentry reloads the entry once.

## Consequences

- Rooms are created, edited and deleted in the UI without touching the house settings.
- Everything that looks across rooms reads `entry.runtime_data.rooms` and needs no cross-entry lookup.
- Only one house entry can exist (`single_config_entry`).
- A change to one room reloads every room, which interrupts a running ventilation run until the state is restored
  after a reload, so persistence of that state is required before the state machine ships.

## Considered options

One config entry per room with copied house settings: no cross-room view without looking up the other entries, and
every change to a house setting would have to be repeated per room.

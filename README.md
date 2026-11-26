# Dispatch Replay Lab

A small C++ simulator that replays ride requests and compares dispatch policies using reproducible scenarios.

## Goal

Measure how dispatch choices affect simulated passenger wait times and how quickly the engine processes requests.

## Initial scope

- Vehicles and requests move on a 2D grid.
- Time is measured in whole seconds.
- Requests arrive at specified times.
- Vehicles become available after completing a trip.
- Compare first-available and nearest-available vehicle assignment.
- Use Python to calculate metrics and produce a comparison figure.

## First design decisions to make

- How is travel time calculated from grid distance?
- What happens when events occur at the same time?
- How are equal-distance vehicles handled?
- What happens to requests still waiting at the end?
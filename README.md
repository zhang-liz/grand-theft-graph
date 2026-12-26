# Grand Theft Graph

A free 3D driving game in your browser. Rob a store, lose the cops, and get to your safe place in Miami Beach or San Francisco.

The cops only know what people saw. [FalkorDB](https://www.falkordb.com), a graph database, knows who can recognize you and finds the way around them while you drive.

## Play

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. Run this in a terminal:

```
docker run --rm -it -p 127.0.0.1:8840:8840 ghcr.io/zhang-liz/grand-theft-graph
```

3. Open http://localhost:8840 in Chrome.

The first start downloads the game. Play on a computer with a keyboard. Press Esc for the menu and the controls. Press Ctrl+C in the terminal to stop.

## What is inside

- One container with FalkorDB (inside Valkey) and a small Python server.
- FalkorDB keeps the city as a graph: corners, roads, people, and what each person saw. It finds your route with weighted shortest paths.
- Valkey keeps the place of each cop car and sends the roadblock alerts.
- The 3D page uses three.js.

## Credits

Models, textures, moves, fonts, and map data: see [CREDITS.md](CREDITS.md). Street data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.

This is a fan-made parody. It is not made by, or connected to, Rockstar Games or Take-Two Interactive.

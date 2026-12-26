# Grand Theft Graph

A free 3D driving game in your browser. Do 6 jobs for Mia, Rex, Sam, and Max in Miami Beach or San Francisco: rob a store, steal a fast car, drive the getaway, lose the cops, and get to your safe place.

The cops only know what people saw. [FalkorDB](https://www.falkordb.com), a graph database, knows who can recognize you and finds the way around them while you drive.

## Play

You need a computer with a keyboard, and Chrome.

### Mac with an M chip, or Linux: no Docker

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), a small tool that starts Python programs.
2. Run this in a terminal:

```
uvx --from https://github.com/zhang-liz/grand-theft-graph/releases/download/v0.2.0/grand_theft_graph-0.2.0-py3-none-any.whl grand-theft-graph
```

The game opens in your browser. The first start downloads about 135 MB.

### Any computer: Docker

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. Run this in a terminal:

```
docker run --rm -it --pull always -p 127.0.0.1:8840:8840 ghcr.io/zhang-liz/grand-theft-graph
```

3. Open http://localhost:8840 in Chrome.

Follow the pink arrows. Press Esc for the menu and the controls, and U for full screen. Press Ctrl+C in the terminal to stop.

## What is inside

- FalkorDB and a small Python server. With Docker, FalkorDB runs inside Valkey. Without Docker, it runs inside Redis ([FalkorDBLite](https://github.com/FalkorDB/falkordblite)).
- FalkorDB keeps the city as a graph: corners, roads, people, and what each person saw. It finds your route with weighted shortest paths.
- Valkey (or Redis) keeps the place of each cop car and sends the roadblock alerts.
- The 3D page uses three.js.

## Credits

Models, textures, moves, fonts, and map data: see [CREDITS.md](CREDITS.md). Street data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.

This is a fan-made parody. It is not made by, or connected to, Rockstar Games or Take-Two Interactive.

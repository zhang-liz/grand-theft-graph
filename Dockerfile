# Grand Theft Graph in one box: FalkorDB (inside Valkey) + the game.
# The database image is cut down and cannot install Python. This Python needs no installer: it is copied in.
FROM python:3-slim AS lib
RUN pip install --no-cache-dir uv && uv python install --install-dir /py 3.13 && ln -s "$(ls -d /py/cpython-3.13.* | head -1)" /py/now \
 && uv pip install --python /py/now/bin/python3 --no-cache --target /lib-py "valkey>=6,<7"

FROM falkordb/falkordb-server:6.4.0
COPY --from=lib /py /py
COPY --from=lib /lib-py /lib-py
WORKDIR /game
COPY CREDITS.md SOURCES.md ./
COPY node_modules/three/LICENSE node_modules/three/package.json node_modules/three/
COPY node_modules/three/build node_modules/three/build
COPY node_modules/three/examples/jsm node_modules/three/examples/jsm
COPY assets assets
COPY ui ui
COPY route/img route/img
COPY chase chase
COPY play/miami play/miami
COPY play/sf play/sf
COPY play/game.py play/story.py play/server.py play/sf_city.py play/index.html play/
COPY start.sh /start.sh
ENV PYTHONPATH=/lib-py HOST=0.0.0.0 PORT=8840 GETAWAY_PORT=6379 PYTHONUNBUFFERED=1
EXPOSE 8840
ENTRYPOINT ["sh", "/start.sh"]

#!/bin/sh
# first the database, then the game. The game builds its city again at each start, so nothing is saved.
/var/lib/falkordb/bin/run.sh > /tmp/db.log 2>&1 &
n=0; until valkey-cli ping 2>/dev/null | grep -q PONG; do n=$((n+1)); [ $n -gt 60 ] && { echo "The database did not start:"; tail -20 /tmp/db.log; exit 1; }; sleep .5; done
echo "Wait 5 seconds, then open http://localhost:8840 in Chrome. Stop the game with Ctrl+C."
exec /py/now/bin/python3 /game/play/server.py

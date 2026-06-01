# Kyofu - Multiplayer Game Server

A high-performance, fixed-timestep multiplayer game server implementation in Python featuring:

- **Fixed-timestep simulation** (60 Hz default, configurable)
- **Server-authoritative physics** (prevents cheating)
- **Delta compression** (efficient network bandwidth usage)
- **AI scheduling** with staggered updates (CPU budget management)
- **UDP-based networking** (fast, low-latency communication)
- **Sequence-number validation** (handles packet reordering)
- **Thread-safe** operation with proper locking

## Architecture

### Core Components

```
server.py          - Main GameServer class and game loop
network.py         - UDP networking layer and packet handling
entities.py        - Entity state definitions (Player, Monster, Prop)
ai.py              - AI scheduling and pathfinding (A* algorithm)
physics.py         - Physics engine with rigid bodies and collision detection
snapshot.py        - Delta compression and snapshot serialization
```

### Game Loop

The server runs a fixed-timestep game loop:

1. **Process incoming packets** - Handle client input, handshakes, chat
2. **Apply player inputs** - Update movement based on client commands
3. **Simulate physics** - Apply forces, gravity, collisions, bounds checking
4. **Update AI** - Perception checks, pathfinding (staggered)
5. **Resolve game logic** - Damage, pickups, triggers, interactions
6. **Build delta snapshot** - Only send changed entity state to clients
7. **Send snapshots** - Queue packets for non-blocking UDP send

## Quick Start

### Installation

```bash
git clone https://github.com/Lkiraz07/Kyofu.git
cd Kyofu
pip install -r requirements.txt
```

### Running the Server

```python
from server import GameServer
import threading

# Create server
server = GameServer(tick_rate=60)

# Add some AI monsters
server.add_monster([50.0, 0.0, 50.0])
server.add_monster([100.0, 0.0, 100.0])

# Run in background thread
server_thread = threading.Thread(target=server.start, daemon=True)
server_thread.start()

# Server is now running
print(server.get_server_stats())

# Stop when done
server.stop()
```

### Running with UDP Networking

```python
from server import GameServer
from network import UDPNetworkServer
import threading

# Create game server
game_server = GameServer(tick_rate=60)

# Create network layer
net = UDPNetworkServer(host="0.0.0.0", port=5000)
net.set_recv_callback(game_server.add_incoming_packet)

# Start both
net.start()
game_thread = threading.Thread(target=game_server.start, daemon=True)
game_thread.start()

print("Server running on port 5000")
```

## Features

### Fixed Timestep Loop
- Deterministic simulation
- Independent of frame rate
- Smooth client interpolation

### Delta Compression
- Only send changed fields (position, rotation, health, velocity)
- Reduces bandwidth by ~70-80%
- Fast serialization/deserialization

### AI Scheduling
- **Light updates** (perception): Every tick
- **Heavy updates** (pathfinding): Staggered across frames
- CPU budget: 8ms pathfinding + 6ms perception per tick
- Prevents frame time spikes

### Physics Simulation
- Rigid bodies with mass and drag
- Gravity simulation
- Sphere collision detection and resolution
- World bounds enforcement

### Pathfinding
- A* algorithm on simplified navmesh
- Grid-based walkable areas
- Hierarchical queries for performance

## Configuration

### Game Server

```python
server = GameServer(
    tick_rate=60,  # Ticks per second
)

server.ai_pathfinding_budget_per_tick_ms = 8
server.ai_perception_budget_per_tick_ms = 6
server.ai_stagger_stride = 5  # Spread heavy ops over 5 ticks
```

### UDP Network

```python
net = UDPNetworkServer(
    host="0.0.0.0",  # Listen on all interfaces
    port=5000          # Port to listen on
)
```

## Protocol

### Packet Format

Packets are JSON-based (can be upgraded to Protobuf for production):

```json
{
  "type": "handshake|input_frame|chat_message",
  "sequence": 42,
  "data": { ... }
}
```

### Snapshot Format

Snapshots sent to clients contain only changed entities:

```json
{
  "tick": 1234,
  "entities": [
    {
      "id": 1,
      "diff_mask": 15,
      "payload": {
        "position": [100.0, 0.0, 100.0],
        "rotation": 0.5,
        "health": 95
      }
    }
  ]
}
```

## Performance

### Benchmarks (Target)

- **Tick rate**: 60 Hz (16.67ms per tick)
- **Max players**: 100+ (depends on entity count and AI)
- **Bandwidth per player**: ~2-5 KB/s with delta compression
- **Physics update**: <1ms for 200 entities
- **AI pathfinding**: ~2-3ms amortized per entity

### Optimization Tips

1. **Increase AI stagger stride** for more entities
2. **Reduce navmesh grid size** for faster pathfinding
3. **Use interest management** to send snapshots only to nearby clients
4. **Batch entity updates** per packet
5. **Consider Protobuf** for smaller packet sizes

## Testing

```bash
pytest tests/
pytest --cov tests/  # With coverage report
```

## Thread Safety

- All shared state access protected by `threading.RLock()`
- Safe for multi-threaded network I/O
- Network thread and game loop thread can run concurrently

## Future Improvements

- [ ] Protobuf message serialization
- [ ] Interest-based entity updates
- [ ] Lag compensation and client-side prediction
- [ ] More sophisticated AI behaviors
- [ ] Combat and damage system
- [ ] Item and loot system
- [ ] Dungeon/level loading
- [ ] Persistent world state
- [ ] Guild/party system
- [ ] Matchmaking and lobby system

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file

## References

- [Fixed Timestep Game Loops](https://gafferongames.com/post/fix_your_timestep/)
- [A* Pathfinding](https://en.wikipedia.org/wiki/A*_search_algorithm)
- [UDP Game Networking](https://www.gabrielgambetta.com/client-side-prediction-server-reconciliation.html)
- [Delta Compression](https://en.wikipedia.org/wiki/Delta_encoding)

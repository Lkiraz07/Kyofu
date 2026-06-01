import time
import threading
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PlayerState:
    """Represents a connected player's state."""
    client_id: int
    entity_id: int
    position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: float = 0.0
    velocity: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    health: int = 100
    stats: Dict = field(default_factory=dict)
    last_input_seq: int = 0
    pending_inputs: List = field(default_factory=list)
    active: bool = True


@dataclass
class MonsterState:
    """Represents an AI-controlled monster."""
    monster_id: int
    entity_id: int
    position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: float = 0.0
    velocity: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    health: int = 50
    target_position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    path: List = field(default_factory=list)
    needs_path_recalc: bool = True
    perception_range: float = 50.0
    
    def update_sensory_quick(self, players: Dict) -> None:
        """Quick perception check for nearby players."""
        for p in players.values():
            if not p.active:
                continue
            dist = sum((a - b) ** 2 for a, b in zip(self.position, p.position)) ** 0.5
            if dist < self.perception_range:
                self.target_position = p.position.copy()
                self.needs_path_recalc = True


@dataclass
class PropState:
    """Represents a dynamic prop/interactive object."""
    prop_id: int
    entity_id: int
    position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: float = 0.0
    state: str = "idle"  # e.g., "open", "closed", "broken"
    owner_id: Optional[int] = None


class GameServer:
    """Fixed-timestep multiplayer game server with delta compression."""
    
    def __init__(self, tick_rate: float = 60.0):
        self.tick_rate = tick_rate
        self.tick_duration = 1.0 / tick_rate
        self.running = False
        self.tick = 0
        self.lock = threading.RLock()
        
        # Networking queues (populated by UDP listener threads)
        self.recv_queue = []  # list of (client_id, packet)
        self.send_queue = []  # populated per tick; send after simulation
        
        # State
        self.players = {}  # client_id -> PlayerState
        self.monsters = {}  # monster_id -> MonsterState
        self.dynamic_props = {}  # prop_id -> PropState
        self.next_entity_id = 1
        self.next_entity_snapshot_version = 1
        self.baseline_snapshots = {}  # entity_id -> last_sent_state (for delta)
        
        # AI scheduling helpers
        self.ai_pathfinding_budget_per_tick_ms = 8
        self.ai_perception_budget_per_tick_ms = 6
        self.ai_stagger_stride = 5  # spread expensive ops over 5 ticks
        
        logger.info(f"GameServer initialized with tick_rate={tick_rate}Hz")
    
    def start(self) -> None:
        """Start the main game loop."""
        logger.info("Starting game server...")
        self.running = True
        last_time = time.time()
        accum = 0.0
        
        while self.running:
            now = time.time()
            elapsed = now - last_time
            last_time = now
            accum += elapsed
            
            # Fixed step loop
            while accum >= self.tick_duration:
                with self.lock:
                    self.tick += 1
                    self._process_incoming_packets()
                    self._apply_player_inputs()
                    self._simulate_physics(self.tick_duration)
                    self._update_ai(self.tick)
                    self._resolve_game_logic()
                    snapshot = self._build_delta_snapshot()
                    self._queue_snapshot_for_send(snapshot)
                accum -= self.tick_duration
            
            # flush outgoing UDP/send operations (non-blocking)
            self._flush_outgoing_packets()
            
            # sleep to avoid busy wait
            time.sleep(0.002)
    
    def stop(self) -> None:
        """Stop the game server."""
        logger.info("Stopping game server...")
        self.running = False
    
    # Networking / packet processing
    def _process_incoming_packets(self) -> None:
        """Process all incoming UDP packets."""
        while self.recv_queue:
            client_id, packet = self.recv_queue.pop(0)
            self._handle_packet(client_id, packet)
    
    def _handle_packet(self, client_id: int, packet: Dict) -> None:
        """Route packet to appropriate handler."""
        packet_type = packet.get('type')
        
        if packet_type == 'handshake':
            self._handle_handshake(client_id, packet.get('data'))
        elif packet_type == 'input_frame':
            self._enqueue_input(client_id, packet.get('data'), packet.get('sequence', 0))
        elif packet_type == 'chat_message':
            self._handle_chat(client_id, packet.get('data'))
    
    def _handle_handshake(self, client_id: int, data: Dict) -> None:
        """Handle client connection handshake."""
        logger.info(f"Handshake from client {client_id}")
        player = PlayerState(
            client_id=client_id,
            entity_id=self.next_entity_id,
            stats={'speed': 10.0, 'acceleration': 5.0}
        )
        self.next_entity_id += 1
        self.players[client_id] = player
        logger.info(f"Player {client_id} joined (entity_id={player.entity_id})")
    
    def _enqueue_input(self, client_id: int, input_frame: Dict, seq: int) -> None:
        """Enqueue player input with sequence validation."""
        player = self.players.get(client_id)
        if not player:
            return
        
        # Sequence check & buffer (drop out-of-order too old seq)
        if seq <= player.last_input_seq:
            return
        
        player.last_input_seq = seq
        player.pending_inputs.append(input_frame)
    
    def _handle_chat(self, client_id: int, message: str) -> None:
        """Handle chat message from client."""
        player = self.players.get(client_id)
        if player:
            logger.info(f"[CHAT] {player.client_id}: {message}")
    
    def add_incoming_packet(self, client_id: int, packet: Dict) -> None:
        """Called by network thread to add incoming packet."""
        with self.lock:
            self.recv_queue.append((client_id, packet))
    
    # Movement application
    def _apply_player_inputs(self) -> None:
        """Process pending player inputs."""
        for p in self.players.values():
            while p.pending_inputs:
                inp = p.pending_inputs.pop(0)
                
                # Extract input data
                input_flags = inp.get('input_flags', 0)
                look_direction = inp.get('look_direction', [0, 0, 1])
                rotation = inp.get('rotation', 0)
                actions = inp.get('actions', [])
                
                # Apply velocity from input
                p.velocity = self._compute_velocity_from_input(input_flags, look_direction, p.stats)
                p.position = [p.position[i] + p.velocity[i] * self.tick_duration for i in range(3)]
                p.rotation = rotation
                
                # Process action events
                for action in actions:
                    self._process_action_event(p, action)
    
    def _compute_velocity_from_input(self, input_flags: int, look_direction: List[float], stats: Dict) -> List[float]:
        """Compute velocity from input flags and direction."""
        speed = stats.get('speed', 10.0)
        
        # Simple directional input: assume bit flags for forward/back/left/right
        vel = [0.0, 0.0, 0.0]
        if input_flags & 0x01:  # forward
            vel[2] += speed
        if input_flags & 0x02:  # back
            vel[2] -= speed
        if input_flags & 0x04:  # left
            vel[0] -= speed
        if input_flags & 0x08:  # right
            vel[0] += speed
        
        return vel
    
    def _process_action_event(self, player: PlayerState, action: Dict) -> None:
        """Process player action (attack, use item, etc)."""
        action_type = action.get('type')
        logger.debug(f"Player {player.client_id} action: {action_type}")
    
    # Physics
    def _simulate_physics(self, dt: float) -> None:
        """Simulate physics: gravity, collisions, bounds checking."""
        # TODO: Implement proper physics engine
        # For now: simple position updates already done in _apply_player_inputs
        pass
    
    # AI scheduling
    def _update_ai(self, tick: int) -> None:
        """Update AI with staggered heavy operations."""
        # Light AI updates every tick
        for m in self.monsters.values():
            self._ai_light_update(m)
        
        # Stagger medium/heavy updates across ticks
        monster_list = list(self.monsters.values())
        for i, m in enumerate(monster_list):
            if (i % self.ai_stagger_stride) == (tick % self.ai_stagger_stride):
                self._ai_heavy_update(m)
    
    def _ai_light_update(self, monster: MonsterState) -> None:
        """Cheap perception checks and state updates."""
        monster.update_sensory_quick(self.players)
    
    def _ai_heavy_update(self, monster: MonsterState) -> None:
        """Expensive AI operations: pathfinding, planning."""
        if monster.needs_path_recalc:
            monster.path = self._pathfind(monster.position, monster.target_position)
            monster.needs_path_recalc = False
    
    def _pathfind(self, from_pos: List[float], to_pos: List[float]) -> List:
        """Simple pathfinding (stub for hierarchical navmesh A*)."""
        # TODO: Implement navmesh query
        return [to_pos]
    
    def _resolve_game_logic(self) -> None:
        """Resolve game interactions: damage, pickups, triggers."""
        # TODO: Implement game logic
        pass
    
    # Snapshot creation with delta compression
    def _build_delta_snapshot(self) -> Dict:
        """Build snapshot with delta compression."""
        snapshot = {'tick': self.tick, 'entities': []}
        
        # Iterate all entities
        for e in self._all_entities():
            last = self.baseline_snapshots.get(e.entity_id)
            diff_mask, diff_payload = self._build_entity_diff(last, e)
            
            if diff_mask != 0 or last is None:
                snapshot['entities'].append({
                    'id': e.entity_id,
                    'diff_mask': diff_mask,
                    'payload': diff_payload
                })
                
                # Update baseline copy
                self.baseline_snapshots[e.entity_id] = self._copy_entity_state(e)
        
        return snapshot
    
    def _all_entities(self):
        """Iterate all game entities."""
        for p in self.players.values():
            if p.active:
                yield p
        for m in self.monsters.values():
            yield m
        for d in self.dynamic_props.values():
            yield d
    
    def _build_entity_diff(self, last_state, current_state) -> Tuple[int, Dict]:
        """Build difference mask and payload between last and current state."""
        if last_state is None:
            # Full state for new entities
            return 0xFFFFFFFF, self._entity_to_dict(current_state)
        
        diff_mask = 0
        payload = {}
        
        # Check position
        if last_state.get('position') != current_state.position:
            diff_mask |= 0x01
            payload['position'] = current_state.position
        
        # Check rotation
        if last_state.get('rotation') != current_state.rotation:
            diff_mask |= 0x02
            payload['rotation'] = current_state.rotation
        
        # Check health
        if hasattr(current_state, 'health') and last_state.get('health') != current_state.health:
            diff_mask |= 0x04
            payload['health'] = current_state.health
        
        # Check velocity
        if last_state.get('velocity') != current_state.velocity:
            diff_mask |= 0x08
            payload['velocity'] = current_state.velocity
        
        return diff_mask, payload
    
    def _entity_to_dict(self, entity) -> Dict:
        """Convert entity to dictionary for serialization."""
        return {
            'entity_id': entity.entity_id,
            'position': entity.position,
            'rotation': entity.rotation,
            'health': getattr(entity, 'health', None),
            'velocity': entity.velocity,
        }
    
    def _copy_entity_state(self, entity) -> Dict:
        """Create a copy of entity state for baseline."""
        return {
            'entity_id': entity.entity_id,
            'position': entity.position.copy() if isinstance(entity.position, list) else entity.position,
            'rotation': entity.rotation,
            'health': getattr(entity, 'health', None),
            'velocity': entity.velocity.copy() if isinstance(entity.velocity, list) else entity.velocity,
        }
    
    def _queue_snapshot_for_send(self, snapshot: Dict) -> None:
        """Queue snapshot for sending to all connected clients."""
        for client_id, p in self.players.items():
            if p.active:
                self.send_queue.append((client_id, snapshot))
    
    def _flush_outgoing_packets(self) -> None:
        """Flush outgoing snapshots (stub for actual UDP send)."""
        with self.lock:
            while self.send_queue:
                client_id, snapshot = self.send_queue.pop(0)
                # TODO: Serialize via Protobuf and send via UDP
                logger.debug(f"Sending snapshot to client {client_id}: {snapshot['tick']} entities={len(snapshot['entities'])}")
    
    def add_monster(self, position: List[float]) -> MonsterState:
        """Add a monster to the world."""
        with self.lock:
            monster_id = len(self.monsters)
            entity_id = self.next_entity_id
            self.next_entity_id += 1
            
            monster = MonsterState(
                monster_id=monster_id,
                entity_id=entity_id,
                position=position
            )
            self.monsters[monster_id] = monster
            logger.info(f"Monster {monster_id} spawned at {position}")
            return monster
    
    def get_server_stats(self) -> Dict:
        """Get current server statistics."""
        with self.lock:
            return {
                'tick': self.tick,
                'players': len(self.players),
                'monsters': len(self.monsters),
                'props': len(self.dynamic_props),
                'entities_in_snapshot': len(self.baseline_snapshots),
            }


if __name__ == "__main__":
    # Example usage
    server = GameServer(tick_rate=60)
    
    # Simulate some monsters
    server.add_monster([50.0, 0.0, 50.0])
    server.add_monster([100.0, 0.0, 100.0])
    
    # Run server in background thread
    server_thread = threading.Thread(target=server.start, daemon=True)
    server_thread.start()
    
    # Simulate for a few ticks
    try:
        time.sleep(0.5)
        print("\nServer Stats:", server.get_server_stats())
        server.stop()
        server_thread.join(timeout=1)
    except KeyboardInterrupt:
        server.stop()

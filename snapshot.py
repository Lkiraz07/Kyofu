"""Delta compression and snapshot serialization."""
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
import struct
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class EntitySnapshot:
    """Represents an entity's state at a point in time."""
    entity_id: int
    entity_type: str  # "player", "monster", "prop"
    position: List[float]
    rotation: float
    velocity: List[float]
    health: int = 100
    
    def to_dict(self) -> Dict:
        return {
            'entity_id': self.entity_id,
            'entity_type': self.entity_type,
            'position': self.position,
            'rotation': self.rotation,
            'velocity': self.velocity,
            'health': self.health,
        }


class DeltaCompressor:
    """Compresses deltas between snapshots for network bandwidth optimization."""
    
    # Bit masks for changed fields
    MASK_POSITION = 0x01
    MASK_ROTATION = 0x02
    MASK_VELOCITY = 0x04
    MASK_HEALTH = 0x08
    
    @staticmethod
    def build_delta(last_snapshot: Dict, current_snapshot: Dict) -> Tuple[int, Dict]:
        """
        Build difference between last and current snapshot.
        Returns (diff_mask, delta_payload).
        """
        diff_mask = 0
        delta = {}
        
        # Check position
        if last_snapshot.get('position') != current_snapshot.get('position'):
            diff_mask |= DeltaCompressor.MASK_POSITION
            delta['position'] = current_snapshot.get('position')
        
        # Check rotation
        if last_snapshot.get('rotation') != current_snapshot.get('rotation'):
            diff_mask |= DeltaCompressor.MASK_ROTATION
            delta['rotation'] = current_snapshot.get('rotation')
        
        # Check velocity
        if last_snapshot.get('velocity') != current_snapshot.get('velocity'):
            diff_mask |= DeltaCompressor.MASK_VELOCITY
            delta['velocity'] = current_snapshot.get('velocity')
        
        # Check health
        if last_snapshot.get('health') != current_snapshot.get('health'):
            diff_mask |= DeltaCompressor.MASK_HEALTH
            delta['health'] = current_snapshot.get('health')
        
        return diff_mask, delta
    
    @staticmethod
    def apply_delta(last_snapshot: Dict, diff_mask: int, delta_payload: Dict) -> Dict:
        """
        Apply delta to reconstruct current snapshot from last snapshot.
        """
        current = last_snapshot.copy()
        
        if diff_mask & DeltaCompressor.MASK_POSITION:
            current['position'] = delta_payload.get('position')
        
        if diff_mask & DeltaCompressor.MASK_ROTATION:
            current['rotation'] = delta_payload.get('rotation')
        
        if diff_mask & DeltaCompressor.MASK_VELOCITY:
            current['velocity'] = delta_payload.get('velocity')
        
        if diff_mask & DeltaCompressor.MASK_HEALTH:
            current['health'] = delta_payload.get('health')
        
        return current


class SnapshotBuffer:
    """Buffers entity snapshots for delta compression."""
    
    def __init__(self, max_snapshots: int = 64):
        self.max_snapshots = max_snapshots
        self.snapshots = {}  # entity_id -> list of (tick, snapshot_dict)
    
    def record_snapshot(self, tick: int, entity_id: int, snapshot: Dict) -> None:
        """Record a snapshot for an entity."""
        if entity_id not in self.snapshots:
            self.snapshots[entity_id] = []
        
        self.snapshots[entity_id].append((tick, snapshot))
        
        # Keep only recent snapshots
        if len(self.snapshots[entity_id]) > self.max_snapshots:
            self.snapshots[entity_id].pop(0)
    
    def get_last_snapshot(self, entity_id: int) -> Tuple[int, Dict]:
        """Get the last recorded snapshot for an entity."""
        if entity_id in self.snapshots and len(self.snapshots[entity_id]) > 0:
            return self.snapshots[entity_id][-1]
        return None, {}
    
    def get_snapshot_at_tick(self, entity_id: int, tick: int) -> Dict:
        """Get snapshot at specific tick (interpolate if necessary)."""
        if entity_id not in self.snapshots:
            return {}
        
        for recorded_tick, snapshot in self.snapshots[entity_id]:
            if recorded_tick == tick:
                return snapshot
        
        return {}
    
    def clear_old_snapshots(self, before_tick: int) -> None:
        """Clear snapshots before a certain tick."""
        for entity_id in list(self.snapshots.keys()):
            self.snapshots[entity_id] = [
                (tick, snap) for tick, snap in self.snapshots[entity_id]
                if tick >= before_tick
            ]


class SnapshotSerializer:
    """Serializes snapshots for network transmission."""
    
    @staticmethod
    def serialize_float(value: float) -> bytes:
        """Serialize a float as 4 bytes."""
        return struct.pack('<f', value)
    
    @staticmethod
    def deserialize_float(data: bytes, offset: int) -> Tuple[float, int]:
        """Deserialize a float from bytes."""
        value = struct.unpack_from('<f', data, offset)[0]
        return value, offset + 4
    
    @staticmethod
    def serialize_vector3(vector: List[float]) -> bytes:
        """Serialize a 3D vector as 12 bytes."""
        return struct.pack('<fff', vector[0], vector[1], vector[2])
    
    @staticmethod
    def deserialize_vector3(data: bytes, offset: int) -> Tuple[List[float], int]:
        """Deserialize a 3D vector from bytes."""
        values = struct.unpack_from('<fff', data, offset)
        return list(values), offset + 12
    
    @staticmethod
    def serialize_snapshot(tick: int, entities: List[Dict]) -> bytes:
        """Serialize a full snapshot to bytes."""
        # Header: tick (4 bytes) + entity count (2 bytes)
        data = struct.pack('<IH', tick, len(entities))
        
        # Entity data
        for entity in entities:
            # entity_id (4 bytes) + diff_mask (1 byte)
            data += struct.pack('<IB', entity['id'], entity.get('diff_mask', 0))
            
            payload = entity.get('payload', {})
            
            # Serialize payload based on diff mask
            if 'position' in payload:
                data += SnapshotSerializer.serialize_vector3(payload['position'])
            if 'rotation' in payload:
                data += SnapshotSerializer.serialize_float(payload['rotation'])
            if 'velocity' in payload:
                data += SnapshotSerializer.serialize_vector3(payload['velocity'])
            if 'health' in payload:
                data += struct.pack('<H', payload['health'])  # 2 bytes for health
        
        return data
    
    @staticmethod
    def deserialize_snapshot(data: bytes) -> Tuple[int, List[Dict]]:
        """Deserialize a snapshot from bytes."""
        offset = 0
        
        # Read header
        tick, entity_count = struct.unpack_from('<IH', data, offset)
        offset += 6
        
        entities = []
        for _ in range(entity_count):
            entity_id, diff_mask = struct.unpack_from('<IB', data, offset)
            offset += 5
            
            payload = {}
            
            # Deserialize based on diff mask
            if diff_mask & 0x01:  # position
                payload['position'], offset = SnapshotSerializer.deserialize_vector3(data, offset)
            if diff_mask & 0x02:  # rotation
                payload['rotation'], offset = SnapshotSerializer.deserialize_float(data, offset)
            if diff_mask & 0x04:  # velocity
                payload['velocity'], offset = SnapshotSerializer.deserialize_vector3(data, offset)
            if diff_mask & 0x08:  # health
                health = struct.unpack_from('<H', data, offset)[0]
                payload['health'] = health
                offset += 2
            
            entities.append({
                'id': entity_id,
                'diff_mask': diff_mask,
                'payload': payload
            })
        
        return tick, entities


if __name__ == "__main__":
    # Example usage
    compressor = DeltaCompressor()
    
    # Create snapshots
    snap1 = {'position': [0.0, 0.0, 0.0], 'rotation': 0.0, 'velocity': [1.0, 0.0, 0.0], 'health': 100}
    snap2 = {'position': [1.0, 0.0, 0.0], 'rotation': 0.0, 'velocity': [1.0, 0.0, 0.0], 'health': 100}
    snap3 = {'position': [2.0, 0.0, 0.0], 'rotation': 0.0, 'velocity': [1.0, 0.0, 0.0], 'health': 90}
    
    # Build deltas
    diff_mask1, delta1 = compressor.build_delta({}, snap1)
    diff_mask2, delta2 = compressor.build_delta(snap1, snap2)
    diff_mask3, delta3 = compressor.build_delta(snap2, snap3)
    
    print(f"Delta 1 (full): mask={diff_mask1:08b}, payload={delta1}")
    print(f"Delta 2: mask={diff_mask2:08b}, payload={delta2}")
    print(f"Delta 3: mask={diff_mask3:08b}, payload={delta3}")
    
    # Test serialization
    snapshot = {'tick': 1, 'entities': [
        {'id': 1, 'diff_mask': 0x0F, 'payload': snap1}
    ]}
    serialized = SnapshotSerializer.serialize_snapshot(snapshot['tick'], snapshot['entities'])
    print(f"\nSerialized snapshot size: {len(serialized)} bytes")
    
    tick, entities = SnapshotSerializer.deserialize_snapshot(serialized)
    print(f"Deserialized: tick={tick}, entities={entities}")

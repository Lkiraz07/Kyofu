"""Entity state definitions for game objects."""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from abc import ABC, abstractmethod


class Entity(ABC):
    """Base class for all game entities."""
    
    def __init__(self, entity_id: int):
        self.entity_id = entity_id
        self.position = [0.0, 0.0, 0.0]
        self.rotation = 0.0
        self.velocity = [0.0, 0.0, 0.0]
    
    @abstractmethod
    def update(self, dt: float) -> None:
        """Update entity state."""
        pass
    
    def to_dict(self) -> Dict:
        """Serialize to dictionary."""
        return {
            'entity_id': self.entity_id,
            'position': self.position.copy(),
            'rotation': self.rotation,
            'velocity': self.velocity.copy(),
        }


@dataclass
class PlayerEntity(Entity):
    """Represents a player character."""
    client_id: int = 0
    health: int = 100
    max_health: int = 100
    stats: Dict = field(default_factory=dict)
    last_input_seq: int = 0
    pending_inputs: List = field(default_factory=list)
    active: bool = True
    username: str = ""
    
    def __init__(self, entity_id: int, client_id: int, username: str = ""):
        super().__init__(entity_id)
        self.client_id = client_id
        self.username = username
        self.stats = {'speed': 10.0, 'acceleration': 5.0, 'max_health': 100}
    
    def update(self, dt: float) -> None:
        """Update player position based on velocity."""
        self.position = [
            self.position[i] + self.velocity[i] * dt
            for i in range(3)
        ]
    
    def take_damage(self, damage: int) -> None:
        """Apply damage to player."""
        self.health = max(0, self.health - damage)
    
    def heal(self, amount: int) -> None:
        """Heal player."""
        self.health = min(self.max_health, self.health + amount)
    
    def to_dict(self) -> Dict:
        d = super().to_dict()
        d.update({
            'client_id': self.client_id,
            'username': self.username,
            'health': self.health,
            'max_health': self.max_health,
        })
        return d


@dataclass
class MonsterEntity(Entity):
    """Represents an AI-controlled monster."""
    monster_id: int = 0
    health: int = 50
    max_health: int = 50
    target_position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    path: List = field(default_factory=list)
    needs_path_recalc: bool = True
    perception_range: float = 50.0
    ai_type: str = "patrol"  # "patrol", "chase", "attack"
    
    def __init__(self, entity_id: int, monster_id: int):
        super().__init__(entity_id)
        self.monster_id = monster_id
    
    def update(self, dt: float) -> None:
        """Update monster position along path."""
        if self.path and len(self.path) > 0:
            target = self.path[0]
            # Move towards target
            direction = [
                target[i] - self.position[i]
                for i in range(3)
            ]
            dist = sum(d ** 2 for d in direction) ** 0.5
            if dist > 0.1:
                speed = 5.0
                self.velocity = [
                    (direction[i] / dist) * speed
                    for i in range(3)
                ]
                self.position = [
                    self.position[i] + self.velocity[i] * dt
                    for i in range(3)
                ]
            else:
                # Reached waypoint, move to next
                self.path.pop(0)
        else:
            self.velocity = [0.0, 0.0, 0.0]
    
    def take_damage(self, damage: int) -> None:
        """Apply damage to monster."""
        self.health = max(0, self.health - damage)
    
    def update_sensory(self, players: Dict) -> None:
        """Update perception of nearby players."""
        for p in players.values():
            if not p.active:
                continue
            dist = sum((a - b) ** 2 for a, b in zip(self.position, p.position)) ** 0.5
            if dist < self.perception_range:
                self.target_position = p.position.copy()
                self.needs_path_recalc = True
                self.ai_type = "chase"
                break
    
    def to_dict(self) -> Dict:
        d = super().to_dict()
        d.update({
            'monster_id': self.monster_id,
            'health': self.health,
            'max_health': self.max_health,
            'ai_type': self.ai_type,
        })
        return d


@dataclass
class PropEntity(Entity):
    """Represents a dynamic prop or interactive object."""
    prop_id: int = 0
    state: str = "idle"  # e.g., "open", "closed", "broken"
    owner_id: Optional[int] = None
    prop_type: str = "generic"
    
    def __init__(self, entity_id: int, prop_id: int, prop_type: str = "generic"):
        super().__init__(entity_id)
        self.prop_id = prop_id
        self.prop_type = prop_type
    
    def update(self, dt: float) -> None:
        """Props don't move by default."""
        pass
    
    def interact(self, player_id: int) -> bool:
        """Attempt interaction with this prop."""
        return True
    
    def to_dict(self) -> Dict:
        d = super().to_dict()
        d.update({
            'prop_id': self.prop_id,
            'prop_type': self.prop_type,
            'state': self.state,
        })
        return d

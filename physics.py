"""Physics simulation for game entities."""
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
import math
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class RigidBody:
    """Simple rigid body for physics."""
    position: List[float]
    velocity: List[float]
    acceleration: List[float]
    mass: float = 1.0
    drag: float = 0.1
    gravity: bool = True
    
    def update(self, dt: float, gravity: float = 9.81) -> None:
        """Update velocity and position."""
        # Apply gravity
        if self.gravity:
            self.acceleration[1] -= gravity
        
        # Apply drag
        for i in range(3):
            self.velocity[i] *= (1.0 - self.drag * dt)
        
        # Update velocity
        for i in range(3):
            self.velocity[i] += self.acceleration[i] * dt
        
        # Update position
        for i in range(3):
            self.position[i] += self.velocity[i] * dt
        
        # Reset acceleration
        self.acceleration = [0.0, 0.0, 0.0]


@dataclass
class Sphere:
    """Simple sphere collider."""
    center: List[float]
    radius: float


@dataclass
class AABB:
    """Axis-aligned bounding box."""
    min_corner: List[float]
    max_corner: List[float]
    
    def contains_point(self, point: List[float]) -> bool:
        """Check if point is inside AABB."""
        for i in range(3):
            if point[i] < self.min_corner[i] or point[i] > self.max_corner[i]:
                return False
        return True
    
    def intersects_sphere(self, sphere: Sphere) -> bool:
        """Check if AABB intersects with sphere."""
        # Find closest point in AABB to sphere center
        closest = [
            max(self.min_corner[i], min(sphere.center[i], self.max_corner[i]))
            for i in range(3)
        ]
        
        # Calculate distance
        dist = sum((closest[i] - sphere.center[i]) ** 2 for i in range(3)) ** 0.5
        return dist < sphere.radius


class PhysicsEngine:
    """Simple physics engine for entity simulation."""
    
    def __init__(self, gravity: float = 9.81):
        self.gravity = gravity
        self.rigid_bodies: Dict[int, RigidBody] = {}
        self.colliders: Dict[int, Sphere] = {}
        self.world_bounds = AABB(
            min_corner=[0.0, 0.0, 0.0],
            max_corner=[1000.0, 100.0, 1000.0]
        )
    
    def register_body(self, entity_id: int, position: List[float], mass: float = 1.0) -> RigidBody:
        """Register a rigid body for an entity."""
        body = RigidBody(
            position=position.copy(),
            velocity=[0.0, 0.0, 0.0],
            acceleration=[0.0, 0.0, 0.0],
            mass=mass
        )
        self.rigid_bodies[entity_id] = body
        self.colliders[entity_id] = Sphere(center=position.copy(), radius=1.0)
        return body
    
    def set_velocity(self, entity_id: int, velocity: List[float]) -> None:
        """Set velocity for an entity."""
        if entity_id in self.rigid_bodies:
            self.rigid_bodies[entity_id].velocity = velocity.copy()
    
    def apply_force(self, entity_id: int, force: List[float]) -> None:
        """Apply force to an entity."""
        if entity_id in self.rigid_bodies:
            body = self.rigid_bodies[entity_id]
            for i in range(3):
                body.acceleration[i] += force[i] / body.mass
    
    def step(self, dt: float) -> None:
        """Step the physics simulation."""
        # Update all bodies
        for entity_id, body in self.rigid_bodies.items():
            body.update(dt, self.gravity)
            
            # Clamp to world bounds
            if not self.world_bounds.contains_point(body.position):
                for i in range(3):
                    body.position[i] = max(self.world_bounds.min_corner[i],
                                          min(body.position[i], self.world_bounds.max_corner[i]))
                # Stop velocity if hitting bounds
                for i in range(3):
                    body.velocity[i] = 0.0
            
            # Update collider
            if entity_id in self.colliders:
                self.colliders[entity_id].center = body.position.copy()
        
        # Check collisions
        self._resolve_collisions()
    
    def _resolve_collisions(self) -> None:
        """Resolve collisions between entities."""
        entity_ids = list(self.colliders.keys())
        for i in range(len(entity_ids)):
            for j in range(i + 1, len(entity_ids)):
                id1, id2 = entity_ids[i], entity_ids[j]
                sphere1 = self.colliders[id1]
                sphere2 = self.colliders[id2]
                
                if self._spheres_collide(sphere1, sphere2):
                    self._resolve_sphere_collision(id1, id2)
    
    @staticmethod
    def _spheres_collide(s1: Sphere, s2: Sphere) -> bool:
        """Check if two spheres collide."""
        dist = sum((s1.center[i] - s2.center[i]) ** 2 for i in range(3)) ** 0.5
        return dist < (s1.radius + s2.radius)
    
    def _resolve_sphere_collision(self, id1: int, id2: int) -> None:
        """Resolve collision between two spheres."""
        body1 = self.rigid_bodies[id1]
        body2 = self.rigid_bodies[id2]
        sphere1 = self.colliders[id1]
        sphere2 = self.colliders[id2]
        
        # Simple elastic collision
        # Calculate collision normal
        normal = [
            sphere2.center[i] - sphere1.center[i]
            for i in range(3)
        ]
        dist = sum(n ** 2 for n in normal) ** 0.5
        
        if dist < 0.001:
            return
        
        normal = [n / dist for n in normal]
        
        # Separate spheres
        overlap = (sphere1.radius + sphere2.radius) - dist
        separation = [n * overlap / 2 for n in normal]
        
        for i in range(3):
            body1.position[i] -= separation[i]
            body2.position[i] += separation[i]
        
        # Exchange velocities (simplified)
        body1.velocity, body2.velocity = body2.velocity, body1.velocity
    
    def get_entity_position(self, entity_id: int) -> Optional[List[float]]:
        """Get current position of an entity."""
        if entity_id in self.rigid_bodies:
            return self.rigid_bodies[entity_id].position.copy()
        return None


if __name__ == "__main__":
    # Example usage
    engine = PhysicsEngine(gravity=9.81)
    
    # Create some bodies
    body1 = engine.register_body(entity_id=1, position=[100.0, 50.0, 100.0], mass=1.0)
    body2 = engine.register_body(entity_id=2, position=[120.0, 50.0, 100.0], mass=1.0)
    
    # Apply initial velocity
    engine.set_velocity(1, [5.0, 0.0, 0.0])
    engine.set_velocity(2, [-5.0, 0.0, 0.0])
    
    # Simulate
    import time
    t_start = time.time()
    for i in range(300):  # 5 seconds at 60 FPS
        engine.step(1/60)
        if i % 60 == 0:
            pos1 = engine.get_entity_position(1)
            pos2 = engine.get_entity_position(2)
            print(f"Tick {i}: Body1={pos1}, Body2={pos2}")

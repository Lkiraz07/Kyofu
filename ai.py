"""AI scheduling and pathfinding for monsters."""
import heapq
import math
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PathfindNode:
    """Node for A* pathfinding."""
    position: Tuple[float, float, float]
    g_cost: float  # cost from start
    h_cost: float  # heuristic to goal
    parent: Optional['PathfindNode'] = None
    
    def f_cost(self) -> float:
        return self.g_cost + self.h_cost
    
    def __lt__(self, other):
        return self.f_cost() < other.f_cost()


class SimpleNavMesh:
    """Simplified navmesh for pathfinding."""
    
    def __init__(self, width: float = 1000.0, height: float = 1000.0, grid_size: float = 10.0):
        self.width = width
        self.height = height
        self.grid_size = grid_size
        self.walkable = set()  # set of walkable grid coordinates
        self._initialize_walkable_area()
    
    def _initialize_walkable_area(self) -> None:
        """Initialize walkable grid cells."""
        for x in range(0, int(self.width), int(self.grid_size)):
            for z in range(0, int(self.height), int(self.grid_size)):
                self.walkable.add((x, z))
    
    def is_walkable(self, pos: Tuple[float, float, float]) -> bool:
        """Check if a position is walkable."""
        grid_x = int(pos[0] // self.grid_size) * int(self.grid_size)
        grid_z = int(pos[2] // self.grid_size) * int(self.grid_size)
        return (grid_x, grid_z) in self.walkable
    
    def get_neighbors(self, pos: Tuple[float, float, float]) -> List[Tuple[float, float, float]]:
        """Get walkable neighbors for a position."""
        neighbors = []
        for dx in [-self.grid_size, 0, self.grid_size]:
            for dz in [-self.grid_size, 0, self.grid_size]:
                if dx == 0 and dz == 0:
                    continue
                new_pos = (pos[0] + dx, pos[1], pos[2] + dz)
                if self.is_walkable(new_pos):
                    neighbors.append(new_pos)
        return neighbors


class PathFinder:
    """A* pathfinding implementation."""
    
    def __init__(self, navmesh: SimpleNavMesh):
        self.navmesh = navmesh
        self.max_iterations = 1000
    
    @staticmethod
    def _heuristic(pos: Tuple[float, float, float], goal: Tuple[float, float, float]) -> float:
        """Euclidean distance heuristic."""
        return math.sqrt(
            (pos[0] - goal[0]) ** 2 +
            (pos[1] - goal[1]) ** 2 +
            (pos[2] - goal[2]) ** 2
        )
    
    @staticmethod
    def _distance(pos1: Tuple[float, float, float], pos2: Tuple[float, float, float]) -> float:
        """Euclidean distance between two positions."""
        return math.sqrt(
            (pos1[0] - pos2[0]) ** 2 +
            (pos1[1] - pos2[1]) ** 2 +
            (pos1[2] - pos2[2]) ** 2
        )
    
    def find_path(self, start: List[float], goal: List[float]) -> List[List[float]]:
        """Find path from start to goal using A*."""
        start_tuple = tuple(start)
        goal_tuple = tuple(goal)
        
        if not self.navmesh.is_walkable(start_tuple):
            logger.warning(f"Start position {start} not walkable")
            return [goal]
        
        if not self.navmesh.is_walkable(goal_tuple):
            logger.warning(f"Goal position {goal} not walkable")
            return [start]
        
        # A* algorithm
        open_set = []
        closed_set = set()
        
        start_node = PathfindNode(
            position=start_tuple,
            g_cost=0.0,
            h_cost=self._heuristic(start_tuple, goal_tuple)
        )
        heapq.heappush(open_set, start_node)
        
        iterations = 0
        while open_set and iterations < self.max_iterations:
            iterations += 1
            current = heapq.heappop(open_set)
            
            if current.position in closed_set:
                continue
            
            if self._distance(current.position, goal_tuple) < self.navmesh.grid_size * 1.5:
                # Found goal, reconstruct path
                path = []
                node = current
                while node:
                    path.append(list(node.position))
                    node = node.parent
                path.reverse()
                return path
            
            closed_set.add(current.position)
            
            for neighbor_pos in self.navmesh.get_neighbors(current.position):
                if neighbor_pos in closed_set:
                    continue
                
                g_cost = current.g_cost + self._distance(current.position, neighbor_pos)
                h_cost = self._heuristic(neighbor_pos, goal_tuple)
                
                neighbor_node = PathfindNode(
                    position=neighbor_pos,
                    g_cost=g_cost,
                    h_cost=h_cost,
                    parent=current
                )
                heapq.heappush(open_set, neighbor_node)
        
        logger.warning(f"No path found from {start} to {goal}")
        return [goal]


class AIScheduler:
    """Manages AI update scheduling with staggered heavy operations."""
    
    def __init__(self, pathfinding_budget_ms: float = 8.0, perception_budget_ms: float = 6.0, stagger_stride: int = 5):
        self.pathfinding_budget_ms = pathfinding_budget_ms
        self.perception_budget_ms = perception_budget_ms
        self.stagger_stride = stagger_stride
        self.pathfinder = None
    
    def set_pathfinder(self, pathfinder: PathFinder) -> None:
        """Set the pathfinder instance."""
        self.pathfinder = pathfinder
    
    def should_update_perception(self, entity_index: int, tick: int) -> bool:
        """Determine if this entity should have its perception updated this tick."""
        # Light perception every tick, heavy perception staggered
        return (entity_index % self.stagger_stride) == (tick % self.stagger_stride)
    
    def should_update_pathfinding(self, entity_index: int, tick: int) -> bool:
        """Determine if this entity should have pathfinding updated this tick."""
        # Spread pathfinding across ticks
        return (entity_index % self.stagger_stride) == (tick % self.stagger_stride)
    
    def update_monster_ai(self, monster, players: Dict, tick: int, entity_index: int) -> None:
        """Update AI for a single monster."""
        # Always do light perception
        monster.update_sensory(players)
        
        # Staggered pathfinding
        if monster.needs_path_recalc and self.should_update_pathfinding(entity_index, tick):
            if self.pathfinder:
                monster.path = self.pathfinder.find_path(monster.position, monster.target_position)
            monster.needs_path_recalc = False


if __name__ == "__main__":
    # Example usage
    navmesh = SimpleNavMesh(width=1000, height=1000, grid_size=10)
    pathfinder = PathFinder(navmesh)
    
    # Find a path
    start = [100.0, 0.0, 100.0]
    goal = [500.0, 0.0, 500.0]
    
    import time
    t0 = time.time()
    path = pathfinder.find_path(start, goal)
    t1 = time.time()
    
    print(f"Path found in {(t1-t0)*1000:.2f}ms")
    print(f"Path length: {len(path)} waypoints")
    print(f"First 5 waypoints: {path[:5]}")

"""Tests for AI and pathfinding."""
import pytest
from ai import SimpleNavMesh, PathFinder, AIScheduler


class TestPathfinding:
    """Test suite for pathfinding."""
    
    def test_navmesh_creation(self):
        """Test navmesh creation."""
        navmesh = SimpleNavMesh(width=1000, height=1000, grid_size=10)
        assert navmesh.width == 1000
        assert navmesh.height == 1000
        assert len(navmesh.walkable) > 0
    
    def test_pathfinding_direct_path(self):
        """Test pathfinding for a direct path."""
        navmesh = SimpleNavMesh(width=1000, height=1000, grid_size=10)
        pathfinder = PathFinder(navmesh)
        
        start = [100.0, 0.0, 100.0]
        goal = [200.0, 0.0, 100.0]
        
        path = pathfinder.find_path(start, goal)
        assert len(path) > 0
        # Path should end at or near goal
        last_waypoint = path[-1]
        distance = sum((a - b) ** 2 for a, b in zip(last_waypoint, goal)) ** 0.5
        assert distance < 20.0
    
    def test_pathfinding_complex_path(self):
        """Test pathfinding for a longer path."""
        navmesh = SimpleNavMesh(width=1000, height=1000, grid_size=10)
        pathfinder = PathFinder(navmesh)
        
        start = [100.0, 0.0, 100.0]
        goal = [500.0, 0.0, 500.0]
        
        path = pathfinder.find_path(start, goal)
        assert len(path) > 1  # Should have multiple waypoints
    
    def test_ai_scheduler_creation(self):
        """Test AI scheduler creation."""
        scheduler = AIScheduler(pathfinding_budget_ms=8, perception_budget_ms=6, stagger_stride=5)
        assert scheduler.pathfinding_budget_ms == 8
        assert scheduler.perception_budget_ms == 6
        assert scheduler.stagger_stride == 5
    
    def test_ai_scheduler_stagger(self):
        """Test that AI scheduler properly staggers updates."""
        scheduler = AIScheduler(stagger_stride=5)
        
        # Check which entities should be updated on specific ticks
        results = []
        for entity_index in range(10):
            should_update = scheduler.should_update_pathfinding(entity_index, 0)
            results.append(should_update)
        
        # With stagger_stride=5, should have some but not all updated
        assert sum(results) > 0
        assert sum(results) < len(results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

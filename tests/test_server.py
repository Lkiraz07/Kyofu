"""Tests for the game server."""
import pytest
import time
from server import GameServer, PlayerState, MonsterState


class TestGameServer:
    """Test suite for GameServer."""
    
    def test_server_creation(self):
        """Test basic server creation."""
        server = GameServer(tick_rate=60)
        assert server.tick_rate == 60
        assert server.tick_duration == 1.0 / 60
        assert server.tick == 0
        assert len(server.players) == 0
        assert len(server.monsters) == 0
    
    def test_add_monster(self):
        """Test adding a monster to the server."""
        server = GameServer()
        monster = server.add_monster([50.0, 0.0, 50.0])
        
        assert len(server.monsters) == 1
        assert monster.entity_id == 1
        assert monster.position == [50.0, 0.0, 50.0]
    
    def test_player_handshake(self):
        """Test client handshake."""
        server = GameServer()
        
        packet = {'type': 'handshake', 'data': {}}
        server.add_incoming_packet(client_id=1, packet=packet)
        server._process_incoming_packets()
        
        assert 1 in server.players
        player = server.players[1]
        assert player.client_id == 1
        assert player.health == 100
    
    def test_player_input_enqueueing(self):
        """Test that player inputs are enqueued."""
        server = GameServer()
        
        # Create player
        packet = {'type': 'handshake', 'data': {}}
        server.add_incoming_packet(client_id=1, packet=packet)
        server._process_incoming_packets()
        
        # Send input
        input_packet = {
            'type': 'input_frame',
            'sequence': 1,
            'data': {
                'input_flags': 0x01,  # forward
                'look_direction': [0, 0, 1],
                'rotation': 0.0,
                'actions': []
            }
        }
        server.add_incoming_packet(client_id=1, packet=input_packet)
        server._process_incoming_packets()
        
        player = server.players[1]
        assert len(player.pending_inputs) == 1
        assert player.pending_inputs[0]['input_flags'] == 0x01
    
    def test_delta_snapshot_generation(self):
        """Test that delta snapshots are generated correctly."""
        server = GameServer()
        
        # Add monster
        monster = server.add_monster([50.0, 0.0, 50.0])
        
        # Build first snapshot (full)
        snapshot = server._build_delta_snapshot()
        assert len(snapshot['entities']) == 1
        assert snapshot['entities'][0]['id'] == monster.entity_id
        assert snapshot['entities'][0]['diff_mask'] != 0
        
        # Build second snapshot (should be empty, no changes)
        snapshot2 = server._build_delta_snapshot()
        assert len(snapshot2['entities']) == 0
        
        # Move monster and rebuild
        monster.position = [51.0, 0.0, 50.0]
        snapshot3 = server._build_delta_snapshot()
        assert len(snapshot3['entities']) == 1
        assert 'position' in snapshot3['entities'][0]['payload']
    
    def test_server_stats(self):
        """Test server stats retrieval."""
        server = GameServer()
        
        # Add players and monsters
        packet = {'type': 'handshake', 'data': {}}
        server.add_incoming_packet(client_id=1, packet=packet)
        server._process_incoming_packets()
        
        server.add_monster([50.0, 0.0, 50.0])
        server.add_monster([100.0, 0.0, 100.0])
        
        stats = server.get_server_stats()
        assert stats['players'] == 1
        assert stats['monsters'] == 2
        assert stats['tick'] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

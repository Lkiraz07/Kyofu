"""Tests for the networking layer."""
import pytest
import json
from network import UDPNetworkServer, UDPPacket


class TestUDPNetworking:
    """Test suite for UDP networking."""
    
    def test_network_server_creation(self):
        """Test network server creation."""
        net = UDPNetworkServer(host="127.0.0.1", port=5000)
        assert net.host == "127.0.0.1"
        assert net.port == 5000
        assert net.running == False
    
    def test_set_recv_callback(self):
        """Test setting receive callback."""
        net = UDPNetworkServer()
        
        called = []
        def callback(client_id, packet):
            called.append((client_id, packet))
        
        net.set_recv_callback(callback)
        assert net.recv_callback is not None
    
    def test_client_id_assignment(self):
        """Test that clients are assigned IDs."""
        net = UDPNetworkServer()
        
        addr1 = ("127.0.0.1", 10001)
        addr2 = ("127.0.0.1", 10002)
        
        # Simulate adding clients
        client_id_1 = net.next_client_id
        net.client_map[addr1] = client_id_1
        net.next_client_id += 1
        
        client_id_2 = net.next_client_id
        net.client_map[addr2] = client_id_2
        net.next_client_id += 1
        
        assert client_id_1 == 1
        assert client_id_2 == 2
        assert len(net.client_map) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

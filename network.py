"""Network layer for UDP packet handling."""
import socket
import threading
import json
import logging
from typing import Dict, Tuple, Callable, Optional
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class UDPPacket:
    """Represents a UDP packet."""
    data: bytes
    addr: Tuple[str, int]
    sequence: int


class UDPNetworkServer:
    """UDP-based network server for handling client connections."""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 5000):
        self.host = host
        self.port = port
        self.socket = None
        self.running = False
        self.lock = threading.RLock()
        self.recv_callback: Optional[Callable] = None
        self.client_map = {}  # addr -> client_id
        self.next_client_id = 1
        
        logger.info(f"UDPNetworkServer initialized at {host}:{port}")
    
    def set_recv_callback(self, callback: Callable[[int, Dict], None]) -> None:
        """Set callback for received packets: callback(client_id, packet_dict)."""
        self.recv_callback = callback
    
    def start(self) -> None:
        """Start the UDP server."""
        logger.info(f"Starting UDP server on {self.host}:{self.port}")
        self.running = True
        
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
        self.socket.setblocking(False)
        
        # Start listener thread
        self.listener_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.listener_thread.start()
        logger.info("UDP server listening...")
    
    def stop(self) -> None:
        """Stop the UDP server."""
        logger.info("Stopping UDP server...")
        self.running = False
        if self.socket:
            self.socket.close()
    
    def _listen_loop(self) -> None:
        """Main listening loop for incoming packets."""
        while self.running:
            try:
                data, addr = self.socket.recvfrom(4096)
                self._handle_incoming_packet(data, addr)
            except BlockingIOError:
                # No data available
                threading.Event().wait(0.001)
            except Exception as e:
                if self.running:
                    logger.error(f"Error receiving packet: {e}")
    
    def _handle_incoming_packet(self, data: bytes, addr: Tuple[str, int]) -> None:
        """Handle incoming UDP packet."""
        with self.lock:
            # Map address to client_id
            if addr not in self.client_map:
                self.client_map[addr] = self.next_client_id
                self.next_client_id += 1
                logger.info(f"New client from {addr} assigned id {self.client_map[addr]}")
            
            client_id = self.client_map[addr]
            
            try:
                # Decode packet (assume JSON for now)
                packet_dict = json.loads(data.decode('utf-8'))
                
                if self.recv_callback:
                    self.recv_callback(client_id, packet_dict)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to decode packet from {addr}: {e}")
            except Exception as e:
                logger.error(f"Error handling packet from {addr}: {e}")
    
    def send_packet(self, client_id: int, packet: Dict) -> None:
        """Send a packet to a client."""
        # Find address for client_id
        addr = None
        with self.lock:
            for a, cid in self.client_map.items():
                if cid == client_id:
                    addr = a
                    break
        
        if not addr:
            logger.warning(f"Client {client_id} not found")
            return
        
        try:
            data = json.dumps(packet).encode('utf-8')
            self.socket.sendto(data, addr)
            logger.debug(f"Sent packet to {addr} ({client_id})")
        except Exception as e:
            logger.error(f"Failed to send packet to {addr}: {e}")
    
    def broadcast_packet(self, packet: Dict, exclude_client_id: Optional[int] = None) -> None:
        """Broadcast a packet to all connected clients."""
        with self.lock:
            for addr, client_id in self.client_map.items():
                if exclude_client_id is None or client_id != exclude_client_id:
                    self.send_packet(client_id, packet)


if __name__ == "__main__":
    # Example usage
    net = UDPNetworkServer(host="127.0.0.1", port=5000)
    
    def on_packet(client_id, packet):
        print(f"Received from client {client_id}: {packet}")
    
    net.set_recv_callback(on_packet)
    net.start()
    
    try:
        import time
        time.sleep(10)
    finally:
        net.stop()

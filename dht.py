# dht.py
import hashlib
from typing import List

from node import Peer


class DHT:
    def __init__(self, node):
        self.node = node
        self.key_bits = 160

    def distance(self, key1: str, key2: str) -> int:
        """Calculate XOR distance between two keys"""
        # For simplicity, using string comparison
        try:
            return abs(int(key1, 16) - int(key2, 16))
        except:
            return abs(hash(key1) - hash(key2))

    def get_closest_peers(self, key: str, count: int = 8) -> List[Peer]:
        """Find the closest peers to a given key"""
        if not self.node.peers:
            return []

        peers_with_distance = [
            (peer, self.distance(peer.node_id, key))
            for peer in self.node.peers.values()
        ]
        peers_with_distance.sort(key=lambda x: x[1])
        return [peer for peer, _ in peers_with_distance[:count]]

    def generate_content_key(self, data: bytes) -> str:
        """Generate a CHK (Content Hash Key) for data"""
        return hashlib.sha256(data).hexdigest()

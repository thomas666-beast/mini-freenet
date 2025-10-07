# node.py
import hashlib
import secrets
from dataclasses import dataclass
from typing import Dict, List, Set, Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding


@dataclass
class Peer:
    node_id: str
    name: str
    ip: str
    port: int
    public_key: str = None
    public_key_obj: any = None  # For RSA public key
    is_verified: bool = False
    proxy_url: str = None  # NEW: Proxy URL for this peer


class PyNetNode:
    def __init__(self, host='localhost', port=0, name=None):
        self.host = host
        self.port = port or secrets.randbelow(20000) + 10000
        self.node_id = self.generate_node_id()
        self.name = name or f"node-{self.node_id[:8]}"
        self.peers: Dict[str, Peer] = {}
        self.peers_by_name: Dict[str, Peer] = {}
        self.data_store: Dict[str, bytes] = {}
        self.encrypted_data_store: Dict[str, bytes] = {}  # NEW: For encrypted content
        self.routing_table: Dict[str, List[Peer]] = {}
        self.private_messages: List[dict] = []

        # NEW: Proxy configuration
        self.default_proxy: Optional[str] = None
        self.proxy_config: Dict[str, str] = {}  # peer_name -> proxy_url

        # Enhanced Encryption - RSA for asymmetric crypto
        self.private_key = self.generate_rsa_keypair()  # Now RSA keypair
        self.public_key = self.private_key.public_key()
        self.symmetric_cipher = Fernet(Fernet.generate_key())  # For symmetric encryption

        # Security settings
        self.whitelist: Set[str] = set()  # NEW: Approved node names
        self.blacklist: Set[str] = set()  # NEW: Banned node names
        self.require_authentication = False  # NEW: Enable/disable auth requirement
        self.message_counter = 0  # NEW: Prevent replay attacks
        self.connection_time = {}  # NEW: Track when peers connected
        self.is_shutting_down = False  # NEW: Prevent duplicate exit messages

    # NEW: Proxy management methods
    def set_default_proxy(self, proxy_url: str):
        """Set default proxy for all outgoing connections"""
        self.default_proxy = proxy_url
        print(f"🔀 Default proxy set: {proxy_url}")

    def set_peer_proxy(self, peer_name: str, proxy_url: str):
        """Set specific proxy for a peer"""
        self.proxy_config[peer_name] = proxy_url
        print(f"🔀 Proxy for {peer_name} set: {proxy_url}")

    def remove_peer_proxy(self, peer_name: str):
        """Remove proxy configuration for a peer"""
        if peer_name in self.proxy_config:
            del self.proxy_config[peer_name]
            print(f"🔀 Proxy removed for {peer_name}")

    def get_proxy_for_peer(self, peer_name: str) -> Optional[str]:
        """Get proxy URL for a specific peer"""
        return self.proxy_config.get(peer_name, self.default_proxy)

    def add_peer(self, peer: Peer):
        """Add a peer with connection time tracking"""
        if peer.name in self.blacklist:
            print(f"🚫 Rejected connection from blacklisted node: {peer.name}")
            return False

        if self.require_authentication and peer.name not in self.whitelist:
            print(f"⚠️  Connection from unauthorized node: {peer.name}")
            peer.is_verified = False

        self.peers[peer.node_id] = peer
        self.peers_by_name[peer.name] = peer
        self.connection_time[peer.node_id] = time.time()  # NEW: Track connection time
        return True

    def remove_peer(self, peer_id: str):
        """Remove a peer and connection time"""
        if peer_id in self.peers:
            peer = self.peers[peer_id]
            if peer.name in self.peers_by_name:
                del self.peers_by_name[peer.name]

            # NEW: Calculate connection duration
            if peer_id in self.connection_time:
                connection_duration = time.time() - self.connection_time[peer_id]
                del self.connection_time[peer_id]
                print(f"⏱️  Was connected to {peer.name} for {connection_duration:.1f} seconds")

            del self.peers[peer_id]

    def generate_rsa_keypair(self):
        """Generate RSA key pair for asymmetric encryption"""
        return rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )

    def get_public_key_pem(self):
        """Get public key in PEM format"""
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')

    def load_peer_public_key(self, pem_data: str):
        """Load a peer's public key from PEM data"""
        return serialization.load_pem_public_key(pem_data.encode('utf-8'))

    def encrypt_for_peer(self, peer: Peer, data: bytes) -> bytes:
        """Encrypt data for a specific peer using their public key"""
        if not peer.public_key_obj:
            raise ValueError(f"No public key for peer {peer.name}")

        return peer.public_key_obj.encrypt(
            data,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )

    def decrypt_with_private_key(self, encrypted_data: bytes) -> bytes:
        """Decrypt data with our private key"""
        return self.private_key.decrypt(
            encrypted_data,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )

    def sign_data(self, data: bytes) -> bytes:
        """Sign data with our private key"""
        return self.private_key.sign(
            data,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )

    def verify_signature(self, peer: Peer, data: bytes, signature: bytes) -> bool:
        """Verify signature from a peer"""
        try:
            if not peer.public_key_obj:
                return False

            peer.public_key_obj.verify(
                signature,
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return True
        except Exception:
            return False

    def generate_node_id(self) -> str:
        """Generate a unique node ID based on host and port"""
        unique_string = f"{self.host}:{self.port}:{secrets.token_hex(8)}"
        return hashlib.sha256(unique_string.encode()).hexdigest()[:16]

    def add_peer(self, peer: Peer):
        """Add a peer with security checks"""
        if peer.name in self.blacklist:
            print(f"🚫 Rejected connection from blacklisted node: {peer.name}")
            return False

        if self.require_authentication and peer.name not in self.whitelist:
            print(f"⚠️  Connection from unauthorized node: {peer.name}")
            # You could implement an approval process here
            # For now, we'll add them but mark as unverified
            peer.is_verified = False

        self.peers[peer.node_id] = peer
        self.peers_by_name[peer.name] = peer
        return True

    def get_peer_by_name(self, name: str) -> Peer:
        """Get peer by name"""
        return self.peers_by_name.get(name)

    def remove_peer(self, peer_id: str):
        """Remove a peer"""
        if peer_id in self.peers:
            peer = self.peers[peer_id]
            if peer.name in self.peers_by_name:
                del self.peers_by_name[peer.name]
            del self.peers[peer_id]

    def add_to_whitelist(self, node_name: str):
        """Add a node to whitelist"""
        self.whitelist.add(node_name)
        print(f"✅ Added {node_name} to whitelist")

    def add_to_blacklist(self, node_name: str):
        """Add a node to blacklist"""
        self.blacklist.add(node_name)
        print(f"🚫 Added {node_name} to blacklist")
        # Remove if currently connected
        for peer in list(self.peers.values()):
            if peer.name == node_name:
                self.remove_peer(peer.node_id)

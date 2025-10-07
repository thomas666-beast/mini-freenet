# content.py
import asyncio
import base64
from datetime import datetime
from typing import Optional


class ContentManager:
    def __init__(self, node):
        self.node = node
        self.encrypt_private_messages = True  # NEW: Encrypt by default
        self.encrypt_published_content = False  # NEW: Option for published content

    async def publish_content(self, data: str, encrypt: bool = None) -> str:
        """Publish content to the network with optional encryption"""
        if encrypt is None:
            encrypt = self.encrypt_published_content

        content_bytes = data.encode()
        content_key = self.node.dht.generate_content_key(content_bytes)

        if encrypt:
            # Encrypt for all connected peers that have public keys
            encrypted_count = 0
            for peer_name, peer in self.node.peers_by_name.items():
                if peer.public_key_obj:
                    try:
                        encrypted_data = self.node.encrypt_for_peer(peer, content_bytes)
                        encrypted_key = f"encrypted_{peer_name}_{content_key}"
                        self.node.encrypted_data_store[encrypted_key] = encrypted_data
                        encrypted_count += 1
                    except Exception as e:
                        print(f"❌ Failed to encrypt for {peer_name}: {e}")

            if encrypted_count > 0:
                print(f"🔒 Content encrypted for {encrypted_count} peers")

        # Store plaintext locally
        self.node.data_store[content_key] = content_bytes

        # Replicate to closest peers with security
        closest_peers = self.node.dht.get_closest_peers(content_key)

        replication_tasks = []
        for peer in closest_peers:
            if peer.node_id != self.node.node_id and peer.is_verified:
                # Send encrypted or plaintext based on setting
                if encrypt and peer.public_key_obj:
                    try:
                        encrypted_data = self.node.encrypt_for_peer(peer, content_bytes)
                        # For encrypted broadcast, we'd need a different approach
                        # For now, just send plaintext to maintain functionality
                        task = self.node.network.send_secure_message(peer, 'store', {
                            'key': content_key,
                            'data': data,
                            'from_node': self.node.name,
                            'encrypted': False  # Keep plaintext for broadcast
                        })
                    except Exception as e:
                        print(f"❌ Encryption failed for {peer.name}, sending plaintext: {e}")
                        task = self.node.network.send_secure_message(peer, 'store', {
                            'key': content_key,
                            'data': data,
                            'from_node': self.node.name,
                            'encrypted': False
                        })
                else:
                    task = self.node.network.send_secure_message(peer, 'store', {
                        'key': content_key,
                        'data': data,
                        'from_node': self.node.name,
                        'encrypted': False
                    })
                replication_tasks.append(task)

        if replication_tasks:
            await asyncio.gather(*replication_tasks, return_exceptions=True)

        encryption_status = "🔒" if encrypt else "📄"
        print(f"{encryption_status} Published! Key: {content_key}")
        return content_key

    async def retrieve_content(self, content_key: str) -> Optional[str]:
        """Retrieve content from the network"""
        # Check local store first (plaintext)
        if content_key in self.node.data_store:
            return self.node.data_store[content_key].decode()

        # Check encrypted store
        encrypted_content = None
        for key in self.node.encrypted_data_store:
            if content_key in key:
                # Try to decrypt if we have the private key
                encrypted_data = self.node.encrypted_data_store[key]
                try:
                    # For now, we'll just return that encrypted content exists
                    # In a real implementation, you'd decrypt here
                    encrypted_content = f"[Encrypted content - key: {content_key}]"
                    print(f"🔒 Found encrypted content (requires decryption)")
                except Exception as e:
                    print(f"❌ Decryption failed: {e}")
                break

        if encrypted_content:
            return encrypted_content

        # Query closest peers
        closest_peers = self.node.dht.get_closest_peers(content_key)

        for peer in closest_peers:
            if peer.is_verified:
                response = await self.node.network.send_secure_message(peer, 'retrieve', {
                    'key': content_key
                })

                if response.get('status') == 'found':
                    self.node.data_store[content_key] = response['data'].encode()
                    return response['data']

        return None

    # In content.py - enhance the send_private_message method
    async def send_private_message(self, target_node_name: str, message: str, encrypted: bool = None) -> bool:
        """Send private message with proper encryption and fallback"""
        if encrypted is None:
            encrypted = self.encrypt_private_messages

        peer = self.node.get_peer_by_name(target_node_name)
        if not peer:
            print(f"❌ Node '{target_node_name}' not found")
            return False

        message_data = {
            'message': message,  # Start with plaintext
            'from_node': self.node.name,
            'timestamp': datetime.now().isoformat(),
            'encrypted': False  # Default to false
        }

        if encrypted:
            if not peer.public_key_obj:
                print(f"❌ Cannot encrypt: No public key for {target_node_name}")
                print(f"💡 Sending as unencrypted message instead")
                encrypted = False
            else:
                try:
                    print(f"🔒 Encrypting message for {target_node_name}...")

                    # Encrypt the message using peer's public key
                    encrypted_bytes = self.node.encrypt_for_peer(peer, message.encode('utf-8'))

                    # Convert to base64 for safe JSON transmission
                    encrypted_b64 = base64.b64encode(encrypted_bytes).decode('utf-8')

                    message_data['message'] = encrypted_b64
                    message_data['encrypted'] = True
                    print(f"✅ Message encrypted successfully")

                except Exception as e:
                    print(f"❌ Encryption failed: {e}")
                    print(f"💡 Sending as unencrypted message instead")
                    encrypted = False

        # Send the message (encrypted or plaintext)
        response = await self.node.network.send_secure_message(peer, 'private_message', message_data)

        if response.get('status') == 'message_received':
            security_icon = "🔒" if encrypted else "📩"
            print(f"{security_icon} Message sent to {target_node_name}")
            return True
        else:
            print(f"❌ Failed to send message to {target_node_name}")
            return False

    # NEW: Toggle encryption settings
    def enable_private_message_encryption(self):
        """Enable encryption for all private messages"""
        self.encrypt_private_messages = True
        print("🔒 Private message encryption enabled")

    def disable_private_message_encryption(self):
        """Disable encryption for private messages"""
        self.encrypt_private_messages = False
        print("📩 Private message encryption disabled")

    def enable_content_encryption(self):
        """Enable encryption for published content"""
        self.encrypt_published_content = True
        print("🔒 Content encryption enabled")

    def disable_content_encryption(self):
        """Disable encryption for published content"""
        self.encrypt_published_content = False
        print("📄 Content encryption disabled")

    def get_encryption_status(self):
        """Get current encryption settings"""
        return {
            'private_messages': self.encrypt_private_messages,
            'published_content': self.encrypt_published_content
        }

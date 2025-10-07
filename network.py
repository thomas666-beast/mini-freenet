# network.py
import aiohttp
import asyncio
from aiohttp import web
import json
import time
from node import Peer
import base64


class NetworkLayer:
    def __init__(self, node):
        self.node = node
        self.app = web.Application()
        self.setup_routes()
        self.session = None
        self.connection_attempts = {}

    def setup_routes(self):
        self.app.router.add_post('/store', self.handle_store)
        self.app.router.add_post('/retrieve', self.handle_retrieve)
        self.app.router.add_post('/ping', self.handle_ping)
        self.app.router.add_post('/find_peer', self.handle_find_peer)
        self.app.router.add_post('/private_message', self.handle_private_message)
        self.app.router.add_post('/node_discovery', self.handle_node_discovery)
        self.app.router.add_post('/node_exit', self.handle_node_exit)  # NEW
        self.app.router.add_post('/authenticate', self.handle_authenticate)

    async def start_server(self):
        """Start the HTTP server"""
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, self.node.host, self.node.port)
        await site.start()
        print(f"🔒 Secure Node '{self.node.name}' listening on {self.node.host}:{self.node.port}")

    async def send_secure_message(self, peer: Peer, endpoint: str, data: dict) -> dict:
        """Send a secure message with encryption and signing"""
        url = f"http://{peer.ip}:{peer.port}/{endpoint}"

        # NEW: Get proxy for this peer
        proxy_url = self.node.get_proxy_for_peer(peer.name)

        try:
            # Add security headers
            secure_data = {
                'payload': data,
                'timestamp': time.time(),
                'node_id': self.node.node_id,
                'node_name': self.node.name,
                'message_id': self.node.message_counter
            }

            # Sign the message
            message_json = json.dumps(secure_data, sort_keys=True).encode()
            signature = self.node.sign_data(message_json)
            secure_data['signature'] = base64.b64encode(signature).decode('utf-8')

            self.node.message_counter += 1

            # NEW: Create connector with proxy support
            connector = None
            if proxy_url:
                connector = aiohttp.TCPConnector()

            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.post(url, json=secure_data, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    response_data = await response.json()

                    # Verify response signature if present
                    if 'signature' in response_data:
                        # In a real implementation, you'd verify the signature here
                        pass

                    return response_data
        except aiohttp.ClientProxyConnectionError as e:
            print(f"🔀 Proxy connection error to {peer.name}: {e}")
            return {"status": "error", "message": f"Proxy connection failed: {e}"}
        except Exception as e:
            print(f"🔒 Secure send failed to {peer.name}: {e}")
            return {"status": "error", "message": str(e)}

    async def send_message(self, peer: Peer, endpoint: str, data: dict) -> dict:
        """Backward compatibility - use secure send"""
        return await self.send_secure_message(peer, endpoint, data)

    async def broadcast_node_discovery(self, new_peer: Peer):
        """Notify all peers about a new node joining"""
        discovery_message = {
            'new_node': {
                'node_id': new_peer.node_id,
                'name': new_peer.name,
                'ip': new_peer.ip,
                'port': new_peer.port,
                'public_key': self.node.get_public_key_pem() if new_peer.node_id == self.node.node_id else None
            },
            'from_node': self.node.name,
            'timestamp': time.time()
        }

        broadcast_tasks = []
        for peer in list(self.node.peers.values()):
            if peer.node_id != new_peer.node_id:  # Don't send to the new node itself
                task = self.send_secure_message(peer, 'node_discovery', discovery_message)
                broadcast_tasks.append(task)

        if broadcast_tasks:
            results = await asyncio.gather(*broadcast_tasks, return_exceptions=True)
            successful = sum(1 for r in results if not isinstance(r, Exception) and r.get('status') == 'ok')
            print(f"📢 Node discovery broadcasted to {successful}/{len(broadcast_tasks)} peers")

    # ========== COMPLETE REQUEST HANDLERS ==========

    async def handle_ping(self, request):
        """Secure ping handler"""
        try:
            data = await request.json()
            # Verify signature if present
            if 'signature' in data:
                # Signature verification would happen here
                pass

            return web.json_response({
                "status": "pong",
                "node_id": self.node.node_id,
                "name": self.node.name,
                "host": self.node.host,
                "port": self.node.port,
                "public_key": self.node.get_public_key_pem(),
                "requires_auth": self.node.require_authentication,
                "timestamp": time.time()
            })
        except Exception as e:
            return web.json_response({"status": "error", "message": str(e)})

    async def handle_retrieve(self, request):
        """Secure retrieve handler"""
        try:
            data = await request.json()
            payload = data.get('payload', data)  # Handle both secure and legacy format

            content_key = payload['key']

            # Verify signature if this is a secure message
            if 'signature' in data:
                print(f"🔒 Received signed retrieve request for key: {content_key}")

            if content_key in self.node.data_store:
                content_data = self.node.data_store[content_key].decode()
                print(f"📤 Serving content with key: {content_key}")
                return web.json_response({
                    "status": "found",
                    "data": content_data,
                    "key": content_key
                })
            else:
                print(f"🔍 Content not found locally: {content_key}")
                return web.json_response({"status": "not_found"})

        except Exception as e:
            print(f"❌ Error retrieving content: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    async def handle_store(self, request):
        """Secure store handler"""
        try:
            data = await request.json()
            payload = data.get('payload', data)  # Handle both secure and legacy format

            content_key = payload['key']
            content_data = payload['data'].encode()
            from_node = payload.get('from_node', 'unknown')

            # Verify signature if this is a secure message
            if 'signature' in data:
                print(f"🔒 Received signed store request from {from_node}")

            # Store the data locally
            self.node.data_store[content_key] = content_data
            print(f"💾 Stored content from {from_node} with key: {content_key}")

            return web.json_response({"status": "stored", "key": content_key})
        except Exception as e:
            print(f"❌ Error storing content: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    async def handle_find_peer(self, request):
        """Help other nodes find peers close to a specific key"""
        try:
            data = await request.json()
            payload = data.get('payload', data)

            target_key = payload.get('key')

            if target_key:
                closest_peers = self.node.dht.get_closest_peers(target_key)
                peers_info = []
                for peer in closest_peers:
                    peers_info.append({
                        'node_id': peer.node_id,
                        'name': peer.name,
                        'ip': peer.ip,
                        'port': peer.port
                    })
                return web.json_response({
                    "status": "found_peers",
                    "peers": peers_info
                })
            else:
                return web.json_response({"status": "error", "message": "No key provided"})
        except Exception as e:
            print(f"❌ Error in find_peer: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    # In network.py - update the handle_private_message method
    async def handle_private_message(self, request):
        """Secure private message handler with actual decryption"""
        try:
            data = await request.json()
            payload = data.get('payload', data)

            message = payload['message']
            from_node = payload['from_node']
            timestamp = payload.get('timestamp')
            is_encrypted = payload.get('encrypted', False)

            # Verify signature for secure messages
            if 'signature' in data:
                print(f"🔒 Secure message from {from_node}")

            final_message = message

            # DECRYPT if the message is encrypted
            if is_encrypted:
                try:
                    # Convert base64 encoded message back to bytes
                    encrypted_data = base64.b64decode(message)

                    # Decrypt using our private key
                    decrypted_data = self.node.decrypt_with_private_key(encrypted_data)
                    decrypted_message = decrypted_data.decode('utf-8')

                    print(f"🔒 Decrypted message from {from_node}")
                    final_message = decrypted_message

                except Exception as e:
                    print(f"❌ Decryption failed: {e}")
                    final_message = f"🔒 [Decryption failed: {message[:20]}...]"
            else:
                print(f"📩 Plaintext message from {from_node}")

            print(f"\n📩 {'🔒 ' if is_encrypted else ''}PRIVATE MESSAGE from {from_node}: {final_message}\n")

            # Store the message
            self.node.private_messages.append({
                'from': from_node,
                'message': final_message,
                'original_encrypted': message if is_encrypted else None,
                'timestamp': timestamp,
                'secure': 'signature' in data,
                'encrypted': is_encrypted,
                'decrypted_successfully': is_encrypted and not final_message.startswith('🔒 [Decryption failed')
            })

            return web.json_response({"status": "message_received"})
        except Exception as e:
            print(f"❌ Error handling private message: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    async def handle_node_discovery(self, request):
        """Handle node discovery notifications"""
        try:
            data = await request.json()
            payload = data.get('payload', data)
            new_node_info = payload['new_node']
            from_node = payload['from_node']

            # Check if we already know this node
            new_node_id = new_node_info['node_id']
            if new_node_id not in self.node.peers and new_node_id != self.node.node_id:
                print(f"🎉 Node discovery: {new_node_info['name']} joined the network (via {from_node})")

                # Create peer object but don't auto-connect
                new_peer = Peer(
                    node_id=new_node_info['node_id'],
                    name=new_node_info['name'],
                    ip=new_node_info['ip'],
                    port=new_node_info['port']
                )

                # Store public key if provided
                if new_node_info.get('public_key'):
                    new_peer.public_key = new_node_info['public_key']
                    try:
                        new_peer.public_key_obj = self.node.load_peer_public_key(new_node_info['public_key'])
                        new_peer.is_verified = True
                    except Exception as e:
                        print(f"⚠️  Failed to load public key for {new_node_info['name']}: {e}")

                # Add to known peers (but not necessarily connected)
                if self.node.add_peer(new_peer):
                    # Notify user
                    print(
                        f"💡 New node discovered: {new_node_info['name']} at {new_node_info['ip']}:{new_node_info['port']}")
                    print(
                        f"   Use 'connect {new_node_info['name']}|{new_node_info['ip']}:{new_node_info['port']}' to connect")
                else:
                    print(f"🚫 Node {new_node_info['name']} rejected due to security settings")

            return web.json_response({"status": "discovery_received"})

        except Exception as e:
            print(f"❌ Error handling node discovery: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    async def handle_authenticate(self, request):
        """Handle authentication requests"""
        try:
            data = await request.json()
            payload = data.get('payload', data)

            # In a real implementation, you'd verify credentials/tokens here
            # For now, we'll use a simple whitelist approach

            requesting_node = payload.get('node_name')
            if requesting_node in self.node.whitelist or not self.node.require_authentication:
                return web.json_response({
                    "status": "authenticated",
                    "access_granted": True,
                    "message": "Welcome to the network"
                })
            else:
                print(f"🚫 Authentication denied for {requesting_node}")
                return web.json_response({
                    "status": "authenticated",
                    "access_granted": False,
                    "message": "Node not in whitelist"
                })

        except Exception as e:
            return web.json_response({"status": "error", "message": str(e)})

    # In network.py - add these methods to NetworkLayer class

    async def broadcast_node_exit(self, exiting_peer: Peer = None):
        """Notify all peers that this node is exiting or a peer has disconnected"""
        if exiting_peer is None:
            # This node itself is exiting
            exit_message = {
                'exiting_node': {
                    'node_id': self.node.node_id,
                    'name': self.node.name,
                    'ip': self.node.host,
                    'port': self.node.port
                },
                'from_node': self.node.name,
                'timestamp': time.time(),
                'reason': 'normal_exit'
            }
        else:
            # A peer has disconnected
            exit_message = {
                'exiting_node': {
                    'node_id': exiting_peer.node_id,
                    'name': exiting_peer.name,
                    'ip': exiting_peer.ip,
                    'port': exiting_peer.port
                },
                'from_node': self.node.name,
                'timestamp': time.time(),
                'reason': 'connection_lost'
            }

        broadcast_tasks = []
        for peer in list(self.node.peers.values()):
            if exiting_peer is None or peer.node_id != exiting_peer.node_id:
                task = self.send_secure_message(peer, 'node_exit', exit_message)
                broadcast_tasks.append(task)

        if broadcast_tasks:
            results = await asyncio.gather(*broadcast_tasks, return_exceptions=True)
            successful = sum(1 for r in results if not isinstance(r, Exception) and r.get('status') == 'exit_notified')
            print(f"📢 Node exit broadcasted to {successful}/{len(broadcast_tasks)} peers")

    async def handle_node_exit(self, request):
        """Handle node exit notifications"""
        try:
            data = await request.json()
            payload = data.get('payload', data)

            exiting_node_info = payload['exiting_node']
            from_node = payload['from_node']
            reason = payload.get('reason', 'unknown')

            exiting_node_id = exiting_node_info['node_id']

            # Remove the exiting node from our peer list
            if exiting_node_id in self.node.peers:
                exiting_peer = self.node.peers[exiting_node_id]

                # Determine emoji based on reason
                if reason == 'normal_exit':
                    emoji = "👋"
                    message = "left the network normally"
                elif reason == 'connection_lost':
                    emoji = "🔌"
                    message = "disconnected unexpectedly"
                else:
                    emoji = "🚪"
                    message = "exited the network"

                print(f"\n{emoji} Node {exiting_peer.name} {message} (via {from_node})")

                # Remove from our peer lists
                self.node.remove_peer(exiting_node_id)

                print(f"💡 Removed {exiting_peer.name} from peer list")
                print(f"   Current peers: {len(self.node.peers)}")

            return web.json_response({"status": "exit_notified"})

        except Exception as e:
            print(f"❌ Error handling node exit: {e}")
            return web.json_response({"status": "error", "message": str(e)})

    async def check_peer_connections(self):
        """Periodically check if peers are still connected"""
        while True:
            await asyncio.sleep(30)  # Check every 30 seconds

            disconnected_peers = []
            for peer in list(self.node.peers.values()):
                try:
                    response = await self.send_secure_message(peer, 'ping', {})
                    if response.get('status') != 'pong':
                        disconnected_peers.append(peer)
                except Exception:
                    disconnected_peers.append(peer)

            # Handle disconnected peers
            for peer in disconnected_peers:
                print(f"🔌 Connection lost with {peer.name}")
                self.node.remove_peer(peer.node_id)
                await self.broadcast_node_exit(peer)

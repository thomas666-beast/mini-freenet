# main.py - COMPLETE VERSION WITH WEB UI SUPPORT
import asyncio
import argparse
from datetime import datetime
import time
from node import PyNetNode, Peer
from dht import DHT
from network import NetworkLayer
from content import ContentManager
from web_server import PyNetWebServer


class PyNet:
    def __init__(self, host='localhost', port=0, name=None, web_port=0, enable_web=True):
        self.node = PyNetNode(host, port, name)
        self.dht = DHT(self.node)
        self.network = NetworkLayer(self.node)
        self.content = ContentManager(self.node)
        self.web_port = web_port
        self.enable_web = enable_web
        self.web_server = None

        # Inject dependencies
        self.node.dht = self.dht
        self.node.network = self.network

        # Setup graceful shutdown
        self.setup_graceful_shutdown()

    def setup_graceful_shutdown(self):
        """Setup signal handlers for graceful shutdown"""
        import signal
        try:
            loop = asyncio.get_event_loop()
            for sig in [signal.SIGTERM, signal.SIGINT]:
                loop.add_signal_handler(sig, lambda: asyncio.create_task(self.graceful_shutdown()))
        except NotImplementedError:
            # Windows compatibility
            pass

    async def graceful_shutdown(self):
        """Gracefully shutdown and notify peers"""
        if self.node.is_shutting_down:
            return

        self.node.is_shutting_down = True
        print(f"\n🔄 Shutting down {self.node.name} gracefully...")

        # Notify all peers about our exit
        if self.node.peers:
            print(f"📢 Notifying {len(self.node.peers)} peers about shutdown...")
            await self.network.broadcast_node_exit()

        print(f"👋 {self.node.name} is shutting down. Goodbye!")
        await asyncio.sleep(1)
        exit(0)

    async def start(self):
        """Start the node with web UI"""
        await self.network.start_server()

        # Start web server if enabled
        if self.enable_web:
            self.web_server = PyNetWebServer(self, port=self.web_port)
            web_started = await self.web_server.start()

            if web_started:
                print(f"🌐 Web UI: http://localhost:{self.web_server.actual_port}")
            else:
                print("⚠️  Web UI failed to start")
        else:
            print("🌐 Web UI: Disabled")

        # Start connection monitoring
        asyncio.create_task(self.network.check_peer_connections())

        print(f"🔒 Secure PyNet Node '{self.node.name}' started!")
        print(f"🆔 ID: {self.node.node_id}")
        print(f"📍 Node Address: {self.node.host}:{self.node.port}")
        if self.enable_web and self.web_server and self.web_server.actual_port:
            print(f"🌐 Web Interface: http://localhost:{self.web_server.actual_port}")
        print(f"🔑 Public Key: {self.node.get_public_key_pem()[:50]}...")
        print(f"💡 Type 'help' for commands, 'quit' to exit gracefully")

    async def add_peer(self, connection_string: str) -> bool:
        """Enhanced peer addition with security and discovery"""
        try:
            # Parse the connection string
            if '|' in connection_string:
                name_part, addr_part = connection_string.split('|', 1)
                peer_name = name_part.strip()
                peer_ip, peer_port = addr_part.split(':')
                peer_port = int(peer_port)
            else:
                peer_name = connection_string
                peer_ip, peer_port = connection_string.split(':')
                peer_port = int(peer_port)

            # Ping the peer to get their info
            temp_peer = Peer("unknown", "unknown", peer_ip, peer_port)
            response = await self.network.send_secure_message(temp_peer, 'ping', {})

            if response.get('status') == 'pong':
                peer_id = response['node_id']
                actual_peer_name = response.get('name', f"node-{peer_id[:8]}")

                # Create peer with public key
                peer = Peer(peer_id, peer_name, peer_ip, peer_port)
                if response.get('public_key'):
                    peer.public_key = response['public_key']
                    peer.public_key_obj = self.node.load_peer_public_key(response['public_key'])
                    peer.is_verified = True

                # Security check
                if not self.node.add_peer(peer):
                    return False

                print(f"✅ Added secure peer: {peer_name} (verified: {peer.is_verified})")

                # Broadcast node discovery to all other peers
                await self.network.broadcast_node_discovery(peer)

                return True
            else:
                print(f"❌ Secure handshake failed with {peer_name}")
                return False

        except Exception as e:
            print(f"❌ Error adding peer: {e}")
            return False

    async def disconnect_peer(self, peer_name: str):
        """Manually disconnect from a peer"""
        peer = self.node.get_peer_by_name(peer_name)
        if not peer:
            print(f"❌ Peer '{peer_name}' not found")
            return

        print(f"🔌 Disconnecting from {peer_name}...")

        # Notify the peer we're disconnecting (optional)
        try:
            await self.network.send_secure_message(peer, 'node_exit', {
                'exiting_node': {
                    'node_id': self.node.node_id,
                    'name': self.node.name,
                    'ip': self.node.host,
                    'port': self.node.port
                },
                'reason': 'manual_disconnect'
            })
        except Exception as e:
            print(f"💡 Could not notify {peer_name} about disconnect: {e}")

        # Notify other peers about this disconnection
        await self.network.broadcast_node_exit(peer)

        # Remove from our list
        self.node.remove_peer(peer.node_id)
        print(f"✅ Disconnected from {peer_name}")

    async def async_input(self, prompt: str) -> str:
        """Get user input asynchronously without using run_in_executor"""
        print(prompt, end='', flush=True)
        return await asyncio.get_event_loop().run_in_executor(None, input)

    async def handle_user_input(self):
        """CORRECTED CLI with proper command parsing and encryption"""
        while True:
            try:
                command_input = await self.async_input(f"pynet[{self.node.name}]# ")
                command = command_input.strip()

                if not command:
                    continue

                # === PUBLISH COMMANDS ===
                if command.startswith("publish "):
                    content = command[8:]
                    key = await self.content.publish_content(content)
                    print(f"✅ Published! Key: {key}")

                elif command.startswith("publish_encrypted "):
                    # Force encrypted publish
                    content = command[18:]
                    key = await self.content.publish_content(content, encrypt=True)
                    print(f"🔒 Encrypted content published! Key: {key}")

                elif command.startswith("publish_plain "):
                    # Force plaintext publish
                    content = command[14:]
                    key = await self.content.publish_content(content, encrypt=False)
                    print(f"📄 Plaintext content published! Key: {key}")

                # === RETRIEVE COMMAND ===
                elif command.startswith("retrieve "):
                    key = command[9:]
                    content = await self.content.retrieve_content(key)
                    if content:
                        print(f"📄 Content: {content}")
                    else:
                        print("❌ Content not found")

                # === CONNECT COMMAND ===
                elif command.startswith("connect "):
                    connection_str = command[8:]
                    await self.add_peer(connection_str)

                # === PRIVATE MESSAGE COMMANDS ===
                elif command.startswith("private_encrypted "):
                    # Force encrypted private message
                    parts = command[18:].split(' ', 1)
                    if len(parts) == 2:
                        target_name, message = parts[0], parts[1].strip('"\'')
                        await self.content.send_private_message(target_name, message, encrypted=True)
                    else:
                        print("❌ Usage: private_encrypted <nodename> \"<message>\"")

                elif command.startswith("private_plain "):
                    # Force plaintext private message
                    parts = command[14:].split(' ', 1)
                    if len(parts) == 2:
                        target_name, message = parts[0], parts[1].strip('"\'')
                        await self.content.send_private_message(target_name, message, encrypted=False)
                    else:
                        print("❌ Usage: private_plain <nodename> \"<message>\"")

                elif command.startswith("private "):
                    # Default private message (encrypted by default)
                    parts = command[8:].split(' ', 1)
                    if len(parts) == 2:
                        target_name, message = parts[0], parts[1].strip('"\'')
                        await self.content.send_private_message(target_name, message)
                    else:
                        print("❌ Usage: private <nodename> \"<message>\"")

                elif command.startswith("msg "):
                    # Shortcut for private message (encrypted by default)
                    parts = command[4:].split(' ', 1)
                    if len(parts) == 2:
                        target_name, message = parts[0], parts[1].strip('"\'')
                        await self.content.send_private_message(target_name, message)
                    else:
                        print("❌ Usage: msg <nodename> \"<message>\"")

                # === PEER MANAGEMENT ===
                elif command == "peers":
                    print(f"👥 Connected to {len(self.node.peers)} peers:")
                    for peer_name, peer in self.node.peers_by_name.items():
                        status = "🔒" if peer.is_verified else "⚠️"
                        print(f"   {status} {peer_name} at {peer.ip}:{peer.port}")

                # === ENCRYPTION MANAGEMENT ===
                elif command == "encryption_status":
                    status = self.content.get_encryption_status()
                    pm_status = "🔒 ON" if status['private_messages'] else "📩 OFF"
                    content_status = "🔒 ON" if status['published_content'] else "📄 OFF"
                    print(f"🔐 Encryption Settings:")
                    print(f"   Private Messages: {pm_status} (default: encrypted)")
                    print(f"   Published Content: {content_status} (default: plaintext)")

                elif command == "encrypt_private_on":
                    self.content.enable_private_message_encryption()

                elif command == "encrypt_private_off":
                    self.content.disable_private_message_encryption()

                elif command == "encrypt_content_on":
                    self.content.enable_content_encryption()

                elif command == "encrypt_content_off":
                    self.content.disable_content_encryption()

                # === SECURITY COMMANDS ===
                elif command == "whitelist":
                    if self.node.whitelist:
                        print(f"✅ Whitelisted nodes: {list(self.node.whitelist)}")
                    else:
                        print("ℹ️  No nodes in whitelist")

                elif command.startswith("whitelist add "):
                    node_name = command[14:].strip()
                    if node_name:
                        self.node.add_to_whitelist(node_name)
                    else:
                        print("❌ Usage: whitelist add <node_name>")

                elif command.startswith("blacklist add "):
                    node_name = command[14:].strip()
                    if node_name:
                        self.node.add_to_blacklist(node_name)
                    else:
                        print("❌ Usage: blacklist add <node_name>")

                elif command == "messages":
                    if self.node.private_messages:
                        print(f"💌 Private messages ({len(self.node.private_messages)}):")
                        for msg in self.node.private_messages[-10:]:
                            security = "🔒" if msg.get('secure') or msg.get('encrypted') else "📩"
                            print(f"   {security} From {msg['from']}: {msg['message']}")
                    else:
                        print("ℹ️  No private messages")

                elif command == "security":
                    print(f"🔒 Security Status:")
                    print(f"   Authentication Required: {self.node.require_authentication}")
                    print(f"   Whitelisted: {len(self.node.whitelist)} nodes")
                    print(f"   Blacklisted: {len(self.node.blacklist)} nodes")
                    print(f"   Verified Peers: {sum(1 for p in self.node.peers.values() if p.is_verified)}")
                    print(f"   Total Messages Sent: {self.node.message_counter}")

                elif command == "enable_auth":
                    self.node.require_authentication = True
                    print("🔒 Authentication enabled - only whitelisted nodes can connect")

                elif command == "disable_auth":
                    self.node.require_authentication = False
                    print("🔓 Authentication disabled")

                # === NETWORK COMMANDS ===
                elif command == "network_status":
                    self.show_network_status()

                elif command.startswith("disconnect "):
                    peer_name = command[11:].strip()
                    await self.disconnect_peer(peer_name)

                # === WEB UI COMMANDS ===
                elif command == "web_info":
                    if self.web_server and self.web_server.actual_port:
                        print(f"🌐 Web UI: http://localhost:{self.web_server.actual_port}")
                    else:
                        print("🌐 Web UI: Not running")

                # === INFO COMMAND ===
                elif command == "info":
                    print(f"🆔 Node Name: {self.node.name}")
                    print(f"🔑 Node ID: {self.node.node_id}")
                    print(f"📍 Address: {self.node.host}:{self.node.port}")
                    if self.web_server and self.web_server.actual_port:
                        print(f"🌐 Web UI Port: {self.web_server.actual_port}")
                    print(f"💾 Stored items: {len(self.node.data_store)}")
                    print(f"🔒 Encrypted items: {len(self.node.encrypted_data_store)}")
                    print(f"👥 Connected peers: {len(self.node.peers)}")
                    print(f"📨 Messages: {len(self.node.private_messages)}")

                # === EXIT COMMANDS ===
                elif command in ["quit", "exit", "q"]:
                    await self.graceful_shutdown()
                    break

                # === HELP COMMAND ===
                elif command in ["help", "?"]:
                    self.show_help()

                else:
                    print("❌ Unknown command. Type 'help' for available commands.")

            except Exception as e:
                print(f"❌ Error: {e}")

    def show_network_status(self):
        """Show detailed network status"""
        print(f"🌐 Network Status for {self.node.name}:")
        print(f"   📍 Address: {self.node.host}:{self.node.port}")
        print(f"   👥 Connected peers: {len(self.node.peers)}")

        if self.node.peers:
            print(f"   🔗 Active connections:")
            for peer_name, peer in self.node.peers_by_name.items():
                if peer.node_id in self.node.connection_time:
                    duration = time.time() - self.node.connection_time[peer.node_id]
                    status = "🔒" if peer.is_verified else "⚠️"
                    print(f"      {status} {peer_name} - {duration:.1f}s")

        print(f"   💾 Stored items: {len(self.node.data_store)}")
        print(f"   📨 Messages received: {len(self.node.private_messages)}")

    def show_help(self):
        """Show comprehensive help"""
        print("📖 PyNet Commands:")

        print("\n🔀 PROXY COMMANDS:")
        print("   set_proxy <proxy_url>              - Set default proxy for all connections")
        print("   set_peer_proxy <node> <proxy_url>  - Set proxy for specific node")
        print("   remove_peer_proxy <node>           - Remove proxy for node")
        print("   connect_proxy <node> <proxy_url>   - Connect using specific proxy")
        print("   show_proxies                       - Show proxy configuration")

        print("\n🔗 NETWORK COMMANDS:")
        print("   connect <name|ip:port>            - Connect to peer securely")
        print("   disconnect <node>                 - Disconnect from peer gracefully")
        print("   peers                             - List connected peers")
        print("   network_status                    - Show detailed network status")

        print("\n💬 MESSAGING COMMANDS:")
        print("   private <node> \"<msg>\"           - Send message (encrypted by default)")
        print("   private_plain <node> \"<msg>\"     - Send unencrypted message")
        print("   private_encrypted <node> \"<msg>\" - Force encrypted message")
        print("   msg <node> \"<msg>\"               - Short for private")
        print("   messages                          - Show recent messages")

        print("\n📄 CONTENT COMMANDS:")
        print("   publish \"<text>\"                 - Publish content (plaintext by default)")
        print("   publish_encrypted \"<text>\"       - Force encrypted publish")
        print("   publish_plain \"<text>\"           - Force plaintext publish")
        print("   retrieve <key>                    - Retrieve content by key")

        print("\n🔐 ENCRYPTION COMMANDS:")
        print("   encryption_status                 - Show encryption settings")
        print("   encrypt_private_on/off            - Toggle private message encryption")
        print("   encrypt_content_on/off            - Toggle content encryption")
        print("   test_encryption <node>            - Test encryption with node")
        print("   show_keys                         - Show available public keys")

        print("\n🔒 SECURITY COMMANDS:")
        print("   whitelist                         - Show whitelisted nodes")
        print("   whitelist add <node>              - Add node to whitelist")
        print("   blacklist add <node>              - Add node to blacklist")
        print("   enable_auth                       - Enable authentication")
        print("   disable_auth                      - Disable authentication")
        print("   security                          - Show security status")

        print("\n🌐 WEB UI COMMANDS:")
        print("   web_info                          - Show web UI information")

        print("\nℹ️  INFO COMMANDS:")
        print("   info                              - Node information")
        print("   help                              - This help message")
        print("   quit                              - Exit gracefully")

        print("\n💡 DEFAULTS:")
        print("   Private messages: 🔒 Encrypted by default")
        print("   Published content: 📄 Plaintext by default")


async def main():
    parser = argparse.ArgumentParser(description='Secure PyNet Node')
    parser.add_argument('--host', default='localhost', help='Host to bind to for node')
    parser.add_argument('--port', type=int, default=0, help='Port for node (0 = auto)')
    parser.add_argument('--name', help='Name for this node')
    parser.add_argument('--web-port', type=int, default=0, help='Port for web UI (0 = auto)')
    parser.add_argument('--no-web', action='store_true', help='Disable web UI')
    parser.add_argument('--secure', action='store_true', help='Enable security features')

    args = parser.parse_args()

    pynet = PyNet(
        host=args.host,
        port=args.port,
        name=args.name,
        web_port=args.web_port,
        enable_web=not args.no_web
    )

    if args.secure:
        pynet.node.require_authentication = True
        print("🔒 Security features enabled")

    await pynet.start()

    # Start CLI interface
    await pynet.handle_user_input()


if __name__ == "__main__":
    asyncio.run(main())

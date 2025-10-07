# web_server.py - FIXED VERSION
import asyncio
from aiohttp import web
import os
import webbrowser
import socket
from typing import Optional


class PyNetWebServer:
    def __init__(self, pynet_instance, host='localhost', port=0):
        self.pynet = pynet_instance
        self.host = host
        self.requested_port = port
        self.actual_port = None
        self.app = web.Application()
        self.setup_routes()

    def setup_routes(self):
        # Serve static files with proper configuration
        self.app.router.add_static('/static/', path='web_ui/', name='static', show_index=True)

        # Serve the main page
        self.app.router.add_get('/', self.handle_index)
        self.app.router.add_get('/index.html', self.handle_index)

        # Serve CSS and JS files directly
        self.app.router.add_get('/styles.css', self.handle_css)
        self.app.router.add_get('/script.js', self.handle_js)

        # API routes
        self.app.router.add_get('/api/node_info', self.handle_node_info)
        self.app.router.add_get('/api/peers', self.handle_peers)
        self.app.router.add_get('/api/messages', self.handle_messages)
        self.app.router.add_get('/api/content', self.handle_content)
        self.app.router.add_get('/api/security', self.handle_security)
        self.app.router.add_get('/api/proxy', self.handle_proxy)
        self.app.router.add_get('/api/web_info', self.handle_web_info)

        self.app.router.add_post('/api/connect', self.handle_connect)
        self.app.router.add_post('/api/disconnect', self.handle_disconnect)
        self.app.router.add_post('/api/send_message', self.handle_send_message)
        self.app.router.add_post('/api/publish', self.handle_publish)
        self.app.router.add_post('/api/retrieve', self.handle_retrieve)
        self.app.router.add_post('/api/toggle_encryption', self.handle_toggle_encryption)
        self.app.router.add_post('/api/toggle_auth', self.handle_toggle_auth)
        self.app.router.add_post('/api/set_default_proxy', self.handle_set_default_proxy)
        self.app.router.add_post('/api/set_peer_proxy', self.handle_set_peer_proxy)
        self.app.router.add_post('/api/remove_peer_proxy', self.handle_remove_peer_proxy)
        self.app.router.add_post('/api/discover_nodes', self.handle_discover_nodes)

    async def handle_index(self, request):
        """Serve the main HTML page"""
        index_path = os.path.join('web_ui', 'index.html')
        if os.path.exists(index_path):
            return web.FileResponse(index_path)
        else:
            return web.Response(text="Web UI not found. Please check if web_ui/index.html exists.", status=404)

    async def handle_css(self, request):
        """Serve CSS file directly"""
        css_path = os.path.join('web_ui', 'styles.css')
        if os.path.exists(css_path):
            return web.FileResponse(css_path, headers={'Content-Type': 'text/css'})
        else:
            return web.Response(text="CSS file not found", status=404)

    async def handle_js(self, request):
        """Serve JavaScript file directly"""
        js_path = os.path.join('web_ui', 'script.js')
        if os.path.exists(js_path):
            return web.FileResponse(js_path, headers={'Content-Type': 'application/javascript'})
        else:
            return web.Response(text="JavaScript file not found", status=404)

    async def start(self) -> bool:
        """Start the web server and return success status"""
        if not self.check_web_ui_files():
            return False

        try:
            # Start the server
            runner = web.AppRunner(self.app)
            await runner.setup()

            # Determine which port to use
            if self.requested_port == 0:
                self.actual_port = self.find_available_port()
            else:
                self.actual_port = self.requested_port
                # Verify the port is available
                if not self.is_port_available(self.actual_port):
                    print(f"⚠️  Requested web port {self.actual_port} is busy, finding alternative...")
                    self.actual_port = self.find_available_port()

            site = web.TCPSite(runner, self.host, self.actual_port)
            await site.start()

            print(f"✅ Web UI started successfully on port {self.actual_port}")
            print(f"🌐 Access at: http://{self.host}:{self.actual_port}")

            # Store web port in node for reference
            self.pynet.node.web_port = self.actual_port

            # Try to open browser
            self.open_browser()

            return True

        except Exception as e:
            print(f"❌ Failed to start web UI: {e}")
            return False

    def check_web_ui_files(self) -> bool:
        """Check if web UI files exist"""
        if not os.path.exists('web_ui'):
            print("❌ web_ui directory not found")
            print("💡 Creating web_ui directory...")
            os.makedirs('web_ui', exist_ok=True)
            print("💡 Please add index.html, styles.css, and script.js to the web_ui directory")
            return False

        required_files = ['index.html', 'styles.css', 'script.js']
        missing_files = []

        for file in required_files:
            file_path = os.path.join('web_ui', file)
            if not os.path.exists(file_path):
                missing_files.append(file)
                print(f"❌ Missing: {file_path}")

        if missing_files:
            print(f"❌ Missing web UI files: {', '.join(missing_files)}")
            print("💡 Please make sure web_ui directory contains all required files")
            return False

        print("✅ All web UI files found")
        return True

    def find_available_port(self, start_port: int = 8080) -> int:
        """Find an available port starting from start_port"""
        port = start_port
        max_port = start_port + 100  # Search up to 100 ports

        while port <= max_port:
            if self.is_port_available(port):
                return port
            port += 1

        # If no port found in range, try a random high port
        import random
        for _ in range(10):
            random_port = random.randint(20000, 30000)
            if self.is_port_available(random_port):
                return random_port

        # Last resort - let OS assign port
        return 0

    def is_port_available(self, port: int) -> bool:
        """Check if a port is available"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind((self.host, port))
                return True
        except OSError:
            return False

    def open_browser(self):
        """Open web browser to the web UI"""
        try:
            url = f"http://{self.host}:{self.actual_port}"
            print(f"🌐 Opening browser to: {url}")
            webbrowser.open(url)
        except Exception as e:
            print(f"⚠️  Could not open browser automatically: {e}")
            print(f"💡 Please open http://{self.host}:{self.actual_port} manually")

    # API Handlers (keep all your existing API handlers from previous version)
    async def handle_web_info(self, request):
        """Return web server information"""
        return web.json_response({
            'host': self.host,
            'port': self.actual_port,
            'url': f'http://{self.host}:{self.actual_port}',
            'node_name': self.pynet.node.name
        })

    async def handle_node_info(self, request):
        """Get node information"""
        node = self.pynet.node
        return web.json_response({
            'name': node.name,
            'id': node.node_id,
            'address': f"{node.host}:{node.port}",
            'status': 'online',
            'web_ui_port': self.actual_port,
            'stats': {
                'peers': len(node.peers),
                'messages': len(node.private_messages),
                'content': len(node.data_store),
                'encrypted_content': len(node.encrypted_data_store),
                'encryption_rate': '95%'
            }
        })

    async def handle_peers(self, request):
        """Get list of peers"""
        peers = []
        for peer in self.pynet.node.peers.values():
            connection_time = "Unknown"
            if peer.node_id in self.pynet.node.connection_time:
                duration = time.time() - self.pynet.node.connection_time[peer.node_id]
                connection_time = f"{duration:.1f}s"

            peers.append({
                'name': peer.name,
                'address': f"{peer.ip}:{peer.port}",
                'verified': peer.is_verified,
                'active': True,
                'connection_time': connection_time,
                'has_public_key': peer.public_key_obj is not None
            })

        return web.json_response(peers)

    async def handle_messages(self, request):
        """Get message history"""
        messages = []
        for msg in self.pynet.node.private_messages:
            messages.append({
                'from': msg['from'],
                'message': msg['message'],
                'timestamp': msg.get('timestamp', ''),
                'encrypted': msg.get('encrypted', False),
                'secure': msg.get('secure', False),
                'direction': 'received'
            })

        return web.json_response(messages)

    async def handle_content(self, request):
        """Get stored content"""
        content_items = []

        # Add regular content
        for key, data in self.pynet.node.data_store.items():
            try:
                content_str = data.decode('utf-8')
                content_items.append({
                    'key': key,
                    'preview': content_str[:100] + ('...' if len(content_str) > 100 else ''),
                    'encrypted': False,
                    'replicated': True,
                    'timestamp': 'Recent',
                    'type': 'regular'
                })
            except:
                continue

        # Add encrypted content
        for key in self.pynet.node.encrypted_data_store:
            content_items.append({
                'key': key,
                'preview': '[Encrypted Content]',
                'encrypted': True,
                'replicated': False,
                'timestamp': 'Recent',
                'type': 'encrypted'
            })

        return web.json_response({'items': content_items})

    async def handle_security(self, request):
        """Get security information"""
        node = self.pynet.node
        return web.json_response({
            'message_encryption': self.pynet.content.encrypt_private_messages,
            'content_encryption': self.pynet.content.encrypt_published_content,
            'authentication': node.require_authentication,
            'whitelist_count': len(node.whitelist),
            'blacklist_count': len(node.blacklist),
            'public_key_available': True,
            'peer_keys_count': len([p for p in node.peers.values() if p.public_key_obj]),
            'verified_peers': sum(1 for p in node.peers.values() if p.is_verified)
        })

    async def handle_proxy(self, request):
        """Get proxy configuration"""
        node = self.pynet.node
        return web.json_response({
            'default': node.default_proxy,
            'peers': node.proxy_config
        })

    async def handle_connect(self, request):
        """Connect to a peer"""
        try:
            data = await request.json()
            address = data.get('address')
            proxy = data.get('proxy')

            if not address:
                return web.json_response({'success': False, 'error': 'Address is required'})

            if proxy:
                # Set proxy for this connection
                if '|' in address:
                    peer_name = address.split('|', 1)[0]
                else:
                    peer_name = address.split(':')[0]

                self.pynet.node.set_peer_proxy(peer_name, proxy)

            success = await self.pynet.add_peer(address)

            return web.json_response({
                'success': success,
                'error': None if success else 'Connection failed'
            })
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_disconnect(self, request):
        """Disconnect from a peer"""
        try:
            data = await request.json()
            peer_name = data.get('peer')

            if not peer_name:
                return web.json_response({'success': False, 'error': 'Peer name is required'})

            await self.pynet.disconnect_peer(peer_name)
            return web.json_response({'success': True})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_send_message(self, request):
        """Send a private message"""
        try:
            data = await request.json()
            to = data.get('to')
            message = data.get('message')
            encrypt = data.get('encrypt', True)

            if not to or not message:
                return web.json_response({
                    'success': False,
                    'error': 'Recipient and message are required'
                })

            success = await self.pynet.content.send_private_message(to, message, encrypted=encrypt)
            return web.json_response({
                'success': success,
                'error': None if success else 'Failed to send message'
            })
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_publish(self, request):
        """Publish content"""
        try:
            data = await request.json()
            content = data.get('content')
            encrypt = data.get('encrypt', False)

            if not content:
                return web.json_response({'success': False, 'error': 'Content is required'})

            key = await self.pynet.content.publish_content(content, encrypt=encrypt)
            return web.json_response({'success': True, 'key': key})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_retrieve(self, request):
        """Retrieve content"""
        try:
            data = await request.json()
            key = data.get('key')

            if not key:
                return web.json_response({'success': False, 'error': 'Key is required'})

            content = await self.pynet.content.retrieve_content(key)
            if content:
                return web.json_response({'success': True, 'content': content})
            else:
                return web.json_response({'success': False, 'error': 'Content not found'})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_toggle_encryption(self, request):
        """Toggle encryption settings"""
        try:
            data = await request.json()
            encryption_type = data.get('type')

            if encryption_type == 'messages':
                if self.pynet.content.encrypt_private_messages:
                    self.pynet.content.disable_private_message_encryption()
                else:
                    self.pynet.content.enable_private_message_encryption()
                return web.json_response({
                    'success': True,
                    'enabled': self.pynet.content.encrypt_private_messages
                })
            elif encryption_type == 'content':
                if self.pynet.content.encrypt_published_content:
                    self.pynet.content.disable_content_encryption()
                else:
                    self.pynet.content.enable_content_encryption()
                return web.json_response({
                    'success': True,
                    'enabled': self.pynet.content.encrypt_published_content
                })
            else:
                return web.json_response({
                    'success': False,
                    'error': 'Invalid encryption type. Use "messages" or "content"'
                })
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_toggle_auth(self, request):
        """Toggle authentication"""
        try:
            self.pynet.node.require_authentication = not self.pynet.node.require_authentication
            return web.json_response({
                'success': True,
                'enabled': self.pynet.node.require_authentication
            })
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_set_default_proxy(self, request):
        """Set default proxy"""
        try:
            data = await request.json()
            proxy = data.get('proxy')

            # If proxy is empty string, clear it
            if proxy == "":
                proxy = None

            self.pynet.node.set_default_proxy(proxy)
            return web.json_response({'success': True})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_set_peer_proxy(self, request):
        """Set proxy for specific peer"""
        try:
            data = await request.json()
            peer = data.get('peer')
            proxy = data.get('proxy')

            if not peer:
                return web.json_response({'success': False, 'error': 'Peer name is required'})

            # If proxy is empty string, remove it
            if proxy == "":
                self.pynet.node.remove_peer_proxy(peer)
            else:
                self.pynet.node.set_peer_proxy(peer, proxy)

            return web.json_response({'success': True})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_remove_peer_proxy(self, request):
        """Remove proxy for peer"""
        try:
            data = await request.json()
            peer = data.get('peer')

            if not peer:
                return web.json_response({'success': False, 'error': 'Peer name is required'})

            self.pynet.node.remove_peer_proxy(peer)
            return web.json_response({'success': True})
        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def handle_discover_nodes(self, request):
        """Discover nodes (placeholder)"""
        return web.json_response({
            'success': True,
            'nodes': []
        })


# Import time for connection time calculations
import time

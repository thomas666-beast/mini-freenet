# mini-freenet - Secure Decentralized Peer-to-Peer Network

A secure, decentralized peer-to-peer network inspired by Freenet, built in Python with end-to-end encryption, automatic node discovery, and proxy support.

# 🌟 Features

## 🔒 Security & Encryption

* <b>End-to-End Encryption</b> - RSA-based encryption for all private messages
* <b>Digital Signatures</b> - Verify message authenticity
* <b>Automatic Key Exchange</b> - Public keys exchanged during connection
* <b>Whitelist/Blacklist</b> - Control which nodes can connect
* <b>Authentication</b> - Optional node authentication requirement

## 🌐 Network Features

* <b>Distributed Hash Table (DHT)</b> - Efficient content routing and storage
* <b>Automatic Node Discovery</b> - Get notified when new nodes join
* <b>Graceful Exit Notifications</b> - Peers are notified when nodes disconnect
* <b>Connection Monitoring</b> - Automatic detection of disconnected peers
* <b>Proxy Support</b> - Connect through HTTP, HTTPS, or SOCKS5 proxies

## 💬 Communication

* <b>Private Messaging</b> - Encrypted direct messages between nodes
* <b>Content Publishing</b> - Share content across the network
* <b>Broadcast Messages</b> - Notify all peers about important events
* <b>Message History</b> - View recent private messages

## ⚡ Performance & Reliability

* <b>Asynchronous Design</b> - Built on asyncio for high performance
* <b>Fault Tolerance</b> - Automatic reconnection and peer management
* <b>Content Replication</b> - Data stored across multiple nodes
* <b>Connection Tracking</b> - Monitor connection duration and status

## 📊 Dashboard

* Live Statistics - Real-time network metrics
* Activity Feed - Recent network events and actions
* Quick Actions - One-click access to common operations
* System Status - Node health and connection information

## 🚀 Quick Start
### Installation
 ### 1. Clone the repository

```bash
git clone git@github.com:thomas666-beast/mini-freenet.git
cd mini-freenet
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start your first node
```bash
python main.py --name "alice" --port 8001
```

### Web-UI

```bash
# Start node with web UI (auto-assigns port)
python main.py --name "alice"

# Start with specific web UI port
python main.py --name "bob" --web-port 8080

# Start without web UI
python main.py --name "charlie" --no-web
```

### Basic Usage

### 1. Start two nodes in separate terminals:

```bash
# Terminal 1
python main.py --name "alice" --port 8001

# Terminal 2  
python main.py --name "bob" --port 8002
```

### 2. Connect the nodes:

```bash
# In bob's terminal
connect alice|localhost:8001
```

### 3. Send encrypted messages:

```bash
# In bob's terminal
private alice "Hello Alice! This is encrypted! 🔒"

# In alice's terminal (automatically appears)
📩 🔒 PRIVATE MESSAGE from bob: Hello Alice! This is encrypted! 🔒
```

### 4. Publish content:

```bash
publish "This is a public message to the network!"
# Returns: ✅ Published! Key: abc123...

retrieve abc123...
# Returns: 📄 Content: This is a public message to the network!
```

## 📖 Command Reference
### 🔀 Proxy Commands

| Command                     | Description                 | Example                                    |
|-----------------------------|-----------------------------|--------------------------------------------|
| set_proxy <url>             | Set default proxy           | set_proxy http://proxy:8080                |
| set_peer_proxy <node> <url> | Set proxy for specific node | set_peer_proxy bob socks5://127.0.0.1:9050 |
| remove_peer_proxy <node>    | Remove proxy for node       | remove_peer_proxy bob                      |
| connect_proxy <node> <url>  | Connect using proxy         | connect_proxy alice http://proxy:3128      |
| show_proxies                | Show proxy configuration    | show_proxies                               |

### 🔗 Network Commands

| Command                   | Description          | Example                          |
|---------------------------|----------------------|----------------------------------|
| `connect <node\|ip:port>` | Connect to peer      | `connect alice\|localhost:8001`  |
| `disconnect <node>`       | Disconnect from peer | `disconnect bob`                 |
| `peers    `               | List connected peers | `peers`                          |
| `network_status`          | Show network status  | `network_status`                 |

### 💬 Messaging Commands
| Command                        | Description               | Example                      |
|--------------------------------|---------------------------|------------------------------|
| `private <node> "<msg>"`       | Send encrypted message    | `private alice "Hello!"`     |
| `private_plain <node> "<msg>"` | Send unencrypted message  | `private_plain bob "Hi!"`    |
| `msg <node> "<msg>"`           | Short for private         | `msg alice "Quick msg"`      |
| `send_secret <node> "<msg>"`   | Force encrypted message   | `send_secret bob "Secret!"`  |
| `messages`                     | Show message history      | `messages`                   |

### 📄 Content Commands
| Command                      | Description        | Example                      |
|------------------------------|--------------------|------------------------------|
| `publish "<text>"`           | Publish content    | `publish "Hello World"`      |
| `publish_encrypted "<text>"` | Encrypted publish  | `publish_encrypted "Secret"` |
| `publish_plain "<text>"`     | Plaintext publish  | `publish_plain "Public"`     |
| `retrieve <key>`             | Retrieve content   | `retrieve abc123`            |

### 🔐 Encryption Commands
| Command                  | Description                 | Example                  |
|--------------------------|-----------------------------|--------------------------|
| `encryption_status`      | Show encryption settings    | `encryption_status`      |
| `encrypt_private_on/off` | Toggle message encryption   | `encrypt_private_on`     |
| `encrypt_content_on/off` | Toggle content encryption   | `encrypt_content_on`     |
| `test_encryption <node>` | Test encryption with node   | `test_encryption` alice  |
| `show_keys`              | Show available public keys  | `show_keys`              |

### 🔒 Security Commands
| Command                    | Description            | Example               |
|----------------------------|------------------------|-----------------------|
| `whitelist`                | Show whitelisted nodes | `whitelist`           |
| `whitelist add <node>`     | Add node to whitelist  | `whitelist add alice` |
| `blacklist add <node> `    | Add node to blacklist  | `blacklist add eve`   |
| `enable_auth/disable_auth` | Toggle authentication  | enable_auth           |
| `security`                 | Show security status   | security              |

### ℹ️ Info Commands
| Command     | Description       |
|-------------|-------------------|
| `info`      | Node information  |
| `help`      | Show help message |
| `quit`      | Exit gracefully   |


## 🛠️ Advanced Usage

### Proxy Configuration Examples
### HTTP Proxy:

```bash
set_proxy http://corporate-proxy:8080
connect external_node|203.0.113.50:8001
```

### SOCKS5 Proxy (Tor):

```bash
set_proxy socks5://127.0.0.1:9050
connect tor_node|onionaddress.onion:8002
```

### Different Proxies for Different Peers:
```bash
set_peer_proxy internal_node http://internal-proxy:8080
set_peer_proxy external_node http://external-proxy:3128
connect internal_node|192.168.1.100:8001
connect external_node|203.0.113.50:8002
```

### Security Setup

#### 1. Enable Authentication:
```bash
whitelist add alice
whitelist add bob
enable_auth
security
```

#### 2. Test Encryption:
```bash
test_encryption alice
show_keys
```

### Network Monitoring

```bash
network_status
# Output:
# 🌐 Network Status for alice:
#    📍 Address: localhost:8001
#    👥 Connected peers: 2
#    🔗 Active connections:
#       🔒 bob - 125.3s
#       🔒 charlie - 89.7s
```

## 🏗️ Architecture

### Core Components

```text
PyNet Network
├── Node Management
│   ├── Peer Discovery
│   ├️── Connection Handling
│   └── Proxy Support
├── Security Layer
│   ├── RSA Encryption
│   ├── Digital Signatures
│   └── Key Exchange
├── Distributed Storage
│   ├── Content Hash Keys (CHK)
│   ├── Data Replication
│   └── DHT Routing
└── Communication
    ├── Private Messaging
    ├── Content Publishing
    └── Broadcast Notifications
```

### Message Flow

1. <b>Connection:</b> Nodes exchange public keys during handshake
2. <b>Encryption:</b> Messages encrypted with recipient's public key
3. <b>Routing:</b> DHT finds optimal path through the network
4. <b>Delivery:</b> Recipient decrypts with private key
5. <b>Verification:</b> Digital signatures ensure message integrity

## 🔧 Development

### File Structure

```text
mini-freenet/
├── main.py              # Main application & CLI
├── node.py              # Node and Peer classes
├── network.py           # Network layer & HTTP handlers
├── content.py           # Content management & encryption
├── dht.py               # Distributed Hash Table
└── requirements.txt     # Dependencies
```

### Adding New Features

1. <b>New Commands:</b> Add to `handle_user_input()` in `main.py`
2. <b>Network Features:</b> `Extend NetworkLayer` in `network.py`
3. <b>Encryption:</b> Enhance `ContentManager` in `content.py`
4. <b>Protocol:</b> Modify message handlers in `network.py`

### Dependencies

```text
aiohttp
cryptography
asyncio
```

## 📄 License
This project is open source and available under the MIT License.

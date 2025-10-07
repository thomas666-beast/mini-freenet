// Lightweight PyNet Web UI
class PyNetWebUI {
    constructor() {
        this.apiBase = '/api';
        this.currentPeer = null;
        this.peers = [];
        this.messages = [];
        this.conversations = new Map();
        this.maxMessages = 100;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.loadInitialData();
        this.startPeriodicUpdates();
    }

    setupEventListeners() {
        // Tab navigation
        document.querySelectorAll('.nav-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                this.switchTab(item.dataset.tab);
            });
        });

        // Modal handling
        document.querySelectorAll('.close-modal').forEach(btn => {
            btn.addEventListener('click', () => this.closeModals());
        });

        // Quick actions
        document.querySelectorAll('.action-card').forEach(btn => {
            btn.addEventListener('click', () => {
                const action = btn.dataset.action;
                this.handleQuickAction(action);
            });
        });

        // Buttons
        document.getElementById('quickConnect').addEventListener('click', () => this.showConnectModal());
        document.getElementById('connectNodeBtn').addEventListener('click', () => this.showConnectModal());
        document.getElementById('newMessageBtn').addEventListener('click', () => this.showMessageModal());
        document.getElementById('startChatBtn').addEventListener('click', () => this.showMessageModal());
        document.getElementById('publishContentBtn').addEventListener('click', () => this.showPublishModal());

        // Message functionality
        document.getElementById('sendMessageBtn').addEventListener('click', () => this.sendQuickMessage());
        document.getElementById('confirmSend').addEventListener('click', () => this.sendMessage());
        document.getElementById('clearMessagesBtn').addEventListener('click', () => this.clearOldMessages());

        // Form submissions
        document.getElementById('confirmConnect').addEventListener('click', () => this.connectToPeer());
        document.getElementById('confirmPublish').addEventListener('click', () => this.publishContent());

        // Message input handling
        const messageInput = document.getElementById('messageInput');
        messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendQuickMessage();
            }
        });

        // Close modals on background click
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) this.closeModals();
            });
        });
    }

    async loadInitialData() {
        try {
            const [nodeInfo, peers, messages] = await Promise.all([
                this.apiCall('node_info'),
                this.apiCall('peers'),
                this.apiCall('messages')
            ]);

            this.updateNodeInfo(nodeInfo);
            this.updatePeersList(peers);
            this.updateMessages(messages);
            this.updateDashboard();
        } catch (error) {
            console.error('Failed to load initial data:', error);
            this.showError('Failed to connect to PyNet node');
        }
    }

    async loadTabData(tabName) {
        switch (tabName) {
            case 'network':
                const peers = await this.apiCall('peers');
                this.updatePeersList(peers);
                break;
            case 'messages':
                await this.loadMessages();
                break;
            case 'content':
                const content = await this.apiCall('content');
                this.updateContentList(content);
                break;
            case 'security':
                const security = await this.apiCall('security');
                this.updateSecurityInfo(security);
                break;
        }
    }

    async loadMessages() {
        try {
            const messages = await this.apiCall('messages');
            this.updateMessages(messages);
        } catch (error) {
            this.showError('Failed to load messages');
        }
    }

    switchTab(tabName) {
        // Update navigation
        document.querySelectorAll('.nav-item').forEach(item => {
            item.classList.remove('active');
        });
        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

        // Update content
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        document.getElementById(tabName).classList.add('active');

        // Load tab-specific data
        this.loadTabData(tabName);
    }

    async apiCall(endpoint, data = null) {
        const url = `${this.apiBase}/${endpoint}`;
        const options = {
            method: data ? 'POST' : 'GET',
            headers: {
                'Content-Type': 'application/json',
            },
        };

        if (data) {
            options.body = JSON.stringify(data);
        }

        const response = await fetch(url, options);
        if (!response.ok) {
            throw new Error(`API call failed: ${response.statusText}`);
        }

        return await response.json();
    }

    updateNodeInfo(nodeInfo) {
        document.getElementById('nodeName').textContent = nodeInfo.name || 'Unknown';

        if (nodeInfo.stats) {
            document.getElementById('statsPeers').textContent = nodeInfo.stats.peers || 0;
            document.getElementById('statsMessages').textContent = nodeInfo.stats.messages || 0;
            document.getElementById('statsContent').textContent = nodeInfo.stats.content || 0;
        }
    }

    updatePeersList(peers) {
        this.peers = peers;
        const nodesList = document.getElementById('nodesList');
        const messageTo = document.getElementById('messageTo');

        // Clear existing options
        nodesList.innerHTML = '';
        messageTo.innerHTML = '<option value="">Select a node...</option>';

        // Update counts
        document.getElementById('peerCount').textContent = peers.length;
        document.getElementById('totalNodes').textContent = peers.length;
        document.getElementById('verifiedNodes').textContent = peers.filter(p => p.verified).length;

        peers.forEach(peer => {
            // Add to nodes list
            const nodeElement = this.createNodeElement(peer);
            nodesList.appendChild(nodeElement);

            // Add to message dropdown
            const option = document.createElement('option');
            option.value = peer.name;
            option.textContent = `${peer.name} (${peer.address})`;
            messageTo.appendChild(option);
        });

        if (peers.length === 0) {
            nodesList.innerHTML = `
                <div style="padding: 40px; text-align: center; color: var(--text-light);">
                    <i class="fas fa-network-wired" style="font-size: 32px; margin-bottom: 12px;"></i>
                    <p>No nodes connected</p>
                </div>
            `;
        }
    }

    createNodeElement(peer) {
        const div = document.createElement('div');
        div.className = 'node-item';
        div.innerHTML = `
            <div class="node-info">
                <div class="node-avatar">
                    ${peer.name.charAt(0).toUpperCase()}
                </div>
                <div class="node-details">
                    <h4>${peer.name}</h4>
                    <p>${peer.address}</p>
                </div>
            </div>
            <div class="node-actions">
                <button class="btn btn-sm" onclick="pynetUI.startChatWith('${peer.name}')">
                    <i class="fas fa-comment"></i>
                </button>
            </div>
        `;
        return div;
    }

    updateMessages(messages) {
        this.messages = messages;

        // Auto-cleanup if we have too many messages
        if (messages.length > this.maxMessages) {
            this.cleanupOldMessages();
            return;
        }

        // Group messages by peer
        this.conversations = this.groupMessagesByPeer(messages);

        // Update message count
        document.getElementById('messageCount').textContent = messages.length;
        document.getElementById('statsMessages').textContent = messages.length;

        // Update conversations list
        this.updateConversationsList();

        // If we have a current peer selected, update their messages
        if (this.currentPeer) {
            this.showPeerMessages(this.currentPeer);
        }
    }

    groupMessagesByPeer(messages) {
        const groups = new Map();

        messages.forEach(message => {
            const peer = message.from;
            if (!groups.has(peer)) {
                groups.set(peer, []);
            }
            groups.get(peer).push(message);
        });

        // Sort messages in each group by timestamp
        groups.forEach((messages, peer) => {
            messages.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
        });

        return groups;
    }

    updateConversationsList() {
        const conversationsList = document.getElementById('conversationsList');
        conversationsList.innerHTML = '';

        if (this.conversations.size === 0) {
            conversationsList.innerHTML = `
                <div style="padding: 40px; text-align: center; color: var(--text-light);">
                    <i class="fas fa-comments" style="font-size: 32px; margin-bottom: 12px;"></i>
                    <p>No conversations yet</p>
                </div>
            `;
            return;
        }

        this.conversations.forEach((messages, peerName) => {
            const lastMessage = messages[messages.length - 1];
            const conversationElement = this.createConversationElement(peerName, lastMessage);
            conversationsList.appendChild(conversationElement);
        });
    }

    createConversationElement(peerName, lastMessage) {
        const div = document.createElement('div');
        div.className = `conversation-item ${this.currentPeer === peerName ? 'active' : ''}`;
        div.addEventListener('click', () => this.selectConversation(peerName));

        const time = this.formatTime(lastMessage.timestamp);
        const preview = lastMessage.message.length > 30 ?
            lastMessage.message.substring(0, 30) + '...' : lastMessage.message;

        div.innerHTML = `
            <div class="conversation-header">
                <span class="conversation-name">${peerName}</span>
                <span class="conversation-time">${time}</span>
            </div>
            <div class="conversation-preview">
                ${lastMessage.encrypted ? '🔒 ' : ''}${preview}
            </div>
        `;
        return div;
    }

    selectConversation(peerName) {
        this.currentPeer = peerName;

        // Update UI
        document.querySelectorAll('.conversation-item').forEach(item => {
            item.classList.remove('active');
        });
        event.currentTarget.classList.add('active');

        // Update chat header
        document.getElementById('chatHeader').innerHTML = `
            <div class="chat-info">
                <i class="fas fa-user"></i>
                <div>
                    <h4>${peerName}</h4>
                    <p>Secure encrypted chat</p>
                </div>
            </div>
        `;

        // Show messages and input
        document.getElementById('noMessages').style.display = 'none';
        document.getElementById('messagesView').style.display = 'flex';
        document.getElementById('messageInputContainer').style.display = 'block';

        // Show messages for this peer
        this.showPeerMessages(peerName);
    }

    startChatWith(peerName) {
        this.switchTab('messages');
        // Find and click the conversation item
        const conversationItem = Array.from(document.querySelectorAll('.conversation-item'))
            .find(item => item.querySelector('.conversation-name').textContent === peerName);
        if (conversationItem) {
            conversationItem.click();
        } else {
            // If no conversation exists, create one and send a message
            this.currentPeer = peerName;
            this.showMessageModal();
        }
    }

    showPeerMessages(peerName) {
        const messagesList = document.getElementById('messagesList');
        const peerMessages = this.conversations.get(peerName) || [];

        messagesList.innerHTML = '';

        if (peerMessages.length === 0) {
            messagesList.innerHTML = `
                <div style="text-align: center; padding: 40px; color: var(--text-light);">
                    <i class="fas fa-comments" style="font-size: 24px; margin-bottom: 12px;"></i>
                    <p>No messages yet. Start the conversation!</p>
                </div>
            `;
            return;
        }

        peerMessages.forEach(message => {
            const messageElement = this.createMessageElement(message);
            messagesList.appendChild(messageElement);
        });

        // Scroll to bottom
        messagesList.scrollTop = messagesList.scrollHeight;
    }

    createMessageElement(message) {
        const div = document.createElement('div');
        const isSent = message.direction === 'sent';
        div.className = `message ${isSent ? 'sent' : 'received'}`;

        const time = this.formatTime(message.timestamp);

        div.innerHTML = `
            <div class="message-header">
                <span class="message-sender">${isSent ? 'You' : message.from}</span>
                <span class="message-time">${time}</span>
            </div>
            <div class="message-content">
                ${message.encrypted ? '🔒 ' : ''}${message.message}
            </div>
        `;
        return div;
    }

    async sendQuickMessage() {
        const input = document.getElementById('messageInput');
        const message = input.value.trim();
        const encrypt = document.getElementById('encryptMessage').checked;

        if (!this.currentPeer || !message) {
            this.showError('Select a conversation and enter a message');
            return;
        }

        try {
            const result = await this.apiCall('send_message', {
                to: this.currentPeer,
                message,
                encrypt
            });

            if (result.success) {
                input.value = '';

                // Add message to UI immediately
                this.addMessageToUI({
                    from: 'You',
                    message,
                    timestamp: new Date().toISOString(),
                    encrypted: encrypt,
                    direction: 'sent'
                });

                this.showSuccess('Message sent');

                // Reload messages to get any response
                setTimeout(() => this.loadMessages(), 1000);
            } else {
                this.showError('Failed to send message');
            }
        } catch (error) {
            this.showError('Failed to send message');
        }
    }

    addMessageToUI(message) {
        if (!this.currentPeer) return;

        const messagesList = document.getElementById('messagesList');
        const messageElement = this.createMessageElement(message);
        messagesList.appendChild(messageElement);

        // Update conversation in memory
        if (!this.conversations.has(this.currentPeer)) {
            this.conversations.set(this.currentPeer, []);
        }
        this.conversations.get(this.currentPeer).push(message);

        // Scroll to bottom
        messagesList.scrollTop = messagesList.scrollHeight;

        // Update conversations list
        this.updateConversationsList();
    }

    async cleanupOldMessages() {
        if (this.messages.length <= this.maxMessages) return;

        // Sort messages by timestamp and keep only the newest ones
        const sortedMessages = this.messages.sort((a, b) =>
            new Date(b.timestamp) - new Date(a.timestamp)
        );

        const messagesToKeep = sortedMessages.slice(0, this.maxMessages);

        // Update the local state
        this.messages = messagesToKeep;
        this.updateMessages(this.messages);
    }

    async clearOldMessages() {
        if (this.messages.length === 0) {
            this.showInfo('No messages to clear');
            return;
        }

        // Keep only the last 20 messages
        const messagesToKeep = this.messages.slice(-20);

        // Update the local state
        this.messages = messagesToKeep;
        this.updateMessages(this.messages);

        this.showSuccess('Cleared old messages');
    }

    // Modal methods
    showConnectModal() {
        document.getElementById('connectModal').classList.add('active');
    }

    showMessageModal() {
        // Refresh the peer list in the dropdown
        const messageTo = document.getElementById('messageTo');
        messageTo.innerHTML = '<option value="">Select a node...</option>';
        this.peers.forEach(peer => {
            const option = document.createElement('option');
            option.value = peer.name;
            option.textContent = `${peer.name} (${peer.address})`;
            messageTo.appendChild(option);
        });

        // If we have a current peer, pre-select it
        if (this.currentPeer) {
            messageTo.value = this.currentPeer;
        }

        document.getElementById('messageModal').classList.add('active');
    }

    showPublishModal() {
        document.getElementById('publishModal').classList.add('active');
    }

    closeModals() {
        document.querySelectorAll('.modal').forEach(modal => {
            modal.classList.remove('active');
        });
    }

    // API call methods
    async connectToPeer() {
        const address = document.getElementById('peerAddress').value;
        const proxy = document.getElementById('connectProxy').value;

        if (!address) {
            this.showError('Please enter a node address');
            return;
        }

        try {
            const result = await this.apiCall('connect', { address, proxy });
            if (result.success) {
                this.showSuccess(`Connected to ${address}`);
                this.closeModals();
                this.loadInitialData();
            } else {
                this.showError(result.error || 'Failed to connect');
            }
        } catch (error) {
            this.showError('Connection failed');
        }
    }

    async sendMessage() {
        const to = document.getElementById('messageTo').value;
        const message = document.getElementById('messageText').value;
        const encrypt = document.getElementById('modalEncrypt').checked;

        if (!to || !message) {
            this.showError('Please select a node and enter a message');
            return;
        }

        try {
            const result = await this.apiCall('send_message', { to, message, encrypt });
            if (result.success) {
                this.showSuccess('Message sent');
                this.closeModals();
                this.loadMessages();
            } else {
                this.showError(result.error || 'Failed to send message');
            }
        } catch (error) {
            this.showError('Failed to send message');
        }
    }

    async publishContent() {
        const content = document.getElementById('publishContent').value;
        const encrypt = document.getElementById('publishEncrypt').checked;

        if (!content) {
            this.showError('Please enter content to publish');
            return;
        }

        try {
            const result = await this.apiCall('publish', { content, encrypt });
            if (result.success) {
                this.showSuccess('Content published');
                this.closeModals();
                this.loadTabData('content');
            } else {
                this.showError(result.error || 'Failed to publish content');
            }
        } catch (error) {
            this.showError('Failed to publish content');
        }
    }

    // Utility methods
    formatTime(timestamp) {
        if (!timestamp) return 'Unknown';
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;

        if (diff < 60000) return 'Just now';
        if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
        if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
        return date.toLocaleDateString();
    }

    showSuccess(message) {
        this.showNotification(message, 'success');
    }

    showError(message) {
        this.showNotification(message, 'error');
    }

    showInfo(message) {
        this.showNotification(message, 'info');
    }

    showNotification(message, type = 'info') {
        const container = document.getElementById('notificationContainer');
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.innerHTML = `
            <i class="fas fa-${type === 'success' ? 'check' : 'exclamation'}-circle"></i>
            <span>${message}</span>
        `;

        container.appendChild(notification);

        // Remove after 3 seconds
        setTimeout(() => {
            notification.remove();
        }, 3000);
    }

    handleQuickAction(action) {
        switch (action) {
            case 'publish':
                this.showPublishModal();
                break;
            case 'message':
                this.showMessageModal();
                break;
            case 'discover':
                this.discoverNodes();
                break;
            case 'security':
                this.switchTab('security');
                break;
        }
    }

    updateDashboard() {
        // Update dashboard data
        this.apiCall('node_info').then(nodeInfo => {
            this.updateNodeInfo(nodeInfo);
        });
    }

    startPeriodicUpdates() {
        // Update dashboard every 10 seconds
        setInterval(() => {
            this.updateDashboard();
        }, 10000);

        // Update messages every 15 seconds if on messages tab
        setInterval(() => {
            if (document.getElementById('messages').classList.contains('active')) {
                this.loadMessages();
            }
        }, 15000);
    }

    // Placeholder methods
    updateSecurityInfo(security) {
        // Simple security info update
        document.getElementById('msgEncryptionStatus').textContent =
            security.message_encryption ? 'Enabled' : 'Disabled';
        document.getElementById('msgEncryptionStatus').className =
            `status-badge ${security.message_encryption ? 'enabled' : 'disabled'}`;
    }

    updateContentList(content) {
        // Simple content list update
        const contentGrid = document.getElementById('contentGrid');
        contentGrid.innerHTML = '';

        (content.items || []).forEach(item => {
            const div = document.createElement('div');
            div.className = 'content-item';
            div.innerHTML = `
                <div class="content-header">
                    <div class="content-key">${item.key}</div>
                </div>
                <div class="content-preview">${item.preview}</div>
                <div class="content-actions">
                    <button class="btn btn-sm">Retrieve</button>
                </div>
            `;
            contentGrid.appendChild(div);
        });
    }
}

// Global functions
function startChatWith(peerName) {
    window.pynetUI.startChatWith(peerName);
}

// Initialize the UI
document.addEventListener('DOMContentLoaded', () => {
    window.pynetUI = new PyNetWebUI();
});

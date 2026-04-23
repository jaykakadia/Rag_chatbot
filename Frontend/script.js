let sessions = {
    'chat_1': {
        id: 'chat_1',
        title: 'Chat 1',
        messages: [],
        sources: [] // Track sources uploaded for this session
    }
};

let currentSessionId = 'chat_1';

// ─── Backend base URL ────────────────────────────────────────────────────────
// Always point to Flask, regardless of how the frontend is opened
const API_BASE = 'http://127.0.0.1:5000';
console.log('✅ script.js loaded. API_BASE =', API_BASE);

// DOM Elements
const chatList = document.getElementById('chat-list');
const messageDisplay = document.getElementById('message-display');
const messageInput = document.getElementById('message-input');
const sendBtn = document.getElementById('send-btn');
const newChatBtn = document.getElementById('new-chat-btn');
const summarizeBtn = document.getElementById('summarize-btn');
const currentChatTitle = document.getElementById('current-chat-title');

// Sources DOM Elements
const sourcesList = document.getElementById('sources-list');
const sourceUpload = document.getElementById('source-upload');
const addSourceBtn = document.getElementById('add-source-btn');
const sourcesSidebar = document.querySelector('.sources-sidebar');

// Initialize
function init() {
    renderSessions();
    renderMessages();
    renderSources();
}

// Render the list of chat sessions in the sidebar
function renderSessions() {
    chatList.innerHTML = '';
    Object.values(sessions).forEach(session => {
        const div = document.createElement('div');
        div.className = `chat-item ${session.id === currentSessionId ? 'active' : ''}`;
        div.textContent = session.title;
        div.onclick = () => switchSession(session.id);
        chatList.appendChild(div);
    });
}

// Switch to a different chat session
function switchSession(sessionId) {
    currentSessionId = sessionId;
    currentChatTitle.textContent = sessions[sessionId].title;
    renderSessions();
    renderMessages();
    renderSources();
}

// Create a new chat session
function createNewChat() {
    const id = `chat_${Date.now()}`;
    const count = Object.keys(sessions).length + 1;
    sessions[id] = {
        id: id,
        title: `Chat ${count}`,
        messages: [],
        sources: []
    };
    switchSession(id);
}

// Render messages for the current session
function renderMessages() {
    messageDisplay.innerHTML = '';
    const messages = sessions[currentSessionId].messages;
    
    messages.forEach(msg => {
        const div = document.createElement('div');
        div.className = `message ${msg.role}-message ${msg.type === 'summary' ? 'summary-message' : ''}`;
        
        if (msg.type === 'summary') {
            const label = document.createElement('span');
            label.className = 'summary-label';
            label.textContent = 'Summary';
            div.appendChild(label);
        }
        
        const content = document.createElement('div');
        content.textContent = msg.content;
        div.appendChild(content);
        
        messageDisplay.appendChild(div);
    });
    
    // Scroll to bottom
    messageDisplay.scrollTop = messageDisplay.scrollHeight;
}

// Render uploaded sources in the right sidebar
function renderSources() {
    const sources = sessions[currentSessionId].sources;
    console.log('renderSources() called. Sources for session', currentSessionId, ':', sources);
    sourcesList.innerHTML = '';

    if (sources.length === 0) {
        sourcesList.innerHTML = `
            <div class="empty-sources">
                <p>Saved sources will appear here</p>
                <p class="subtext">Click Add source above to upload PDFs, text, or data files.</p>
            </div>
        `;
        return;
    }

    sources.forEach(source => {
        const card = document.createElement('div');
        card.className = 'source-card';

        const icon = document.createElement('div');
        icon.className = 'source-icon';
        icon.textContent = getFileIcon(source.name);

        const details = document.createElement('div');
        details.className = 'source-details';
        
        const name = document.createElement('div');
        name.className = 'source-name';
        name.textContent = source.name;
        name.title = source.name;

        const size = document.createElement('div');
        size.className = 'source-size';
        size.textContent = formatFileSize(source.size);

        details.appendChild(name);
        details.appendChild(size);

        card.appendChild(icon);
        card.appendChild(details);

        sourcesList.appendChild(card);
    });
}

// Get icon based on file extension
function getFileIcon(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    const icons = {
        'pdf': '📄',
        'txt': '📝',
        'doc': '📃',
        'docx': '📃',
        'csv': '📊',
        'json': '📋'
    };
    return icons[ext] || '📎';
}

// Format file size for display
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// Upload sources to backend
async function uploadSources(files) {
    if (files.length === 0) return;

    // Show temporary loading state on button
    const originalText = addSourceBtn.textContent;
    addSourceBtn.textContent = 'Uploading...';
    addSourceBtn.disabled = true;

    try {
        const formData = new FormData();
        formData.append('sessionId', currentSessionId);
        
        Array.from(files).forEach(file => {
            formData.append('files', file);
        });

        const response = await fetch(`${API_BASE}/api/upload`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errText = await response.text();
            throw new Error(`Server error ${response.status}: ${errText}`);
        }

        const data = await response.json();
        console.log('Upload success:', data);
        
        // Add the uploaded files to the current session's sources list
        if (data.sources && data.sources.length > 0) {
            sessions[currentSessionId].sources.push(...data.sources);
            renderSources();
        } else {
            alert('No valid files were saved. Check the file type.');
        }
    } catch (error) {
        // Note: `response` is not in scope here — log only `error`
        console.error('Upload error:', error.message);
        alert(`Failed to upload sources: ${error.message}`);
    } finally {
        addSourceBtn.textContent = originalText;
        addSourceBtn.disabled = false;
        sourceUpload.value = ''; // Reset input
    }
}

// Send message to API
async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text) return;

    // Build user message
    const userMsg = { role: 'user', content: text };
    sessions[currentSessionId].messages.push(userMsg);
    renderMessages();
    
    // Clear input
    messageInput.value = '';

    try {
        const payload = {
            sessionId: currentSessionId,
            message: text,
            sources: sessions[currentSessionId].sources.map(s => s.id) // Send array of source IDs
        };

        const response = await fetch(`${API_BASE}/api/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) throw new Error('Failed to send message');

        const data = await response.json();
        
        // Add assistant reply to UI
        sessions[currentSessionId].messages.push({ role: 'assistant', content: data.reply });
        renderMessages();
    } catch (error) {
        console.error('Chat error:', error);
        sessions[currentSessionId].messages.push({ role: 'assistant', content: 'Error: Could not connect to the server.' });
        renderMessages();
    }
}

// Get summary from API
async function summarizeChat() {
    const currentSession = sessions[currentSessionId];
    if (currentSession.messages.length === 0) return;

    try {
        const response = await fetch(`${API_BASE}/api/summary`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                sessionId: currentSessionId,
                messages: currentSession.messages.filter(m => m.type !== 'summary') // Don't summarize summaries
            })
        });

        if (!response.ok) throw new Error('Failed to get summary');

        const data = await response.json();
        
        // Add summary as a special message
        sessions[currentSessionId].messages.push({ 
            role: 'assistant', 
            content: data.summary,
            type: 'summary' 
        });
        renderMessages();
    } catch (error) {
        console.error('Error:', error);
        alert('Could not generate summary.');
    }
}

// Event Listeners
sendBtn.addEventListener('click', sendMessage);
messageInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

newChatBtn.addEventListener('click', createNewChat);
summarizeBtn.addEventListener('click', summarizeChat);

addSourceBtn.addEventListener('click', () => sourceUpload.click());
sourceUpload.addEventListener('change', (e) => {
    uploadSources(e.target.files);
});

// Drag and Drop for Sources sidebar
sourcesSidebar.addEventListener('dragover', (e) => {
    e.preventDefault();
    sourcesSidebar.classList.add('drag-over');
});

sourcesSidebar.addEventListener('dragleave', () => {
    sourcesSidebar.classList.remove('drag-over');
});

sourcesSidebar.addEventListener('drop', (e) => {
    e.preventDefault();
    sourcesSidebar.classList.remove('drag-over');
    if (e.dataTransfer.files.length > 0) {
        uploadSources(e.dataTransfer.files);
    }
});

// Start the app
init();

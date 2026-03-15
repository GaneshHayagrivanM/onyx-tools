import React, { useState, useEffect, useRef } from 'react';
import AgentStatusColumn from './components/AgentStatusColumn';
import MainCanvas from './components/MainCanvas';
import { Send } from 'lucide-react';
import './Layout.css';

function App() {
  const [messages, setMessages] = useState([]);
  const [agentStates, setAgentStates] = useState({
    analyst: 'IDLE',
    architect: 'IDLE',
    builder: 'IDLE',
    reviewer: 'IDLE',
    budget: 'IDLE'
  });
  const [logs, setLogs] = useState([]);
  const [imageData, setImageData] = useState(null);
  const [budgetReport, setBudgetReport] = useState(null);
  const wsRef = useRef(null);
  const [agentWidth, setAgentWidth] = useState(450);
  const isResizing = useRef(false);

  // Define core agents
  const coreAgents = ['analyst', 'architect', 'builder', 'reviewer', 'budget'];

  useEffect(() => {
    const handleMouseMove = (e) => {
      if (!isResizing.current) return;
      // Offset = padding-lg (24px) + gap-sm (8px for first gap)
      const newWidth = e.clientX - 32; 
      if (newWidth > 250 && newWidth < 800) {
        setAgentWidth(newWidth);
      }
    };

    const handleMouseUp = () => {
      isResizing.current = false;
      document.body.style.cursor = 'default';
      document.body.style.userSelect = 'auto';
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, []);

  const startResizing = (e) => {
    isResizing.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  };

  useEffect(() => {
    // Initial system message
    setMessages([{ role: 'system', content: 'Environment initialized. Awaiting architectural constraints.' }]);
  }, []);

  const connectWebSocket = (prompt) => {
    // Reset state for new run
    setAgentStates({ analyst: 'IDLE', architect: 'IDLE', builder: 'IDLE', reviewer: 'IDLE', budget: 'IDLE' });
    setLogs([]);
    setBudgetReport(null);

    if (wsRef.current) {
      wsRef.current.close();
    }

    const ws = new WebSocket('ws://localhost:8000/ws/workflow');
    wsRef.current = ws;

    ws.onopen = () => {
      ws.send(JSON.stringify({ prompt }));
      setMessages(prev => [...prev, { role: 'user', content: prompt }]);
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === 'info' || data.type === 'success' || data.type === 'error') {
        setLogs(prev => [...prev, { type: data.type, text: data.message }]);
        if (data.type === 'success' || data.type === 'error') {
          // Reset all agents to idle on finish
          setAgentStates({ analyst: 'IDLE', architect: 'IDLE', builder: 'IDLE', reviewer: 'IDLE', budget: 'IDLE' });
        }
      } else if (data.type === 'node_update') {
        const nodeName = data.node;

        // Update agent states based on active node
        if (coreAgents.includes(nodeName)) {
          setAgentStates(prev => {
            const newState = { analyst: 'IDLE', architect: 'IDLE', builder: 'IDLE', reviewer: 'IDLE', budget: 'IDLE' };
            newState[nodeName] = 'PROCESSING';
            return newState;
          });
        }

        if (data.data?.messages) {
          data.data.messages.forEach(msg => {
            if (msg.role === 'ai') {
              let content = msg.content;
              // Handle array of blocks from Gemini
              if (Array.isArray(content)) {
                content = content
                  .map(c => {
                    if (typeof c === 'string') return c;
                    if (c.type === 'text') return c.text;
                    if (c.text) return c.text;
                    return '';
                  })
                  .filter(text => text)
                  .join('\\n\\n');
              } else if (typeof content === 'object' && content !== null) {
                content = content.text || JSON.stringify(content);
              }
              if (!content && msg.tool_calls?.length) {
                content = `Calling tools: ${msg.tool_calls.map(tc => tc.name).join(', ')}`;
              }
              if (content) {
                setMessages(prev => [...prev, { role: 'ai', agent: nodeName.toUpperCase(), content, thought: msg.thought }]);

                // If this is the budget agent, save its textual output to display in the modal
                if (nodeName === 'budget') {
                  setBudgetReport(content);
                }
              }
            } else if (msg.role === 'tool') {
              if (msg.is_image) {
                setImageData(msg.raw_content);
                setLogs(prev => [...prev, { type: 'success', text: `Generated floorplan image from ${msg.name}` }]);
              } else {
                // Shorten tool output for logs so it doesn't flood vertically too much
                let textContent = typeof msg.content === 'object' ? JSON.stringify(msg.content) : String(msg.content);
                if (textContent.length > 100) textContent = textContent.substring(0, 97) + '...';
                setLogs(prev => [...prev, { type: 'info', text: `Tool ${msg.name} returned: ${textContent}` }]);
              }
            }
          });
        }
      }
    };

    ws.onerror = (err) => {
      setLogs(prev => [...prev, { type: 'error', text: 'WebSocket connection error' }]);
      setAgentStates({ analyst: 'IDLE', architect: 'IDLE', builder: 'IDLE', reviewer: 'IDLE', budget: 'IDLE' });
    };
  };

  const handleSendMessage = (e) => {
    e.preventDefault();
    const inputStr = e.target.elements.prompt.value;
    if (inputStr.trim()) {
      connectWebSocket(inputStr);
      e.target.reset();
    }
  };

  return (
    <div className="app-container">
      {/* Top Navigation */}
      <nav className="top-nav">
        <div className="logo">
          <span className="logo-icon">▲</span> ONYX<span className="logo-accent">CONSTRUCTION</span>
        </div>
        <div className="user-profile">
          <div className="avatar"></div>
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="main-content" style={{ '--agent-width': `${agentWidth}px` }}>
        <AgentStatusColumn agentStates={agentStates} logs={logs} messages={messages} />
        <div className="resize-handle" onMouseDown={startResizing} />
        <MainCanvas imageData={imageData} budgetReport={budgetReport} />
      </main>

      {/* Floating Input Bar */}
      <div className="floating-input-container">
        <form onSubmit={handleSendMessage} className="floating-input-wrapper">
          <input
            name="prompt"
            type="text"
            placeholder="Type your construction request..."
            className="floating-command-input"
            autoComplete="off"
          />
          <button type="submit" className="floating-send-btn">
            <Send size={20} />
          </button>
        </form>
      </div>
    </div>
  );
}

export default App;

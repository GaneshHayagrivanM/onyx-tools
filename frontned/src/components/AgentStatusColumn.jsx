import React, { useRef, useEffect } from 'react';
import { Shield, Sun, Box } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './AgentColumn.css';

const AgentCard = ({ name, title, state, icon: Icon, activeColor = 'var(--text-accent)', messages = [] }) => {
    const isProcessing = state !== 'IDLE';
    const messagesEndRef = useRef(null);

    // Auto-scroll to bottom of active agent
    useEffect(() => {
        if (messagesEndRef.current && isProcessing) {
            messagesEndRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
    }, [messages, isProcessing]);

    return (
        <div className={`agent-card panel ${isProcessing ? 'processing' : ''}`} style={{ '--active-color': activeColor }}>
            <div className="card-header">
                <div>
                    <h3 className="agent-title">{title}</h3>
                    <span className="agent-status">STATUS: {state}</span>
                </div>
                <div className="icon-wrapper">
                    {Icon && <Icon size={16} />}
                </div>
            </div>

            <div className="agent-messages">
                {messages.length === 0 ? (
                    <div className="empty-state-message">Waiting for tasks...</div>
                ) : (
                    messages.map((msg, idx) => (
                        <div key={idx} className="agent-message-block">
                            {msg.thought && (
                                <div className="thought-block">
                                    <div className="thought-header">Thinking Process</div>
                                    <div className="thought-content">
                                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.thought}</ReactMarkdown>
                                    </div>
                                </div>
                            )}
                            {msg.content && (
                                <div className="output-content">
                                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                                </div>
                            )}
                        </div>
                    ))
                )}
                <div ref={messagesEndRef} />
            </div>

            {isProcessing && (
                <div className="progress-container">
                    <div className="progress-bar">
                        <div className="progress-fill"></div>
                    </div>
                </div>
            )}
        </div>
    );
};

const AgentStatusColumn = ({ agentStates, logs, messages = [] }) => {

    // Filter messages for each agent
    const getMessagesForAgent = (agentName) => {
        return messages.filter(msg => msg.role === 'ai' && msg.agent === agentName.toUpperCase());
    };

    return (
        <div className="agent-column">
            <div className="agents-list">
                <AgentCard
                    name="analyst"
                    title="REQUIREMENTS ANALYST"
                    state={agentStates.analyst}
                    icon={Sun}
                    activeColor="#fbbf24"
                    messages={getMessagesForAgent('analyst')}
                />
                <AgentCard
                    name="architect"
                    title="DESIGN ARCHITECT"
                    state={agentStates.architect}
                    icon={Shield}
                    messages={getMessagesForAgent('architect')}
                />
                <AgentCard
                    name="builder"
                    title="AUTOCAD ENGINEER"
                    state={agentStates.builder}
                    icon={Box}
                    activeColor="#60a5fa"
                    messages={getMessagesForAgent('builder')}
                />
                <AgentCard
                    name="reviewer"
                    title="FLOOR PLAN REVIEWER"
                    state={agentStates.reviewer}
                    icon={Box} // Reusing box icon, or alternatively a DollarSign/Lock
                    activeColor="#10b981"
                    messages={getMessagesForAgent('reviewer')}
                />
            </div>

            <div className="live-execution panel">
                <div className="execution-header">
                    <div className="title-area">
                        <div className="pulse-dot"></div>
                        <span className="section-title">LIVE EXECUTION</span>
                    </div>
                    <span className="time-metric">RUNTIME: {logs.length ? "0.4s" : "0.0s"}</span>
                </div>
                <div className="terminal-view">
                    {logs.map((log, i) => (
                        <div key={i} className="log-line">
                            <span className="log-prompt">&gt;</span>
                            <span className={log.type || 'info'}>{log.text}</span>
                        </div>
                    ))}
                    {!logs.length && (
                        <div className="log-line">
                            <span className="log-prompt">&gt;</span>
                            <span className="idle">Awaiting execution...</span>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default AgentStatusColumn;

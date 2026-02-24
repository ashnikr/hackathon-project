import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import './App.css';

const STEP_COLORS = ['#60a5fa', '#34d399', '#fbbf24', '#f97316', '#a78bfa', '#c084fc'];

function LogLine({ line }) {
  // Separator line
  if (line.startsWith('═')) {
    return <div className="log-sep" />;
  }
  // Empty line
  if (!line.trim()) {
    return <div className="log-spacer" />;
  }
  // Step header: "STEP N ▸ TITLE"
  const stepMatch = line.match(/^STEP (\d+) ▸ (.+)/);
  if (stepMatch) {
    const color = STEP_COLORS[(parseInt(stepMatch[1]) - 1) % STEP_COLORS.length];
    return (
      <div className="log-step" style={{ borderLeftColor: color }}>
        <span className="log-step-num" style={{ color }}>STEP {stepMatch[1]}</span>
        <span className="log-step-title">{stepMatch[2]}</span>
      </div>
    );
  }
  // Success lines (✓)
  if (line.includes('✓')) {
    return <div className="log-line"><span className="log-text success">{line}</span></div>;
  }
  // Warning / failure lines (⚠ ✗)
  if (line.includes('⚠') || line.includes('✗')) {
    return <div className="log-line"><span className="log-text warning">{line}</span></div>;
  }
  // Arrow result lines (→ N sources)
  if (line.trim().startsWith('→')) {
    return <div className="log-line"><span className="log-text arrow">{line}</span></div>;
  }
  // Sub-question lines (Q1. Q2. ...)
  if (/^\s+Q\d+\./.test(line)) {
    return <div className="log-line"><span className="log-text question">{line}</span></div>;
  }
  // Verdict lines
  if (line.includes('Verdict') || line.includes('verdict')) {
    const good = line.includes('SUFFICIENT') && !line.includes('INSUFFICIENT');
    return <div className="log-line"><span className="log-text" style={{ color: good ? '#34d399' : '#f97316' }}>{line}</span></div>;
  }
  // Query lines ([2.1] [4.1] ...)
  if (/^\s+\[\d/.test(line)) {
    return <div className="log-line"><span className="log-text query">{line}</span></div>;
  }
  // Default
  return <div className="log-line"><span className="log-text dim">{line}</span></div>;
}

function ConfidenceBar({ value }) {
  const num = parseInt(value) || 0;
  const color = num >= 75 ? '#10b981' : num >= 50 ? '#f59e0b' : '#ef4444';
  const label = num >= 75 ? 'High' : num >= 50 ? 'Medium' : 'Low';
  return (
    <div className="confidence-block">
      <div className="confidence-header">
        <span>Confidence Score</span>
        <div className="confidence-right">
          <span className="confidence-label-badge" style={{ color, background: color + '20', borderColor: color + '40' }}>{label}</span>
          <span className="confidence-pct" style={{ color }}>{value}</span>
        </div>
      </div>
      <div className="confidence-track">
        <div className="confidence-fill" style={{ width: `${num}%`, background: `linear-gradient(90deg, ${color}aa, ${color})` }} />
      </div>
    </div>
  );
}

function App() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const logRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [result]);

  const runResearch = async () => {
    if (!query.trim() || loading) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const res = await axios.post('http://localhost:8000/research', { query });
      setResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Connection failed. Is the backend running?');
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); runResearch(); }
  };

  const downloadReport = () => {
    if (!result) return;
    const blob = new Blob([result.final_report], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `research-report-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const exampleQueries = [
    'Compare India vs US semiconductor policy',
    'Impact of AI on healthcare 2025',
    'Future of quantum computing',
  ];

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <div className="header-inner">
          <div className="logo-row">
            <div className="logo-icon">
              <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
                <polygon points="14,2 26,8 26,20 14,26 2,20 2,8" fill="none" stroke="url(#g)" strokeWidth="1.5"/>
                <polygon points="14,7 21,11 21,17 14,21 7,17 7,11" fill="url(#g2)" opacity="0.3"/>
                <circle cx="14" cy="14" r="3" fill="url(#g)"/>
                <defs>
                  <linearGradient id="g" x1="0" y1="0" x2="28" y2="28" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#6366f1"/><stop offset="1" stopColor="#a78bfa"/>
                  </linearGradient>
                  <linearGradient id="g2" x1="0" y1="0" x2="28" y2="28" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#6366f1"/><stop offset="1" stopColor="#a78bfa"/>
                  </linearGradient>
                </defs>
              </svg>
            </div>
            <h1 className="logo-text">Autonomous Research Agent</h1>
          </div>
          <p className="tagline">Multi-step AI reasoning · Real-time web search · Structured synthesis</p>
        </div>
      </header>

      {/* Search */}
      <section className="search-section">
        <div className="search-inner">
          <div className="search-box">
            <textarea
              ref={textareaRef}
              className="search-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask any complex research question..."
              rows={2}
            />
            <button className="run-btn" onClick={runResearch} disabled={loading || !query.trim()}>
              {loading
                ? <><span className="spinner" /> Researching...</>
                : <><span className="btn-icon">⚡</span> Run Research</>
              }
            </button>
          </div>
          {!result && !loading && (
            <div className="examples">
              <span className="examples-label">Try:</span>
              {exampleQueries.map((q) => (
                <button key={q} className="example-chip" onClick={() => setQuery(q)}>{q}</button>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Error */}
      {error && (
        <div className="error-wrap">
          <div className="error-banner">
            <span className="error-icon">⚠</span> {error}
          </div>
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div className="loading-screen">
          <div className="loading-orb" />
          <p className="loading-title">Agent is reasoning...</p>
          <p className="loading-sub">Planning · Searching · Evaluating · Synthesizing</p>
          <div className="loading-steps">
            {['Planner', 'Search', 'Evaluator', 'Synthesizer'].map((s, i) => (
              <div key={s} className="loading-step" style={{ animationDelay: `${i * 0.3}s` }}>{s}</div>
            ))}
          </div>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="results-layout">
          {/* Left: Thinking Log */}
          <div className="panel thinking-panel">
            <div className="panel-header">
              <span className="panel-icon">🧠</span>
              <h2>Thinking Log</h2>
              <span className="step-count">{result.thinking_log.split('\n').filter(Boolean).length} steps</span>
            </div>
            <div className="log-scroll" ref={logRef}>
              {result.thinking_log.split('\n').map((line, i) => (
                <LogLine key={i} line={line} />
              ))}
              <div className="log-done">✓ Research complete</div>
            </div>
          </div>

          {/* Right: Report */}
          <div className="panel report-panel">
            <div className="panel-header">
              <span className="panel-icon">📋</span>
              <h2>Research Report</h2>
              <button className="download-btn" onClick={downloadReport}>↓ Download .md</button>
            </div>

            <div className="report-scroll">
              <ConfidenceBar value={result.confidence} />

              <div className="report-body">
                <ReactMarkdown>{result.final_report}</ReactMarkdown>
              </div>

              {result.sources.length > 0 && (
                <div className="sources-block">
                  <div className="sources-title">
                    <span className="sources-icon">🔗</span>
                    Sources <span className="sources-count">{result.sources.length}</span>
                  </div>
                  <div className="sources-list">
                    {result.sources.map((src, i) => (
                      <a key={i} href={src.url} target="_blank" rel="noopener noreferrer" className="source-row">
                        <span className="source-num">{i + 1}</span>
                        <div className="source-info">
                          <span className="source-title">{src.title || 'Untitled'}</span>
                          <span className="source-url">{src.url}</span>
                        </div>
                        <span className="source-arrow">↗</span>
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;

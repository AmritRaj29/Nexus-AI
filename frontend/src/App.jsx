import Answer from './Answer';
import { useEffect, useMemo, useState } from 'react';
import { Activity, ArrowDown, ArrowUp, Bot, Brain, Calculator, Check, ChevronDown, Code2, Command, FileText, Globe2, Image, Menu, MessageSquare, Paperclip, Plus, Search, Settings2, Shield, Sparkles, Workflow, X, Zap } from 'lucide-react';
import { getHealth, getModels, getConversations, getConversation, getPlugins, runPlugin, sendChat, togglePlugin } from './api';

const starterPrompts = [
  { icon: Code2, title: 'Build something', text: 'Help me plan and build a React application.' },
  { icon: Globe2, title: 'Research a topic', text: 'Explain how modern AI agents work and cite what I should investigate.' },
  { icon: FileText, title: 'Work with documents', text: 'Help me design a workflow for analysing PDF documents.' },
  { icon: Workflow, title: 'Automate a task', text: 'Help me design a safe task automation workflow.' },
];

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [plugins, setPlugins] = useState([]);
  const [health, setHealth] = useState('checking');
  const [panel, setPanel] = useState('');
  const [mobileNav, setMobileNav] = useState(false);
  const [notice, setNotice] = useState('');
  const [calcExpression, setCalcExpression] = useState('12 * (8 + 4)');
  const [calcResult, setCalcResult] = useState(null);
  const [models, setModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState('');
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);

  async function refresh() {
    try {
      const [h, p, c] = await Promise.all([getHealth(), getPlugins(), getConversations()]);
      setHealth(h.status); setPlugins(p.plugins || []); setConversations(c.conversations || []);
      try {
        const m = await getModels();
        setModels(m.models || []);
        if (!selectedModel && m.models?.length) setSelectedModel(m.models.find(x=>x.id===m.default)?.id || m.models[0].id);
        if (!m.models?.length) setHealth("degraded");
      } catch { setModels([]); setHealth("degraded"); }
    } catch { setHealth('offline'); }
  }
  useEffect(() => { refresh(); }, []);

  const enabledCount = useMemo(() => plugins.filter(p => p.enabled).length, [plugins]);

  async function openConversation(id) { if(busy)return; setInput("");
    try { const data = await getConversation(id); setConversationId(id); setMessages(data.messages.map(m => ({role:m.role,content:m.content}))); setPanel(''); setMobileNav(false); }
    catch (error) { setNotice(error.message); }
  }

  async function submit(text = input) {
    const content = text.trim();
    if (!content || busy) return;
    const next = [...messages, { role:'user', content }];
    setMessages(next); setInput(''); setBusy(true); setNotice('');
    try {
      const result = await sendChat(next.slice(-39).map(({role, content}) => ({role, content})), conversationId, selectedModel || undefined);
      setConversationId(result.conversation_id);
      setMessages([...next, { role:'assistant', content:result.reply }]);
      getConversations().then(saved=>setConversations(saved.conversations || [])).catch(()=>setNotice("Reload to refresh history."));
    } catch (error) {
      setMessages(messages); setInput(content); setNotice(error.message || "Check your model connection.");
    } finally { setBusy(false); }
  }

  async function changePlugin(plugin) {
    try {
      const result = await togglePlugin(plugin.id, !plugin.enabled);
      setPlugins(current => current.map(p => p.id === plugin.id ? result.plugin : p));
    } catch (error) { setNotice(error.message); }
  }

  async function calculate() {
    try {
      const result = await runPlugin('calculator', { expression:calcExpression });
      setCalcResult(String(result.result.result)); setNotice('');
    } catch (error) { setNotice(error.message); setCalcResult(null); }
  }

  function newChat() { if(busy)return; setPanel(""); setInput(""); setMessages([]); setConversationId(null); setNotice(''); setMobileNav(false); }
  useEffect(()=>{if(messages.length)document.querySelector(".message:last-child")?.scrollIntoView({block:"start"})},[messages.length,busy]);
  const showWelcome = messages.length === 0;

  return (
    <div className="app-shell">
      {mobileNav && <button className="mobile-scrim" onClick={() => setMobileNav(false)} aria-label="Close navigation" />}
      <aside className={`sidebar ${mobileNav ? 'sidebar-open' : ''}`}>
        <div className="brand"><div className="brand-mark"><Command size={20}/></div><div><b>NEXUS</b><span>INTELLIGENCE OS</span></div><button className="icon-btn mobile-close" onClick={() => setMobileNav(false)}><X size={18}/></button></div>
        <button className="new-chat" onClick={newChat}><Plus size={17}/> New conversation</button>
        <div className="nav-label">WORKSPACE</div>
        <button className="nav-item active" onClick={() => (setMobileNav(false), setPanel(''))}><MessageSquare size={17}/> AI Chat</button>
        <div className="nav-label">RECENT CHATS</div>
        <div className="history-list">{conversations.slice(0,7).map(c => <button className={`history-item ${conversationId === c.id ? 'selected' : ''}`} key={c.id} onClick={() => openConversation(c.id)}><MessageSquare size={13}/><span>{c.title}</span></button>)}</div>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('agents'))}><Workflow size={17}/> AI Agents <span className="soon">SOON</span></button>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('models'))}><Brain size={17}/> Model hub</button>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('plugins'))}><Zap size={17}/> Plugin marketplace <span className="count">{plugins.length}</span></button>
        <div className="nav-label nav-label-spaced">TOOLS</div>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('calculator'))}><Calculator size={17}/> Calculator</button>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('research'))}><Globe2 size={17}/> Research <span className="soon">SOON</span></button>
        <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('files'))}><FileText size={17}/> File workspace <span className="soon">SOON</span></button>
        <div className="sidebar-bottom">
          <div className="system-card"><div className="system-top"><span><Activity size={14}/> SYSTEM STATUS</span><i className={health === 'ok' ? 'dot online' : 'dot'} /></div><b>{health === 'ok' ? 'Model list available' : health === 'offline' ? 'Backend unavailable' : health==='degraded' ? 'Model unavailable' : 'Connecting...'}</b><small>{enabledCount} active plugins · Local workspace</small></div>
          <button className="nav-item" onClick={() => (setMobileNav(false), setPanel('settings'))}><Settings2 size={17}/> Settings</button>
          <div className="profile"><div className="avatar">N</div><div><b>NEXUS Workspace</b><small>Personal environment</small></div><ChevronDown size={15}/></div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar"><div className="top-left"><button className="icon-btn mobile-menu" onClick={() => setMobileNav(true)}><Menu size={19}/></button><span className="crumb">Workspace</span><span className="slash">/</span><b>{panel ? panel[0].toUpperCase()+panel.slice(1) : 'AI Chat'}</b></div><div className="top-actions"><span className="provider-pill"><i className={health === 'ok' ? 'dot online' : 'dot'}/>{health === 'ok' ? 'API connected' : 'Not connected'}</span><button className="icon-btn" onClick={() => (setMobileNav(false), setPanel('settings'))} title="Settings"><Settings2 size={18}/></button></div></header>

        {panel === '' && <section className={`chat-area ${showWelcome ? 'welcome' : ''}`}>
          {showWelcome ? <div className="welcome-content">
            <div className="orb-wrap"><div className="orb"><Sparkles size={30}/></div><div className="orb-ring ring-one"/><div className="orb-ring ring-two"/></div>
            <div className="eyebrow"><span/> YOUR INTELLIGENCE WORKSPACE</div>
            <h1>What can we <em>create</em><br/>together?</h1>
            <p className="welcome-sub">One place for ideas, code, research and everything you're building.</p>
            <div className="prompt-grid">{starterPrompts.map(item => <button className="prompt-card" key={item.title} onClick={() => submit(item.text)}><item.icon size={18}/><b>{item.title}</b><span>{item.text}</span></button>)}</div>
          </div> : <div className="conversation">{messages.map((m, i) => <div className={`message ${m.role}`} key={i}><div className="message-avatar">{m.role === 'assistant' ? <Command size={16}/> : 'Y'}</div><div className="message-body"><b>{m.role === 'assistant' ? 'NEXUS' : 'You'}</b>{m.role==='assistant'?<Answer text={m.content}/>:<p>{m.content}</p>}</div></div>)}{busy && <div className="message assistant"><div className="message-avatar"><Command size={16}/></div><div className="typing"><i/><i/><i/> NEXUS is thinking</div></div>}</div>}
          <div className="composer-wrap"><form className="composer" onSubmit={e => {e.preventDefault(); submit();}}><textarea disabled={busy} value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => {if(e.key === 'Enter' && !e.shiftKey){e.preventDefault();submit();}}} placeholder="Message NEXUS... ask anything, build anything" rows={2}/><div className="composer-bottom"><div className="composer-tools"><button type="button" title="Attachments (coming soon)" onClick={() => setNotice('File uploads are on the roadmap.')}><Paperclip size={17}/></button><label className="model-select-label"><Sparkles size={13}/><select value={selectedModel} onChange={e => setSelectedModel(e.target.value)} aria-label="Choose model"><option value="">Default model</option>{models.map(m => <option key={m.id} value={m.id}>{m.id}</option>)}</select></label></div><button className="send-btn" disabled={!input.trim() || busy} type="submit"><ArrowUp size={18}/></button></div></form><div className="composer-hint">{selectedModel || 'Start Ollama and refresh'} <span>Enter to send · Shift + Enter for new line</span></div></div>
          {notice && <div className="notice">{notice}<button onClick={() => setNotice('')}><X size={14}/></button></div>}
        </section>}

        {panel === 'plugins' && <section className="panel-page"><div className="page-heading"><div className="eyebrow">EXTEND YOUR WORKSPACE</div><h1>Plugin <em>marketplace</em></h1><p>Turn capabilities on or off. New plugins can be added through the backend registry.</p></div><div className="plugin-list">{plugins.map(p => <div className="plugin-card" key={p.id}><div className="plugin-icon"><Zap size={20}/></div><div className="plugin-info"><b>{p.name}</b><span>{p.description}</span><small>{p.category} · v{p.version}</small></div><button className={`toggle ${p.enabled ? 'enabled' : ''}`} onClick={() => changePlugin(p)} aria-label={`Toggle ${p.name}`}><i/></button></div>)}</div></section>}

        {panel && notice && <div className="notice">{notice}<button onClick={()=>setNotice("")}>Dismiss</button></div>}
        {panel === 'calculator' && <section className="panel-page"><div className="page-heading"><div className="eyebrow">BUILT-IN TOOL</div><h1>Smart <em>calculator</em></h1><p>Runs through the NEXUS calculator plugin on your backend.</p></div><div className="tool-card"><label>Expression</label><input value={calcExpression} onChange={e => setCalcExpression(e.target.value)} onKeyDown={e => e.key === 'Enter' && calculate()}/><button className="primary-btn" onClick={calculate}><Calculator size={16}/> Calculate</button>{calcResult !== null && <div className="calc-result"><small>RESULT</small><strong>{calcResult}</strong></div>}</div></section>}

        {panel && !['plugins','calculator'].includes(panel) && <section className="panel-page"><div className="page-heading"><div className="eyebrow">NEXUS WORKSPACE</div><h1>{panel === 'models' ? 'Model' : panel === 'settings' ? 'Workspace' : panel[0].toUpperCase()+panel.slice(1)} <em>{panel === 'models' ? 'hub' : panel === 'settings' ? 'settings' : 'module'}</em></h1><p>{panel === 'models' ? 'Choose and configure the AI provider in backend/.env. Provider credentials stay on the server.' : 'This module is part of the extensible NEXUS architecture.'}</p></div><div className="tool-card"><div className="module-icon"><Shield size={22}/></div><h3>{panel === 'models' ? 'Provider configuration' : 'Foundation module'}</h3><p>{panel === 'models' ? 'Supported now: OpenAI-compatible APIs and Ollama. Set AI_PROVIDER and model details in backend/.env, then restart the backend.' : 'This module is scaffolded for future development. The plugin system is live and ready to expand.'}</p><code>backend/.env · backend/app/plugins/</code></div></section>}
      </main>
    </div>
  );
}
